# Testing Lexer Rules

## Role of Lexer Testing in a DSL

A lexer (lexical analyzer, also called a tokenizer) is the first component in a DSL frontend, responsible for converting a source character stream into a sequence of tokens. The parser uses that token sequence to determine syntactic structure. If the lexer misidentifies tokens, every downstream stage can misinterpret the program even when the grammar and semantic analyzer are implemented correctly.

**Testing lexer rules** verifies that the lexer classifies characters and character sequences strictly according to the DSL's lexical specification. Testing should cover valid input, invalid input, token boundaries, ambiguous cases, source positions, and how the lexer continues after errors.

For example, given the source:

~~~text
WHEN order.total >= 1000 AND customer.active
~~~

the lexer can produce the token sequence:

~~~text
WHEN_KEYWORD
IDENTIFIER("order")
DOT
IDENTIFIER("total")
GREATER_EQUAL
INTEGER_LITERAL(1000)
AND_KEYWORD
IDENTIFIER("customer")
DOT
IDENTIFIER("active")
EOF
~~~

If the lexer splits `>=` into two tokens `GREATER` and `EQUAL`, the parser may reject an otherwise valid expression. If the lexer recognizes `WHEN` as an identifier instead of a keyword, the rule structure may fail to parse properly as well.

Lexer testing focuses on the contract between source text and the token stream. It does not replace parser testing or semantic checking. A correct token stream only proves that lexical units were recognized accurately; it does not prove that the token sequence forms a valid or business-meaningful program.

## Defining the Lexical Contract Before Testing

To test rigorously, you need a sufficiently clear lexical specification. Every rule should define:

- Token kind name.
- Character pattern or recognition conditions.
- Value stored in the token.
- Accepted character range.
- Case-sensitivity rules.
- Precedence when multiple rules match simultaneously.
- How whitespace and comments are handled.
- How source positions are recorded.
- Behavior when a token is incomplete or invalid.

Example token table for a rule DSL:

| Category | Example tokens | Input form |
|---|---|---|
| Keywords | RULE, WHEN, THEN, ELSE | Defined keywords |
| Identifiers | IDENTIFIER | `order`, `customer`, `calculateTax` |
| Numbers | INTEGER_LITERAL, DECIMAL_LITERAL | `12`, `12.5` |
| Strings | STRING_LITERAL | `"VIP customer"` |
| Booleans | TRUE, FALSE | `TRUE`, `FALSE` |
| Operators | PLUS, MINUS, GREATER_EQUAL, AND | `+`, `-`, `>=`, `AND` |
| Delimiters | DOT, COMMA, LPAREN, RPAREN | `.`, `,`, `(`, `)` |
| Terminators | NEWLINE, SEMICOLON, EOF | Line break, `;`, end of file |
| Trivia | WHITESPACE, COMMENT | Spaces, comments if retained by the lexer |
| Errors | INVALID_TOKEN or lexical diagnostic | Disallowed characters |

Token names and syntax in the table are illustrative. A real specification must state clearly which tokens the parser receives, which are skipped, and which are kept for formatters or IDEs.

### Separating lexical grammar from syntactic grammar

Lexical grammar describes how tokens are formed from characters. Syntactic grammar describes how tokens combine into expressions and statements.

For example, the lexer can specify:

- An identifier starts with a letter or underscore.
- An integer consists of one or more digits.
- Strings are enclosed in double quotes and support escapes.
- The `>=` operator is a single token.

The parser then decides whether a comparison expression has the shape `operand`, `GREATER_EQUAL`, `operand`.

When writing tests, identify which stage owns an error. A malformed numeric string can be a lexical error if numeric rules reject it; a valid token sequence in the wrong order is normally a parser syntax error. This boundary must stay consistent so tests do not depend on accidental implementation details.

## Designing a Lexer Test Harness

A test harness for a lexer should allow feeding source text and comparing results against expected tokens. Each token typically carries at least:

- Token kind.
- Raw lexeme or decoded value.
- Start and end offsets.
- Line and column if computed by the lexer.
- Source metadata if the DSL supports multiple files or includes.
- Error status or trivia if present.

A simple test can be described as:

~~~text
Input:
  order.total >= 1000

Expected:
  IDENTIFIER("order")
  DOT
  IDENTIFIER("total")
  GREATER_EQUAL
  INTEGER_LITERAL(1000)
  EOF
~~~

A general testing API:

~~~text
tokens = lex(source)

assert tokenKinds(tokens) == expectedKinds
assert tokenValues(tokens) == expectedValues
assert tokenSpans(tokens) == expectedSpans
assert diagnostics(tokens) == expectedDiagnostics
~~~

Not every test needs to assert every field. Basic tokenization tests can verify only token kinds and values; position tests verify spans; error tests check error codes, positions, and expected diagnostic info.

### Structured token comparison

Avoid comparing only debug strings printed by the lexer if those formatting strings might change. Better yet, compare structured token attributes: kind, value, offsets, and status. If using snapshots or golden files, keep the snapshot format stable and easy to read.

Example expected table:

| Index | Kind | Value | Start | End |
|---:|---|---|---:|---:|
| 0 | IDENTIFIER | order | 0 | 5 |
| 1 | DOT | . | 5 | 6 |
| 2 | IDENTIFIER | total | 6 | 11 |
| 3 | GREATER_EQUAL | >= | 12 | 14 |
| 4 | INTEGER_LITERAL | 1000 | 15 | 19 |
| 5 | EOF | — | 19 | 19 |

Offsets in the example are character offsets of a hypothetical string. The specification and tests must agree on whether offsets count bytes, Unicode code points, UTF-16 code units, or another convention.

### Checking the final EOF token

Lexers usually emit an `EOF` token so the parser knows the token stream has ended. Verify:

- `EOF` appears exactly once per contract.
- `EOF` position sits at the end of the source.
- Empty source still yields `EOF` if specified by the lexer.
- The lexer emits no tokens after `EOF`.
- Trailing comments or whitespace do not corrupt the `EOF` position.

If the lexer returns tokens via an iterator or stream, verify well-defined behavior when called again after `EOF`, such as stably returning `EOF` or signaling end-of-stream.

## Testing Token Boundaries and Precedence Rules

Token boundaries are one of the most common sources of bugs. Two adjacent character sequences can form one token or multiple tokens depending on the spec.

### Longest match rule

Many lexers follow maximal munch (longest match): among valid tokens starting at the current position, the lexer picks the one matching the most characters, then applies precedence rules if ties remain.

Example operators:

~~~text
>
>=
==
!=
&&
||
~~~

Given `>=`, the lexer should emit one `GREATER_EQUAL` token rather than `GREATER` then `EQUAL` if the two-character operator is specified. Tests must include both single-character and multi-character operators:

| Input | Expected token |
|---|---|
| `>` | `GREATER` |
| `>=` | `GREATER_EQUAL` |
| `=` | `ASSIGN` |
| `==` | `EQUAL_EQUAL` |
| `!` | `NOT` if supported |
| `!=` | `NOT_EQUAL` |
| `&&` | `LOGICAL_AND` |
| `&` | Error or dedicated token per specification |

Also test sequences longer than any valid operator, such as `===` or `>>>`. The lexer must classify them according to published rules; never assume all symbol combinations are valid.

### Common prefixes between tokens

Some tokens share prefixes. For example, a dot can be a `DOT` token while also appearing inside decimals. Tests should cover:

~~~text
object.field
12.5
12.
.5
1..4
~~~

A DSL may accept certain forms and reject others. For instance, if decimals require digits on both sides of the dot, `12.5` is valid while `12.` and `.5` are invalid. If the DSL allows `.5`, the lexer needs rules distinguishing it from `DOT`.

A solid test suite records expected token streams and diagnostics for each case rather than just marking pass/fail.

### Precedence between keywords and identifiers

Keywords typically look like identifiers. For example, `RULE` also matches the identifier rule. A common strategy is for the lexer to recognize the full identifier sequence first and then consult a keyword table:

~~~text
source word -> identifier candidate -> keyword lookup -> final token kind
~~~

This prevents a short keyword from being matched inside a longer identifier. If the DSL has the keyword `RULE`, tests should include:

| Input | Expected result |
|---|---|
| `RULE` | `RULE_KEYWORD` |
| `rule` | Depends on case-sensitivity rules |
| `RULES` | `IDENTIFIER` |
| `MY_RULE` | `IDENTIFIER` |
| `RULE1` | `IDENTIFIER` |
| `ruleName` | `IDENTIFIER` |

`RULE` must not be recognized as a keyword at the start of `RULES` when rules require matching the whole identifier.

### Contextual keywords

Some DSLs treat a word as a keyword only in specific positions. For instance, `FROM` might be a keyword in a query clause yet allowed as a property name elsewhere. This is a contextual keyword.

Tests should cover that word across all relevant contexts. If the lexer simply emits `IDENTIFIER` and the parser decides contextually, lexer tests must confirm that behavior. If the lexer emits distinct tokens, tests must verify exact positions and disambiguation rules.

Do not test a contextual keyword with a single test in its common position. Bugs often appear when that word is used as a variable name, property name, or component of a qualified name.

## Testing Identifiers

Identifiers name variables, properties, modules, functions, or types. Identifier rules govern starting characters, continuation characters, length, and Unicode policy.

### Start and continuation characters

Example simple rule:

~~~text
identifier = letter, { letter | digit | "_" }
~~~

Under this rule, the following names are valid:

~~~text
order
customer2
_order
discountRate
~~~

The following names are invalid under the illustrative grammar:

~~~text
2customer
customer-name
"order"
~~~

If the DSL permits hyphens in identifiers, the lexer must resolve conflicts with the subtraction operator. For example, `order-total` can be one identifier or three tokens: `order`, `MINUS`, `total`. This decision must be reflected in both the spec and tests.

### Length and limits

If the DSL enforces identifier length limits, test:

- Minimum length.
- Identifier exactly at the maximum limit.
- Identifier exceeding the limit by one character.
- Unusually long identifiers.
- Length calculation with multi-code-unit Unicode characters.
- Whether diagnostics point properly to the start or end of the identifier.

Do not check limits purely in bytes when the spec defines character counts. In Unicode, one visible character can span multiple code points or multiple UTF-16 code units.

### Unicode and normalization

If the DSL supports Unicode identifiers, specify accepted character classes. Rules can rely on Unicode identifier properties instead of checking ASCII alone.

Cases to consider:

- Accented letters across scripts.
- Combining marks.
- Unicode digits.
- Visually similar characters with different code points.
- Unicode normalization such as NFC.
- Control or zero-width characters.

Two strings can look identical while having different Unicode representations. The DSL must decide whether to normalize identifiers before comparison. Even when normalizing, diagnostics and source spans must still point back to the original source text.

If the DSL accepts ASCII only, test non-ASCII characters to verify the lexer reports clear errors rather than silently dropping or transforming them.

## Testing Numeric Literals

Numeric literals often have many formats and edge cases. The lexer must accurately recognize integers, decimals, exponents, signs, grouping separators, and unit suffixes if supported by the DSL.

### Integers

For an integer rule consisting solely of digits:

~~~text
integer = digit, { digit }
~~~

Basic tests:

| Input | Expected |
|---|---|
| `0` | `INTEGER_LITERAL` |
| `7` | `INTEGER_LITERAL` |
| `12345` | `INTEGER_LITERAL` |
| `0007` | Per leading-zero policy |
| `+7` | `PLUS` and `INTEGER`, or signed literal per spec |
| `-7` | `MINUS` and `INTEGER`, or signed literal per spec |
| `12a` | Tokenization or lexical error per identifier/number rules |

Do not assume negative signs belong inside literals by default. Many lexers separate `MINUS` into an operator and the number into its own token; the parser decides when minus is a unary operator. This lets the same `MINUS` token serve both subtraction and negation.

### Decimals

If the DSL uses a dot as the decimal point, test cases include:

~~~text
0.0
12.5
.5
5.
5.0.1
1..2
~~~

The spec might accept only numbers with digits on both sides of the dot. Then `.5` and `5.` are rejected or split into other tokens per explicit rules.

Tests must verify the lexer does not accidentally parse `5.0.1` as two adjacent literals without an operator or separator if the grammar forbids that.

### Exponents

If exponents are supported, common forms include:

~~~text
1e3
1E3
1.25e-2
1e+6
~~~

Invalid cases:

~~~text
1e
1e+
1e-
1.2e3.4
~~~

The lexer must distinguish valid exponents from identifiers starting with `e`. Specify whether uppercase `E` is accepted, whether a sign in the exponent is required or optional, and whether exponent magnitudes are bounded.

### Grouping separators and locales

If the DSL allows thousand separators, avoid ambiguity between commas separating arguments and commas inside numbers. Technical DSLs usually choose a fixed numeric syntax, such as a dot decimal point without locale-dependent grouping separators in source literals.

If multiple locales exist, never let the same DSL file be parsed differently depending on machine locale settings. Source syntax should follow fixed rules; locale mainly governs display formatting.

### Suffixes and units

If numbers can carry suffixes like `10ms`, `5kg`, or `12km/h`, test the boundary between numbers and units:

~~~text
10ms
10 ms
10m
10meter
10meters
10m/s
10msExtra
~~~

The lexer can emit a `QUANTITY_LITERAL` token or `NUMBER` followed by a `UNIT` token. Either way, tests must confirm units are recognized against the valid catalog without accidentally swallowing trailing identifiers.

## Testing String Literals

String literals must be tested at both the lexical layer and the value-decoding layer. The lexer must recognize start points, end points, escape sequences, newlines, and unclosed strings.

### Basic strings

~~~text
""
"hello"
"VIP customer"
"Line one"
~~~

Verify the decoded token value matches the exact content and that the source span covers quotes per convention.

### Escape sequences

If the DSL supports escapes, common cases include:

| Source form | Expected value |
|---|---|
| `\"` | Double quote |
| `\\` | Backslash |
| `\n` | Newline character |
| `\t` | Tab |
| `\r` | Carriage return |
| `\uXXXX` | Code point or code unit per DSL rules |

Specify invalid escapes. For instance, if `\q` is unsupported, the lexer should report an error at the escape rather than silently keeping or deleting the character.

### Unclosed strings

Test inputs missing a closing quote:

~~~text
"hello
"hello
world
~~~

If the DSL disallows newlines in regular strings, the lexer needs to report an error before or at the newline. If the DSL supports multiline strings, specify separate delimiters and closing rules.

### Raw and multiline strings

If the DSL has raw strings or multiline strings, tests must verify:

- Opening and closing delimiters.
- Whether escapes are interpreted or kept verbatim.
- How delimiters are represented inside the content.
- Whether newlines are preserved verbatim.
- Whether indentation is stripped.
- How EOF before the closing delimiter is reported.

In particular, comment markers inside strings must not be recognized as comments. The string `"https://example.test"` remains a single literal when `//` is simply content.

## Testing Comments and Whitespace

Comments and whitespace are typically skipped by the lexer, yet their handling must remain consistent.

### Whitespace between tokens

If spaces and tabs have no syntactic meaning, formatting variations normally yield identical token streams:

~~~text
order.total>=1000
order.total >= 1000
order   .   total   >=   1000
~~~

Tests should compare token kinds and values while verifying source spans update accurately to actual positions.

### Newlines

Newlines can be ordinary whitespace or statement-terminating tokens. Test according to the DSL's policy:

- LF.
- CRLF.
- CR if supported.
- Multiple blank lines.
- Leading and trailing newlines in the file.
- Newlines inside open expressions.
- Newlines following end-of-line comments.

If the DSL uses indentation, add tests for `INDENT`/`DEDENT` and mixed tabs/spaces.

### Single-line and block comments

Example:

~~~text
# leading comment
RULE "VIP"  # trailing comment

/* multiline
   comment */
WHEN customer.active
~~~

Verify comments are removed at the right positions and do not fuse surrounding tokens together. Example:

~~~text
customer/* note */segment
~~~

If comments act like whitespace, output must keep two separate identifiers. If the grammar forbids comments there, the lexer/parser must report an error per contract.

### Comment markers inside strings

~~~text
message = "Use // in this URL"
path = "folder/*literal*/name"
~~~

Markers inside strings must not start comments. This test catches a common bug where comments are stripped via plain-text passes before string recognition.

## Testing Source Locations and Spans

Token spans are critical for parser diagnostics, IDEs, syntax highlighting, and refactoring. A lexer can recognize the right token kind yet attach the wrong span; such bugs often surface only when users receive error squiggles in the wrong places.

### Start and end offsets

For every token, verify:

- Start offset points to the exact first character of the token.
- End offset is exclusive or inclusive per convention.
- Span length matches token text.
- Adjacent tokens have accurate spans even without intervening whitespace.
- `EOF` has an empty span at the end of the source.

For example, given the source:

~~~text
a >= 10
~~~

With 0-based character offsets:

| Token | Start | End (exclusive) |
|---|---:|---:|
| `IDENTIFIER(a)` | 0 | 1 |
| `GREATER_EQUAL` | 2 | 4 |
| `INTEGER_LITERAL(10)` | 5 | 7 |
| `EOF` | 7 | 7 |

### Lines and columns

If the lexer records line/column, test:

- Tokens on the first line.
- Tokens after a newline.
- Tokens across multiple lines.
- Tabs before a token.
- Multi-byte or multi-code-unit Unicode characters.
- CRLF counted as a single line break.
- Unicode combining characters.

The spec should define whether columns count bytes, code points, UTF-16 code units, or display columns. Editors and compilers must use compatible conventions or map between them.

### Multi-file sources

If the DSL supports source includes or imports, tokens should retain a source ID. Tests must confirm tokens from included files point back to their original file, not solely to concatenated text. If macro expansion exists, preserve mappings to both definition sites and call sites.

## Testing Lexical Errors and Recovery

The lexer must handle malformed input in a controlled way. Depending on goals, it may stop immediately, emit an error token and continue, or collect multiple diagnostics.

Common errors:

- Disallowed characters.
- Unclosed string literals.
- Invalid escape sequences.
- Unclosed block comments.
- Malformed numbers.
- Oversized identifiers.
- Invalid operator symbols.
- Invalid or unsupported Unicode.
- Unrecognized unit suffixes.
- End of file mid-token where a delimiter is required.

### Checking diagnostic contents

A lexical diagnostic should have a stable code, position, description, and actionable fix hints. Tests should assert codes and spans rather than depending on exact prose wording if wording may be edited.

Example:

~~~text
rules.dsl:4:12: error LEX-STRING-001
Unterminated string literal.
~~~

Or:

~~~text
rules.dsl:7:9: error LEX-CHAR-002
Unexpected character: @
~~~

Example messages must match the DSL's real policy. Do not merely check that an error occurred; verify the lexer reports the right error kind and does not attach the wrong location.

### Error recovery

If the lexer continues after an error, verify that it finds the next token boundary and does not emit streams of nonsensical diagnostics.

Example:

~~~text
SET value = @
SET next = 10
~~~

If `@` is invalid, the lexer can emit `INVALID_TOKEN` or record a diagnostic, then continue on the next line to recognize `SET`, `next`, and `10`. Recovery policies must prevent infinite loops at the same offset.

Some errors cannot be recovered locally, such as an unclosed string running to `EOF`. In that case, the lexer may finish with a single diagnostic. Tests must verify behavior matches the spec.

## Categorizing the Lexer Test Suite

No single test type covers all risks. Combine multiple targeted test layers.

### Per-rule unit tests

Each token group gets small, isolated tests:

- Identifiers.
- Keywords.
- Number literals.
- String literals.
- Operators.
- Delimiters.
- Comments.
- Whitespace.
- Invalid characters.

Unit tests isolate failures and quickly pinpoint which rule broke.

### Boundary tests

Boundary tests focus on transitions between valid and invalid: trailing dots on numbers, digit-prefixed identifiers, operators with shared prefixes, strings missing delimiters, and lengths right at and one past limits.

For example, if identifiers max out at 64 code points, test 63, 64, and 65 code points. If numeric literals allow at most 100 digits, test 100 and 101 digits.

### Golden or snapshot tests

Golden tests store inputs alongside expected token streams. They are handy when a lexer has many token types or needs stability across refactorings.

A fixture might contain:

~~~text
# source.dsl
RULE "VIP"
WHEN order.total >= 1000
THEN discount.rate = 10
~~~

Expected output is stored as a token list with kinds, values, and spans. When lexical grammar changes, diffs show reviewers exactly which tokens shifted.

Snapshots do not replace targeted assertions. If snapshots grow huge or hard to read, tiny regressions can hide inside large diffs. Organize fixtures by topic with descriptive names.

### Property-based tests

Property-based testing generates numerous inputs satisfying expected invariants instead of only hand-picked examples. Examples:

- Every grammar-generated identifier string produces exactly one identifier or matching keyword token.
- Every generated integer within allowed range is recognized and decoded accurately.
- Token spans always stay within source bounds.
- The lexer always advances or terminates; never loops forever at the same offset.
- Inserting whitespace in allowed spots does not alter token kinds or values.
- Tokenizing and reconstructing source via trivia rules preserves content when lossless mode is supported.

Property-based tests are especially effective for broad input spaces, Unicode, and symbol combinations. On failure, frameworks can shrink inputs to produce minimal counterexamples.

### Fuzz testing

Fuzzing feeds random or heavily mutated inputs to uncover crashes, hangs, memory errors, or pathological slowdowns. The lexer should survive arbitrary byte/character sequences without crashing the process.

Inputs can include:

- Random bytes if the API accepts bytes.
- Random Unicode strings if the API accepts text.
- Token mutations of valid programs.
- Extremely long repetitive sequences.
- Control characters and unusual escapes.
- Repeated sequences of quotes, backslashes, and operators.

Fuzzing does not prove semantic correctness. It complements deterministic tests by exploring inputs test authors never thought to write.

### Integration tests with the parser

While the lexer can be tested standalone, add integration tests confirming the token stream actually works with the parser. For example, a full rule should pass through both lexer and parser to produce the expected AST.

When an integration test fails, determine whether the bug is in tokenization or grammar. Logging the intermediate token stream on test failure is a helpful diagnostic aid.

### Regression tests

Every fixed lexer bug should have a reproduction test. For example, if `RULES` was once misparsed as `RULE` followed by `IDENTIFIER`, keep that test so the bug never returns.

Regression tests should be small, named after the behavior, and assert concrete expectations. Avoid duplicate tests once a fixture already covers the exact scenario.

## Table-Driven Lexer Testing

For lexical rules with many variants, table-driven tests avoid repetitive boilerplate. A table can list input, expected token, and expected diagnostic.

Operator example:

| Input | Expected token | Notes |
|---|---|---|
| `+` | `PLUS` | Single-character operator |
| `-` | `MINUS` | Can be unary or binary in parser |
| `>=` | `GREATER_EQUAL` | Longer match than `>` |
| `>` | `GREATER` | Standalone token |
| `==` | `EQUAL_EQUAL` | Not confused with `ASSIGN` |
| `=` | `ASSIGN` | Standalone token |
| `&&` | `LOGICAL_AND` | If supported by the DSL |
| `&` | Error or `BIT_AND` | Per specification |

Number example:

| Input | Outcome | Notes |
|---|---|---|
| `0` | Valid | Minimum value |
| `42` | Valid | Integer |
| `3.14` | Valid if decimals supported | Decimal |
| `3.` | Per spec | Trailing dot |
| `.14` | Per spec | Missing integer part |
| `1e5` | Per spec | Exponent |
| `1e` | Error or split tokens | Exponent missing digits |
| `12abc` | Per spec | Number/identifier boundary |

Table-driven tests make adding edge cases effortless without writing a separate test function for every string.

## Testing Invariants and Metamorphic Relations

Beyond fixed input examples, you can test invariants the lexer must uphold.

### Adding whitespace at valid positions

Where whitespace carries no structural meaning between two tokens, inserting one or more spaces must not change token kinds or values:

~~~text
order.total>=100
order . total >= 100
~~~

Token spans will change, so compare only position-independent fields. When newlines are significant tokens, do not apply this transformation across newlines.

### Changing keyword casing per case policy

If the DSL is case-insensitive, `RULE`, `Rule`, and `rule` must produce the same token kind. If case-sensitive, tests must confirm only the canonical spelling is a keyword while other spellings are identifiers or errors per spec.

### Token reconstruction

If the lexer preserves trivia and original lexemes, a tool can reconstruct source text by concatenating lexemes and trivia in order. Tests can verify reconstruction preserves exact bytes or characters per encoding policy.

If the lexer discards comments and whitespace, verbatim reconstruction cannot be required. In that case, test only token structures or canonical formatting.

### Lexer forward progress

For any input, each lexer step must consume at least one input unit or terminate. This is vital to avoid infinite loops on invalid characters or empty matches.

Tests can enforce timeouts or assert that offsets strictly advance. On timeout, tests should output the smallest reproducing input.

## Performance and Resource Limits

Lexers usually run in linear time in input length under normal designs, yet complex regexes or uncontrolled backtracking can cause severe slowdowns. Performance testing should focus on representative inputs and worst-case scenarios.

Scenarios to consider:

- Large files with many short tokens.
- A very long identifier or string.
- Millions of repeated delimiters.
- Many block comments or escaped strings.
- Complex Unicode.
- Sources packed with lexical errors.
- Tokens whose regex patterns risk backtracking.

Measure execution time, memory, and token counts. Avoid picking arbitrary performance thresholds; base targets on real file sizes and compiler/IDE latency budgets.

Resource limits can include maximum token length, maximum source size, maximum diagnostics, and processing timeouts. When limits are exceeded, the lexer should fail gracefully instead of hanging or exhausting memory.

## Testing Incremental Lexers in IDEs

In an IDE, the lexer can re-run whenever a user edits a small section of a file. Incremental lexing must preserve accuracy across insertions, deletions, and replacements.

Important scenarios:

- Inserting a character inside an identifier.
- Deleting a string's closing quote.
- Adding a comment opener at the start of a line.
- Turning a single-character operator into a two-character operator.
- Inserting a newline that alters `NEWLINE` or indentation tokens.
- Editing a Unicode character with a different encoded length.
- Editing ahead of long tokens or multiline comments.

Incremental tests must compare output against lexing the full source from scratch. Given the same final text, both approaches must yield equivalent token streams and diagnostics. This acts as a powerful oracle for catching cache bugs or wrong affected-range calculations.

If the lexer maintains state across lines, such as multiline strings or block comments, an edit near the top of the file can alter how later lines parse. The incremental lexer must find the proper resynchronization point rather than updating only the edited characters.

## Example Test Suite for a DSL Lexer

Suppose a DSL has the rules:

- Keywords `RULE`, `WHEN`, `THEN`, `ELSE` are case-insensitive.
- Identifiers start with a letter or underscore, followed by letters, digits, or underscores.
- Numbers are integers or decimals with at least one digit on both sides of the dot.
- Strings use double quotes and support escaped quotes and backslashes.
- Operators `>=`, `<=`, `==`, `!=` take precedence over single-character operators.
- Single-line comments start with `#`.
- Spaces and tabs are ignored; newlines produce `NEWLINE` tokens.

An example test set might include:

~~~text
Input:
RULE "VIP"
WHEN order.total >= 1000
THEN discount.rate = 10
~~~

Expected token stream:

~~~text
RULE_KEYWORD
STRING_LITERAL("VIP")
NEWLINE
WHEN_KEYWORD
IDENTIFIER("order")
DOT
IDENTIFIER("total")
GREATER_EQUAL
INTEGER_LITERAL(1000)
NEWLINE
THEN_KEYWORD
IDENTIFIER("discount")
DOT
IDENTIFIER("rate")
ASSIGN
INTEGER_LITERAL(10)
NEWLINE
EOF
~~~

Boundary cases:

~~~text
RULES
Rule
_rule2
2rule
12.5
12.
.5
>=
>
"hello"
"hello
# comment
"// not a comment"
~~~

For each case, tests must state the expected token or error per the spec. For example, `RULES` must be an identifier; `2rule` can be `INTEGER_LITERAL` followed by `IDENTIFIER` or a lexical error if the DSL forbids digits adjoining names; `12.` and `.5` are rejected under the decimal rule above; unclosed strings generate a diagnostic; and comment markers inside strings remain preserved.

## Test Suite Organization and Maintenance

A maintainable lexer test suite is usually split by rule category rather than dumping everything into one giant file.

Illustrative layout:

~~~text
lexer-tests/
  keywords/
  identifiers/
  numeric-literals/
  string-literals/
  operators/
  delimiters/
  whitespace-comments/
  source-spans/
  invalid-input/
  unicode/
  incremental/
  regression/
~~~

Each fixture should have a behavior-oriented name, such as:

- `keyword-boundary-rules`
- `identifier-start-digit`
- `operator-maximal-munch`
- `decimal-missing-fraction`
- `string-escaped-quote`
- `comment-marker-inside-string`
- `crlf-line-column`
- `invalid-character-recovery`

When using fixture files, store inputs and expected outputs side by side. When using code, table-driven tests work well for short variations. For Unicode or special newline fixtures, control file encoding carefully so editors do not silently rewrite line endings or normalization.

Whenever lexical rules change, update the specification, tests, and parser metadata together. For instance, adding a `**` operator requires not only testing that the lexer produces the new token; the parser must also know its precedence and semantics. Lexer tests verify tokens, while downstream layers verify meaning.

## Principles for Designing an Effective Lexer Test Suite

Several principles keep a test suite valuable over time:

1. **Follow the specification:** every test must have a clear rationale and deterministic expectation.
2. **Test both valid and invalid inputs:** the lexer must accept valid tokens and reject malformed ones properly.
3. **Focus on boundaries:** common prefixes, long/short tokens, keywords/identifiers, and literals/units harbor the most bugs.
4. **Verify source positions:** right tokens with wrong spans still cause serious bugs in IDEs and diagnostics.
5. **Separate lexical from syntax errors:** avoid unnecessarily coupling lexer tests to the parser.
6. **Maintain regression tests:** every fixed bug needs a minimal reproduction test.
7. **Add property-based and fuzz testing:** use them to explore inputs beyond hand-written cases.
8. **Bound time and memory:** verify the lexer makes progress and handles large inputs within resource limits.
9. **Test Unicode and encodings:** never assume all inputs are ASCII.
10. **Compare incremental with full lexing:** ensure IDE results stay consistent with full analysis.
11. **Avoid brittle assertions:** check structured token data and stable error codes instead of fragile debug strings.
12. **Update tests alongside the spec:** token changes must be reflected in documentation and relevant frontend layers.

## Conclusion

Testing lexer rules verifies that DSL source text converts into a token stream strictly according to the lexical specification. The test suite should cover token recognition, longest match, keyword precedence, identifiers, numeric and string literals, operators, whitespace, comments, Unicode, source spans, and lexical errors.

A complete strategy combines per-rule unit tests, boundary tests, golden tests, property-based tests, fuzzing, regression tests, and parser integration tests. By verifying token kinds, values, positions, and error recovery together, a team can catch lexical bugs early and keep the DSL frontend stable as the language evolves.
