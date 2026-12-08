# Independent DSL

## 1. Concept of an Independent DSL

A Domain-Specific Language (DSL) is designed to express concepts and operations within a bounded problem domain. There are multiple ways to build a DSL. One approach leverages the syntax and mechanisms of a host programming language; another defines a language with its own syntax, parsed and processed by tooling dedicated to that language.

Within the scope of distinguishing internal and external DSLs, an **independent DSL** generally refers to an **external DSL**: a language with its own writing style, syntactic rules, and interpretation rules, separated from the syntax of a host programming language. Users write descriptions in this language inside a file or specialized environment; a DSL parser and processing components read, validate, and then turn those descriptions into results.

For example, a team can create a DSL to declare data processing pipelines:

```text
pipeline "customer-revenue" {
    source "orders.csv" format csv
    filter status == "PAID"
    group_by customer_id
    aggregate total = sum(amount)
    output "customer-revenue.csv" format csv
}
```

The snippet above is hypothetical syntax for illustration, not the syntax of an existing tool. Authors do not need to place these expressions inside Java, Kotlin, or Python. A dedicated tool can read the file, parse the structure, check field names and data types, and build a pipeline execution plan.

Here, “independent” refers to **independence in syntax and language model from a host language**. It does not mean the DSL must be a standalone executable program, free of library dependencies, or unintegrated with other applications. An external DSL can still be implemented in Java, use Java libraries, and run inside a Java application. What matters is that DSL users write in the DSL's own grammar rather than writing expressions in Java's grammar.

## 2. Identifying Characteristics

An independent DSL typically has the following characteristics:

1. **Has its own syntax.** The language defines keywords, operators, delimiters, naming rules, and statement organization.
2. **Has a describable grammar.** Valid structures can be specified using EBNF, PEG, or another grammar formalism.
3. **Has its own parser.** A tool reads DSL text and builds a syntactic structure such as an AST (Abstract Syntax Tree).
4. **Has domain semantics.** Syntactic constructs are interpreted according to domain concepts, rules, and constraints.
5. **Has dedicated processing tools.** Depending on the goal, tools can validate, interpret, generate code, produce configuration, or create execution plans.
6. **Can be used from multiple environments.** Because syntax is not tied to a specific host language, multiple applications or technology stacks can exchange the same DSL format if they follow the specification.

Not every independent DSL needs a full compiler. A small DSL can be processed with a simple parser and an interpreter. A larger DSL may need a type system, intermediate model, optimization, code generation, runtime, and development tools.

## 3. Independent DSLs Within Internal and External DSLs

The two common directions are internal (or embedded) DSLs and external DSLs. They both serve a domain but differ in how users express intent and how tools process it.

### 3.1. Internal DSL

An internal DSL is built inside a host language. It leverages the host language's syntax, type system, functions, objects, expressions, and tooling to create expressions close to the domain.

Hypothetical example in Java:

```java
Pipeline pipeline = pipeline("customer-revenue")
    .source("orders.csv")
    .filter(eq(field("status"), value("PAID")))
    .groupBy(field("customer_id"))
    .aggregate("total", sum(field("amount")))
    .output("customer-revenue.csv");
```

This snippet must still follow Java syntax. Functions such as `pipeline`, `field`, and `sum` are APIs provided by a library. The Java compiler handles overall syntax; the DSL library provides domain meaning.

### 3.2. Independent or External DSL

An independent DSL has syntax separated from the host language:

```text
pipeline "customer-revenue" {
    source "orders.csv"
    filter status == "PAID"
    group_by customer_id
    aggregate total = sum(amount)
    output "customer-revenue.csv"
}
```

This snippet is not valid Java code. The DSL tool needs a lexer/parser or a suitable parsing library to read the dedicated structure. After parsing, the application can convert the AST into an internal execution model.

### 3.3. Comparison Table

| Criterion | Internal DSL | Independent / External DSL |
|---|---|---|
| Syntax | Based on host language syntax | Has its own grammar and writing style |
| Parser | Usually uses the host language's parser | Needs a custom parser or a parser for the chosen format |
| Type system | Can leverage host language types | Can define its own types or map to platform types |
| IDE tooling | Usually benefits from host language support | May need its own formatter, syntax highlighting, autocomplete, and language server |
| Expressive capability | Partially constrained by host syntax | Can design syntax closer to the domain |
| Integration with application code | Usually direct and convenient | Needs communication via parser, API, intermediate model, or files |
| Users | Usually need to know the host language | Can target domain experts who do not use the host language |
| Initial cost | Can be low if APIs and host language are already suitable | Usually higher due to building and maintaining language tooling |
| Portability | May depend on the host language and runtime | Format can be processed by multiple platforms if compatible implementations exist |

Neither option is always better. An independent DSL is appropriate when the benefits of dedicated syntax, multi-team usability, or language control requirements are large enough to offset the cost of building tooling. An internal DSL is appropriate when users already know the host language, integration with source code is important, and APIs can express the domain clearly.

## 4. General Architecture of an Independent DSL

An independent DSL processor typically consists of multiple stages. Not every project needs every component, but separating responsibilities makes the language easier to understand, test, and extend.

```text
DSL file
   |
   v
Lexer / Tokenizer
   |
   v
Parser
   |
   v
AST (Abstract Syntax Tree)
   |
   v
Semantic analysis and constraint checking
   |
   v
Intermediate Representation (IR) or execution plan
   |
   +--------------------+
   |                    |
   v                    v
Interpreter          Code Generator
   |                    |
   v                    v
Runtime / Engine     Target source code or configuration
   |                    |
   +---------+----------+
             |
             v
       Results / Error reporting
```

### 4.1. DSL Source File

This is the content written by users, usually saved with a dedicated extension such as `.pipe`, `.query`, `.flow`, or a project-defined extension. The file extension only helps identify the file; it does not by itself define syntax or semantics.

A source file can contain one declaration, multiple declarations, comments, references to resources, or import directives. Character encoding rules, line-ending conventions, and how included files are handled must also be specified.

### 4.2. Lexer or Tokenizer

The lexer reads character sequences and groups them into lexically meaningful tokens. For example:

```text
filter status == "PAID"
```

Can be split into tokens:

```text
FILTER_KEYWORD
IDENTIFIER("status")
EQUAL_EQUAL
STRING("PAID")
```

Lexers typically recognize keywords, identifiers, numbers, strings, operators, delimiters/parentheses, and comments. They also need to record line/column positions so the parser and subsequent stages can report errors accurately.

### 4.3. Parser

The parser receives the token stream and verifies whether it conforms to the grammar. If valid, the parser creates a syntax tree. If not, it detects the error location and may attempt recovery to continue reporting additional errors.

For example, if the grammar requires `filter` to be followed by an expression, yet the file only has:

```text
filter
```

the parser can report a missing expression after the `filter` keyword.

### 4.4. AST — Abstract Syntax Tree

The AST represents the meaningful structure of the program, omitting many formatting details such as whitespace or comments. For the pipeline example, the AST might consist of a `Pipeline` node containing `Source`, `Filter`, `GroupBy`, `Aggregate`, and `Output` nodes.

The AST allows downstream stages to work with a clear structure instead of manipulating raw character strings directly. It also makes it possible to test the parser independently of the runtime.

### 4.5. Semantic Analysis

The parser only confirms that the structure matches the grammar. A program can be syntactically valid yet wrong in domain meaning. For example:

```text
aggregate total = sum(status)
```

This expression may be syntactically valid, but if `status` is a string then the `sum` function is inappropriate. The semantic analyzer must check field names, data types, reference scopes, argument counts, and domain rules.

### 4.6. Intermediate Model and Execution Plan

An IR (Intermediate Representation) is an intermediate representation between user syntax and execution method. An IR can normalize different syntactic constructs into a single model, simplifying optimization, code generation, or execution.

For example, an expression `filter status == "PAID"` can be turned into an IR node consisting of an equality comparison, a reference to the `status` field, and the string constant `PAID`.

### 4.7. Interpreter, Compiler, and Runtime

- **Interpreter:** reads the AST or IR and performs operations directly.
- **Compiler:** translates the DSL into another target form, such as Java code, SQL, or configuration for an engine.
- **Runtime:** provides the services required when the DSL program runs, such as reading data, managing resources, invoking domain functions, and reporting errors.

A DSL can support both interpretation and code generation. The choice depends on performance requirements, debuggability, deployment environment, and domain complexity.

## 5. Designing Custom Syntax

With custom syntax, the design team must determine how users write domain concepts. Syntax should be readable, consistent, parsable, and flexible enough for core use cases.

### 5.1. Keywords, Identifiers, and Literals

A DSL typically has the following groups of lexical elements:

| Group | Role | Example |
|---|---|---|
| Keywords | Directives or constructs with fixed meaning | `pipeline`, `source`, `filter`, `output` |
| Identifiers | User-defined names or references | `customer_id`, `total_amount` |
| Strings | Text values | `"orders.csv"`, `"PAID"` |
| Numbers | Numeric values | `10`, `3.14` |
| Operators | Represent comparisons or calculations | `==`, `!=`, `>=`, `+` |
| Delimiters | Define structural boundaries | `{`, `}`, `(`, `)`, `,` |
| Comments | Notes that do not participate in execution | `# order data` |

Naming rules must be clearly defined: are identifiers case-sensitive, is Unicode supported, can keywords be used as variable names, and how are strings escaped.

### 5.2. Formal Grammar

The grammar describes valid statement structures. Part of a simple grammar for the pipeline example can be written in EBNF:

```ebnf
pipeline      = "pipeline", string, "{", statement, { statement }, "}" ;
statement     = source
              | filter
              | group_by
              | aggregate
              | output ;
source        = "source", string, [ "format", identifier ] ;
filter        = "filter", expression ;
group_by      = "group_by", identifier, { ",", identifier } ;
aggregate     = "aggregate", identifier, "=", function_call ;
output        = "output", string, [ "format", identifier ] ;
function_call = identifier, "(", expression, ")" ;
expression    = comparison ;
comparison    = identifier, comparison_operator, literal ;
comparison_operator = "==" | "!=" | ">" | "<" | ">=" | "<=" ;
literal       = string | number | "true" | "false" | "null" ;
```

This is only an illustrative grammar for a small subset. A real grammar must also specify string syntax, nested expressions, comments, semicolons, declaration ordering, and error cases.

### 5.3. Operator Precedence and Associativity

If the DSL supports expressions such as:

```text
amount > 100 and status == "PAID" or priority == "HIGH"
```

it must define the evaluation order of `and` and `or`. Otherwise, users may interpret it differently from the parser. You can specify that `and` has higher precedence than `or`, or require parentheses for clarity:

```text
(amount > 100 and status == "PAID") or priority == "HIGH"
```

Precedence rules, left/right associativity, and unary expression handling must be documented in the language specification and covered by corresponding tests.

### 5.4. Syntax Should Reflect the Domain

Keyword and construct names should come from vocabulary users understand. If users say “filter orders”, `filter` syntax may be more suitable than a cryptic technical function name. However, do not turn every term into a keyword. Overly verbose constructs or too many keywords make a DSL hard to learn and hard to extend.

Good syntax balances three factors: user readability, language consistency, and parser simplicity. The shortest syntax is not necessarily the easiest to understand; natural-language-like syntax is not necessarily unambiguous either.

## 6. Designing Semantics

Semantics determines what a DSL construct means and how tools must handle it. The same syntax can be understood differently if the semantic specification is unclear.

### 6.1. Static Semantics and Dynamic Semantics

- **Static semantics** are checked before execution, such as whether a field name exists, whether data types are compatible, and whether a variable is declared in scope.
- **Dynamic semantics** describe runtime behavior, such as how filtering handles `null`, whether a file-read error halts the pipeline, and the order in which output is written.

As many errors as possible should be caught early when sufficient information is available. However, some conditions can only be known at runtime, such as whether a file exists or an external service is available.

### 6.2. Type System

A DSL can define its own types or map to platform types. For a data-processing DSL, basic types might include:

- `String`: character string.
- `Integer`: integer number.
- `Decimal`: decimal number with defined precision.
- `Boolean`: true or false.
- `Date` and `DateTime`: date and timestamp.
- `Null`: absent or undetermined value.
- `List<T>`: list of values of the same type or according to permitted rules.

The type system helps validate operators and functions. For example, `sum(amount)` is only valid if `amount` has a supported numeric type; a comparison `date > "tomorrow"` needs conversion rules or must be rejected.

### 6.3. Name Scoping and References

If the DSL supports variables, functions, modules, or aliases, it must specify where names are declared and the scope in which they can be referenced. Duplicate names, undeclared references, circular imports, and name resolution order must be handled explicitly.

For a small DSL, variables or modules may not be needed. Do not add scoping mechanisms merely because general-purpose programming languages usually have them; add them only when the problem requires them.

### 6.4. Execution Order and Errors

Semantics must answer these questions:

- Are statements executed in textual order or according to a dependency graph?
- If a step fails, do subsequent steps run?
- Is there a retry mechanism, and could retries create duplicate side effects?
- Are partial results preserved?
- Are errors attached to a step, an expression, or the entire program?

These decisions are especially important for DSLs orchestrating workflows, builds, or system deployments.

## 7. Workflow for Processing a DSL File

A common processing flow can be described as follows:

1. Read the source file and determine the language version.
2. Tokenize content into tokens while recording source locations.
3. Parse tokens according to the grammar and build an AST.
4. Check structural and semantic rules.
5. Resolve names, data types, imports, and resource references.
6. Convert the AST into a normalized IR or execution plan.
7. Execute the IR or generate target code/configuration.
8. Collect results, warnings, and errors to display to the user.

Not every DSL needs a separate IR stage. For small languages, the parser can directly construct the data structures used by the interpreter. For large DSLs, an IR is often useful because it decouples surface syntax from the runtime and enables optimization or supporting multiple backends.

## 8. Example Processing from Text to Result

Consider the expression:

```text
filter status == "PAID"
```

### 8.1. Tokens

The lexer can produce the token sequence:

```text
FILTER
IDENTIFIER("status")
EQ_EQ
STRING("PAID")
```

### 8.2. Illustrative AST

The parser creates an expression node:

```text
FilterNode
  predicate:
    EqualsExpression
      left: FieldReference("status")
      right: StringLiteral("PAID")
```

### 8.3. Semantic Checking

The checker looks up the data source schema and verifies:

- The `status` field exists.
- The field's type can be compared with a string.
- The `==` operator is allowed for this pair of types.
- The expression returns a Boolean type.

If `status` does not exist, the tool reports a semantic error at the reference location instead of waiting until runtime.

### 8.4. Execution

The interpreter iterates over records and retains only records satisfying the expression. Rules for `null` values must be specified. For example, a DSL might use three-valued logic and exclude records when the condition result is `UNKNOWN`; another DSL might define its own behavior. What matters is that the behavior is consistent and tested.

## 9. Ways to Implement an Independent DSL

There are multiple options for building parsers and processing tools. Choose based on grammar complexity, team capability, implementation language, and maintenance requirements.

### 9.1. Hand-Written Parser

For small DSLs, a team can write a lexer and parser by hand. Common techniques include recursive descent and Pratt parsers.

Advantages:

- Direct control over parsing logic and error messages.
- Can start with a small subset of syntax.
- No dependency on a large parser generation tool.

Limitations:

- Error-prone as grammar complexity grows.
- Must manually maintain operator precedence rules, error recovery, and source locations.
- The grammar can become hard to read if parser logic is scattered across code.

### 9.2. Using a Parser Generator

A parser generator takes a grammar specification and generates parsing code. Examples in the JVM ecosystem include ANTLR and JavaCC.

Advantages:

- The grammar is described centrally.
- Can generate the parser and supporting structures such as visitors/listeners.
- Suitable for languages with many syntax rules.

Limitations:

- The team must learn how to write and debug the tool's grammar.
- Code generation configuration and tool versions must be managed.
- Default error messages may need customization to match domain terminology.

### 9.3. Using an Existing Format as Syntax

A DSL can use YAML, JSON, XML, or TOML as surface syntax. In that case, the format's parser library handles reading the basic structure; the team focuses on defining the schema and domain semantics.

Example YAML configuration:

```yaml
pipeline:
  name: customer-revenue
  source:
    path: orders.csv
    format: csv
  steps:
    - filter:
        field: status
        operator: equals
        value: PAID
    - group_by:
        fields: [customer_id]
    - aggregate:
        name: total
        function: sum
        field: amount
  output:
    path: customer-revenue.csv
    format: csv
```

Existing formats let you leverage common parsers and tools. However, YAML or JSON only provide data-structure syntax; they do not automatically define pipeline semantics. The team still needs schemas, validators, reference rules, type checking, and an execution mechanism.

### 9.4. Choosing an Execution Strategy

After parsing, the DSL can be processed in several ways:

| Strategy | How It Works | When Appropriate |
|---|---|---|
| Interpreter | Traverses the AST/IR and executes each operation | Small languages needing fast feedback and easy debugging |
| Code generation | Translates DSL into code of another language or platform | Strong target runtime exists or want to leverage an existing compiler |
| Configuration generation | Translates DSL into JSON/YAML/XML or another tool's format | DSL acts as a friendly description layer for an existing system |
| Planning | Builds a graph or plan, then an engine executes it | Queries, data pipelines, and orchestration systems |

Strategies can be combined. For instance, a DSL can be parsed into an IR, optimized, and then translated into SQL queries for a database.

## 10. Project Organization for an Independent DSL

For a project implemented in Java, components can be divided by responsibility:

```text
my-dsl/
├── grammar/
│   └── Pipeline.g4
├── src/main/java/
│   └── example/dsl/
│       ├── frontend/
│       │   ├── SourceLoader.java
│       │   ├── AstBuilder.java
│       │   └── Diagnostic.java
│       ├── model/
│       │   ├── Pipeline.java
│       │   ├── Step.java
│       │   └── Expression.java
│       ├── validation/
│       │   ├── SemanticAnalyzer.java
│       │   └── TypeChecker.java
│       ├── ir/
│       │   └── PipelinePlan.java
│       ├── runtime/
│       │   └── PipelineExecutor.java
│       └── Main.java
├── src/test/
│   └── ...
└── examples/
    └── customer-revenue.pipe
```

This is a reference organization, not a mandatory structure. Small projects can combine packages; large projects can split frontend, compiler, runtime, and IDE tooling into separate modules.

The key point is not to put every responsibility inside a single large string-processing class. The lexer/parser should focus on syntax; the semantic analyzer handles domain rules; the runtime executes operations; the CLI or API layer coordinates steps and displays diagnostics.

## 11. Integrating an Independent DSL with Applications

A syntactically independent DSL still needs a place where it is used and a way to connect to the system. It can be integrated using several models:

### 11.1. Command-Line Tool

Users run a command to validate or execute a DSL file:

```bash
domain-tool validate customer-revenue.pipe
domain-tool run customer-revenue.pipe
```

A CLI fits CI/CD pipelines, automation scripts, and technical users. It needs clear exit codes, readable error messages, configuration options, and log output.

### 11.2. In-Application API

An application can call the DSL library to parse or execute content:

```java
String source = Files.readString(Path.of("customer-revenue.pipe"));
PipelinePlan plan = dslCompiler.compile(source);
PipelineResult result = pipelineEngine.execute(plan);
```

This is an illustrative example. The host application uses the DSL tool's API, yet users still write content in the dedicated DSL syntax.

### 11.3. DSL Processing Service

A central service can accept DSL files via API, validate them, and return results or execution status. This approach is useful when multiple teams share one engine. Authentication, authorization, resource limits, audit trails, and language version handling must be defined.

### 11.4. IDE or Editor Integration

To make the DSL easy to use, you can add:

- Syntax highlighting to distinguish keywords, identifiers, and literals.
- A formatter to standardize layout.
- Autocomplete for keywords, field names, and domain functions.
- Live error checking as the user types.
- Go-to-declaration and documentation navigation.
- Language Server Protocol (LSP) to reuse language services across multiple editors.

These utilities do not change DSL semantics, yet they greatly impact developer experience and adoption.

## 12. Versioning and Compatibility Management

Once a DSL is used by many people, syntax and semantics will evolve. Changes can cause old files to fail parsing or produce different results than before. Therefore, a versioning policy should be established early.

Some decisions to clarify:

- How version is declared in files or metadata.
- Which tool version supports which language version.
- Rules for handling deprecated old syntax.
- Whether migration tools exist to convert old DSL files to newer versions.
- Which changes are considered compatible and which require migration.
- How to re-test stored DSL files when upgrading the engine.

Example version declaration:

```text
language_version 1

pipeline "customer-revenue" {
    source "orders.csv"
    filter status == "PAID"
}
```

A version keyword is not strictly required in every DSL; external metadata can serve the same role. However, the method of identifying versions must be consistent and traceable.

## 13. Security and Reliability

A DSL with restricted syntax can help control what users can ask the system to do. However, **having a dedicated DSL does not automatically make execution secure**. Risk depends on the operations the DSL allows and how the runtime executes them.

Points to design:

- Expose only permitted domain operations; avoid executing arbitrary code without real need and proper isolation mechanisms.
- Check access permissions for files, databases, network services, and resources before execution.
- Normalize and validate paths to prevent access outside allowed areas.
- Do not place secrets such as passwords or tokens directly in DSL files; use the environment's secret management mechanism.
- Limit execution time, memory, record count, step count, and concurrency when processing untrusted inputs.
- Validate data and types before calling backends or generating commands for other systems.
- Avoid directly concatenating DSL input strings into SQL statements or OS commands; use parameterized APIs and proper escaping.
- Log enough for traceability without leaking sensitive data.

If the DSL can call extension functions or plugins, there must be a registration, authorization, and versioning policy for those functions.

## 14. Testing an Independent DSL

Testing should cover grammar, semantics, and execution behavior.

| Test Group | Content | Example |
|---|---|---|
| Lexer | Recognizing tokens and positions | Escaped strings, decimal numbers, comments |
| Parser | Building ASTs matching syntax | Pipeline missing `}` must report an error |
| AST | Tree structure accurately reflects source | `Filter` node has the appropriate condition expression |
| Semantic analysis | Detecting invalid references or types | Non-existent field, `sum` receiving a string |
| Runtime | Correct processing outcome | Pipeline produces expected total revenue |
| Error handling | Clear and stable diagnostics | Error pinpoints line/column and domain concept |
| Compatibility | Old files still handled per policy | Running sample suite from previous language version |
| Security | Rejecting unauthorized operations | Path outside allowed area is blocked |

Maintain a set of domain examples as a regression test suite. Whenever changing the grammar, semantic analyzer, or runtime, re-run verified examples to detect unintended behavior changes.

## 15. Advantages and Costs of Independent DSLs

### 15.1. Advantages

- **Domain-close syntax:** expressions can be chosen to match users and specialized terminology.
- **Reduced host-language dependency:** authors do not necessarily have to know Java, Python, or a specific language.
- **Separating description from implementation:** the same DSL file can be processed by different backends if they obey the same semantics.
- **Controlled operation set:** tools only need to support defined expressions.
- **Deep validation possible:** parsers and semantic analyzers can provide diagnostics tied to domain concepts.
- **Can serve multiple tools:** the DSL format can be used in CLIs, IDEs, CI/CD, or services.

### 15.2. Costs and Limitations

- **Higher build cost:** requires designing syntax, semantics, a parser, error messages, and a runtime.
- **Must maintain dedicated tooling:** formatters, autocomplete, debuggers, or language servers may require extra investment.
- **Learning curve:** users must learn a new language and understand its rules.
- **Risk of flawed design:** unsuitable syntax or domain models can make it hard for users to express their needs.
- **Long-term compatibility:** grammar and semantic changes can affect existing DSL files.
- **Complex integration:** must connect with external system data, APIs, runtimes, and permissions.

## 16. When Should You Choose an Independent DSL?

An independent DSL is generally worth considering when:

1. Primary users are not programmers of the host language and need a more approachable form of expression.
2. The domain has sufficiently distinct vocabulary, structure, and rules that dedicated syntax provides clear value.
3. The same description needs to be used across multiple applications or platforms.
4. Strict control is needed over the set of expressions users are permitted to declare.
5. There is a need to validate, analyze, or transform descriptions prior to execution.
6. The project has sufficient resources to build and maintain a parser, semantics, runtime, and supporting tools.

An independent DSL may not yet be suitable if:

- The task involves only a few simple expressions and a host-language API is already clear enough.
- All users are programmers proficient in the host language.
- The domain changes so constantly that stabilizing concepts and rules is difficult.
- There are not enough real-world scenarios to determine syntax and semantics.
- The cost of maintaining a custom language outweighs the benefits it brings.

When unsure, the team can create a small prototype with a few representative examples. Compare writing in the independent DSL against writing with an API or existing configuration in terms of readability, validatability, flexibility, and maintenance cost.

## 17. Process for Designing an Independent DSL

An implementation process can include:

1. **Define the problem and users.** Document the work to support, current pain points, and who will write or read the DSL.
2. **Gather domain examples.** Include typical cases, variations, edge cases, and invalid inputs.
3. **Build the domain model.** Define concepts, properties, relationships, operations, and rules.
4. **Define language scope.** Choose which capabilities to support and explicitly state what is out of scope.
5. **Design surface syntax.** Choose keywords, expressions, naming conventions, file structure, and grammar rules.
6. **Specify semantics.** Define types, name scopes, processing order, error behavior, and results for each construct.
7. **Choose processing architecture.** Decide on parser, AST, IR, interpreter, or code generator according to needs.
8. **Create a prototype.** Process a small set of examples end-to-end from DSL text to outcome.
9. **Test with users and real examples.** Check readability, expressiveness, errors, and outcomes.
10. **Add tooling and documentation.** Build CLI, formatter, guides, examples, and helpful diagnostics.
11. **Manage versions and releases.** Define compatibility, migration, upgrade processes, and support.

These steps are typically iterative. When users try the syntax, the team may discover unclear domain concepts. When building the runtime, the team may realize semantics need adjustment. Every change should be verified with examples and documented in the specification.

## 18. Common Mistakes

### 18.1. Creating a New Language Just Because You Can

A custom parser and exotic syntax do not create value on their own. If the existing API is already readable, verifiable, and suitable for users, an independent DSL may only increase costs.

### 18.2. Designing Syntax Before Understanding the Domain

If you start by picking braces and keywords, the team may force domain concepts into an unsuitable structure. Examples and a domain model must serve as the foundation before finalizing the grammar.

### 18.3. Only Checking Syntax

A file that parses successfully is not necessarily valid in the domain. Names, types, relationships, permissions, and other constraints must be checked before execution.

### 18.4. Putting Domain Logic Inside the Parser

The parser should focus on syntactic structure. If type checking, data access, or execution logic is placed directly inside the parser, code becomes tangled and hard to test. Stages should be separated by responsibility.

### 18.5. Not Designing Error Messages

DSL users usually cannot read parser source code. Errors should use domain terminology, point to source locations, and explain how to fix them. A generic “syntax error” message is usually unhelpful.

### 18.6. Ignoring Versioning

When a DSL is used across many files and workflows, semantic changes can affect outcomes. A compatibility policy and regression test suite are essential.

### 18.7. Treating the DSL as a Complete Security Boundary

Syntactic restrictions do not replace permission, resource, and runtime operation controls. A valid statement can still have major impact if the runtime grants overly broad access.

## 19. Self-Check Questions

1. What is an independent DSL? Which aspect of a language does the word “independent” refer to?
2. Distinguish an internal DSL from an independent DSL by syntax, parser, and integration method.
3. Why can an independent DSL still be implemented in Java and run inside a Java application?
4. Explain the roles of the lexer, parser, AST, semantic analyzer, IR, and runtime in a DSL architecture.
5. How can an expression be syntactically valid yet semantically invalid? Provide an example.
6. Name two ways to implement a parser for an independent DSL along with one advantage and one limitation of each.
7. When should YAML or JSON be used as surface syntax for a DSL? Why is domain semantic checking still necessary?
8. Propose an independent DSL for a domain you know, write an example of its syntax, and describe how a tool would process it.
