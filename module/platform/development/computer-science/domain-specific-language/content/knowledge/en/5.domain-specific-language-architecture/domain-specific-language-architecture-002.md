# Preprocessing and Frontend

## Role of Preprocessing and Frontend in DSL Architecture

A domain-specific language (DSL) needs a pipeline of components to accept user-written content, understand its structure, and transform it into a representation that the rest of the system can validate or execute. This pipeline of components is commonly called the DSL *frontend*.

The frontend is the entry point of the language system. It works with source text and produces a structured representation, such as an Abstract Syntax Tree (AST), while detecting and reporting errors. Depending on the architecture, the frontend may continue with semantic analysis and lower the AST into an Intermediate Representation (IR) for the backend to process.

Preprocessing is an optional step before or interleaved with parts of syntactic analysis. It transforms, combines, or prepares source text according to defined rules. For example, a configuration DSL may support an include directive to merge content from another file; a rule DSL may support constants or macros; a deployment description language may support environment-conditional directives.

A typical pipeline can be visualized as follows:

```text
Source file / text
        |
        v
Read source, determine encoding and locations
        |
        v
Preprocessing (if supported by the DSL)
  - directives / includes
  - macros / constants
  - environment conditionals
        |
        v
Lexer (lexical analysis)
        |
        v
Parser (syntactic analysis)
        |
        v
AST (Abstract Syntax Tree)
        |
        v
Semantic analysis and domain validation
        |
        v
IR / validated model
        |
        v
Backend: interpretation, code generation, or execution
```

This diagram is a common organization pattern, not a strict mandate. A simple DSL may not need preprocessing and might even run a parser directly over a character stream. Another DSL might parse include directives with a dedicated lexer/parser instead of performing text substitution before the main parse. What matters is clearly defining the responsibilities, inputs, outputs, and errors of each stage.

## Receiving and Managing Source Text

Before parsing content, the frontend needs to know exactly what data is being processed and the position of each part within that data. This is the foundation for error messages, include handling, IDE support, and expression origin tracing.

### Reading Source and Encoding

DSL source can come from a single file, multiple files, a UI string, a database, or a stream provided by another program. The source reader must determine the encoding, handle decoding errors, and convert the content into characters the lexer can consume.

Key decisions must be clearly specified:

- Which encodings the DSL accepts, such as UTF-8.
- Whether invalid byte sequences are rejected or replaced with a replacement character.
- Whether a leading BOM is allowed at the start of a file.
- Whether line endings are LF, CRLF, or both are accepted.
- Whether line and column numbers in error messages are counted in bytes, code points, or UTF-16 code units.
- How tabs, combining characters, and Unicode characters affect reported positions.

Consistent position calculation is crucial. If the parser reports an error at column 12 while the editor displays column 11 due to different character-counting conventions, users will struggle to find the exact location.

### Source File, Source Unit, and Source Location

The frontend should represent source input with a structure that has a stable identifier and content. A source unit may contain:

- An ID or URI for the source, such as a file path or document identifier.
- The decoded content.
- Original encoding and version information if needed.
- A lookup table mapping character offsets to line/column numbers.
- Parent source relationships if the content comes from an include or macro expansion.

A source location is typically represented by a source ID together with start and end offsets. Using a span instead of just a line number allows the frontend to highlight the exact token or expression causing an error.

Example of a conceptual data model:

```text
SourceFile
  id: "file:///rules/discount.dsl"
  text: "RULE ..."
  lineStarts: [0, 18, 42, ...]

SourceSpan
  sourceId: "file:///rules/discount.dsl"
  startOffset: 42
  endOffset: 55
```

This is an illustrative representation. An actual system may use byte offsets, code point offsets, or a custom offset type, as long as all components follow the same convention.

## What Is Preprocessing and When Is It Needed?

Preprocessing is the stage that performs DSL-defined source transformations before or during main syntactic parsing. Its purpose is usually content reuse, environment-based configuration, constant declarations, convenient syntax expansion, or preparing input for the parser.

Not every DSL needs preprocessing. If a language has only a small set of constructs and does not need source inclusion or macros, adding a preprocessing layer can complicate the architecture and make error messages harder to understand. It should only be added when there is a real need, clear semantics, and controllable transformation effects.

### Common Preprocessing Capabilities

**Source merging or inclusion.** A file can request content from another file. This capability helps split large configurations into reusable parts. The frontend must handle relative paths, include cycles, missing files, and access permissions.

**Defining constants or parameters.** Users can declare values used in multiple places, such as thresholds, environment names, or rule codes. It is necessary to decide whether substitution happens during preprocessing or is kept as an AST node for type and scope checking.

**Macros or templates.** A named construct can be expanded into multiple expressions. Macros can reduce repetition, but they change source positions and structure. The system must define parameters, scope, nesting rules, and expansion limits.

**Conditional compilation.** Parts of the source may be selected based on a profile or configuration variable. For example, test and production environment configurations may use different values. Avoid letting the same DSL exhibit unpredictable behavior due to undocumented environment conditions.

**Input normalization.** It may be necessary to strip BOMs, normalize line endings, or handle certain control characters. Normalization steps must preserve location mappings back to the original source for accurate error reporting.

## Designing Preprocessing Directives

If a DSL supports directives, their syntax and semantics must be defined. Some DSLs place directives at the start of a line with a special symbol; others treat include or import as ordinary syntactic constructs. Hypothetical example:

```text
include "common/customer.dsl"

define MIN_ORDER_TOTAL = 1000000

RULE "VIP shipping"
WHEN order.total >= MIN_ORDER_TOTAL
  AND customer.segment IS "VIP"
THEN shipment.fee = 0
```

In this example, `include` and `define` are hypothetical DSL syntax. Actual syntax must be specified in the grammar. It must be decided whether directives are recognized before the main lexer or read by the parser as normal nodes.

### Include and Import

Include typically inserts the content of one file at the declaration site. Import usually involves loading a module or namespace with its own identity, scope, and referencing rules. These two concepts can be designed differently:

| Aspect | Include | Import/module |
|---|---|---|
| Common purpose | Combine source content | Use declarations from another module |
| Processing model | May expand into content at the include site | May retain references to the module or symbol |
| Name scope | May share the same scope after merging | Usually has a namespace or export/import rules |
| Traceability | Must know which file content came from | Must know which module declared a symbol |

There is no universal rule that include is always textual substitution or import is always an independent module. That is a design decision of the DSL and must be documented in the specification.

An include processor should check:

- Whether paths are resolved relative to the current file or a fixed root directory.
- Whether absolute paths are allowed.
- Whether access outside the project directory is allowed.
- How files included multiple times are handled.
- How direct or indirect include cycles are detected.
- Limits on depth, file count, and total source size.
- How errors are reported when a file does not exist or cannot be read.

Example of a cycle:

```text
// a.dsl
include "b.dsl"

// b.dsl
include "a.dsl"
```

The frontend needs to detect the cycle and show the include chain leading to the error. A simple depth limit can prevent infinite execution, but a good message should identify the involved files.

### Constants, Macros, and Templates

Constants usually just replace a name with a value. Macros can expand into an expression or a group of statements. Templates can generate text or structure based on parameters. These mechanisms differ in power and risk.

Constant example:

```text
define MAX_RETRY = 3
```

Hypothetical macro example:

```text
macro IS_VIP(customer) = customer.segment IS "VIP"

RULE "Priority processing"
WHEN IS_VIP(order.customer)
THEN order.priority = "HIGH"
```

When designing macros, answer:

- Are parameters substituted textually or as parsed AST nodes?
- Can a macro declare another macro or call itself recursively?
- Is there a risk of name collision for internal names generated during expansion?
- Is a macro allowed to produce directives, declarations, or alter scope?
- When expansion fails, is the error attached to the definition or the macro call site?
- Can users inspect the expanded output for debugging?

Simple text substitution is easy to implement but can introduce token errors, operator precedence bugs, or string literal issues. Expanding over tokens or AST nodes preserves structure and data types better, though it requires a clearer macro model.

### Conditional Compilation

A DSL may support selecting configuration sections based on a profile:

```text
if profile == "production":
    endpoint = "https://service.example"
else:
    endpoint = "https://test.example"
```

This is a hypothetical example, not standard syntax. With conditional compilation, it is necessary to determine where the profile variable comes from, which values are allowed, whether the inactive branch is syntactically parsed, and whether tooling can check both branches.

If only the active branch is parsed, syntax errors in the other branch may go undetected until the profile changes. If all branches are parsed but only the selected branch is semantically checked, that distinction must be clearly documented.

## Preserving Origin After Transformations

A major issue with preprocessing is that the transformed text may no longer match the source written by the user. If the parser reports an error in the expanded text without a reverse mapping, users will struggle to locate the bug in the original file.

### Source Maps and Expansion Traces

A source map is a structure that maps a span in the transformed text or AST back to its original source location. When content is included, each span still needs to be associated with its originating file. When a macro expands, a generated node can reference both the macro definition site and the macro invocation site.

For example, a macro is defined on line 2 but invoked on line 20. If the expansion produces an invalid expression, the diagnostic can point to:

- The macro call site at line 20.
- The macro definition site at line 2.
- The location of the problematic argument if identifiable.

An expansion trace might record the transformation chain:

```text
discount.dsl:20:5
  -> macro IS_VIP defined at common/macros.dsl:2:1
  -> expanded expression at generated source offset 145
```

This is an illustrative presentation. The system can store a machine-readable structure and then render user-friendly messages in the diagnostics layer.

### Preserving Comments and Whitespace

Comments and whitespace may not affect program semantics, yet they are very useful for documentation, formatting, reviews, and IDE tools. If preprocessing strips them completely, some features may lose essential information.

One of the following strategies can be chosen:

- Keep comments and trivia (whitespace, newlines, comments) in the token stream.
- Store them in an auxiliary structure attached to tokens or AST nodes.
- Use a concrete syntax tree (CST) to preserve syntactic details while building a leaner AST for semantic analysis.

It is not necessary to keep every detail in the AST. Choose a structure suited to the needs of formatting, refactoring, IDE features, and error reporting.

## Frontend: Core Components

After the source is prepared, the frontend parses the text into meaningful structures. Common components include the lexer, parser, AST builder, semantic analyzer, and diagnostics. Some architectures merge or split these components depending on language complexity.

### Lexer — Lexical Analysis

The lexer (also called tokenizer or lexical analyzer) reads a character stream and produces a sequence of tokens. A token is a meaningful unit at the lexical level, such as an identifier, number, string, keyword, operator, or delimiter.

Example source:

```text
WHEN order.total >= 1000000 AND customer.active
```

Can be turned into a token stream:

```text
WHEN_KEYWORD
IDENTIFIER("order")
DOT
IDENTIFIER("total")
GREATER_EQUAL
NUMBER(1000000)
AND_KEYWORD
IDENTIFIER("customer")
DOT
IDENTIFIER("active")
```

The exact list of tokens depends on the DSL grammar. The lexer typically performs the following tasks:

- Skip or retain whitespace and comments according to language policy.
- Recognize keywords, identifiers, literals, operators, and delimiters.
- Handle escaped strings, decimal numbers, or unit suffixes.
- Detect invalid characters and unterminated strings.
- Attach source spans to each token.

The lexer needs clear rules for ambiguous cases, such as whether `-` is a subtraction operator or the sign of a negative number, whether `.` is property access or a decimal point, or whether a word is treated as a keyword in all contexts.

### Parser — Syntactic Analysis

The parser receives a sequence of tokens and checks whether they form a construct allowed by the grammar. If valid, the parser builds a CST or AST. If invalid, it produces diagnostics and may attempt recovery to continue parsing the rest of the input.

For example, a simple rule might have an EBNF-style grammar:

```ebnf
rule        = "RULE", string, "WHEN", expression,
              "THEN", action ;

expression  = comparison, { ("AND" | "OR"), comparison } ;

comparison  = operand, comparisonOperator, operand ;

operand     = identifier, { ".", identifier }
            | number
            | string ;

action      = identifier, "=", operand ;
```

This is a simplified grammar for illustration. A real grammar must define operator precedence and associativity, parentheses, nested expressions, literal types, and action structures. If arithmetic expressions exist, the parser must clearly distinguish whether `a + b * c` means `a + (b * c)` or `(a + b) * c` according to the precedence table.

Two common parser families:

- **Top-down:** starts from the root symbol and predicts the construct to read. Recursive descent is a popular approach, easy to write by hand and easy to attach rule-specific error messages to.
- **Bottom-up:** starts from tokens and reduces them into larger structures. LR parsers and their variants can handle complex grammars and are often generated by parser generators.

The choice depends on grammar complexity, maintainability, error reporting requirements, and available tools. No single technique is always best for every DSL.

### AST — Abstract Syntax Tree

The AST represents the syntactic structure and meaning of a program as a tree. It omits many details unnecessary for semantic analysis, such as some parentheses or whitespace, while preserving key relationships.

Example expression:

```text
order.total >= 1000000 AND customer.active
```

Can be represented conceptually as:

```text
LogicalAnd
├── GreaterThanOrEqual
│   ├── MemberAccess(order, total)
│   └── NumberLiteral(1000000)
└── MemberAccess(customer, active)
```

The AST allows subsequent steps to work with structure instead of repeatedly parsing raw strings. Nodes typically contain:

- Node kind, such as RuleDeclaration, BinaryExpression, or FunctionCall.
- Child nodes and ordering relationships.
- Source span of the original syntax.
- Auxiliary information such as resolved symbols or data types after semantic analysis.

A syntactic AST should be distinguished from a resolved semantic model. An AST freshly created by the parser may contain the name `customer` without yet knowing which variable, object, or module it refers to. Name resolution usually belongs to the semantic phase.

### How Do CST and AST Differ?

A Concrete Syntax Tree stays close to the syntactic structure the user wrote, typically including parentheses, delimiters, and intermediate grammar nodes. An AST retains only the structure needed for meaning and subsequent operations.

| Criterion | CST | AST |
|---|---|---|
| Proximity to source | Close to text and grammar | Abstracts away syntactic details |
| Parentheses, delimiters | Usually retained as nodes/tokens | Can be omitted if they do not affect structure |
| Formatting and refactoring | Convenient because source details are kept | May require extra metadata or the original CST |
| Semantic analysis and codegen | May have many auxiliary nodes | Usually more convenient |
| Memory and complexity | Can be larger | Usually more compact |

An IDE-oriented DSL tool may maintain both a CST and an AST. A small configuration processor that only needs an AST may not need a CST.

## Semantic Analysis After the Parser

The parser confirms syntactic structure, but a syntactically valid expression can still be meaningless in the domain. Semantic analysis checks relationships and constraints that cannot or should not be fully expressed in the grammar.

Common tasks include:

- **Name resolution:** determining which variable, property, function, rule, or module a name refers to.
- **Scope management:** determining where a declaration is visible and name-shadowing rules.
- **Type checking:** verifying that operand types and operation results are compatible.
- **Operation signature checking:** checking whether the count, names, and types of function or action arguments are valid.
- **Domain rule checking:** checking whether states, roles, limits, and business conditions are satisfied.
- **Consistency checking:** checking whether references, declarations, dependencies, and rules conflict.

Example:

```text
WHEN order.total >= "one million"
THEN shipment.fee = 0
```

The expression may be syntactically valid if the grammar allows comparing two operands, but it is a type error if `order.total` is Money or Decimal while the right-hand side is String. Similarly, `shipment.fee = 0` may be type-correct yet violate a rule if shipping fees cannot be changed in the current state.

### Symbol Table and Scope

A symbol table stores information about names declared in or provided to the DSL, such as name, symbol kind, data type, scope, declaration location, and relevant metadata.

Example:

| Name | Symbol kind | Type or meaning | Scope |
|---|---|---|---|
| `order` | Domain object | Current order | Rule |
| `customer` | Domain object | Associated customer | Rule |
| `MIN_TOTAL` | Constant | Money | Module |
| `isEligible` | Function | `(Customer) -> Boolean` | Imported module |

Scope can be program-wide, module, rule, block, or expression. Scope rules must be consistent so users know which names are accessible at the position they are writing. For a configuration DSL, complex variables and scopes may not be needed; for an expression or rule DSL, a symbol table is usually an important component.

### Type Checking and Domain Types

Beyond primitive types like String, Boolean, Integer, and Decimal, a DSL may need domain-specific types such as Money, Percentage, Date, Duration, Distance, or CustomerId. Domain types help prevent meaningless operations.

For example, adding two Money values with the same currency may be valid; adding Money to Duration is usually invalid. Comparing two Money values with different currencies may require explicit conversion. Type checking should define which operations are supported and how null or missing data is handled.

## Diagnostics: Useful Errors and Warnings

The frontend must report errors so DSL authors can understand what happened and where to fix it. A good diagnostic typically has:

- A stable error code or category for IDEs and automated tools to handle.
- Precise source location.
- A brief description of the problem.
- Expected and actual values where appropriate.
- A fix suggestion when it can be safely determined.
- Related locations, such as where a symbol was declared or a macro was defined.

Example:

```text
discount.dsl:12:18: error DSL-TYPE-004
Cannot compare Money with String.
Expected: Money
Found: String
Hint: Use a numeric money literal, for example 1000000 VND.
```

The illustrative diagnostic above must match the actual types and syntax of the DSL. Incorrect fix suggestions or automatic edits should not be offered when semantics are ambiguous.

### Syntax Error Recovery

A parser may stop at the first error or attempt to recover to detect additional errors in a single pass. A common technique is *panic-mode recovery*: skipping tokens until a synchronization point such as `;`, the keyword starting the next rule, or a closing block delimiter.

For example, if a rule is missing `THEN`, the parser can report the error and scan for the next `RULE` keyword to continue parsing subsequent rules. Recovery must be careful not to produce a cascade of spurious errors caused by an initial error making downstream constructs misparsed.

The frontend should limit the number of errors reported in a single parse and distinguish root errors from errors induced by recovery. For an editor, returning a partial AST alongside diagnostics can be useful for continuing syntax highlighting and displaying partially written structures.

## Lowering AST to an Intermediate Model

After the AST is parsed and checked, the frontend can convert it into an IR or a validated model. An IR typically represents operations in a stable form that depends less on DSL syntax and is well-suited for the backend.

For example, a DSL expression:

```text
WHEN order.total >= MIN_TOTAL
THEN shipment.fee = 0
```

Can be lowered to an intermediate model:

```text
Rule
  condition:
    Compare(GREATER_OR_EQUAL,
      LoadProperty(order, "total"),
      Constant(MIN_TOTAL))
  actions:
    Assign(LoadProperty(shipment, "fee"), Money(0, "VND"))
```

The IR can make types, units, resolved references, and implicit conversions explicit. The backend can then interpret the IR, generate Java code, generate SQL, or transform it into configuration for another system.

Not every DSL needs a separate IR. If the AST is already stable and the backend is simple, the AST can be used directly as input. An IR is useful when there are multiple backends, multiple optimizations, or a need to decouple language semantics from execution strategy.

## Integrating Preprocessing and Frontend in a Pipeline

Stages must exchange information according to clear contracts. A pipeline can be organized as follows:

| Stage | Input | Output | Primary responsibility |
|---|---|---|---|
| Source manager | URI, bytes, or text | Source units | Source reading, encoding, locations, and caching |
| Preprocessor | Source units, profile | Expanded source or token stream | Includes, macros, directives, and source maps |
| Lexer | Characters or expanded source | Token stream | Token recognition and source spans |
| Parser | Token stream | CST/AST | Grammatical structure checking |
| Semantic analyzer | AST and symbol environment | Resolved AST or diagnostics | Name resolution, type checking, domain rules |
| Lowering | Validated AST | IR | Normalization into a model for the backend |
| Backend | IR | Execution result or target code | Interpretation, code generation, or system integration |

In practice, the source manager and diagnostics are often shared across multiple stages. The parser may accept source text directly if the lexer is integrated; the preprocessor may operate on tokens rather than text. The table above describes responsibility boundaries and does not require each row to be an independent service or module.

### Contracts Between Stages

Each component should specify:

- Input and output formats.
- Errors that may occur and how they are represented.
- Rules for preserving source locations.
- How task cancellation or resource limits are applied.
- Assumptions about state, configuration, and language version.

For example, if the preprocessor returns expanded source without returning a source map, parser diagnostics will struggle to point back to the original file. If the parser returns an AST without source spans, attaching semantic errors to expressions becomes difficult. These contracts should be defined upfront to prevent components from adopting incompatible conventions.

## Complete Pipeline Example

Suppose a DSL is used to declare promotion rules. Main file:

```text
include "common/customer.dsl"
define MIN_TOTAL = 1000000

RULE "VIP discount"
WHEN order.total >= MIN_TOTAL
  AND customer.segment IS "VIP"
THEN discount.rate = 10%
```

The `common/customer.dsl` file may contain model declarations or domain functions. The frontend processes it in the following conceptual steps:

1. The source manager reads the main file and referenced file, storing source IDs and locations.
2. The preprocessor resolves the include, checks for cycles, and handles constants according to defined semantics.
3. The lexer recognizes `RULE`, identifiers, literals, operators, and delimiters.
4. The parser validates the rule structure, condition, and action, then builds the AST.
5. The semantic analyzer resolves `order`, `customer`, `MIN_TOTAL`, and `discount`; it checks Money, Percentage, and Boolean types.
6. Domain checks verify whether the promotion rule is allowed for the order type and current state.
7. Lowering converts the validated AST into IR for the backend.
8. The backend executes the rule or generates code suited to the target system.

If `customer.segment` does not exist, the error should point to the reference location in the main file or corresponding include file. If `MIN_TOTAL` has type String while `order.total` is Money, the type error must explain the incompatibility. If a macro or include introduces an invalid construct, diagnostics should provide both the original source location and the relevant transformation chain.

## Security and Resource Limits

Preprocessing and the frontend often process user-provided content or files from multiple sources. Therefore, they should be treated as an input boundary that may contain untrusted data.

Design measures to consider:

- Limit file size, total size after includes, and number of loaded files.
- Limit include depth, macro expansion depth, and token or AST node counts.
- Detect cycles and prevent unbounded recursive expansion.
- Restrict root directories, paths, and file read permissions; prevent path traversal.
- Do not allow the preprocessor to freely execute OS commands or access the network without explicit requirements and controls.
- Bound CPU time and memory for the parser, especially on deeply nested expressions or inputs crafted to exhaust resources.
- Avoid putting secrets, sensitive content, or full source text into unprotected error logs.
- Do not assume that because a DSL is only configuration it cannot cause harmful effects; the backend may execute real actions based on the parsed content.

Limits should be clearly configured, and diagnostics should state which limit was exceeded. Security checks must be applied end-to-end from the source manager to the backend, because a valid frontend does not guarantee safe final actions.

## Performance, Caching, and Incremental Analysis

For small files, the entire source can be re-parsed on every change. When a DSL is used in large projects or an IDE, the frontend should consider caching and incremental parsing to reduce response times.

### Caching Preprocessing Results

Include or macro expansion results can be cached if inputs and environment remain unchanged. The cache key should account for:

- Source content or hash.
- DSL version and preprocessor version.
- Parameters, macros, and profiles affecting the result.
- Version or hash of every dependent file.
- Relevant configuration options.

If a dependency is missing from the cache key, the frontend may return stale results after an included file has changed. A dependency graph should be maintained to invalidate caches when a related source is updated.

### Incremental Parsing

IDEs often need to re-parse when the user edits a small region. An incremental parser can reuse unaffected structural subtrees, but it must track dependency spans and how an edit shifts downstream tokens or structures.

Not every DSL needs incremental parsing. First, establish a clear pipeline and measure actual timings. If full-file parsing already meets requirements, the simpler approach is usually easier to maintain. When optimization is needed, you can start with source caching, module caching, or per-file parsing before implementing a complex incremental parser.

## IDE and Developer Tooling Support

The frontend can provide the foundation for features that help DSL authors work productively:

- Token- and context-based syntax highlighting.
- Auto-completion of keywords, domain names, and valid properties.
- Real-time error and warning display while typing.
- Go to symbol declaration.
- Find all usages of a term or variable.
- Controlled symbol renaming.
- Code formatting while preserving comments.
- Displaying the AST or preprocessed output for debugging.
- Providing documentation or type information when hovering over a symbol.

These features depend on the frontend preserving source locations, symbol tables, CST/AST, and structured diagnostics. Simply producing an expanded text string and discarding origin information makes building IDE tools much harder.

An IDE-oriented frontend interface typically needs to support incomplete source states. While the user is partway through typing an expression, the parser can return a partial AST and provisional diagnostics rather than simply failing completely. Provisional diagnostics while typing should be distinguished from final errors at compilation or deployment.

## Testing Preprocessing and Frontend

Each stage should have tests matching its responsibilities, alongside integration tests for the entire pipeline.

### Lexer Tests

Test input strings and expected tokens, including:

- Keywords and similar-looking identifiers.
- Integers, decimals, units, and negative signs.
- Escaped strings, empty strings, and unterminated strings.
- Comments, whitespace, tabs, and newlines.
- Unicode and invalid characters.
- Source spans of tokens at the start of lines, end of lines, and after multi-byte characters.

### Parser Tests

Test valid and invalid programs, nested expressions, operator precedence, missing delimiters, and error recovery. Golden tests can be used to compare expected ASTs or diagnostics.

### Preprocessor Tests

Important cases include nested includes, duplicate includes, nonexistent paths, cycles, nested macros, invalid arguments, expansions exceeding limits, and post-transformation source maps.

### Semantic Tests

Test nonexistent names, duplicate names, wrong scopes, type mismatches, invalid action signatures, and domain rule violations. Examples verifying both valid results and expected errors should be included.

### Integration Tests

Run DSL source end-to-end, verify the AST/IR or backend output, and check that diagnostics point to the exact original file and location. For source transformations, also test cases where errors arise inside included content or macro expansions.

### Property-Based and Fuzz Testing

For the lexer and parser, many random inputs or mutations of valid programs can be generated to verify the frontend does not crash, hang, or consume excessive resources. The goal is not only to validate valid inputs but also to ensure invalid inputs are handled cleanly.

## Design Decisions to Document in the Specification

For the frontend to behave consistently across tools and versions, the DSL specification should document at least:

| Decision group | Questions to answer |
|---|---|
| Source | Where does source come from, and what are the encoding and line-ending rules? |
| Preprocessing | Are includes, imports, macros, constants, or conditionals supported? |
| Paths | How are paths resolved and what are the access restrictions? |
| Tokens | How are keywords, identifiers, literals, comments, and operators defined? |
| Grammar | What are the valid constructs, precedence, and associativity? |
| AST/CST | What information is retained for semantics, IDEs, and formatting? |
| Semantics | How are names, scopes, types, and domain rules checked? |
| Diagnostics | How are error codes, locations, recovery, and fix hints structured? |
| Limits | What are the maximum size, depth, token count, and processing time? |
| Compatibility | How are language versions and legacy syntax handled? |

These decisions help DSL authors, frontend builders, and backend developers share a common understanding of the rules by which a program will be parsed.

## Conclusion

Preprocessing and the frontend form the input ingestion and analysis portion of a DSL. Preprocessing prepares source through well-defined transformations; the lexer and parser recognize tokens, syntactic structure, and build an AST; semantic analysis checks names, types, and domain rules; and the frontend can then produce an IR for the backend.

Pipeline quality depends on clear responsibility boundaries, preserved source locations, understandable diagnostics, sensible resource limits, and per-stage testing. A well-designed frontend enables a DSL to be processed accurately by machines while supporting users in writing, reading, editing, and debugging programs effectively.
