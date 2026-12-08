# Lexical Errors

## 1. What is a lexical error in a DSL?

In a Domain-Specific Language (*DSL*), the lexer (*lexical analyzer*) reads the source text and splits the character stream into tokens such as keywords, identifiers, literals, operators, and delimiters. A **lexical error** occurs when the lexer cannot interpret a portion of the input according to any valid token rule of the language or detects a malformed token construct.

For example, suppose a DSL specifies that strings must be closed with double quotes:

~~~text
message = "Hello
~~~

The lexer saw the opening quote but reached the end of the line or the end of the file without finding a valid closing quote. This is a lexical error because the string does not form a complete string token according to the lexical specification.

Another example:

~~~text
total = 10 @ 5
~~~

If the `@` character is not defined as a token in the DSL, the lexer cannot classify it and must emit a lexical diagnostic.

Lexical errors differ from syntax errors and semantic errors:

| Phase | Question | Error example |
|---|---|---|
| Lexing | Do the characters form valid tokens? | Unterminated string, invalid character |
| Parsing | Do the tokens form a valid grammar structure? | Missing parenthesis, wrong keyword order |
| Semantic analysis | Does the valid structure make sense in context? | Undeclared identifier, type mismatch |
| Runtime | Does execution complete according to the rules? | Division by zero, timeout, external service failure |

For example, `customer.age +` may consist of valid tokens but is missing a trailing operand, so that is usually a syntax error. Conversely, `customer.age @ 5` may contain a character with no corresponding token, so the error occurs in the lexer.

Proper classification helps tools produce appropriate messages and prevents asking the user to fix the wrong layer.

## 2. Why should lexical errors be handled explicitly?

Lexical errors are often the first errors to appear in a DSL pipeline. If the lexer does not describe errors clearly and lacks a suitable recovery strategy, the parser may receive a distorted token stream, producing many cascading errors or stopping too early.

A good handling mechanism needs to:

- Pinpoint the exact character location causing the error or the incomplete token span.
- State the cause in terminology understood by the DSL author.
- Distinguish real errors from warnings or incomplete syntax while typing.
- Specify whether the lexer stops or continues after an error.
- Provide an error token or recovery information so the parser can continue when appropriate.
- Preserve source locations so the editor highlights the correct text span.
- Avoid exposing sensitive content in diagnostics or logs.
- Ensure the lexer does not hang or consume excessive resources on malformed input.

In a CLI or compiler environment, the lexer may stop on severe errors. In an editor, continuing to analyze the remainder is often more useful because users need to see multiple errors at once and still use code completion.

## 3. Common categories of lexical errors

### 3.1. Invalid character

This error occurs when a character cannot start any token at the current position.

For example, if the DSL does not support the `@` symbol:

~~~text
discount = price @ rate
~~~

The lexer may emit:

~~~text
LEX-CHAR-001: Unexpected character '@'
~~~

An invalid character should be distinguished from a valid character in the wrong position. For instance, a closing parenthesis may be a valid token, yet if there is no matching opening parenthesis, the parser is responsible for detecting the structural error.

### 3.2. Unterminated string literal

An unterminated string occurs when the lexer encounters an opening quote but does not find a closing quote according to the rules.

~~~text
title = "Monthly report
~~~

Cases to consider:

- Reaching end of line before closing the string, if the DSL forbids newlines in strings.
- Reaching end of file before closing the string.
- The closing quote is escaped and thus does not terminate the string.
- An unterminated multiline string.
- Mismatched opening and closing delimiters.

The diagnostic should point to the start of the string or the last position where the lexer could still expect the closing character.

### 3.3. Invalid escape sequence

If the DSL supports escapes inside strings, the lexer or literal-decoding step needs to validate allowed escape sequences.

Valid examples depending on the DSL:

~~~text
"line one\nline two"
"quote: \""
"folder\\file"
~~~

Invalid example if the DSL only allows newline, tab, quote, and backslash escapes:

~~~text
message = "Hello\q"
~~~

The lexer needs to decide whether an invalid escape produces an error token or emits a string token accompanied by a diagnostic. It should not silently strip the backslash or interpret it as another character because that can alter user data.

### 3.4. Unterminated comment

For multiline comments:

~~~text
/*
  temporary rule
~~~

if there is no closing delimiter before EOF, the lexer needs to emit an unterminated comment error.

A DSL must specify whether comments can be nested. If nesting is not supported, a comment-opening sequence inside a comment does not add a nesting level. If nesting is supported, the lexer must track comment depth and enforce a depth limit to prevent malicious input from consuming excessive resources.

### 3.5. Malformed number literal

A number literal may be malformed due to:

- Multiple decimal points.
- Missing digits on one side of the decimal point according to the grammar.
- An exponent with no digits.
- Misplaced digit separators.
- Unsupported unit suffix.
- Alphabetic characters immediately following a number without a separation rule.

Examples:

~~~text
1.2.3
4e+
12__000
~~~

The boundary between lexical errors and value-conversion errors must be defined. A very large digit sequence may match the integer grammar yet exceed the range of the target numeric type. The lexer can produce a valid NUMBER token, while literal conversion or type checking emits an overflow error. The documentation should state which phase is responsible.

### 3.6. Invalid identifier

If identifiers may only start with a letter or underscore, the following name may be invalid:

~~~text
2customer = "An"
~~~

However, the lexer might emit NUMBER `2` followed by IDENTIFIER `customer`; two adjacent tokens are not necessarily a lexical error. The parser can report an error because the declaration construct does not expect those two tokens.

The specification should distinguish:
- Characters disallowed inside an identifier.
- Identifiers starting with a disallowed character.
- A sequence split into multiple valid tokens that do not fit the grammar.
- A lexically valid name that collides with a keyword or is disallowed in context.

### 3.7. Invalid Unicode characters or encoding

DSL source may contain invalid Unicode characters due to decoding errors, forbidden control characters, or characters outside the supported identifier set.

Decoding errors while reading the file must be distinguished from lexical errors on the decoded character stream. If a byte sequence is invalid UTF-8, the lexer cannot yet receive a corresponding Unicode character.

If the DSL supports Unicode identifiers, the start and continuation character sets, normalization, and homoglyph handling must be specified. Unrecognized characters should not be silently stripped, as that can cause the program to be interpreted differently from the text the user entered.

### 3.8. Incomplete tokens while the user is typing

In an editor, users often temporarily leave incomplete text:

~~~text
message = "
count = 1e
~~~

This may represent an in-progress typing state rather than an error requiring prominent display. An editor-oriented lexer can emit an incomplete-token state or a low-severity diagnostic, then update as the user continues typing.

Complete-file analysis mode should be distinguished from editing-in-progress analysis mode.

## 4. Determining the error boundary: lexer, parser, or semantic analyzer?

An error can look like a lexical error while belonging to another phase. Consider these examples:

| Input | Common classification | Reason |
|---|---|---|
| `value = 10 @ 2` | Lexical | `@` has no valid token |
| `value = "open` | Lexical | String is unterminated |
| `value = 10 +` | Syntax | Tokens are valid, but an operand is missing |
| `)` | Syntax | Closing parenthesis is a valid token, but has no matching construct |
| `unknown = 1` | Semantic, depending on declaration rules | Name may be valid but undeclared |
| `age + "old"` | Type/semantic | Tokens and grammar may be valid, but types are incompatible |
| Integer exceeding type range | Literal conversion or semantic | Numeric pattern is valid, but value may exceed type bounds |

Not every DSL divides phases identically. What matters is that the specification and implementation agree on where detection happens, the diagnostic kind, and recovery behavior.

### 4.1. Classification principles

- If no token can be formed under the lexical specification, the lexer emits a lexical error.
- If the tokens are valid but do not match the grammar, the parser emits a syntax error.
- If the structure is valid but references, types, or constraints are invalid, the semantic/model validator emits the corresponding error.
- If behavior only fails during execution, the runtime emits a runtime error.

### 4.2. Avoiding cascading errors

A lexical error can cause the parser to see a missing or corrupted token stream. For example, an unterminated string can cause all subsequent characters to be treated as string contents. The lexer should emit the primary error at the string start or where the missing closing delimiter is detected; the parser should not generate dozens of noisy secondary errors.

A diagnostic can be marked as a *primary error*, while errors produced during recovery can have reduced severity or be suppressed if they do not help the user fix the error.

## 5. Lexical error detection workflow

The lexer can check for errors while scanning tokens. A general workflow:

1. Determine the current lexical state.
2. Check which tokens the input character can start.
3. Attempt token recognition using longest-match and priority rules.
4. If recognized, consume characters and produce the token.
5. If not recognized, identify the specific error instead of returning only a generic error.
6. Record the source span and diagnostic.
7. Apply the defined recovery strategy.
8. Continue to EOF or stop according to policy.

Pseudocode:

~~~text
function scanNextToken():
    start = cursor
    startLocation = currentLocation()

    if isAtEnd():
        return makeEOF()

    if startsValidToken():
        return scanValidToken()

    badChar = currentChar()
    advance()

    reportLexicalError(
        code = "LEX-CHAR-001",
        span = [start, cursor],
        message = "Unexpected character"
    )

    return ERROR_TOKEN(badChar, startLocation)
~~~

This is illustrative pseudocode. A real lexer must avoid infinite loops: when no token is recognized, it must consume at least one unit of input or terminate. Otherwise, the same erroneous character could be processed repeatedly forever.

## 6. Source location and source span

An error message is only useful when it points to the right text segment.

### 6.1. Start and end offsets

Each token and diagnostic should have start and end offsets. A common convention uses a half-open interval `[start, end)`: `start` is inclusive, `end` is exclusive. This makes the span length equal to `end - start` and convenient for text-selection operations.

Example:

~~~text
total = 10 @ 2
           ^
           error at character @
~~~

If the offset of `@` is 11, the error span can be `[11, 12)`.

### 6.2. Line and column

Editors usually display positions by line and column. The lexer must properly handle:
- LF.
- CRLF.
- CR if supported.
- Tab.
- Unicode characters outside the BMP.
- Combining diacritical marks.

Columns may be counted by bytes, UTF-16 code units, Unicode code points, or tab-expanded display columns. Systems integrating with an editor must agree on the unit or convert accurately.

### 6.3. Error location for incomplete tokens

For an unterminated string, the span can cover from the opening quote to EOF or to the end of the line per the DSL rules. For an invalid escape, the span should highlight the escape sequence itself. For a single invalid character, highlight that exact character.

Do not report line 1, column 1 for every error. Accurate source spans help users fix issues quickly and enable code actions.

## 7. Designing diagnostics for lexical errors

A diagnostic should have a stable structure rather than being just a message string.

Example model:

~~~text
Diagnostic {
    code: "LEX-STRING-001",
    severity: ERROR,
    message: "Unterminated string literal",
    source: "rules.dsl",
    startOffset: 42,
    endOffset: 58,
    line: 4,
    column: 12,
    relatedInformation: [],
    suggestedFixes: []
}
~~~

Key fields:

| Field | Purpose |
|---|---|
| Code | Stable error code for docs, tests, and tooling references |
| Severity | Error, warning, info, or hint |
| Message | Concise explanation of the cause |
| Source | File or document where the error occurred |
| Range | Start and end positions |
| Related information | Related locations, such as the string opening quote |
| Suggested fix | Safe fix suggestion if available |
| Phase | Lexing, parsing, or another phase |
| Recovery data | Internal information for parser/editor if needed |

### 7.1. Stable error codes

A project can use a code table:

| Code | Meaning |
|---|---|
| LEX-CHAR-001 | Invalid character |
| LEX-STRING-001 | Unterminated string |
| LEX-ESCAPE-001 | Invalid escape sequence |
| LEX-COMMENT-001 | Unterminated multiline comment |
| LEX-NUMBER-001 | Malformed number literal |
| LEX-IDENT-001 | Invalid identifier |
| LEX-UNICODE-001 | Disallowed Unicode character |
| LEX-LIMIT-001 | Token exceeds supported limit |

These codes are illustrative examples; the project must manage its code catalog so the same code is not reused for different meanings.

### 7.2. Helpful messages

A good message should state:
- What is wrong.
- Where it is wrong.
- Why it was rejected.
- A likely fix.

Example:

~~~text
rules.dsl:4:12: error LEX-ESCAPE-001
Unsupported escape sequence "\q".
Use one of the supported escapes: \n, \t, \", or \\.
~~~

The message should list only escapes actually supported by the DSL. It should not make speculative suggestions when there is insufficient information.

### 7.3. Language and message stability

Error codes can remain stable across versions, while messages can be localized or refined. Automated tests should prefer checking code, severity, and range, avoiding full reliance on exact wording if messages may be translated.

## 8. Error recovery strategies

*Error recovery* determines what the lexer does after detecting an error. The goal is to let subsequent steps continue analyzing enough to provide useful information without pretending the input is valid.

### 8.1. Stop immediately

The lexer stops at the first error and returns diagnostics. This is simple and suitable for compilers or pipelines that should not continue when source is invalid.

Pros:
- Easy to control.
- Does not generate spurious tokens.
- Avoids secondary errors from a distorted token stream.

Cons:
- Users must fix errors one by one across multiple passes.
- Editors struggle to provide multiple diagnostics at once.

### 8.2. Skip the erroneous character

The lexer emits a diagnostic and consumes the offending character to continue.

Example:

~~~text
total = 10 @ 2
next = 5
~~~

The lexer can skip `@` and continue scanning `2` and the next line. This helps detect subsequent errors, though the recovered token stream may not accurately reflect the original intent.

### 8.3. Emit an ERROR token

The lexer can produce a special `ERROR` token containing the lexeme and source span:

~~~text
IDENTIFIER("total")
EQUAL("=")
NUMBER("10")
ERROR("@")
NUMBER("2")
~~~

The parser can recognize the error token and continue according to its strategy. This preserves the error position in the token stream and prevents the parser from mistaking that character for a valid token.

### 8.4. Synchronize at boundaries

For certain errors, the lexer can skip input up to a suitable boundary:
- End of line.
- Semicolon.
- Block closing delimiter.
- String or comment terminator.
- Token starting a new construct.

There is no single boundary for all errors. For example, with an unterminated string, if the DSL forbids newlines in strings, synchronization at newline is possible. If multiline strings are allowed, newline is not a safe synchronization point.

### 8.5. Recovery by lexical mode

When an error occurs inside a string or comment, the lexer needs to know how to exit the mode:
- Unterminated string: can terminate at newline or EOF.
- Unterminated comment: can remain in comment mode until EOF and emit a single diagnostic.
- Invalid interpolation: can search for the interpolation closing delimiter if rules allow.
- Invalid escape: consume the invalid escape as one unit and continue inside the string.

Recovery must be consistent with the grammar and not discard too much valid source.

## 9. Lexical errors in editors vs. compilers

### 9.1. Compiler or CLI mode

In a compiler, input is usually treated as a complete document. The lexer can:
- Emit diagnostics.
- Continue to collect multiple errors if recovery is safe.
- Return a failure status to prevent compilation or execution.
- Disallow running the program while lexical errors remain unresolved.

### 9.2. Editor mode

Editors frequently analyze source being typed mid-edit. The following states may be temporary:
- Opening string quote without closing quote yet.
- Identifier currently being typed.
- Number with an incomplete exponent.
- Open comment.
- Unbalanced parentheses or braces.

Lexer/editor integration can mark diagnostics as provisional or lower severity until the user finishes the token. However, when saving or compiling, complete-document rules must still apply.

### 9.3. Incremental lexing

When a user edits a region, an incremental lexer only needs to re-scan the affected area and continue until the lexical state stabilizes. A small edit can affect many later characters: adding an opening quote at the start of a line can cause the rest of the file to be treated as a string.

Therefore, token caches must attach input and output states at checkpoints. If the state changes, dependent token regions must be invalidated, not just the token directly under the cursor.

## 10. Unicode and hard-to-spot display errors

### 10.1. Homoglyphs

Two characters from different scripts can look identical. For example, Latin `a` and a similar character in another alphabet may appear nearly indistinguishable while having different code points.

If the DSL allows Unicode identifiers, the lexer and tooling should consider warning on homoglyphs in important names. They should not automatically merge visually similar characters because doing so could alter valid user names.

### 10.2. Normalization

An accented letter can be represented by a precomposed code point or by a base letter plus combining mark. If the DSL compares names as raw strings, the two spellings may differ even though they display identically.

A normalization policy such as NFC should be applied consistently at declarations and references. The lexer should retain the original lexeme for display and source mapping; normalization for comparison must follow the language specification.

### 10.3. Control characters and invisible characters

Some non-printing characters or bidirectional text controls can make source hard to review. The DSL can reject them in identifiers or emit warnings. Diagnostics should display them in an identifiable way, such as Unicode name and code point, rather than printing an invisible character.

### 10.4. Invalid byte sequences

UTF-8 or other encoding errors are typically detected during source reading/decoding, prior to the lexer. The system should distinguish:
- File cannot be decoded.
- Decoded source contains a code point forbidden by the DSL.
- Valid code point disallowed in the token kind being scanned.

This distinction ensures error messages reflect the true cause.

## 11. Security and resilience against malformed input

Lexers often process user-supplied input. Therefore, lexical error handling is also part of system safety.

Key considerations:

- Limit token, string, comment, and identifier lengths.
- Limit nesting depth of mode stacks or interpolation.
- Avoid regexes with catastrophic backtracking.
- Ensure every error branch consumes input or terminates.
- Never enter infinite loops when a token pattern fails to match.
- Do not log full source that may contain passwords or personal data.
- Limit the number of diagnostics so malformed input cannot generate millions of messages.
- Avoid building messages by directly concatenating untrusted data without escaping.
- Handle control characters and hard-to-display Unicode properly.
- Do not proceed with program execution when lexical errors alter source interpretation.

### 11.1. Regex denial of service

A carelessly written regex token pattern can backtrack many times on crafted input. When a lexer accepts user source, a string designed to make the regex run excessively long can cause denial of service.

Risk can be mitigated by using linear automata, avoiding dangerous nested quantifiers, bounding input length, and benchmarking worst-case inputs.

### 11.2. Diagnostic flooding

A single bad character can cause the lexer to emit a diagnostic for every subsequent character. There should be an error cap, grouping of consecutive errors, or termination when reliable recovery is no longer possible.

Capping diagnostics must not silently turn source into valid input. The result must still carry a failed status and indicate that the displayed error count was truncated.

## 12. Error handling examples in a hand-written lexer

A hand-written lexer can use error tokens and diagnostics:

~~~java
Token scanUnexpectedCharacter() {
    int start = cursor;
    SourceLocation location = currentLocation();
    char bad = advance();

    diagnostics.add(Diagnostic.error(
        "LEX-CHAR-001",
        "Unexpected character: " + printable(bad),
        sourceSpan(start, cursor),
        location
    ));

    return new Token(
        TokenType.ERROR,
        String.valueOf(bad),
        null,
        sourceSpan(start, cursor)
    );
}
~~~

The `printable` function should safely represent non-printable characters. If the character could contain sensitive data or terminal control codes, it should be escaped rather than printed verbatim.

For an unterminated string:

~~~java
Token scanString() {
    int start = cursor;
    advance(); // consume opening quote

    while (!isAtEnd() && peek() != '"') {
        if (peek() == '\\') {
            scanEscapeOrReportError();
        } else if (isNewline(peek())) {
            reportUnterminatedString(start, cursor);
            return errorToken(start, cursor);
        } else {
            advance();
        }
    }

    if (isAtEnd()) {
        reportUnterminatedString(start, cursor);
        return errorToken(start, cursor);
    }

    advance(); // consume closing quote
    return stringToken(start, cursor);
}
~~~

This is illustrative code. A real implementation must determine whether newlines are allowed in strings, handle CRLF, Unicode, escapes, source spans, and recovery policy. If multiline strings are permitted, the newline condition in the loop must change.

## 13. Testing lexical errors

The lexer needs dedicated tests for each error category, covering both location and post-error behavior.

### 13.1. Testing invalid characters

Input:

~~~text
value = 10 @ 2
next = 3
~~~

Expected result:
- One `LEX-CHAR-001` diagnostic at character `@`.
- Error token or skip behavior per recovery policy.
- Lexer continues to the next line if recovery mode is enabled.
- Does not emit the same error infinitely.

### 13.2. Testing unterminated strings

Input:

~~~text
message = "unfinished
next = 10
~~~

Expected result depends on string rules:
- If strings cannot cross lines, error at opening quote or end of line.
- If multiline strings are allowed, error only emitted when EOF is reached without a closing quote.
- Lexer must restore mode properly according to policy.

### 13.3. Testing escapes

Input:

~~~text
message = "bad\qescape"
~~~

Expected result:
- Diagnostic `LEX-ESCAPE-001`.
- Range pointing to the `\q` escape.
- Remaining characters processed under the documented recovery rules.

### 13.4. Testing number literals

Cases to include:

| Input | Expected result |
|---|---|
| `42` | Valid integer |
| `12.5` | Valid decimal if supported by grammar |
| `1.2.3` | Malformed number error or token sequence leading to syntax error per lexical rule |
| `4e+` | Malformed exponent if exponents are supported |
| `1_000` | Valid if digit separators are allowed |
| `1__000` | Error if consecutive separators are disallowed |
| Out-of-range number | Literal conversion/type diagnostic if lexical pattern is still valid |

Tests must distinguish tokenization from converting the lexeme into a representable value.

### 13.5. Testing unterminated comments

Input:

~~~text
/* comment begins
still in comment
~~~

Expected result:
- Diagnostic `LEX-COMMENT-001` at comment open or EOF.
- Do not emit comment contents as code tokens.
- Lexer terminates or recovers per policy.

### 13.6. Testing source locations

Use source containing:
- Multiple lines.
- CRLF and LF.
- Tabs.
- Vietnamese characters.
- Non-BMP characters.
- Unicode combining marks.

Verify offsets, lines, columns, and ranges are compatible with the editor. Do not check only the message; wrong locations can cause users to edit the wrong character.

### 13.7. Fuzz testing and property-based testing

Generate random input mixing valid characters, unusual characters, quotes, backslashes, comment markers, and Unicode. Useful properties:

- Lexer does not crash.
- Lexer does not enter infinite loops.
- Cursor always advances or the lexer terminates.
- Every token has a valid source span.
- Diagnostic count does not exceed configured limit.
- EOF is emitted exactly once if required by the API.
- Running with the same input and configuration yields deterministic tokens/diagnostics.

## 14. Example lexical error code table

A project can maintain a reference table:

| Code | Error name | Cause | Suggestion |
|---|---|---|---|
| LEX-CHAR-001 | Unexpected character | Character has no matching token | Remove or replace with a supported symbol |
| LEX-STRING-001 | Unterminated string | Missing closing quote | Add closing quote |
| LEX-ESCAPE-001 | Invalid escape | Escape not in allowed set | Use a valid escape |
| LEX-COMMENT-001 | Unterminated comment | Missing comment terminator | Close the comment |
| LEX-NUMBER-001 | Malformed number | Literal does not match numeric grammar | Fix decimal point or exponent |
| LEX-IDENT-001 | Invalid identifier character | Disallowed character in identifier | Rename or use a quoted identifier |
| LEX-UNICODE-001 | Unsupported Unicode character | Forbidden code point | Use a supported character |
| LEX-LIMIT-001 | Token too long | Token exceeds limit | Shorten the token |

Codes and error names must be centrally managed so documentation, implementation, editor, and tests use the same identifiers.

## 15. Lexical error handling workflow

A workflow can be implemented in the following steps:

1. **Define the lexical specification:** document valid tokens, allowed characters, escapes, and lexical modes.
2. **Catalog errors:** categorize unexpected characters, malformed literals, unterminated tokens, Unicode, and limits.
3. **Define source coordinates:** choose offset units and line/column rules.
4. **Design diagnostics:** error code, severity, message, range, and related information.
5. **Choose recovery policy:** stop, skip, ERROR token, or boundary synchronization.
6. **Separate decoding errors from lexing errors:** report at the actual phase of detection.
7. **Integrate parser/editor:** define how error tokens are passed and how diagnostics are updated.
8. **Enforce resource limits:** token length, nesting, regex complexity, and diagnostic count.
9. **Write tests:** each error category, positions, recovery, large inputs, and fuzz cases.
10. **Maintain stable behavior:** govern error codes and messages as grammar or lexical rules evolve.

When changing the lexical specification, existing saved DSL documents must be considered. A character previously rejected that becomes a valid token can alter how the parser interprets old source.

## 16. Conclusion

Lexical errors occur when the lexer cannot form valid tokens from part of the source text, such as unexpected characters, unterminated strings or comments, invalid escapes, malformed number literals, or forbidden Unicode characters. These errors must be distinguished from syntax, semantic, and runtime errors to diagnose the true cause.

A reliable lexer provides diagnostics with clear codes and source ranges, handles errors under a consistent recovery policy, shields the parser from misleading token streams, and bounds resources on abnormal input. When error cases are documented and tested independently, DSL authors can fix errors faster, while editors, compilers, and runtimes exhibit predictable behavior.
