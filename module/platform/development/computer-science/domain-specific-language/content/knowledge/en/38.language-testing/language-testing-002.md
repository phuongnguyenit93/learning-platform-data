# Parser Testing

The parser is the component that transforms a language's input sequence into a meaningful structure so that subsequent stages can analyze, validate, or execute it. In a DSL (Domain-Specific Language), the parser determines which source is accepted, what structure is produced, and which location is reported when syntax is invalid. A parser may successfully compile most ordinary examples while still having bugs in nested expressions, delimiters, Unicode, operator precedence, or truncated inputs.

**Parser testing** is the practice of verifying that the lexer and parser interpret source according to the grammar, produce the right syntactic structure, and handle invalid inputs in a controlled manner. Parser testing must cover valid sources, invalid sources, boundary cases, error recovery, source locations, determinism, and performance.

Example of a configuration DSL with declarations:

~~~text
service "orders-api" {
    replicas = 3
    enabled = true
}
~~~

The parser must recognize `service` as a keyword, `orders-api` as a string literal, curly braces as forming a block, `replicas` and `enabled` as attribute names, and `3` and `true` as typed literals. The outcome is not merely that the parser reports no errors; it must be a syntax tree accurately representing the relationship among the declaration, block, and attributes.

The parser must also handle invalid sources:

~~~text
service "orders-api" {
    replicas = 3
    enabled = true
~~~

The closing brace is missing. The parser should emit a diagnostic attached to a reasonable location, without crashing, hanging, or producing a fake complete AST that downstream stages mistake for valid source.

In the **DSL Testing** chapter, parser testing is the foundation for the reliability of the entire toolchain. If the parser constructs the wrong structure, downstream semantic analysis, type checking, code generation, and diagnostics can all fail accordingly.

## 1. The Parser in DSL Architecture

A DSL pipeline typically consists of multiple stages:

~~~mermaid
flowchart LR
    A[Source text] --> B[Lexer]
    B --> C[Token stream]
    C --> D[Parser]
    D --> E[AST]
    E --> F[Semantic analysis]
    F --> G[Code generation or evaluation]
~~~

The lexer converts characters into tokens. The parser receives tokens and applies the grammar to build a parse tree or AST. Semantic analysis then checks names, types, scopes, and domain rules.

### 1.1. Lexer and parser have distinct responsibilities

The lexer typically handles:

- Identifiers and keywords.
- Number, string, and boolean literals.
- Operators and punctuation.
- Whitespace and comments.
- Escape sequences.
- Line, column, and byte offset positions.

The parser typically handles:

- Declarations and statements.
- Expressions and precedence.
- Blocks and collections.
- Nesting relationships.
- Component ordering.
- Valid grammar structures.
- Error recovery and parse diagnostics.

Some parsers integrate the lexer. Regardless of organization, tests should distinguish lexical errors from syntax errors to ease root-cause identification.

### 1.2. Parse tree and AST

A parse tree typically retains extensive grammar details, including punctuation and intermediate nodes. An AST strips away syntactic details unnecessary for downstream stages.

Example expression:

~~~text
1 + 2 * 3
~~~

Expected AST if multiplication has higher precedence than addition:

~~~text
Add
  Literal(1)
  Multiply
    Literal(2)
    Literal(3)
~~~

Parser tests need to verify structure, not only that the expression is accepted.

### 1.3. Parser succeeds while semantic analysis may fail

Example:

~~~text
service "api" {
    replicas = "three"
}
~~~

If the grammar allows an attribute to take any expression, the parser may succeed. The type checker then determines that `replicas` requires an Integer but received a String. Parser tests should focus on syntax and AST; semantic testing is a separate layer.

### 1.4. The parser is a data ingestion boundary

DSL source may come from a repository, API, plugin, uploaded file, or external module. Therefore, the parser must be tested against untrusted input, not just examples written by the language author.

## 2. Goals of Parser Testing

A good parser test suite needs to verify:

1. Valid sources are accepted.
2. Sources are transformed into the right structure.
3. Invalid sources are rejected or recovered per contract.
4. Operator precedence and associativity are accurate.
5. The lexer handles literals, escapes, and Unicode properly.
6. Source locations and diagnostic ranges are accurate.
7. The parser does not crash, hang, or consume unbounded resources.
8. The same source produces the same parse result under the same grammar version.
9. The grammar does not accidentally accept forbidden syntax.
10. Grammar changes do not break existing sources beyond compatibility policy.

### 2.1. Acceptance correctness

The parser must accept every source permitted by the grammar. If the parser rejects a valid program, users cannot express the domain the DSL promises to support.

### 2.2. Rejection correctness

The parser must reject sources outside the grammar. Accepting invalid syntax can introduce ambiguity or cause other tools to interpret it differently.

### 2.3. Structural correctness

The parser may accept a source yet build an incorrect AST. This is a severe bug because downstream stages may execute semantics different from what the author intended.

### 2.4. Diagnostic correctness

When source is invalid, the parser must report understandable and locatable errors. Diagnostics should not merely report a syntax error at the end of the file if the parser can identify the offending token or construct.

### 2.5. Robustness

The parser needs to withstand random, truncated, deeply nested, or very long inputs within published limits.

## 3. Defining the Grammar as a Test Oracle

Parser tests need an authoritative source to determine which inputs are valid and which AST is expected. That source is usually the formal grammar or DSL specification.

Example of a simple EBNF grammar:

~~~text
program       = { declaration } ;
declaration   = serviceDecl | variableDecl ;
serviceDecl   = "service" , string , block ;
variableDecl  = "let" , identifier , "=" , expression ;
block         = "{" , { attribute } , "}" ;
attribute     = identifier , "=" , expression ;
expression    = additive ;
additive      = multiplicative , { ("+" | "-") , multiplicative } ;
multiplicative = primary , { ("*" | "/") , primary } ;
primary       = number | string | identifier | "(" , expression , ")" ;
~~~

This grammar is illustrative only. A real DSL needs to specify comments, separators, newlines, lists, maps, function calls, references, and error behavior.

### 3.1. Grammar and implementation must be verified independently

Do not use the parser implementation as the sole oracle for itself. If tests generate expected output via the same code path, a bug can appear in both actual and expected results and go undetected.

You can use:

- A reviewed grammar specification.
- Hand-authored expected ASTs.
- A second independent parser, if available.
- Reviewed golden parse trees.
- Defined language properties.

### 3.2. Grammar ambiguity

If a string has multiple ways to parse, the grammar must resolve it via precedence, associativity, or disambiguation rules. Tests must cover identified ambiguous cases.

### 3.3. Grammar versions

If the DSL has language versions, tests should bind sources to specific versions. The same syntax may be valid in a newer version yet forbidden in an older one.

## 4. Unit Tests for the Lexer

Lexer tests verify that character sequences are converted into tokens with the right type, value, and source range.

Example input:

~~~text
replicas = 12
enabled = true
name = "orders"
~~~

Expected token stream:

| Token | Lexeme or value |
|---|---|
| IDENTIFIER | replicas |
| EQUAL | = |
| INTEGER | 12 |
| IDENTIFIER | enabled |
| EQUAL | = |
| BOOLEAN | true |
| IDENTIFIER | name |
| EQUAL | = |
| STRING | orders |

### 4.1. Keywords and identifiers

Verify that keywords are recognized properly without turning prefix-matching identifiers into keywords:

~~~text
service "api" {}
serviceName = "catalog"
service2 = "worker"
~~~

If the grammar allows identifiers starting with a keyword, the lexer must apply longest match or exact keyword lookup.

### 4.2. Number literals

Check:

- Integers.
- Decimals.
- Negative numbers if the minus sign is a unary operator.
- Exponent notation if supported.
- Digit separators if present.
- Out-of-range numbers.
- Literals missing digits.

Example:

~~~text
0
42
3.14
1e6
~~~

The lexer should distinguish tokenization from semantic range checking. A numeric literal may tokenize successfully yet exceed the numeric type supported by the compiler.

### 4.3. String literals

Check:

- Empty strings.
- Strings with escaped quotes.
- Backslashes.
- Newline escapes.
- Unicode escapes.
- End of file while string is unclosed.
- Invalid escape sequences.

### 4.4. Long and short operators

If the DSL has both `=` and `==`, `<` and `<=`, `!` and `!=`, the lexer must pick the longest token according to the grammar.

### 4.5. Comments and whitespace

Check line comments, block comments, tabs, spaces, LF/CRLF newlines, and comments at the end of a file. Whitespace usually does not affect semantics but can affect source locations.

### 4.6. Unicode

Test Unicode identifiers if allowed by the grammar, strings with emojis, combining characters, and characters outside the BMP. Specify whether source offsets use bytes, UTF-16 code units, or Unicode code points.

## 5. Unit Tests for the Parser

Parser tests typically construct a token stream or source and compare the AST against an expected structure.

Example source:

~~~text
let replicas = 3
~~~

Expected AST:

~~~text
VariableDeclaration
  name: "replicas"
  initializer:
    IntegerLiteral(3)
~~~

### 5.1. Testing each production rule

Each important production should have at least:

- A basic valid example.
- A valid example with optional components.
- A boundary example.
- A closest invalid example.

### 5.2. Testing blocks

~~~text
service "api" {
    replicas = 2
}
~~~

Verify:

- Service name is correct.
- Block is attached to the declaration.
- Attribute is inside the block.
- Value is an `IntegerLiteral`.
- Source ranges of the declaration and attribute are accurate.

### 5.3. Testing lists

~~~text
regions = ["asia", "europe", "us"]
~~~

Check element count, ordering, and literal values.

### 5.4. Testing maps

~~~text
labels = {
    team = "commerce"
    tier = "backend"
}
~~~

Check key-value pairing, duplicate keys, and separators per grammar.

### 5.5. Testing function calls

~~~text
region = chooseRegion("staging", fallback = "local")
~~~

Check function name, positional arguments, named arguments, and ordering if significant.

### 5.6. Testing references

~~~text
network = network.backend
~~~

The parser must create a properly structured reference node. Whether `network.backend` exists belongs to name resolution.

## 6. Testing Expression Precedence

Precedence determines which operators are grouped first when building an AST. Wrong precedence can alter execution results while the source still parses cleanly.

Example:

~~~text
1 + 2 * 3
~~~

If multiplication has higher precedence than addition, the AST must be:

~~~text
Add
  1
  Multiply
    2
    3
~~~

Under standard arithmetic semantics the result is 7, not 9.

### 6.1. Testing each operator pair

If the DSL has multiple operator groups, test potentially competing pairs:

| Group | Example |
|---|---|
| Unary and multiplicative | -a * b |
| Multiplicative and additive | a + b * c |
| Comparison and equality | a < b == c |
| Equality and logical AND | a == b && c |
| Logical AND and OR | a && b || c |
| Conditional | condition ? left : right |

Actual grammars may use keywords instead of symbols. What matters is verifying the AST structure against the precedence table.

### 6.2. Parentheses

Parentheses must change grouping as intended:

~~~text
(1 + 2) * 3
~~~

The AST must have `Multiply` at the root and `Add` as a child.

### 6.3. Associativity

For subtraction, left associativity typically means:

~~~text
a - b - c
~~~

is parsed into:

~~~text
Subtract
  Subtract(a, b)
  c
~~~

For assignment or exponentiation, the grammar may choose right associativity. Test explicitly rather than inferring from a single example.

### 6.4. Non-associative operators

Some DSLs disallow chained comparisons like `a < b < c`. The parser should reject them if the grammar does not support them, rather than silently picking an undocumented grouping.

### 6.5. Unary operators

Test sequences like `-a`, `!enabled`, `--value` if the DSL has corresponding syntax. Specify whether the minus sign is a unary node or part of a numeric token.

## 7. Testing Nested Grammar Constructs

DSLs often allow nested blocks, expressions, lists, or function calls. This is an area prone to parse bugs.

Example:

~~~text
service "api" {
    environment = {
        region = "asia"
        labels = {
            team = "commerce"
        }
    }
}
~~~

Tests need to verify each opening delimiter matches its corresponding closing delimiter and child nodes belong to the right parent.

### 7.1. Nested blocks

Create multiple block levels and verify the AST accurately reflects parent-child relationships.

### 7.2. Nested collections

Test lists containing maps, maps containing lists, and nested collections up to the depth allowed by the grammar.

### 7.3. Delimiter matching

Check curly braces, parentheses, square brackets, and separators. Missing or extra delimiters must produce clear diagnostics.

### 7.4. Separator rules

If the DSL uses commas, newlines, or semicolons to separate elements, test cases for:

- Required separators.
- Whether trailing separators are allowed.
- Two consecutive separators.
- A separator before a closing delimiter.
- Newlines inside expressions.

### 7.5. Empty constructs

Check empty blocks, empty lists, empty argument lists, and empty maps according to the grammar.

## 8. Testing Valid Sources

Positive tests confirm the parser accepts programs within the grammar.

A test suite should include:

- Minimal valid program.
- Each kind of declaration.
- Each kind of expression.
- Nested blocks.
- Comments and whitespace.
- Literals and escapes.
- Imports/includes.
- Annotations or metadata.
- Language-version-specific features.

### 8.1. Minimal examples

Minimal examples isolate production rules and make regressions easy to identify.

### 8.2. Representative examples

Examples close to real-world sources verify components work together properly. However, small tests remain essential for fast isolation when a failure occurs.

### 8.3. Corpus of valid programs

Maintain a corpus of reviewed real-world DSL files as a regression suite. Each file should specify its grammar version and expected parse status.

### 8.4. Versioned examples

If the parser supports multiple language versions, each fixture should state its version explicitly. Do not let tests rely on an implicit default version.

## 9. Testing Invalid Sources

Negative tests confirm the parser rejects invalid syntax and does not produce dangerous outputs.

Input categories:

- Missing keyword.
- Extra token.
- Missing closing delimiter.
- Unterminated string.
- Expression missing operand.
- Invalid separator.
- Unsupported token.
- Misplaced declaration.
- Construct invalid in the language version.

Example:

~~~text
service "api" {
    replicas =
}
~~~

The parser should report a missing expression after the equals sign.

### 9.1. One error at a time

Single-error tests establish expected diagnostics. Then add multi-error tests to verify recovery.

### 9.2. Invalid tokens

Characters outside the grammar must be clearly identified. The lexer should not silently skip invalid characters.

### 9.3. Unexpected end of input

Files truncated mid-string, mid-block, or mid-expression must report an appropriate EOF error. It must not read tokens out of bounds or hang waiting for more input in a complete-file parse API.

### 9.4. Trailing garbage

If a valid program ends and extra tokens follow, the parser must report an error. Do not successfully parse the prefix and ignore the rest unless the API is explicitly designed to parse fragments.

### 9.5. Reasonably stable error messages

Machine-readable error codes and source ranges should be stable. Message text may be improved over time, so tests should avoid brittle dependence on exact wording unless wording is part of the public contract.

## 10. Testing Error Recovery

IDE or compiler parsers often need to continue parsing after an error to display multiple diagnostics. This is error recovery.

Example:

~~~text
service "api" {
    replicas =
    enabled = true
    port = 8080
}
~~~

The parser can report an error on `replicas` while still recognizing `enabled` and `port`.

### 10.1. Synchronization points

The parser may recover at tokens such as newlines, semicolons, block closing braces, or declaration keywords. Tests must confirm recovery does not swallow the next declaration.

### 10.2. Avoiding excessive cascading diagnostics

One root error can cause the parser to emit hundreds of secondary errors. Tests should confirm the count and positions of diagnostics are reasonable and bounded.

### 10.3. Partial AST

If the parser builds an incomplete AST, erroneous nodes must be clearly marked such as `ErrorNode` or `MissingExpression`. Downstream stages must not treat these nodes as valid expressions.

### 10.4. Recovery does not mutate source

The parser must not silently fix source or rewrite files. If an automatic fix exists, it must be a separate action with a documented edit range.

### 10.5. IDE incremental parse

In an editor, source may temporarily be invalid while the user types. The parser needs to retain enough structure for diagnostics and completion to keep working, and update as the source changes.

## 11. Testing Source Locations and Diagnostics

Source locations are critical for IDEs, compiler errors, and toolchains. The parser must attach accurate source spans to nodes and diagnostics.

Typical fields include:

- File or source ID.
- Start offset.
- End offset.
- Start line and column.
- End line and column.
- Related locations.
- Severity and diagnostic code.

### 11.1. Token locations

Verify tokens start and end at the right positions, especially with tabs, CRLF, Unicode, and escape sequences.

### 11.2. Node spans

A declaration span may include the keyword, identifier, and block. Tests need to check whether the range includes the closing delimiter per the AST contract.

### 11.3. Error spans

Diagnostics should highlight the offending token or where a token was expected. For missing tokens, the range can be a zero-width insertion point.

### 11.4. Unicode offsets

Some runtimes count UTF-16 code units, while some APIs use Unicode code points or UTF-8 byte offsets. Representation must be consistent and tested with characters outside the BMP to avoid misaligned highlights.

### 11.5. Multiple source files

If the DSL supports imports, source ranges must retain the original file's source ID. Diagnostics in an imported module must not be misattributed to the importing file.

### 11.6. Related diagnostics

For duplicate declarations or unmatched delimiters, the parser can point to both the current location and the related location. Tests verify related locations point to the right source.

## 12. Golden Tests for Parse Trees and ASTs

Golden tests store canonical outputs to compare against new parser results.

Example fixture:

~~~text
Input:
let count = 1 + 2 * 3

Expected AST:
VariableDeclaration(name="count")
  Add
    IntegerLiteral(1)
    Multiply
      IntegerLiteral(2)
      IntegerLiteral(3)
~~~

### 12.1. Advantages

- Easy to inspect structural changes.
- Well-suited for large grammars.
- Catches regressions in node types or source spans.
- Useful when the parser is generated from a grammar.

### 12.2. Risks

Golden files can be overly sensitive to non-contract changes such as formatting or internal node names. Serialize the AST using a stable representation dedicated to testing.

### 12.3. Reviewing golden diffs

When golden output changes, reviewers need to determine whether the change is:

- An intentional parser improvement.
- A grammar change.
- An AST schema change.
- A regression.
- Merely a formatting difference.

Do not automatically update all golden files just to turn CI green.

### 12.4. Golden diagnostics

Diagnostic codes, severities, source ranges, and related locations can be snapshotted. Avoid snapshotting stack traces or unstable internal messages.

## 13. Property-Based Testing for Parsers

Property-based testing generates many inputs via generators and verifies general properties rather than checking only a few fixed examples.

Useful properties:

- Parse, pretty-print, then parse again preserves AST semantics.
- Every valid source generated by an AST generator parses successfully.
- The parser does not crash on any byte sequence within test limits.
- Adding comments or whitespace at allowed locations does not change AST semantics.
- Renaming an identifier does not change node structure.
- Parsing the same source multiple times produces identical results.

### 13.1. Generating ASTs then serializing

A strong test approach:

1. Generate a valid AST from a model.
2. Pretty-print to create source.
3. Parse the source.
4. Normalize the AST before and after.
5. Compare semantics.

~~~text
AST generator
     |
     v
Pretty printer
     |
     v
Source text
     |
     v
Parser
     |
     v
Parsed AST
     |
     v
Semantic comparison
~~~

If it fails, the property framework can shrink the input to find the smallest case reproducing the bug.

### 13.2. Generating source from the grammar

A grammar-based generator produces valid tokens and productions. It helps explore syntax combinations developers rarely think of.

### 13.3. Invalid mutations

Starting from a valid source, change a token, remove a delimiter, or alter a separator to create a near-valid but erroneous source. This is very useful for negative tests.

### 13.4. Shrinking

When a large input fails, shrinking removes unnecessary declarations, expressions, or tokens until a minimal case remains.

### 13.5. Seeds and reproducibility

Record the seed and minimized input to reproduce failures. Do not rely on unseeded random tests because bugs can be hard to reproduce in CI.

## 14. Fuzz Testing

Fuzzing feeds large volumes of automatically generated inputs to the parser to uncover crashes, hangs, memory exhaustion, or abnormal internal states.

Strategies:

- Byte-level fuzzing.
- Token-level fuzzing.
- Grammar-based fuzzing.
- Mutation-based fuzzing.
- Differential fuzzing.

### 14.1. Byte-level fuzzing

Generate random byte sequences to verify the lexer and parser do not crash on unusual encodings or characters.

### 14.2. Grammar-based fuzzing

Generate sources based on the grammar to produce deeply structured inputs and diverse valid combinations.

### 14.3. Mutation fuzzing

Start from a real source corpus and mutate bytes, tokens, delimiters, literals, or comment positions.

### 14.4. Fuzz harness

The harness should invoke the parser under time and memory bounds. One input must not be allowed to hang a fuzzing worker indefinitely.

### 14.5. Crashes and hangs

Record:

- Failing input.
- Seed.
- Stack trace or internal crash signature.
- Execution duration.
- Peak memory.
- Parser version.

### 14.6. Corpus management

Keep bug-triggering inputs as a regression corpus. Deduplicate without deleting small samples capable of detecting distinct bug classes.

### 14.7. Security boundaries

Parser fuzzing should not run with production secrets or broad filesystem/network capabilities. Use isolated processes/containers.

## 15. Differential Testing

Differential testing compares results of two independent implementations on the same input.

Examples:

- Hand-written parser and grammar-generated parser.
- New parser version and old parser version.
- Compiler parser and editor parser.
- Two backend parsers supporting the same language version.

If results differ, determine which implementation conforms to the specification.

### 15.1. Normalizing before comparing

Two parsers may produce ASTs that differ in intermediate nodes or source metadata while sharing the same semantics. Normalize or compare a common representation.

### 15.2. Do not use majority vote instead of specification

If two parsers agree and one differs, the two agreeing parsers can still both be wrong. The grammar and language contract remain the ultimate authority.

### 15.3. Version comparison

Differential testing between old and new parser versions is useful when modifying the grammar. Differences must be classified as intentional changes, bug fixes, or breaking changes.

## 16. Metamorphic Testing

Metamorphic testing defines how results must change when the input is transformed by a known rule.

Examples:

- Adding valid whitespace does not change AST semantics.
- Adding comments does not change AST semantics.
- Adding parentheses around an expression does not change grouping if parentheses do not alter precedence.
- Renaming an identifier does not change node kinds.
- Changing LF newlines to CRLF does not change semantics.

### 16.1. Whitespace transformations

Generate multiple spacing and newline variants for the same source. Parse results after stripping source spans must be equivalent.

### 16.2. Comment insertion

Insert comments at positions allowed by the grammar. Verify comments are not misparsed into expressions or cause adjacent tokens to be lost.

### 16.3. Parentheses transformations

Add redundant parentheses around an expression. Compare ASTs after removing `ParenthesizedExpression` nodes if the AST retains them.

### 16.4. Formatting transformations

A pretty-printer may change indentation and line breaks but must not change semantics.

### 16.5. Metamorphic relations must be justified

Not every syntactic transformation preserves semantics. For instance, newlines may terminate statements in some DSLs. Use only transformations confirmed as equivalent by the grammar.

## 17. Testing Parser Generators and Grammar Changes

Some DSLs use parser generators such as ANTLR, JavaCC, yacc/bison, or parser combinators. When the grammar changes, test both the generated parser and integration with the AST builder.

### 17.1. Grammar compilation

CI must verify the grammar file is processed successfully by the parser generator without unexpected conflicts.

### 17.2. Ambiguities and conflicts

The parser generator may report shift/reduce or reduce/reduce conflicts. If a conflict is accepted, understand the precedence resolution and write tests for the corresponding cases.

### 17.3. Generated parser consistency

Generated sources must stay up to date with the grammar version. If generated code is committed, tests must detect stale generated files.

### 17.4. Semantic actions

If the grammar has embedded actions, tests must confirm actions do not cause unexpected side effects and build the right AST. Decoupling grammar recognition from AST construction can make testing easier.

### 17.5. Parser combinators

With parser combinators, tests need to cover backtracking, cut/commit behavior, error labeling, and alternative complexity. Some combinators may retry many branches and cause steep runtime growth.

## 18. Testing Ambiguity and Disambiguation

Ambiguous grammars can cause the same source to be interpreted in multiple ways or depend on rule ordering.

Example:

~~~text
value = a + b * c
~~~

If the grammar does not define precedence, the parser generator or implementation may choose an unintended grouping.

### 18.1. Dangling else

Languages with nested `if` statements must specify which `if` an `else` binds to. Tests must verify the chosen rule.

### 18.2. Identifiers and keywords

Test names resembling or containing keywords to verify tokenization. For example, whether `serviceName` is treated as an identifier or split into `service` and `Name`.

### 18.3. Generics and comparisons

If the DSL uses angle brackets for generics and less-than/greater-than for comparisons, test cases where the parser might confuse them.

### 18.4. Newline sensitivity

If newlines act as statement separators, the grammar must define when newlines are allowed inside expressions or argument lists.

### 18.5. Explicit disambiguation

Parentheses, keywords, or separators can eliminate ambiguity. Tests should protect both valid syntax and diagnostics when disambiguation is missing.

## 19. Testing Incremental Parsers

Editors typically do not re-parse the entire file on every keystroke. An incremental parser updates the parse tree when the source changes.

### 19.1. Edit sequences

Tests can simulate:

1. Parse initial source.
2. Insert a character.
3. Delete a delimiter.
4. Complete the expression.
5. Compare incremental result with full parse result.

### 19.2. Tree reuse

Incremental parsers may reuse unaffected subtrees. Tests must confirm node reuse does not retain stale source ranges or parent references.

### 19.3. Invalid intermediate states

While typing, source may temporarily lack closing delimiters or expressions. The parser must return a partial tree and diagnostics without crashing.

### 19.4. Equivalence with full parse

After a sequence of edits, the incremental parse tree must match a full parse of the final source in semantics and source locations.

### 19.5. Cancellation

An editor may send a new parse request before the previous one finishes. The older parser invocation should support cancellation so stale work does not accumulate.

## 20. Testing Performance and Resource Behavior

Parsers must be tested for performance because valid or malicious inputs can incur high costs.

Metrics:

- Throughput.
- Parse latency.
- Peak memory.
- Token count.
- AST node count.
- Allocation count.
- Garbage collection time.
- Error recovery cost.
- Scaling with source size.

### 20.1. Linear scaling

For appropriate grammars and input classes, parse time should generally scale near linearly with source size. Do not assume every grammar has linear complexity; benchmarks should watch for backtracking-prone patterns.

### 20.2. Worst-case inputs

Test deep nesting, many alternatives, long identifiers, long strings, and many consecutive errors.

### 20.3. Backtracking

Parsers with backtracking must be tested on inputs causing many alternatives to fail near the end. Avoid grammar or parser designs with exponential behavior.

### 20.4. Resource limits

Test max input bytes, token count, nesting depth, AST nodes, and parse deadlines. When thresholds are exceeded, the parser must stop gracefully.

### 20.5. Benchmarks are not correctness tests

Benchmarks measure performance trends and regressions; unit tests verify correctness. Do not enforce overly tight timing assertions on shared CI because schedulers and runners vary.

## 21. Testing Unicode, Encoding, and Newlines

DSL source is usually saved as UTF-8, though toolchains may receive multiple encodings or newline styles.

Cases:

- UTF-8 with or without BOM.
- LF and CRLF.
- Tabs and spaces.
- Unicode combining characters.
- Characters outside the BMP.
- Invalid UTF-8 sequences.
- Zero-width characters.
- Non-breaking spaces.
- Bidirectional control characters.

### 21.1. Encoding contract

Specify whether the parser only accepts UTF-8 or supports other encodings. On malformed encoding, report a clear error instead of silently substituting characters.

### 21.2. Normalization

Unicode may have multiple code point sequences representing the same visual character. If identifiers require normalization, the specification must state the form and its effect on name equality.

### 21.3. Confusable characters

Visually similar characters from different scripts can cause name confusion. Some DSLs warn or restrict identifier scripts. This is a distinct language/security policy and needs testing.

### 21.4. Bidirectional controls

Control characters can cause source to display in a different reading order. Tooling can warn or show escaped representations in diagnostics.

### 21.5. Source columns

Test locations with tabs, emojis, and combining characters to ensure accurate editor highlighting. Distinguish visual columns from code unit offsets.

## 22. Testing Comments, Documentation, and Annotations

Comments are usually ignored in AST semantics but can affect formatters or documentation generators.

Tests:

- Line comments.
- Block comments.
- Nested comments if supported.
- Comments containing delimiters.
- Documentation comments attached to declarations.
- Annotations before declarations.
- Misplaced annotations.
- Comments at EOF.

Example:

~~~text
/// Service that processes orders.
@owner("commerce")
service "orders-api" {
    replicas = 3 # default production capacity
}
~~~

If comments or annotations are retained in the AST, tests must confirm attachment to the right declaration.

## 23. Testing Import, Include, and Module Syntax

The parser may read import syntax:

~~~text
import "modules/network.dsl"
~~~

The parser only validates import syntax structure. Whether the file exists and is accessible belongs to the module resolver or loader.

### 23.1. Import syntax

Check string paths, aliases, version constraints, and import modifiers if supported by the grammar.

### 23.2. Import placement

If imports are only allowed at the top of a module, the parser or semantic checker must enforce and test that rule.

### 23.3. Duplicate imports

The parser may create multiple import declarations; the resolver decides whether to deduplicate or report an error per semantics. Tests must separate the two layers.

### 23.4. Source mapping

Declarations coming from an imported file must keep that file's source identity.

### 23.5. Avoid filesystem access in parser unit tests

The parser should receive pre-loaded tokens or source text. File loading is a separate responsibility, keeping parser unit tests deterministic and independent of the filesystem.

## 24. Test Architecture and Suite Organization

A parser test suite can be organized by layer:

~~~text
parser-tests/
    lexer/
        identifiers
        literals
        comments
        unicode
    syntax/
        declarations
        blocks
        expressions
        collections
    precedence/
        arithmetic
        comparison
        logical
    diagnostics/
        invalid-token
        missing-delimiter
        source-ranges
        recovery
    properties/
        round-trip
        whitespace
        grammar-generated
    fuzz/
        corpus
        regression
    performance/
        large-source
        deep-nesting
~~~

This is an illustrative layout. You can group by project module or grammar rule.

### 24.1. Small test fixtures

Each fixture should focus on one rule or behavior to stay readable and easy to debug.

### 24.2. Shared assertions

Create helpers to compare normalized ASTs, diagnostic codes, and source ranges. Helpers must not hide important differences.

### 24.3. Regression corpus

Save inputs that previously caused bugs. Each fixed parser bug should have the smallest possible regression fixture.

### 24.4. Test naming

Test names should state the grammar construct and expected behavior, such as `parses_nested_map_value` or `reports_missing_closing_brace`.

### 24.5. Deterministic tests

Avoid tests depending on file order, timezone, locale, or unfixed random seeds. Parser output must be deterministic per contract.

## 25. Parser Unit Test Examples

Java-style pseudocode example:

~~~java
@Test
void parsesArithmeticWithMultiplicationPrecedence() {
    var result = parser.parseExpression("1 + 2 * 3");

    assertTrue(result.isSuccess());

    var expected = add(
        integer(1),
        multiply(integer(2), integer(3))
    );

    assertEquals(expected, normalize(result.ast()));
}
~~~

This test verifies AST structure. If it only asserted parse success, precedence bugs would go undetected.

### 25.1. Testing invalid input

~~~java
@Test
void reportsMissingExpressionAfterAssignment() {
    var result = parser.parse("let count =");

    assertFalse(result.isSuccess());
    assertTrue(result.diagnostics().stream()
        .anyMatch(d -> d.code().equals("PARSE_EXPECTED_EXPRESSION")));
}
~~~

### 25.2. Testing source range

~~~java
@Test
void pointsToUnexpectedToken() {
    var result = parser.parse("let count = )");

    var diagnostic = findDiagnostic(
        result,
        "PARSE_EXPECTED_EXPRESSION"
    );

    assertEquals(12, diagnostic.range().startOffset());
}
~~~

The offset in this example depends on the test harness convention and character counting method. Real tests should use a source map helper to avoid confusing bytes with UTF-16 offsets.

### 25.3. Testing recovery

~~~java
@Test
void continuesAfterMalformedAttribute() {
    var result = parser.parse("""
        service "api" {
            replicas =
            enabled = true
        }
        """);

    assertTrue(hasDiagnostic(result, "PARSE_EXPECTED_EXPRESSION"));
    assertTrue(containsAttribute(result.partialAst(), "enabled"));
}
~~~

This tests a parser that supports partial ASTs. If the parser contract is fail-fast, expected behavior differs.

## 26. Round-Trip Property Test Example

A property test can verify the pretty-printer and parser together:

~~~text
property "pretty printed AST parses back to equivalent AST":
    for each generated valid AST:
        source = prettyPrint(ast)
        parsed = parse(source)
        assert parsed.success
        assert normalize(parsed.ast) == normalize(ast)
~~~

### 26.1. Normalization

Normalization can strip:

- Parentheses nodes without distinct semantics.
- Source locations.
- Trivia not retained in the AST.
- Internal node IDs.

Do not strip information affecting semantics such as list order or associativity.

### 26.2. Generator constraints

The generator must obey the grammar and resource bounds. If generating expressions that are too deep, the property test may verify limit behavior rather than normal round-tripping.

### 26.3. Shrinking

When a property fails, the framework should shrink the AST and source. Save the minimized case into the regression corpus.

## 27. Parser Tests in CI

Parser tests typically run on every pull request because runtime is relatively low and failures have wide impact.

A pipeline can:

1. Compile the parser and grammar.
2. Run lexer unit tests.
3. Run positive/negative parser tests.
4. Run AST golden tests.
5. Run diagnostic tests.
6. Run property tests with a fixed seed.
7. Run time-bounded fuzz smoke tests.
8. Run performance benchmarks periodically or on major changes.

### 27.1. Pull request gates

Deterministic and regression tests should be required checks. Long fuzzing runs and benchmarks can run on a schedule or on dedicated runners.

### 27.2. Grammar change reviews

When modifying the grammar, a pull request should include:

- Rationale for the change.
- Before/after sources.
- AST differences.
- Compatibility impact.
- Updated fixtures.
- Parser generator conflict report, if any.

### 27.3. Versioned test matrix

If supporting multiple language versions, CI can run the corresponding corpus for each version and verify deprecation behavior.

### 27.4. Reproducible failures

Fuzz failures should publish the seed and minimized input so CI or developers can rerun them.

## 28. Common Mistakes in Parser Testing

| Mistake | Consequence | Remedy |
|---|---|---|
| Checking only parse success | Wrong AST goes undetected | Compare AST structures |
| Testing only valid sources | Parser may crash on invalid inputs | Add negative and fuzz tests |
| Generating expected AST using the parser under test | Bugs can self-validate | Use independent expectations |
| Not testing precedence | Expressions group wrongly | Test each operator group |
| Not testing associativity | Wrong AST when chaining operators | Use multi-operand examples |
| Snapshotting unnormalized full output | Tests break on internal changes | Use a stable AST representation |
| Not testing source ranges | IDE highlighting is off | Check offsets and Unicode |
| Recovery swallows declarations after errors | Diagnostics and completion break | Test synchronization points |
| Fuzzing without timeouts | Fuzzer may hang | Worker isolation and deadlines |
| Not saving fuzz regressions | Old bugs resurface | Keep a minimized corpus |
| Parser unit tests read real files | Tests become slow and non-deterministic | Decouple loader from parser |
| Ignoring language versions | Old sources silently change semantics | Use versioned grammar fixtures |
| Running performance tests on noisy runners | Unstable results | Dedicated benchmarks and trend tracking |
| Updating golden files blindly without review | Hides breaking changes | Review semantic diffs |
| Testing only parser generator output | AST builder and integration remain untested | Test the full parser-to-AST pipeline |

## 29. Workflow for Building a Parser Testing Strategy

This can be carried out in the following steps:

1. **Gather the grammar:** identify production rules, precedence, and versions.
2. **Define the parser contract:** parse tree/AST, error behavior, source spans, and recovery.
3. **Separate lexer and parser tests:** verify tokenization independently from syntax.
4. **Build a positive corpus:** each construct has a minimal example and a representative example.
5. **Build a negative corpus:** missing tokens, unexpected tokens, delimiters, and malformed literals.
6. **Verify the AST:** confirm parent-child links, precedence, associativity, and node types.
7. **Verify diagnostics:** codes, severities, source ranges, and recovery.
8. **Add property tests:** round-trips, whitespace, and grammar-generated sources.
9. **Add fuzzing:** byte, token, and grammar-based with sandboxing.
10. **Add a regression corpus:** retain every input that ever triggered a bug.
11. **Test performance:** large inputs, deep nesting, and backtracking.
12. **Integrate into CI:** deterministic gates, fuzz smoke runs, and periodic benchmarks.
13. **Manage language versions:** test compatibility for each grammar version.

## 30. Comprehensive Example: Parser for a Configuration DSL

Suppose the DSL supports service declarations, attributes, nested blocks, and arithmetic expressions.

Source:

~~~text
service "catalog" {
    replicas = 1 + 2 * 3

    resources {
        cpu = "500m"
        memory = "512Mi"
    }

    enabled = true
}
~~~

### 30.1. Lexer expectations

The lexer creates tokens for the `service` keyword, string literal, braces, identifiers, assignment, numbers, arithmetic operators, strings, and boolean literals.

### 30.2. Parser expectations

The parser produces:

~~~text
ServiceDeclaration
  name: StringLiteral("catalog")
  body:
    Attribute("replicas")
      Add
        IntegerLiteral(1)
        Multiply
          IntegerLiteral(2)
          IntegerLiteral(3)
    Block("resources")
      Attribute("cpu")
        StringLiteral("500m")
      Attribute("memory")
        StringLiteral("512Mi")
    Attribute("enabled")
      BooleanLiteral(true)
~~~

### 30.3. Negative variation

Replace with:

~~~text
replicas = 1 + * 3
~~~

The parser must report a malformed expression at the operator lacking a matching operand, retain accurate source ranges, and not drop subsequent declarations if recovery is supported.

### 30.4. Property variation

Adding whitespace or comments at valid positions does not change AST semantics. Changing newline style does not change structure.

### 30.5. Boundary variation

Increase nested block count up to the depth limit. The parser must handle sources just below the limit and reject sources exceeding it per resource policy.

### 30.6. Regression

Save the original source, malformed variation, and minimized fuzz cases into the corpus. When the grammar or parser implementation changes, CI reruns all of these cases.

## 31. Criteria for a Strong Parser Test Suite

A strong parser test suite verifies acceptance, rejection, and interpretation of source. It uses independent expected ASTs, tests precedence and associativity, verifies diagnostics with source ranges, and covers unusual inputs. Property testing, fuzzing, and performance tests add cases that manual test authors struggle to anticipate.

Key questions:

- Which grammar and language version serve as the oracle?
- Does the lexer have dedicated tests for keywords, literals, operators, comments, and Unicode?
- Does the parser test every production rule?
- Do AST tests verify structure rather than only parse success?
- Are precedence, associativity, and parentheses tested?
- Do valid sources, invalid sources, and unexpected EOF all have fixtures?
- Does error recovery preserve declarations after errors?
- Are diagnostic codes and source ranges accurate?
- Do golden outputs use a stable representation and undergo review?
- Do property tests use valid round-trip and metamorphic relations?
- Does the fuzzer have seeds, timeouts, sandboxing, and a regression corpus?
- Is the incremental parser equivalent to a full parse after edits?
- Are Unicode, newlines, and source offsets tested?
- Are resource limits tested at the parser boundary?
- Does CI run parser regressions on every grammar change?

The parser is the first gateway turning DSL source into a structure trusted by the entire toolchain. When parser testing covers grammar, AST, precedence, diagnostics, recovery, Unicode, robustness, and resource behavior, language changes can be made in a controlled manner. A strong test suite helps DSL authors get accurate messages, keeps IDEs stable, and prevents compilers from interpreting source differently from user intent.
