# Building an Interpreter or Code Generator

A DSL practice project walks learners through the complete lifecycle of a small language: syntax design, source parsing, intermediate model construction, semantic checking, and turning the model into observable behavior. Two common implementation paths are an **interpreter** and a **code generator (codegen)**.

An interpreter reads the DSL model and directly evaluates or executes it within a runtime controlled by the project. A code generator transforms the DSL model into another language or artifact, such as Java source, SQL, JSON Schema, configuration, or a workflow definition. Both paths can share the lexer, parser, AST, type checker, and semantic model; they differ mainly in the backend.

This project should start with a DSL that has a small scope and clear objectives. For example, an expression language for calculating order prices, a DSL describing approval rules, or a DSL declaring entities and operations. There is no need to build a general-purpose language from the start. What matters is having a working vertical slice from source text to final output, then expanding feature by feature.

## 1. Choosing a problem and project goals

Before writing a parser, clarify what the DSL describes and who will use it.

Suitable problems include:
- Expression DSL: evaluating expressions and variables.
- Rule DSL: conditions and actions.
- Query DSL: filtering, sorting, and projecting data.
- Configuration DSL: declaring application configuration.
- Workflow DSL: describing steps and state transition conditions.
- Schema DSL: declaring entities, fields, and relationships.
- API DSL: declaring endpoints, inputs, and responses.

Example of choosing a small Rule DSL:

~~~text
rule "bulk-discount" {
    when order.quantity >= 10
    then order.discountRate = 0.10
}
~~~

Goals may include:
- Reading DSL source from a file.
- Parsing into an AST.
- Resolving field names and types.
- Detecting errors before execution.
- Executing rules against Java objects.
- Or generating equivalent Java source that compiles cleanly.

Define deliverables from the outset:
- A CLI with compile/run commands.
- A Java library with a clean API.
- A suite of DSL fixtures.
- Diagnostics with source locations.
- Automated tests.
- A small integration example inside an application.

## 2. How do an interpreter and a code generator differ?

| Criterion | Interpreter | Code generator |
|---|---|---|
| Output | Runtime values or behavior | Source code or artifacts |
| Execution | Directly over AST/IR | Another compiler/backend executes output |
| Processing time | Potentially on every run | Usually generated ahead of time then run |
| Debugging | Can attach traces to AST nodes | Needs source maps between DSL and generated code |
| Portability | Depends on interpreter runtime | Depends on target and generated runtime |
| Optimization | Runtime optimization or compiled expressions | Optimizes output code/artifacts |
| Use cases | Rule evaluation, expressions, workflows | Java, SQL, schemas, configs, client SDKs |

An interpreter fits when:
- The DSL needs rapid changes and flexible execution.
- You want to keep runtime semantics in one place.
- You do not want to generate and compile source for every change.
- You need per-expression or per-rule tracing.

Codegen fits when:
- You want to leverage an existing compiler or runtime.
- You need standalone deployable artifacts.
- You want to generate type-safe code.
- You need integration with an existing build system or toolchain.
- You want to target multiple languages or platforms.

Both backends can be built over the same front end. This is a good way to test whether the semantic model is independent of execution strategy.

## 3. Overall architecture

A basic pipeline:

~~~mermaid
flowchart TD
    A[DSL source] --> B[Lexer]
    B --> C[Parser]
    C --> D[AST]
    D --> E[Name resolution]
    E --> F[Type checking]
    F --> G[Semantic model or IR]
    G --> H[Interpreter]
    G --> I[Code generator]
    H --> J[Runtime result]
    I --> K[Generated artifact]
    K --> L[Target compiler or runtime]
~~~

Layer responsibilities:

- Lexer: converts characters into tokens.
- Parser: checks grammar and builds an AST.
- AST: represents syntactic structure.
- Name resolver: looks up referenced symbols.
- Type checker: checks types and conversions.
- Semantic model/IR: represents resolved meaning.
- Interpreter: evaluates the IR.
- Codegen: emits target artifacts.
- Target runtime/compiler: executes generated artifacts.

Do not place all logic in the parser or generator. Separating layers keeps each contract testable and supports multiple backends.

## 4. Limiting the first version of the language

A first version should have few constructs yet be complete.

Example Expression DSL:
- Literals: numbers, strings, booleans.
- Variable references.
- Arithmetic: addition, subtraction, multiplication, division.
- Comparisons: equal, not equal, greater than, less than.
- Logical: and, or, not.
- Parentheses.
- Variable declarations.
- If expressions or rule conditions.

Example:

~~~text
let subtotal = quantity * unitPrice
let eligible = quantity >= 10 and customer.isMember
if eligible {
    subtotal * 0.90
} else {
    subtotal
}
~~~

Defer:
- User-defined functions.
- Generic types.
- Macros.
- Dynamic reflection.
- Arbitrary plugin execution.
- Concurrency.
- Complex module systems.

Once core semantics stabilize, add features based on real demand.

## 5. Defining the grammar

The grammar is the syntactic contract. A small grammar can be written in EBNF:

~~~text
program       = { statement } ;
statement     = variableDecl | ruleDecl | expressionStmt ;
variableDecl  = "let" identifier "=" expression ;
ruleDecl      = "rule" stringLiteral "{" "when" expression
                "then" statement "}" ;
expressionStmt = expression ;

expression    = logicalOr ;
logicalOr     = logicalAnd { "or" logicalAnd } ;
logicalAnd    = equality { "and" equality } ;
equality      = comparison { ("==" | "!=") comparison } ;
comparison    = term { (">" | ">=" | "<" | "<=") term } ;
term          = factor { ("+" | "-") factor } ;
factor        = unary { ("*" | "/") unary } ;
unary         = ("!" | "-") unary | primary ;
primary       = number | string | boolean | identifier
              | "(" expression ")" ;
~~~

The grammar expresses precedence: multiplication/division have higher precedence than addition/subtraction; comparisons have higher precedence than logical and/or.

Also define:
- Comment syntax.
- String escapes.
- Decimal literals.
- Identifier character set.
- Whitespace.
- End-of-file behavior.
- Error recovery.
- Reserved keywords.

Do not infer the grammar solely from example sources. An explicit grammar keeps the parser, formatter, editor, and documentation aligned.

## 6. Designing tokens and lexer

The lexer reads source and produces a token stream. Tokens should store kind, lexeme or literal value, and source span.

Token example:

~~~java
enum TokenKind {
    IDENTIFIER,
    NUMBER,
    STRING,
    LET,
    RULE,
    WHEN,
    THEN,
    TRUE,
    FALSE,
    PLUS,
    MINUS,
    STAR,
    SLASH,
    EQUAL_EQUAL,
    BANG_EQUAL,
    LEFT_PAREN,
    RIGHT_PAREN,
    LEFT_BRACE,
    RIGHT_BRACE,
    EOF
}

record SourceSpan(
    String sourceName,
    int startOffset,
    int endOffset,
    int line,
    int column
) {}

record Token(
    TokenKind kind,
    String lexeme,
    Object literal,
    SourceSpan span
) {}
~~~

The lexer must handle:
- Whitespace.
- Newlines and line/column tracking.
- Identifiers and keywords.
- Integer/decimal literals.
- String escapes.
- Multi-character operators.
- Comments.
- Invalid characters.
- Unterminated strings.

For instance, upon seeing `=`, the lexer must peek at the next character to distinguish assignment from equality. Tokens store source spans so diagnostics point to exact locations.

## 7. Parser and AST

The parser receives the token stream and produces an Abstract Syntax Tree (AST). The AST retains meaningful structure without necessarily keeping every punctuation mark or whitespace.

An expression AST can use sealed interfaces:

~~~java
sealed interface Expr
    permits NumberLiteral, BooleanLiteral,
            VariableRef, BinaryExpr, UnaryExpr {}

record NumberLiteral(
    BigDecimal value,
    SourceSpan span
) implements Expr {}

record BooleanLiteral(
    boolean value,
    SourceSpan span
) implements Expr {}

record VariableRef(
    String name,
    SourceSpan span
) implements Expr {}

record BinaryExpr(
    Expr left,
    TokenKind operator,
    Expr right,
    SourceSpan span
) implements Expr {}

record UnaryExpr(
    TokenKind operator,
    Expr operand,
    SourceSpan span
) implements Expr {}
~~~

The AST should keep source spans on key nodes so type errors and runtime traces can point back to source.

The parser can use recursive descent for small grammars. For expressions, precedence climbing or a Pratt parser handles operator precedence more concisely.

## 8. Recursive descent parser

Each grammar production typically maps to one parser method.

~~~java
Expr expression() {
    return logicalOr();
}

Expr logicalOr() {
    Expr expr = logicalAnd();

    while (match(TokenKind.OR)) {
        Token operator = previous();
        Expr right = logicalAnd();
        expr = new BinaryExpr(
            expr,
            operator.kind(),
            right,
            span(expr, right)
        );
    }

    return expr;
}
~~~

The parser must:
- Verify expected tokens.
- Report errors with source locations.
- Recover to continue parsing subsequent code where possible.
- Avoid creating bogus invalid AST nodes that semantic phases cannot interpret.
- Cap nesting depth when input is untrusted.

Error recovery lets editors surface multiple diagnostics at once. For batch compilers, stopping earlier may be preferable if errors break structure.

## 9. Name resolution and symbol tables

After parsing, identifiers must resolve to concrete symbols. A symbol may be a variable, field, function, type, or rule.

Example:

~~~text
let taxRate = 0.08
let total = subtotal * (1 + taxRate)
~~~

The resolver must look up `taxRate` in the current scope. If absent, emit diagnostic `UNRESOLVED_NAME`.

A conceptual symbol table:

~~~java
record Symbol(
    int id,
    String name,
    SymbolKind kind,
    Type type,
    SourceSpan declaration
) {}

final class Scope {
    private final Scope parent;
    private final Map<String, Symbol> symbols =
        new HashMap<>();

    Optional<Symbol> resolve(String name) {
        Symbol local = symbols.get(name);
        if (local != null) {
            return Optional.of(local);
        }
        return parent == null
            ? Optional.empty()
            : parent.resolve(name);
    }
}
~~~

Define:
- Nested scopes.
- Shadowing.
- Declaration order.
- Import/module resolution.
- Duplicate declarations.
- Built-in symbols.
- Qualified names.

Never let the interpreter or codegen look up names by string. Resolve upfront and attach stable symbol IDs in the semantic model.

## 10. Type system and semantic validation

The type checker determines expression types and validates operations.

A small type system may include:
- Integer.
- Decimal.
- Boolean.
- String.
- Null/Optional.
- Domain types like Money or CustomerId.

Examples:
- Number + Number is valid.
- String + String is valid only if the DSL defines concatenation.
- Boolean and Boolean is valid.
- Date * Integer is invalid without defined semantics.
- An `if` condition must be Boolean.

A type checker interface might look like:

~~~java
Type check(
    Expr expression,
    TypeEnvironment environment
);
~~~

The type checker should emit diagnostics rather than merely throwing exceptions on user errors. Define implicit conversions, numeric promotion, nullability, and error propagation.

## 11. Canonical IR

The AST reflects syntactic structure. An Intermediate Representation (IR) reflects resolved meaning and suits backends.

Example source:

~~~text
subtotal * (1 + taxRate)
~~~

The IR can store:
- Symbol ID of subtotal.
- Decimal type.
- Add node with constant 1.
- Symbol ID of taxRate.
- Multiply node.
- Source mapping.

An IR node:

~~~java
record IrBinary(
    IrExpression left,
    IrOperator operator,
    IrExpression right,
    Type resultType,
    SourceSpan source
) implements IrExpression {}
~~~

The IR should:
- Have no unresolved identifiers.
- Carry explicit types.
- Represent conversions explicitly.
- Preserve source mappings.
- Carry a version if serialized.
- Be independent of any specific interpreter or target backend.

If both the interpreter and codegen consume the same IR, both backends can be tested against identical semantic inputs.

## 12. Path A: building an interpreter

An interpreter evaluates the AST or IR directly.

A simple interpreter can use a visitor:

~~~java
interface IrVisitor<R> {
    R visitNumber(IrNumber expression);
    R visitBoolean(IrBoolean expression);
    R visitVariable(IrVariable expression);
    R visitBinary(IrBinary expression);
    R visitUnary(IrUnary expression);
}
~~~

The evaluator maintains an Environment holding variable values:

~~~java
final class Environment {
    private final Environment parent;
    private final Map<Integer, Object> values =
        new HashMap<>();

    Object get(int symbolId) {
        if (values.containsKey(symbolId)) {
            return values.get(symbolId);
        }
        if (parent != null) {
            return parent.get(symbolId);
        }
        throw new IllegalStateException(
            "Missing runtime binding: " + symbolId
        );
    }
}
~~~

The evaluator can process binary operations:

~~~java
Object evaluateBinary(
        IrBinary expression,
        Environment environment) {

    Object left = evaluate(expression.left(), environment);

    if (expression.operator() == IrOperator.AND
            && Boolean.FALSE.equals(left)) {
        return false;
    }

    if (expression.operator() == IrOperator.OR
            && Boolean.TRUE.equals(left)) {
        return true;
    }

    Object right = evaluate(expression.right(), environment);

    return switch (expression.operator()) {
        case ADD -> add(left, right);
        case SUBTRACT -> subtract(left, right);
        case MULTIPLY -> multiply(left, right);
        case DIVIDE -> divide(left, right);
        case EQUAL -> Objects.equals(left, right);
        case AND -> (Boolean) left && (Boolean) right;
        case OR -> (Boolean) left || (Boolean) right;
    };
}
~~~

This is a conceptual example; an implementation must check runtime types and report errors with source locations instead of casting blindly.

## 13. Environment and scopes in the interpreter

The interpreter must manage variable bindings and lifetimes.

Cases:
- Global variables.
- Local variables.
- Function parameters.
- Nested blocks.
- Shadowing.
- Mutable/immutable bindings.
- Closures if the DSL supports functions.

Each scope can reference a parent scope. When exiting a block, local bindings cease to be visible.

If the DSL has functions, define call frames:
- Argument evaluation.
- Parameter binding.
- Return values.
- Recursion.
- Maximum call depth.
- Exception propagation.

Never make Environment a shared global mutable map when handling multiple requests or concurrent evaluations. Each evaluation needs its own context or an immutable shared environment.

## 14. Runtime value model

Do not use arbitrary Objects without rules. A value model can include:
- NumberValue.
- BooleanValue.
- StringValue.
- NullValue.
- ListValue.
- RecordValue.
- DomainValue.

The value model must define:
- Equality.
- Hashing.
- Serialization.
- Numeric precision.
- Null behavior.
- Mutability.
- Display/formatting.
- Type identity.

For instance, Decimal should use BigDecimal if exact precision is required. Division by zero must create a runtime diagnostic with code and source span. Never expose raw Java exceptions to users.

## 15. Rule execution and side effects

If the DSL has rules or commands, separate pure expressions from operations with side effects.

A rule engine can:
1. Resolve inputs.
2. Evaluate conditions.
3. If the condition is true, build an action plan.
4. Check capabilities.
5. Execute actions.
6. Record traces/audits.

Never let a pure expression send emails or write to a database directly. Separating evaluation from effects enables:
- Deterministic tests.
- Decision replay.
- Shadow evaluation.
- Permission enforcement.
- Idempotent retries.
- Clear auditing.

If an action fails, specify whether rollback, compensation, or partial state applies.

## 16. Path B: building a code generator

Codegen converts IR into target artifacts. Possible targets include:
- Java source.
- Kotlin source.
- SQL.
- JSON Schema.
- OpenAPI.
- Configuration files.
- Bytecode or custom VM instructions.
- Workflow definitions.

A backend needs:
- Target selection.
- Type mapping.
- Name mangling.
- Literal formatting.
- Import/dependency management.
- Source maps.
- Diagnostics.
- Output manifests.
- Deterministic ordering.

Example Java backend emitting expressions:

~~~java
String emit(IrExpression expression) {
    return switch (expression) {
        case IrNumber number ->
            number.value().toPlainString();

        case IrBoolean bool ->
            Boolean.toString(bool.value());

        case IrVariable variable ->
            names.javaName(variable.symbolId());

        case IrBinary binary ->
            "(" + emit(binary.left())
                + operator(binary.operator())
                + emit(binary.right()) + ")";
    };
}
~~~

The generator should emit code from type-checked IR. Never parse source and concatenate Java strings in a single step.

## 17. Type mapping to the target language

Type mapping translates DSL types into target types.

Example:

| DSL type | Java target |
|---|---|
| Integer | long or BigInteger |
| Decimal | BigDecimal |
| Boolean | boolean/Boolean |
| String | String |
| UUID | UUID |
| LocalDate | LocalDate |
| Instant | Instant |
| List<T> | List<TargetType> |
| Optional<T> | Optional<TargetType> or nullable contract |

Mapping must consider:
- Nullability.
- Precision.
- Overflow.
- Equality semantics.
- Collection mutability.
- Date/time timezones.
- Domain type wrappers.
- Serialization.

Do not map merely by type name. For example, DSL Integer might support arbitrary precision; mapping to `int` drops large values.

## 18. Name mangling and identifier safety

Names in the DSL may not be valid identifiers in the target language or may collide with keywords.

Examples:
- A DSL field named `class`.
- Two distinct fields differing only by unsupported characters.
- Unicode names.
- Names starting with digits.
- Two symbols sharing the same short name in different namespaces.

The generator needs a NameAllocator:
- Produces valid identifiers.
- Avoids keywords.
- Prevents collisions.
- Keeps mappings stable.
- Can use symbol IDs rather than raw name strings.
- Builds a source map from target names back to DSL source.

Do not simply lowercase every name, as that can introduce collisions and alter semantics.

## 19. Expression precedence in codegen

The generator must preserve grouping and precedence. Example:

~~~text
a + b * c
~~~

can be emitted directly because multiplication has higher precedence than addition. Yet:

~~~text
(a + b) * c
~~~

must preserve parentheses.

A safe approach is having each IR expression report a precedence level. The parent emitter compares the child's precedence against the parent operator to decide whether parentheses are needed.

Never generate code via unchecked string concatenation. A misplaced pair of parentheses can change the result even though the generated source compiles cleanly.

## 20. Runtime support library for codegen

Generated code often requires runtime helpers:
- Decimal operations.
- Null-safe comparisons.
- Collection utilities.
- Rule context.
- Error/diagnostic mapping.
- Domain conversions.
- Date/time helpers.
- Runtime function registry.

Codegen must declare runtime dependencies and version constraints. If generated code calls a helper API missing from the installed runtime, integration will fail.

A manifest can be emitted:

~~~yaml
generator:
  id: java
  version: 2.3.0
dsl:
  languageVersion: "1"
runtime:
  required: ">=4.1 <5"
artifacts:
  - path: src/generated/java/OrderRules.java
    kind: java-source
~~~

The manifest tells the build system which artifacts were generated and which runtime is required.

## 21. Source mapping and diagnostics

When the interpreter or generated code raises an error, users need to see the original DSL location.

Source maps can map:
- IR node → DSL source span.
- Generated file/line → DSL source span.
- Runtime instruction → DSL expression.
- Generated symbol → DSL symbol ID.

If generated Java throws an exception, the runtime adapter can use the source map to report:
- DSL file.
- Line/column.
- Rule or expression.
- Error code.
- Safe message.

Never expose only the generated Java stack trace. It helps backend developers, not DSL authors.

## 22. Deterministic generation

The same semantic model and toolchain should produce stable output.

Control:
- Symbol ordering.
- Import ordering.
- Whitespace/formatter.
- Encoding and newlines.
- Timestamps.
- Absolute paths.
- Random identifiers.
- Hash seeds.
- Locales.
- Target platforms.

Deterministic output supports:
- Stable golden tests.
- Effective build caching.
- Clean diff reviews.
- Reproducible builds.
- Trustworthy artifact provenance.

If a timestamp is required, pass build time explicitly or keep it out of generated source so it does not invalidate all outputs.

## 23. CLI and project layout

A small Java project can use this layout:

~~~text
mini-dsl/
  language/
    Token.java
    Lexer.java
    Parser.java
    Ast.java
    TypeChecker.java
    Ir.java
  interpreter/
    Evaluator.java
    Environment.java
    RuntimeValue.java
  codegen/
    JavaGenerator.java
    NameAllocator.java
    SourceMap.java
  cli/
    Main.java
  runtime/
    DslRuntime.java
  src/
    main/
    test/
    test-resources/
  examples/
    discount.dsl
    order.dsl
~~~

The CLI can provide:
- dsl parse file.dsl
- dsl check file.dsl
- dsl run file.dsl
- dsl generate java file.dsl
- dsl explain file.dsl
- dsl version

Each command needs clear exit codes. Parse/type errors should return non-zero with diagnostics; help/version should not load heavy runtimes or plugins.

## 24. Error model and diagnostics

The compiler/interpreter should use structured diagnostics instead of plain exception messages.

A diagnostic can contain:
- Code.
- Severity.
- Message.
- Source span.
- Related locations.
- Suggested fix.
- Phase.
- Cause if an internal error.

Example:

~~~text
E-TYPE-004: Cannot multiply Money by String
  at order.dsl:12:18
  expression: quantity * unitPrice
  expected: Numeric × Numeric
  actual: Integer × String
~~~

Distinguish:
- User errors: syntax/type/validation.
- Runtime domain errors: division by zero, missing binding.
- Infrastructure errors: file I/O, unavailable dependencies.
- Internal compiler errors: violated implementation invariants.

Do not turn every exception into "Invalid DSL". Internal errors need correlation IDs and technical logs; user errors need guidance on fixing source.

## 25. Testing lexer and parser

Lexer tests:
- Every token kind.
- Long/short operators.
- String escapes.
- Unicode identifiers.
- Comments.
- Decimal literals.
- Invalid characters.
- Unterminated strings.
- Line/column tracking.

Parser tests:
- AST shape.
- Operator precedence.
- Parentheses.
- Nested blocks.
- Missing tokens.
- Unexpected tokens.
- Error recovery.
- Deep nesting.

Parser snapshots or structural assertions can be used. Never assert only that the parser threw no exceptions; verify the AST has the right structure.

## 26. Testing the semantic model

Type checker/resolver tests:
- Name resolution.
- Scopes and shadowing.
- Duplicate symbols.
- Unknown symbols.
- Type mismatches.
- Implicit conversions.
- Nullability.
- Function signatures.
- Cross-module imports.
- Dependency cycles.

IR tests:
- All references resolved.
- Complete type annotations.
- Explicit conversions.
- Preserved source spans.
- IR serialization/versioning if applicable.

A compiler pipeline must have tests confirming semantic errors block the backend from running on invalid models.

## 27. Testing the interpreter

Interpreter tests should check:
- Arithmetic and comparisons.
- Boolean short-circuiting.
- Scopes.
- Variable bindings.
- Null behavior.
- Decimal precision.
- Runtime errors.
- Rule match/no-match.
- Action authorization.
- Timeouts/step limits.
- Cancellation.
- Determinism.

Example properties:
- Evaluating the same IR and unchanged environment produces the same result if expressions are pure.
- Adding comments does not alter results.
- Short-circuiting does not evaluate unneeded branches.
- Runtime errors carry accurate source spans.

For side effects, use test doubles at the effect boundary and verify actions run only when conditions hold and permissions are valid.

## 28. Testing the code generator

Generator tests include:
- Snapshot/golden output.
- Target syntax validation.
- Compiling generated source.
- Running generated artifacts.
- Comparing results against the interpreter.
- Name collisions.
- Type mappings.
- Source maps.
- Deterministic output.
- Dependency manifests.

A strong strategy is differential testing:
1. Run the DSL with the interpreter.
2. Generate code from the same IR.
3. Compile and execute the generated code.
4. Compare outputs, errors, and side effects per contract.

If the two backends diverge, there may be a bug in the interpreter, IR semantics, or generator.

## 29. End-to-end tests

An end-to-end test can:
1. Read a DSL fixture.
2. Run the CLI compiler.
3. Verify diagnostics.
4. Emit artifacts.
5. Compile artifacts.
6. Load into the runtime.
7. Feed input fixtures.
8. Assert output.
9. Verify logs and source maps.

Include both success paths and failure paths. For example, a valid DSL file produces a runnable artifact; a file referencing an unknown symbol must stop before code generation and emit the right diagnostic.

## 30. Example: mini expression interpreter

A small program can support:

~~~text
let quantity = 3
let unitPrice = 12.50
quantity * unitPrice
~~~

Flow:
1. Lexer produces tokens.
2. Parser produces declarations and binary expressions.
3. Resolver assigns symbol IDs for quantity and unitPrice.
4. Type checker determines Decimal result.
5. Interpreter evaluates in the environment.
6. CLI prints result 37.50.

When extending, add:
- Function calls.
- If expressions.
- Lists.
- Records.
- Rules.
- Imports.
- User-defined functions.

Each feature should have grammar, AST, semantics, interpreter/codegen support, and tests before being considered complete.

## 31. Example: mini Java code generator

For the same expression, the generator can emit:

~~~java
import java.math.BigDecimal;

public final class GeneratedCalculation {
    public static BigDecimal evaluate() {
        BigDecimal quantity =
            new BigDecimal("3");

        BigDecimal unitPrice =
            new BigDecimal("12.50");

        return quantity.multiply(unitPrice);
    }
}
~~~

Generated code needs:
- Accurate type mapping.
- Exact literals.
- Proper parentheses/precedence.
- Deduplicated imports.
- Collision-free names.
- Source maps.
- Runtime dependencies if helpers are used.

After generation, compile with JavaCompiler or a build task and invoke `evaluate` to verify the result.

## 32. Choosing interpreter or codegen for your project

Choose an interpreter when:
- The DSL has dynamic logic evaluated repeatedly.
- You want per-node tracing.
- You want to restrict functions/capabilities at runtime.
- You do not want to depend on a target compiler.

Choose codegen when:
- The target runtime is mature.
- You need deployable artifacts.
- You want to leverage target compiler optimizations.
- You need to produce source/schemas/configs for other systems.

Choose both when:
- You want the interpreter as a reference implementation.
- You want codegen for production.
- You need differential testing.
- You want to support multiple target backends.

If implementing both, build the shared IR and semantic test suite first. Otherwise, the two backends can evolve divergent semantics.

## 33. Milestone-based implementation roadmap

A practical roadmap:

**Milestone 1 — Language slice**
- Pick a small domain.
- Write the grammar.
- Lexer and parser.
- AST and syntax diagnostics.

**Milestone 2 — Semantic front end**
- Symbol table.
- Name resolution.
- Type checking.
- Canonical IR.

**Milestone 3 — First backend**
- Interpreter or codegen.
- Runtime values or target type mapping.
- Error/source mapping.
- CLI commands.

**Milestone 4 — End-to-end**
- DSL fixtures.
- Runtime/target compilation.
- Functional tests.
- Error tests.

**Milestone 5 — Hardening**
- Resource limits.
- Deterministic behavior.
- Cancellation.
- Security/capabilities if the DSL has side effects.
- Build/package integration.

**Milestone 6 — Extensions**
- Functions or rules.
- Modules/imports.
- Second plugin/backend.
- Documentation and sample project.

Do not start with a plugin system, optimizer, or distributed execution before a basic vertical slice works.

## 34. Project completion criteria

A practice project meets its goals when:
- There is a grammar and concise language reference.
- Lexer/parser produce stable ASTs.
- Diagnostics point to accurate source locations.
- Name resolution and type checking have tests.
- A semantic IR exists.
- Interpreter or codegen works on fixtures.
- Generated code compiles cleanly if codegen was chosen.
- Results have end-to-end tests.
- Errors are represented via structured diagnostics.
- CLI has help, version, and exit codes.
- Project has a README and examples.
- Resource limits exist for untrusted source.
- A reproducible build command exists.

If building both backends, add tests proving the interpreter and generated artifacts produce equivalent results on the same input suite.

## 35. Design principles

- **Choose a small domain:** a complete vertical slice beats a broad grammar that cannot run.
- **Define semantics before backends:** specify types, nulls, conversions, and evaluation order.
- **Separate front end from backend:** lexer/parser/analyzer must not depend on the interpreter or target language.
- **Preserve source spans:** every diagnostic and runtime trace must trace back to DSL source.
- **Resolve symbols before execution:** do not look up names by string on every evaluation.
- **Use a canonical IR:** establish a shared contract for interpreter and codegen.
- **Separate pure expressions from side effects:** simplifies testing and capability control.
- **Generate code from checked IR:** avoid concatenating strings directly from raw input.
- **Keep output deterministic:** aids reviews, caching, and reproducibility.
- **Test across layers:** lexer, parser, semantics, backend, compilation, and runtime.
- **Compare backends if both exist:** the interpreter can serve as a reference for codegen.
- **Set resource limits:** bound recursion, evaluation steps, memory, and output size.
- **Design user-centric diagnostics:** clear codes, source spans, and remediation guidance.
- **Integrate builds early:** generated artifacts must be compiled and packaged in a real pipeline.
- **Expand by milestones:** add modules, functions, plugins, or optimizations only once the core is solid.

Building an interpreter or code generator is a practice project that connects grammar, parser, AST, type system, IR, runtime, and compiler backends. By starting with a small language, keeping the front end independent, defining semantics clearly, and verifying output through an end-to-end flow, learners can build a runnable, explainable DSL with a solid foundation for growing into a real-world tool.
