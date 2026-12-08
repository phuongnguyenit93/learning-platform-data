# Lexer Testing in DSLs

The lexer (lexical analyzer) is the first component in a language processing pipeline. It reads source text and splits the character sequence into tokens such as identifiers, keywords, literals, operators, delimiters, and comments. The parser uses the token stream to build syntactic structure. If the lexer misclassifies a character or splits a token at the wrong position, downstream stages may receive a program different from what the author intended.

**Lexer testing** verifies that the lexer turns source text into a token stream according to the DSL's lexical specification, while properly handling lexemes, literal values, source spans, trivia, Unicode, errors, and recovery. A good test does not only check token types, but also verifies positions, ordering, channels, and behavior at input boundaries.

In a DSL, the lexer may have specific rules for keywords, identifiers, numbers with units, strings, comments, multi-character operators, or interpolation modes. Therefore, the lexer needs a clear lexical grammar and an independent test suite before testing the parser or the language as a whole.

## 1. The Lexer in a DSL Pipeline

### 1.1. Role

Example source:

~~~text
rule FreeShipping {
    when order.total >= 1000000 VND
    then shippingFee = 0 VND
}
~~~

Conceptual token stream:

~~~text
KEYWORD_RULE
IDENTIFIER("FreeShipping")
LBRACE
KEYWORD_WHEN
IDENTIFIER("order")
DOT
IDENTIFIER("total")
GREATER_EQUAL
INTEGER_LITERAL(1000000)
IDENTIFIER("VND")
KEYWORD_THEN
IDENTIFIER("shippingFee")
EQUAL
INTEGER_LITERAL(0)
IDENTIFIER("VND")
RBRACE
EOF
~~~

The lexer does not need to understand the business meaning of `FreeShipping`. It only recognizes lexical units.

### 1.2. Lexer and parser

The lexer recognizes tokens; the parser determines structure. The lexer knows `>=` is a comparison token, while the parser knows whether that token appears in a valid expression. The semantic analyzer then checks variables, types, and meaning.

If the lexer splits `>=` into `>` and `=`, the parser may report an error even though the source conforms to the specification. Testing the lexer directly helps isolate errors early.

### 1.3. Token contract

A token typically stores:
- Token type.
- Lexeme: the original source slice.
- Decoded literal value, if any.
- Start and end position.
- Source file or document ID.
- Channel or trivia flag.
- Diagnostic if it is an error token.

Example:

~~~text
Token {
    type: INTEGER_LITERAL
    lexeme: "1000"
    value: 1000
    span: [24, 28)
}
~~~

### 1.4. EOF

Many lexers emit an EOF token so the parser knows the source has ended. It is necessary to specify that EOF is emitted exactly once, its position, and how an empty source or a source ending immediately after a token is handled.

### 1.5. Lexeme and literal value

The lexeme is the raw content. The literal value is the value after escape processing or conversion. For a string with an escaped newline, the lexeme contains the backslash character and the letter `n`, whereas the literal value contains an actual newline. Tests should check both if the token model stores both.

## 2. Lexical Specification and Lexical Grammar

### 2.1. Lexical grammar

A lexical grammar describes how tokens are recognized using character classes, regular expressions, or scanner rules.

~~~text
IDENTIFIER = LETTER (LETTER | DIGIT | "_")*
INTEGER    = DIGIT+
DECIMAL    = DIGIT+ "." DIGIT+
~~~

This is a simple example. A real DSL needs to specify Unicode, hyphens, suffixes, dots, and separation rules.

### 2.2. Token type

Common tokens include:
- IDENTIFIER.
- KEYWORD_RULE.
- INTEGER_LITERAL.
- DECIMAL_LITERAL.
- STRING_LITERAL.
- PLUS.
- GREATER_EQUAL.
- LEFT_PAREN.
- RIGHT_PAREN.
- NEWLINE.
- EOF.
- ERROR.

Token types need stable names so the parser, formatter, and test harness can use them consistently.

### 2.3. Token span

Source spans commonly use a half-open interval `[start, end)`, where `end` does not belong to the token. This convention allows computing length as `end - start` and concatenating adjacent spans.

It must be specified whether offsets are measured in UTF-8 bytes, UTF-16 code units, or Unicode code points. Editors may use UTF-16, while the lexer reads UTF-8. Inconsistency will cause diagnostics to be misaligned.

### 2.4. Trivia and channel

Whitespace and comments may be skipped, emitted on a hidden channel, or stored as trivia attached to a token. Formatters and refactorings often need to preserve comments and whitespace, so tests must follow the exact storage policy.

### 2.5. Token equality

Two tokens may have the same type and value but different lexemes or spans. Assertions must check all properties belonging to the contract, avoiding overly loose comparisons that allow position bugs to go undetected.

## 3. Designing a Lexer Test Suite

### 3.1. Token-table tests

| Input | Expected token |
|---|---|
| alpha | IDENTIFIER("alpha") |
| 42 | INTEGER_LITERAL(42) |
| >= | GREATER_EQUAL |
| "hi" | STRING_LITERAL("hi") |
| { | LBRACE |

Each case should run independently to pinpoint the exact failing rule.

### 3.2. Token stream tests

Verify the entire token sequence from a multi-token source, including whitespace and comments. This test confirms ordering, boundaries, and that the lexer neither drops nor duplicates tokens.

### 3.3. Literal decoding tests

For strings and numbers, check the lexeme, decoded value, type, precision, source span, and diagnostics if malformed.

### 3.4. Error tests

Invalid input must produce deterministic diagnostics, without crashing, hanging, or silently dropping characters if the specification requires reporting errors.

### 3.5. Parser-independent tests

Most lexer tests should invoke the lexer directly. If tested only through the parser, tokenization errors can be mistaken for syntax errors.

### 3.6. Deterministic tests

Run the same input multiple times and verify identical token streams. This helps detect state leaks in lexers that reuse buffers or objects.

## 4. Character Classes

### 4.1. Letters and Unicode

Specify whether identifiers support ASCII, Unicode letters, combining marks, and accented characters. Do not assume all non-ASCII characters are invalid if the DSL needs to support international identifiers.

### 4.2. Digits

Specify whether digits in literals use only ASCII `0-9` or accept Unicode decimal digits. If only ASCII is supported, similar-looking Unicode digits must be explicitly rejected.

### 4.3. Underscores and hyphens

Identifiers may allow underscores or hyphens. However, a hyphen can also be the subtraction operator, so rules for identifier start and end must be clear.

### 4.4. Dots

A dot can represent member access, a decimal separator, or a range operator. Test cases such as `a.b`, `12.5`, and `1..10` to verify separation rules.

### 4.5. Whitespace

Specify which spaces, tabs, CR, LF, and Unicode separators are accepted. If newlines are syntactically significant, the lexer needs to emit `NEWLINE` or preserve line breaks in the token stream.

### 4.6. Control characters

Disallowed control characters must produce diagnostics. Do not let them corrupt logs, terminals, or editor output.

## 5. Identifiers and Keywords

### 5.1. Identifiers

Identifiers typically start with a letter or underscore and continue with letters, digits, or underscores. The specific grammar must define the allowed characters.

### 5.2. Keyword boundary

If `rule` is a keyword, `ruleName` must usually be a single identifier, not split into `KEYWORD_RULE` and `IDENTIFIER(Name)`. Test keywords, identifiers with keyword prefixes, and identifiers with keyword suffixes.

### 5.3. Case sensitivity

If the DSL is case-sensitive, `Rule` and `RULE` differ from `rule`. If case-insensitive, test variants and verify they produce the same token type. Policies for keywords and identifiers may differ.

### 5.4. Contextual keywords

Contextual keywords have special meaning only in certain positions. The lexer may always emit `IDENTIFIER` for the parser to recognize by context, or emit a dedicated token while allowing it as an identifier elsewhere. Tests must align with the design.

### 5.5. Reserved keywords and compatibility

When adding a keyword, old identifiers with the same name may become invalid. Test compatibility and identifier escaping if supported by the DSL.

### 5.6. Escaped identifiers

If identifiers can be enclosed in quotes or backticks, test delimiters, escapes, Unicode, newlines, and the decoded semantic name.

## 6. Unicode and Source Positions

### 6.1. Code points and code units

A Unicode code point is an abstract code unit. A character may occupy multiple UTF-8 bytes or two UTF-16 code units. Source spans must use the documented unit.

### 6.2. UTF-8 and UTF-16

If the lexer reads UTF-8 bytes while the editor expects UTF-16 offsets, mapping is required. Test tokens located after characters outside the Basic Multilingual Plane to catch offset drift.

### 6.3. Unicode normalization

Two strings may look identical while having different code point representations, such as a precomposed character versus a letter plus a combining mark. The DSL must decide whether to normalize identifiers or compare them literally.

### 6.4. Combining marks and homoglyphs

If combining marks are allowed in identifiers, test positions and composition rules. Characters that resemble Latin letters but belong to other scripts can cause confusion; the system may restrict scripts or warn.

### 6.5. Line endings

Test LF, CRLF, CR if supported, files without a trailing newline, and files containing only newlines. CRLF is typically one line break even though it consists of two code units.

### 6.6. Tabs and columns

Character offsets and display columns differ when tabs are present. The lexer stores exact offsets; the diagnostic renderer may compute display columns using tab width.

### 6.7. Empty source spans

EOF or insertion markers may have zero-width spans. Tests verify `start == end` and that the editor places diagnostics at the correct position.

## 7. Numeric Literals

### 7.1. Integers

Test zero, positive numbers, leading zeros, very large numbers, grouping underscores if supported, and values at end of file.

### 7.2. Decimals

Test `0.5`, `12.0`, decimals missing an integer or fractional part if allowed by the grammar, multiple dots, and precision exceeding limits.

### 7.3. Exponents

If scientific notation is supported, test `1e3`, `2.5E-4`, exponents missing digits, exponent signs, and overflow.

### 7.4. Hexadecimal and binary

If the DSL supports `0xFF` or `0b1010`, test uppercase/lowercase prefixes, invalid digits, prefixes without digits, and misplaced underscores.

### 7.5. Negative sign

Some lexers emit a separate `MINUS` and then the parser applies a unary operator. Test `-1`, `a-1`, and `a--1` to verify tokenization.

### 7.6. Unit suffixes

DSLs may support `1000 VND`, `12.5 km`, or `30 ms`. Specify whether the suffix is a separate token, a keyword, or part of the literal. Test whitespace, casing, similar-looking suffixes, and unknown units.

### 7.7. Overflow and locale

Distinguish lexical errors from out-of-range numeric conversion errors. Numeric sources should use a stable format independent of machine locale; run tests under different locales to ensure unchanged results.

## 8. String Literals and Escapes

### 8.1. Quotes

If the DSL supports both single and double quotes, specify their semantics. If only one kind is supported, the other quote must be handled according to the grammar.

### 8.2. Escape sequences

Common escapes include newline, carriage return, tab, backslash, quote, and Unicode escapes. Test both the original lexeme and the decoded literal value.

### 8.3. Invalid escapes

Unsupported escapes or Unicode escapes missing digits must produce diagnostics. Do not silently drop the backslash or substitute characters unless specified.

### 8.4. Unterminated strings

~~~text
"unfinished
~~~

The lexer needs to report an error at a reasonable position and have a recovery strategy. It must not read infinitely or hang waiting for input in a finite file.

### 8.5. Newlines and multiline strings

If regular strings disallow newlines, test that the lexer rejects them. If multiline is supported, define delimiters, CRLF handling, and indentation stripping.

### 8.6. Raw strings

Raw strings do not process escapes in the usual way. Test prefixes, delimiters, and inner quotes.

### 8.7. Triple-quoted strings

Test closing delimiters, strings containing one or two consecutive quotes, indentation, and EOF when unclosed.

### 8.8. String interpolation

Example:

~~~text
"Hello, {{ customer.name }}"
~~~

The lexer may transition across modes: string start, string content, interpolation start, expression, interpolation end, and string continuation. Test nested interpolation, nested braces, strings inside expressions, and escaped delimiters.

## 9. Operators and Delimiters

### 9.1. Single-character operators

Examples include `+`, `-`, `*`, `/`, `%`, `=`, `<`, `>`, `!`, `&`, and `|`. Each operator needs the exact token type and source span.

### 9.2. Multi-character operators

Examples include `==`, `!=`, `<=`, `>=`, `&&`, `||`, `->`, and `=>`. Lexers commonly use maximal munch: choosing the longest valid token at the current position.

### 9.3. Prefix overlap

Test pairs sharing a common prefix:
- `=` and `==`.
- `!` and `!=`.
- `<`, `<=`, and `<<` if present.
- `>`, `>=`, and `>>` if present.
- `/`, `//`, and `/*`.
- `:` and `::` if present.

### 9.4. Comments and slash

If `/` is division, `//` is a line comment, and `/*` is a block comment, the lexer must define precedence. Test a slash at EOF and a slash adjacent to other punctuation.

### 9.5. Punctuation

Test comma, dot, colon, semicolon, parentheses, square brackets, and curly braces, including when adjacent.

### 9.6. Operator-like characters

Unsupported characters must produce `ERROR` or a diagnostic, rather than being silently converted into another operator.

## 10. Whitespace, Newlines, and Comments

### 10.1. Whitespace

If spaces and tabs are not syntactically significant, the lexer may skip them, but source spans of subsequent tokens must still be accurate.

### 10.2. Significant newlines

If newlines terminate statements, the lexer needs to emit `NEWLINE` or retain line breaks according to the contract. Test consecutive newlines and newlines inside blocks.

### 10.3. Line comments

~~~text
// comment
# comment if supported by the DSL
~~~

Test comments at EOF without a trailing newline, comments with Unicode, and markers appearing inside strings.

### 10.4. Block comments

~~~text
/* comment
   across lines
*/
~~~

Test empty comments, multiline comments, closing delimiters, and unclosed comments before EOF.

### 10.5. Nested comments

If nested comments are allowed, the lexer needs to track nesting depth. Test multiple levels and delimiters appearing inside content.

### 10.6. Documentation comments

If the DSL distinguishes documentation comments from regular comments, test the dedicated token type or channel so documentation generators can consume them.

### 10.7. Comments inside interpolation

Specify whether comments are allowed inside interpolated expressions. Test mode switching so comments do not accidentally terminate the string.

## 11. Lexical Modes

### 11.1. Modes

A lexer may have `DEFAULT`, `STRING`, `TEMPLATE`, `INTERPOLATION`, `BLOCK_COMMENT`, or `REGEX_LITERAL`. Each mode has its own set of tokens and delimiters.

### 11.2. Mode transitions

Upon encountering a quote, the lexer transitions from `DEFAULT` to `STRING`. Upon encountering the closing delimiter, it returns to `DEFAULT`. Test both valid transitions and abnormal termination cases.

### 11.3. Nested modes

Interpolation may contain another string or a block. If the grammar allows nesting, the lexer needs a mode stack rather than a single mode variable.

### 11.4. State isolation

State must be reinitialized for each source or document. Do not let the mode, line counter, or buffer from a previous file affect the next file.

### 11.5. EOF inside a mode

If EOF is reached while in `STRING` or `BLOCK_COMMENT`, the diagnostic should indicate the unclosed construct and its corresponding start position.

## 12. Lexical Errors and Recovery

### 12.1. Lexical errors

A lexical error occurs when the lexer encounters a character or character sequence that cannot form a valid token under the current grammar.

~~~text
name = @@@
~~~

If `@` is unsupported, the lexer must report an error according to the defined rules.

### 12.2. ERROR tokens

Some lexers emit an `ERROR` token containing the lexeme and span; others record a diagnostic and skip the character. A consistent contract is needed for the parser and editor to handle.

### 12.3. Recovery strategies

Strategies include skipping one character, skipping to a delimiter/newline, emitting an `ERROR` token and continuing, or stopping when resynchronization is impossible.

### 12.4. Avoiding cascading errors

One invalid character can cause the parser to emit many follow-on errors. The lexer needs to produce reasonable spans and recovery points so the parser can resynchronize at subsequent tokens.

### 12.5. Diagnostic structure

Diagnostics should have a stable code, message, severity, source span, and related location if needed. Tests should check the code and span without over-relying on exact message wording.

### 12.6. Recovery determinism

The same source and same lexer version must produce the same token/error sequence. Non-deterministic recovery makes tests and editor behavior hard to reproduce.

## 13. Incremental Lexing

### 13.1. Concept

Editors usually do not re-tokenize an entire file after every keystroke. An incremental lexer processes only the changed region and whatever subsequent portion is necessary.

### 13.2. Token cache and state

The lexer can cache tokens along with start/end states per line. When a line changes, it re-lexes until the state and token stream synchronize again.

### 13.3. State convergence

The synchronization point is where the new lexer state matches the old state and subsequent tokens are unchanged. Tests must verify that the lexer stops re-lexing at the right time.

### 13.4. Edits at boundaries

Test inserting, deleting, or replacing characters at token start, token end, in the middle of a multi-character operator, inside escapes, inside comment delimiters, and at EOF.

### 13.5. Edits that change modes

Adding or removing a quote can shift the rest of the file into a different mode. The incremental lexer must re-lex far enough.

### 13.6. Comparing incremental with full lex

A strong test:
1. Tokenize the initial source.
2. Apply an edit.
3. Run incremental lex.
4. Run full lex on the edited source.
5. Compare types, lexemes, values, spans, and diagnostics.

### 13.7. Cancellation and document versions

If a new document version arrives while the lexer is processing an older version, the stale result must not overwrite the new state. Test cancellation and stale result handling.

## 14. Unit Tests and Table-Driven Tests

### 14.1. Testing each token type

Write tests for identifiers, keywords, literals, operators, delimiters, whitespace, comments, EOF, and errors.

### 14.2. Table-driven tests

~~~text
cases = [
  { input: "abc", expected: IDENTIFIER("abc") },
  { input: "42", expected: INTEGER_LITERAL(42) },
  { input: ">=", expected: GREATER_EQUAL },
  { input: "{", expected: LBRACE }
]
~~~

### 14.3. Multi-token tests

~~~text
input: "a>=10 and b!=0"
expected:
  IDENTIFIER("a")
  GREATER_EQUAL
  INTEGER_LITERAL(10)
  KEYWORD_AND
  IDENTIFIER("b")
  NOT_EQUAL
  INTEGER_LITERAL(0)
  EOF
~~~

### 14.4. Detailed assertions

Compare type, lexeme, value, span, channel, diagnostics, and EOF count. Do not compare only the list of token types.

### 14.5. Realistic small source tests

Use a short rule, query, or workflow containing comments, whitespace, literals, and operators to test token interactions.

## 15. Property-Based Testing

### 15.1. Round-trip

If the lexer preserves trivia and full lexemes, concatenating lexemes can reconstruct the source:

~~~text
reconstruct(lex(source)) == source
~~~

If whitespace is dropped, the property must use trivia or source spans to reconstruct it.

### 15.2. Span invariant

For every token:
- `start <= end`.
- Span lies within source length.
- Token stream is in non-decreasing order.
- Lexeme matches the source substring under the chosen offset unit.

### 15.3. Progress invariant

Each lexer step must consume at least one input unit or terminate. This prevents infinite loops on invalid characters.

### 15.4. EOF invariant

The lexer emits EOF according to contract and does not continue producing tokens after EOF.

### 15.5. Unicode and literal generators

Generate strings with ASCII, Unicode, combining marks, newlines, and control characters; generate valid as well as near-valid numbers and strings. Verify no crashes and always-valid spans.

### 15.6. Shrinking

When a property fails, the framework can shrink the input to a minimal failing case. Save that case as a regression test.

## 16. Fuzz Testing

### 16.1. Goals

Fuzzing generates unusual inputs to find crashes, infinite loops, memory issues, panics, or wrong tokenization.

### 16.2. Byte-level fuzzing

Generate arbitrary byte streams, including invalid UTF-8. The lexer must handle encoding errors per contract instead of crashing.

### 16.3. Grammar-aware fuzzing

Generate near-valid source and mutate it by dropping delimiters, repeating operators, inserting strange characters, cutting mid-escape, or nesting comments.

### 16.4. Mutation fuzzing

Take valid source and insert, delete, or replace characters at random positions. This effectively finds boundary bugs.

### 16.5. Resource limits and corpus

Fuzz jobs need timeouts and memory caps. The corpus should retain valid examples, error cases, Unicode, extreme literals, operator overlaps, nested modes, and previously discovered bugs.

### 16.6. Regressions from fuzz findings

Each finding should be minimized, categorized, and added to the regression corpus. Do not just fix the bug while forgetting the triggering input.

## 17. Golden Tests and Token Stream Snapshots

### 17.1. Golden output

Golden tests store the expected token stream for a sample source. When the lexer changes, the test compares the new output with the golden file.

### 17.2. Readable snapshots

~~~text
1:1-1:5 IDENTIFIER "rule"
1:6-1:17 IDENTIFIER "FreeShipping"
1:18-1:19 LBRACE "{"
2:5-2:9 KEYWORD "when"
~~~

### 17.3. Snapshot diagnostics

Store error codes, message keys, and spans for invalid sources.

### 17.4. Updating golden files

Do not automatically accept a new snapshot just to make tests pass. Tokenization changes can be breaking changes for the parser, formatter, or editor.

### 17.5. Combining with assertions

Snapshots are useful for inspecting diffs, but structural assertions remain necessary to check invariants and explain failures accurately.

## 18. Lexer Coverage

### 18.1. Token type coverage

Measure which token types have appeared in tests to identify untested tokens.

### 18.2. Rule and branch coverage

If the lexer uses regexes or grammar rules, measure each lexical rule. Branch coverage should include escapes, delimiters, EOF, mode transitions, error recovery, and maximal munch.

### 18.3. Boundary coverage

Test single-character tokens, long tokens, characters at buffer start/end, adjacent delimiters, newlines, and EOF.

### 18.4. Coverage does not prove correctness

A lexer can achieve high coverage and still misclassify tokens. Combine coverage with expected token streams, properties, and fuzzing.

### 18.5. Mapping specification to tests

A mapping from lexical grammar rules to test IDs can be maintained. This helps when reviewing scope or needing verification evidence.

## 19. Integration with Parser and Editor

### 19.1. Parser integration

Run some sources through the parser to verify the token stream is compatible with the syntax grammar. However, independent lexer tests remain primary for isolating bugs.

### 19.2. Diagnostic mapping

If the parser reports an error at a token, the location must point to the lexer's source span. Test after Unicode, tabs, and CRLF.

### 19.3. Hidden tokens and formatter

The parser may skip comments while the formatter needs to keep them. Integration tests ensure token channels and trivia are consumed properly.

### 19.4. Partial documents

Editors often send incomplete sources. The lexer must handle unclosed strings or partially typed operators while still returning a useful token stream for the preceding portion.

### 19.5. Semantic highlighting

The lexer provides basic tokens; semantic tokens may distinguish symbols, types, or variables. Test that keywords are not mistaken for identifiers and newer document versions are not overwritten by stale results.

### 19.6. Latency

Measure latency on large files and during character-by-character typing. An incremental lexer should avoid unnecessary full re-lexing while prioritizing correctness.

## 20. Performance and Robustness

### 20.1. Linear scanning

Lexers should generally run near $O(n)$ in source length. Uncontrolled regex backtracking can cause runtime to spike on crafted inputs.

### 20.2. Long tokens and many tokens

Test very long identifiers, comments, strings, and sources containing many short tokens. Monitor token limits, allocations, and memory.

### 20.3. Buffer boundaries

If the lexer reads in chunks, test tokens or escapes spanning across buffer boundaries. The result must match tokenizing the entire source in a single buffer.

### 20.4. Streaming input

Distinguish temporarily having no more bytes from true EOF. An incomplete string or comment may need to wait for the next chunk.

### 20.5. Object reuse

If reusing tokens or buffers to reduce allocations, ensure tokens from a previous request do not reference an overwritten buffer.

### 20.6. Benchmarks

Benchmarks need fixed inputs, warmup, and a sufficiently stable environment. Track throughput, percentile latency, and memory.

## 21. Lexer Security Testing

### 21.1. Control characters

Test NUL, ESC, CR, LF, and other control characters. The lexer must reject or handle them per grammar, without allowing terminal log manipulation.

### 21.2. Unicode bidi controls and homoglyphs

Bidirectional text control characters can make source appear in a different order than its logical order. Visually identical characters from other scripts can cause confusion. Rejecting or warning in sensitive identifiers may be appropriate.

### 21.3. Deep nesting

If nested comments or interpolation are supported, limit depth to prevent stack exhaustion.

### 21.4. Oversized tokens

Limit the length of strings, identifiers, and comments when required by the environment. Report a clear error instead of allocating without bound.

### 21.5. Malformed encoding

Invalid UTF-8 input byte sequences must be detected at the decoding layer or lexer. Do not let different components interpret the same bytes differently.

### 21.6. Log safety

Lexemes containing control characters or secrets should not be printed raw into logs. Escape output and cap diagnostic length.

## 22. Example Test Suite for a DSL

Suppose the DSL has keywords `rule`, `when`, `then`, Boolean operators, identifiers, integers, decimals, strings, comparisons, and block comments.

### 22.1. Token tests

~~~text
case "keyword":
    input: "rule"
    expected: KEYWORD_RULE, EOF

case "identifier":
    input: "ruleName"
    expected: IDENTIFIER("ruleName"), EOF

case "operator":
    input: ">="
    expected: GREATER_EQUAL, EOF

case "decimal":
    input: "12.50"
    expected: DECIMAL_LITERAL(12.50), EOF
~~~

### 22.2. Longest-match test

~~~text
input: "a>=10 && b!=0"
expected:
    IDENTIFIER("a")
    GREATER_EQUAL
    INTEGER_LITERAL(10)
    AND_AND
    IDENTIFIER("b")
    NOT_EQUAL
    INTEGER_LITERAL(0)
    EOF
~~~

### 22.3. String test

~~~text
input: "a quoted string with an escaped newline"
expected:
    STRING_LITERAL
    EOF
~~~

### 22.4. Error test

~~~text
input: "unfinished string
expected:
    LEX_UNTERMINATED_STRING
    EOF
~~~

### 22.5. Position test

With a multiline source containing tabs and Unicode characters, verify start/end offsets in the documented unit and line/column according to the compiler/editor convention.

## 23. Workflow for Building a Lexer Test Suite

A workflow may include:
1. Read the lexical grammar: list token types, patterns, priorities, and modes.
2. Define the token contract: type, lexeme, value, span, channel, and EOF.
3. Build a test matrix: single tokens, token sequences, boundaries, errors, and modes.
4. Test character classes: letters, digits, underscores, whitespace, Unicode, and control characters.
5. Test keywords: boundaries, case sensitivity, contextual keywords, and escaped identifiers.
6. Test literals: integers, decimals, exponents, unit suffixes, strings, and escapes.
7. Test operators: prefix overlaps, maximal munch, and punctuation.
8. Test comments: line, block, nested, and EOF.
9. Test positions: CRLF, tabs, Unicode, offsets, and source spans.
10. Test recovery: lexical errors, diagnostics, and tokens after errors.
11. Test incremental lexing: edits, mode transitions, state convergence, and cancellation.
12. Add property/fuzz tests: progress, span invariants, round-trips, and malformed inputs.
13. Create a golden corpus: representative sources and verified token snapshots.
14. Test parser integration: token streams, trivia, and diagnostic mapping.
15. Measure coverage/performance: token/rule/branch coverage, throughput, and memory.
16. Automate in CI: run regressions when the lexer, grammar, or encoding layer changes.

## 24. Self-Assessment Questions

1. How does a lexer differ from a parser?
2. What information should a token store besides its token type?
3. How does maximal munch resolve operator prefix overlaps?
4. What bugs do keyword boundary tests help prevent?
5. Why is it important to distinguish lexeme and decoded literal value?
6. How do UTF-8 byte offsets differ from UTF-16 code units?
7. How should CRLF be counted for lines?
8. What lexer modes does string interpolation require?
9. How does lexer recovery help an editor continue analyzing source?
10. Why does an incremental lexer need state convergence?
11. What invariants can property-based testing verify?
12. How does fuzz testing differ from table-driven tests?
13. Does token coverage prove a lexer is correct?
14. Why should incremental lexing be compared against full lexing?
15. Which cases require lexer security testing?

## Conclusion

The lexer transforms source text into a token stream and forms the foundation for the parser, semantic analysis, formatter, and editor tooling. Lexer testing must verify token types, lexemes, literal values, source spans, channels, EOF, and diagnostics. Key areas include character classes, identifiers and keywords, numeric/string literals, operator maximal munch, whitespace/comments, Unicode, lexical modes, and error recovery.

A solid test suite combines table-driven cases, boundary tests, property-based tests, fuzzing, golden snapshots, coverage, and parser integration. For editors, incremental lexing, source positions, cancellation, and incomplete inputs must be tested. When every token stream invariant is specified and verified, lexical bugs are caught early, diagnostics are more accurate, and downstream components can rely on a stable input contract.
