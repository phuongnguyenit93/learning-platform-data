# Invalid Characters in DSL Lexical Analysis

## Learning Objectives

After this lesson, learners can:

- Explain what an invalid character is in a DSL and why the lexer must detect it.
- Distinguish lexical errors from syntax errors, type errors, and business logic errors.
- Identify allowed character sets in DSL code, identifiers, literals, comments, and lexer modes.
- Understand how to handle Unicode, encoding, control characters, invisible characters, and lookalike characters.
- Design error messages with source positions and recovery strategies so the lexer can continue safely.
- Avoid data loss or hiding errors when normalizing, skipping, or replacing characters.
- Build tests for valid characters, invalid characters, and boundary cases.

## 1. What is an Invalid Character?

A lexer (lexical analyzer) reads source text from left to right and groups characters into tokens such as keywords, identifiers, numbers, strings, operators, and delimiters. Every DSL has a lexical specification defining which character sequences can form valid tokens.

An **invalid character** is a character that the lexer cannot accept at the current position according to the active lexical rules. For example, if a DSL only supports addition, subtraction, multiplication, and division operators, the `@` character may not belong to any token in regular code mode.

Example:

~~~text
set order.total = 120000
set order.total = 120000 @ 5
~~~

If `@` is not defined by the DSL, the lexer cannot classify it into a valid token. This is a lexical error. The parser may not receive a valid token sequence to parse the second statement.

Invalid characters depend on lexical context. `@` may be invalid in an expression, yet allowed in a string literal or a dedicated lexer mode. Similarly, `#` may start a comment in default mode yet simply be text content inside a string.

Therefore, rather than asking whether a character is valid across the entire DSL, ask: **is that character allowed at the current position and lexer mode?**

## 2. Role of the Lexer When Encountering Invalid Characters

A DSL processing pipeline usually consists of:

~~~text
Source text
    |
    v
Lexer
    |-- recognize valid tokens
    |-- detect unrecognizable characters
    v
Token sequence and lexical diagnostics
    |
    v
Parser
    |
    v
AST
    |
    v
Name resolution, type checking, and semantics
    |
    v
Execution or code generation
~~~

The lexer is responsible for determining token boundaries and reporting errors when it cannot recognize the current source slice. It does not need to decide whether an expression is valid in the business domain.

For instance, if the DSL does not define `@`, the lexer reports an error at `@`. If a semicolon is recognized as a valid token yet the grammar forbids it at that position, the parser reports a syntax error. If a field name is parsed properly yet does not exist in the schema, name resolution reports an error.

Separating responsibilities makes error messages more accurate and avoids putting syntactic or business logic inside the lexer.

## 3. Distinguishing Lexical Errors from Other Error Types

Not every strange-looking character is an invalid character. A character may form a valid token yet appear in the wrong place; a character sequence may be a valid token yet violate types or domain rules.

| Case | Detection phase | Example |
|---|---|---|
| Character belongs to no token in current mode | Lexer | `@` if unsupported by the DSL |
| Unclosed string literal or invalid escape | Lexer | String starting with a quote without a closing quote |
| Valid token violating the grammar | Parser | Comma appearing in a disallowed position |
| Undeclared name or missing field | Name resolution | `order.prcie` when the schema has no such field |
| Operands with incompatible types | Type checker | `Money + Customer` |
| Structurally valid value violating policy | Semantic check or runtime | Order quantity exceeding limit |

### 3.1. Unrecognized characters vs. unexpected tokens

An unrecognized character is a character the lexer does not know how to classify. An unexpected token is a token already recognized by the lexer that the parser rejects at the current position.

For instance, if `;` is a valid token in the DSL yet the grammar forbids it after a conditional expression, the error belongs to the parser. Do not report "invalid character `;`" when the lexer actually recognized it properly.

### 3.2. Valid characters used in the wrong context

A character can be valid inside a string yet invalid in an expression:

~~~text
message = "Customer #42"
total = 100 @ 2
~~~

On the first line, `#` and the digits are string content. On the next line, `@` causes an error if it is not a supported operator.

### 3.3. Wrong encoding is not the same as an invalid character

If a file contains bytes invalid under the declared encoding, the tool may fail to decode them into Unicode characters. This is an input decoding error occurring before or while feeding characters to the lexer.

If bytes decode into a valid Unicode character that the DSL forbids, that is a lexical error under the DSL specification.

## 4. Valid Character Set of a DSL

A DSL must clearly specify which characters can appear in each position. The character set does not have to be identical across the whole language.

Common groups:

- Letters used in keywords and identifiers.
- Digits used in numeric literals and identifier names if allowed.
- Underscores or name-connecting characters.
- Quotes and escape characters in string literals.
- Operators and delimiters.
- Spaces, tabs, and newline characters.
- Comment-opening characters.
- Allowed Unicode characters in identifiers or text.

A lexical specification might define:

| Region | Typically allowed characters |
|---|---|
| Identifiers | Letters, digits in continuation positions, underscores |
| Numbers | Digits, decimal point, grouping separators, or defined suffixes |
| Strings | Most text characters except delimiters and forbidden control characters; escapes per rules |
| Operators | A fixed symbol set such as `+`, `-`, `*`, `/`, `==` |
| Whitespace | Spaces, tabs, and newlines per DSL rules |
| Comments | Text content until the closing marker |

For example, a DSL may define identifiers by a simple rule:

~~~text
IDENTIFIER:
  first character: ASCII letter or underscore
  following characters: ASCII letter, digit, or underscore
~~~

Under this rule, `customer_id` is valid; `2customer` is invalid as a single identifier because it starts with a digit. However, the lexer might recognize `2` as `INTEGER` and `customer` as `IDENTIFIER` depending on token-splitting rules.

Behavior must not depend randomly on check order. The specification must clarify how to handle sequences starting with a digit followed by letters.

## 5. Invalid Characters in Specific Token Kinds

### 5.1. Identifiers

Identifiers name variables, properties, types, functions, or resources. The specification must determine:

- Which characters are allowed at the start.
- Which characters are allowed in subsequent positions.
- Whether uppercase and lowercase letters are allowed.
- Whether underscores or hyphens are allowed.
- Whether Unicode letters are allowed.
- Whether two visually similar Unicode spellings are distinguished.
- Whether there is a length limit.

Example with ASCII rules:

| Lexeme | Possible outcomes |
|---|---|
| `order` | `IDENTIFIER` |
| `customer_id` | `IDENTIFIER` |
| `customer2` | `IDENTIFIER` |
| `2customer` | `INTEGER(2)` then `IDENTIFIER(customer)`, or an error per numeric rules |
| `customer-id` | `IDENTIFIER`, `MINUS`, `IDENTIFIER` if hyphen is the subtraction operator |
| `customer@id` | Error at `@` if `@` is unsupported |

If the DSL allows hyphens in identifiers, the lexer must distinguish them from the subtraction operator. Clear rules on identifier boundaries prevent the same source from having multiple parses.

### 5.2. Numeric literals

Numeric literals can allow digits, decimal points, grouping separators, exponents, and unit suffixes. Each character is valid only in its specified position.

For example, if a DSL supports only integers and decimals with digits on both sides of the dot:

~~~text
42
3.14
~~~

may be valid, while these forms must be handled per the specification:

~~~text
12.       dot without fractional digits
.5        missing integer part
1e3       unsupported exponent suffix
12kg      undefined unit suffix
~~~

Not every case above is necessarily a character error. The lexer can split into multiple valid tokens, after which the parser reports a structural error. If the spec treats the whole sequence as a single numeric literal and it fails to match the pattern, the lexer can report a numeric literal error.

What matters is defining consistent token boundaries so error messages reflect the actual cause.

### 5.3. String literals

Strings usually allow more characters than ordinary DSL code. Nevertheless, some characters still require rules:

- String-closing quote.
- Backslash initiating an escape.
- Newline characters if single-line strings disallow newlines.
- Unsupported control characters.
- End of file before the closing quote.

Example:

~~~text
message = "Hello, customer"
message = "This string is not closed
~~~

The second line is an unclosed string. If the DSL disallows newlines in regular strings, the lexer reports an error at the string opener or at the newline/EOF according to its diagnostic policy.

### 5.4. Escape sequences

A character following a backslash may need to belong to the valid escape set:

| Illustrative escape | Possible meaning |
|---|---|
| BACKSLASH + double quote | Double quote |
| BACKSLASH + BACKSLASH | Backslash |
| BACKSLASH + `n` | Newline |
| BACKSLASH + `r` | Carriage return |
| BACKSLASH + `t` | Tab |
| BACKSLASH + `uXXXX` | Unicode character code if supported by the DSL |

If the DSL does not define `BACKSLASH + q`, the lexer should report an invalid escape error. Do not silently drop the backslash and keep `q`, as the author may have made a typo and the resulting string would differ from intent.

### 5.5. Operators and delimiters

The lexer should only recognize defined operators. For example, if the DSL has `>=` without `>>>`, `>>>` might be recognized as `>`, `>`, `>` or reported as an error depending on the lexical grammar and longest-match mechanism. The parser then decides whether the token sequence is valid.

When designing multi-character operators, specify longest match to avoid incorrect splits:

| Source text | Expected token if supported |
|---|---|
| `>` | `GREATER` |
| `>=` | `GREATER_EQUAL` |
| `==` | `EQUAL_EQUAL` |
| `!=` | `NOT_EQUAL` |
| `&&` | `AND` |

If standalone `!` is undefined, the lexer can report an error at `!`. If `!` is a valid token yet unusable at the current position, the parser reports a syntax error.

### 5.6. Comments

Comment content usually allows more characters than DSL code because the lexer does not parse inner words into keywords or operators. However, comments still need termination and encoding rules.

If a single-line comment starts with `#`, `@` inside the comment is not an error:

~~~text
# email: user@example.test
when order.total > 100
~~~

If the lexer reports `@` as an invalid character on the comment line, the lexer most likely failed to transition properly into `COMMENT` mode.

## 6. Invalid Characters Depend on Lexer Mode

A lexer can have multiple modes such as `DEFAULT`, `STRING`, `COMMENT`, or `INTERPOLATION`. The same character can be valid in one mode and invalid in another.

Example:

| Character | DEFAULT | STRING | COMMENT |
|---|---|---|---|
| `@` | Error if no matching token exists | Can be text | Comment text |
| `#` | May start a comment | Text | Text or regular character |
| double quote | Opens string | May close string | Text |
| newline | Whitespace or statement terminator | Depends on string type | Ends single-line comment |

Therefore, error messages should record the current mode. If the lexer encounters a strange character in `STRING`, the error might be a forbidden control character inside a string. If encountered in `DEFAULT`, it might be a character unsupported by the DSL.

### 6.1. Interpolation mode

Inside a template string, the lexer can switch to expression mode at the interpolation opener. Inside the expression, operator and identifier characters are processed by DSL rules; outside, they are merely text.

When the interpolation closing delimiter appears, the lexer returns to string mode. Specify how to handle delimiters nested in braces or child strings so the interpolation region does not end prematurely.

### 6.2. Embedded language mode

If the DSL allows embedding SQL or regexes, the valid character set inside that region may differ from the host DSL. The lexer should hand it off to a specialized lexer or store the embedded region as an opaque text block. Do not apply the host DSL's character table to embedded content.

## 7. Unicode and Internationalized Identifiers

Unicode enables representing scripts across many languages. If a DSL allows users to write identifiers in Vietnamese or other languages, clearly specify the allowed character set.

### 7.1. ASCII and Unicode

A simple DSL may restrict identifiers to ASCII letters. This is easy to implement and widely compatible, though it prevents direct use of many scripts.

A Unicode-supporting DSL may permit Unicode letter and digit categories. In that case, determine:

- Which characters are allowed to start an identifier.
- Which characters are allowed in the middle or at the end.
- Whether combining marks are allowed.
- Whether formatting and control characters are forbidden.
- Whether Unicode normalization is performed before comparison.

Do not treat every non-ASCII code point as valid. Unicode includes letters, combining marks, symbols, formatting characters, and many other categories with distinct purposes.

### 7.2. Vietnamese diacritics

A name like `khách_hàng` can be represented using Vietnamese letters with diacritics. If the DSL supports Unicode identifiers, the lexer must properly recognize letters and combining marks according to the chosen policy.

An accented character can be represented as a single precomposed code point or as a base letter followed by a combining mark. Two strings can look identical while having different code point sequences.

If the system compares names in normalized form, specify the normalization form, such as NFC. Do not normalize silently across different layers, as the lexer, parser, symbol table, and runtime might produce inconsistent results.

### 7.3. Visually similar characters

Some characters from different scripts resemble Latin letters closely. For example, Latin `a` and a similar-looking Cyrillic character are two distinct code points.

This can cause confusion when naming variables or fields. A DSL can:

- Allow only a chosen set of scripts in identifiers.
- Warn when an identifier mixes multiple scripts.
- Warn on confusable characters in sensitive names.
- Preserve the data verbatim and show Unicode code points in diagnostics when needed.

Do not automatically replace a lookalike character with another character, as doing so changes the name and can break references.

### 7.4. Normalization does not replace character validation

Unicode normalization resolves certain canonical representation differences, yet it does not turn arbitrary characters into valid ones. The lexer must still enforce identifier rules and the DSL's character policy after determining how normalization works.

## 8. Invisible Characters and Control Characters

Some characters are not easily visible when rendered. They can cause hard-to-spot bugs or alter how code reads.

Examples:

- `NUL`.
- Tabs and special whitespace variants.
- Zero-width characters.
- Bidirectional text control characters.
- Unsupported line-break characters.
- `BOM` appearing in an unexpected position.

Not all of them need to be rejected. Tabs and newlines are usually valid in specific places. The policy must distinguish supported whitespace characters from disallowed formatting or control characters.

### 8.1. NUL character

The `NUL` character is normally disallowed in regular DSL code. If it appears in a file, the lexer should report a clear error rather than treating it as end-of-string or silently ignoring it.

### 8.2. Tabs and special whitespace

Tabs may be allowed for indentation. Non-breaking spaces or other Unicode spaces may look like normal spaces yet not be treated the same by the lexer.

The DSL should decide:

- Accept only ASCII space and tab, or also accept Unicode whitespace.
- Normalize newlines or preserve them verbatim.
- Whether special whitespace triggers a warning.
- How tabs count toward columns in error messages.

If an unsupported whitespace character appears between two tokens, the message should display its Unicode code point and position instead of printing a hard-to-spot blank space.

### 8.3. Text directionality characters

Certain Unicode characters can reverse or alter left-to-right vs. right-to-left display order. In source code, they can make names or text snippets render differently from their stored code point order.

For DSLs whose code is reviewed or shared, consider forbidding or warning on unnecessary bidirectional control characters in identifiers and syntactic structures. If needed in text content, provide clear escaping or explicit visualization.

### 8.4. Zero-width characters

Zero-width characters can make two identifiers look identical yet not compare equal. A DSL can forbid them in identifiers while still allowing them in strings if business requirements demand verbatim storage.

Policies should be region-specific: what is forbidden in an identifier need not be forbidden in a string literal.

## 9. Encoding and Source Decoding

Lexers normally work on already-decoded character sequences. Before that, tooling must read bytes from a file or input and convert them into characters according to an encoding.

### 9.1. Choosing an explicit encoding

UTF-8 is a common choice for DSL text. Tooling should define the default encoding and how to handle metadata or BOMs in files.

If a file is saved in another encoding while the tool assumes UTF-8, bytes may be decoded wrongly or trigger decoding errors.

### 9.2. Invalid bytes

A byte sequence invalid under the encoding cannot produce valid Unicode characters. The tool must decide whether to:

- Reject the file at the offending byte position.
- Report the byte value and offset.
- Support a replacement mode or not.

For DSL source code, rejecting or reporting a decoding error is usually safer than silently substituting a replacement character, because substitution can alter tokens.

### 9.3. Byte Order Mark

Some UTF-8 files start with a BOM. Tooling can accept and strip a BOM at the start of the file. A BOM appearing in the middle of a file can be treated as an invalid character or disallowed formatting character.

Distinguish a leading BOM at the start of a file from `U+FEFF` appearing inside content. Do not strip every `U+FEFF` at all positions without an explicit policy.

### 9.4. CRLF and LF

Windows typically uses CRLF; many other systems use LF. The lexer should process newlines under clear rules so line positions do not drift.

If the DSL supports both, the scanner must treat CRLF as one line break rather than two lines. If only one form is supported, normalize the other at the input layer or report errors consistently.

## 10. How the Lexer Detects Invalid Characters

A simple lexer can read one code point or character unit at a time per the runtime's encoding. At each position, it tries token rules valid for the current mode.

A conceptual scanning loop:

~~~text
while not endOfInput:
    start = currentPosition

    if currentMode == DEFAULT:
        if isWhitespace(peek()):
            consumeWhitespace()
        else if startsIdentifier(peek()):
            scanIdentifierOrKeyword()
        else if startsNumber(peek()):
            scanNumber()
        else if startsString(peek()):
            scanString()
        else if startsKnownOperator(peek()):
            scanOperator()
        else:
            reportInvalidCharacter(peek(), currentPosition)
            recoverFromInvalidInput()
~~~

This is pseudocode. A production lexer must account for multi-character tokens, maximal munch, modes, encoding, source locations, and literal kinds.

### 10.1. Longest match rule

When multiple tokens start with the same character, the lexer typically selects the longest matching token. For instance, if `>` and `>=` exist, `>=` must be recognized as `GREATER_EQUAL`.

If no valid token is found at the current position, the lexer reports an error. Do not arbitrarily consume multiple characters before knowing the error's span, as that could swallow the start of the next token.

### 10.2. Recognizing identifiers before keyword lookup

A keyword like `when` can share the same shape as an identifier. The common approach is reading the full identifier lexeme and then checking a keyword table. If there is no match, emit `IDENTIFIER`.

If a disallowed character appears inside an identifier, the lexer must decide whether it ends the identifier or constitutes an error right after the identifier. For instance, `customer@id` might emit `IDENTIFIER(customer)`, report `@` as invalid, and continue at `id`. The message must pinpoint `@` so users do not think the whole name was accepted.

### 10.3. Handling undecodable input

If an error happens at the decoding layer, the lexer may not receive a valid code point. Tooling should retain the byte offset to pinpoint the error in the raw file. Do not convert an invalid byte into an arbitrary character and continue silently without reporting.

## 11. Recovery Strategies After Lexical Errors

When encountering an invalid character, the lexer has two main choices:

1. Stop immediately and return the first error.
2. Record the error, skip or consume part of the input, and continue to find further errors.

The choice depends on the tool's purpose.

### 11.1. Fail fast

Suited for command-line tools or configuration validation steps that need deterministic outcomes and do not need to report multiple errors at once.

Advantages:

- Simple control flow.
- Does not produce erroneous tokens after an error.
- Avoids cascading errors from a corrupted source region.

Limitations:

- Authors must fix errors one at a time and re-run.
- Unsuitable for editors requiring continuous feedback.

### 11.2. Skipping one character

The lexer can record an error and consume exactly one code point to move forward:

~~~text
total = 100 @ 2
~~~

After reporting `@`, the lexer continues at the whitespace and the number `2`. This usually preserves most of the remaining source.

However, if the offending character is part of a multi-byte sequence or an incomplete token construct, consume by decoded character unit rather than arbitrarily dropping a single byte.

### 11.3. Skipping to a synchronization point

In some cases, the lexer can skip the rest of the line or up to the next reliable delimiter. For instance, if a numeric literal is malformed, it can resume at the newline if the grammar treats each line as a unit.

Do not skip to an arbitrary character if that character could appear inside a string or comment. Synchronization points must suit the active mode and DSL structure.

### 11.4. Emitting error tokens

An IDE-oriented lexer can emit an `INVALID` or `ERROR_TOKEN` with a source span and diagnostic metadata. The parser can skip that token or build an error node so the rest of the file can still be parsed.

An error token is not a valid language token. It is a vehicle carrying position and structure so tools can keep working.

### 11.5. No infinite loops

A critical rule: every iteration of the lexer loop must consume input, emit a token, terminate, or alter state in a way that guarantees forward progress. Reporting an error without advancing the cursor can cause an infinite loop at the same character.

When recovering, verify:

- Has the source cursor advanced?
- Is the mode still valid?
- Is the mode stack preserved properly?
- Are empty tokens being generated repeatedly?
- Can EOF be handled safely multiple times?

## 12. Designing Error Messages for Invalid Characters

Good error messages help authors find the exact location and understand why a character was rejected.

Provide:

- File name or DSL source identifier.
- Line and column.
- The displayable character if safe.
- Unicode code point or byte value when the character is invisible or hard to render.
- Current lexer mode or region being read if helpful for explanation.
- Some expected character classes or tokens.
- A suggested fix if it can be determined with certainty.

Example:

~~~text
rules.dsl:8:19: Invalid character '@'.
This character is not supported in expressions in DEFAULT mode.
Use an operator defined by the DSL.
~~~

For invisible characters:

~~~text
rules.dsl:12:7: Unsupported whitespace character.
Unicode code point: U+00A0 (NO-BREAK SPACE).
Replace it with an ASCII space if this is whitespace separating tokens.
~~~

For undecodable bytes:

~~~text
Cannot decode file rules.dsl as UTF-8 at byte offset 143.
Save the file as UTF-8 or select the correct input encoding.
~~~

### 12.1. Safe character display

Do not print control or bidirectional characters directly into error messages if doing so could alter rendering. Display them in escaped form or by code point instead.

For instance, rather than printing an invisible character, show `U+200B` and the name `ZERO WIDTH SPACE` if the tool has a Unicode name table.

### 12.2. Source positions

The lexer should store start and end offsets of tokens or errors. Lines/columns can be computed from offsets per the editor's convention.

Column conventions can vary:

- UTF-8 bytes.
- Unicode code points.
- UTF-16 code units.
- Display columns accounting for tabs and wide characters.

If the editor uses UTF-16 while the lexer counts code points, convert them so squiggles underline the right column.

### 12.3. Error spans

For a single character, the span can cover that exact code point. For an invalid escape, the span should cover both the backslash and the following character. For an unclosed string, point to the string opener and the EOF position.

## 13. Normalization and Character Substitution

Normalizing input can be helpful, yet it can also alter the meaning of a DSL.

### 13.1. Do not silently delete unrecognized characters

If the lexer silently drops invalid characters, the program may be interpreted differently from what the author typed.

Example:

~~~text
total = 10 @ 5
~~~

If `@` is deleted, the program can turn into a different sequence than intended. If `@` is replaced with whitespace or a default operator, behavior becomes even harder to predict.

Report the error and continue only under a documented recovery policy.

### 13.2. Newline normalization

Some tools normalize CRLF to LF before running the lexer. If doing so, maintain a mapping from normalized offsets back to original source offsets if error messages or formatters need positions in the original file.

### 13.3. Unicode normalization

Unicode normalization helps compare identifiers consistently. However:

- Apply it only per a published policy.
- Do not alter string literal content when the domain needs verbatim data.
- Preserve source spans so error messages point to the right locations.
- Use the same rules across the lexer, symbol table, and runtime.

### 13.4. Replacement during decoding

Some decoding libraries offer a mode that replaces invalid bytes with `U+FFFD`. This works well for displaying corrupted text, yet for DSL code it can mask encoding bugs. If replacement mode is used, record a decoding error and never treat the result as valid executable source.

## 14. Confusable Characters and Source Code Safety

Some characters do not make the lexer fail yet can cause human readers to misread the content.

### 14.1. Visually identical characters

For example, Latin `a` and a character from another script may look identical. Two names appear virtually indistinguishable yet are not equal at the code point level.

For sensitive identifiers such as permission names, function names, or configuration keys, tooling can warn on mixed-script identifiers or confusable characters.

### 14.2. Invisible characters in identifiers

A name might contain a zero-width character so readers see no visual difference. The DSL can disallow them in identifiers and include the Unicode code point in the error message.

### 14.3. Text directionality characters

Directional control characters can make code display in a different order than stored order. If unnecessary, forbid them in syntax and identifiers; if needed in text content, use escapes or show them explicitly in review tools.

### 14.4. Do not confuse security warnings with lexer errors

A character may be lexically valid yet worth a warning because it is confusable. Tooling can emit a warning-level diagnostic while keeping the token valid. Separating errors from warnings prevents wrongly rejecting valid content.

### 14.5. Preserve input evidence

When investigating an error or suspicious input, retain the original source or byte spans to identify exactly which characters were entered. Do not automatically rewrite content and store only the sanitized version without a trace.

## 15. Invalid Characters in String and Comment Modes

Strings and comments generally permit a broader character set than DSL code, yet they are not completely unrestricted.

### 15.1. Single-line strings

If the DSL forbids newlines inside single-line strings, the lexer must report an error upon hitting a newline before the closing quote. It can recover at the newline and return to `DEFAULT` so the parser continues.

### 15.2. Multiline strings

If the DSL has triple-quoted strings or heredocs, newlines are allowed. Still, closing delimiters, escapes, and EOF need explicit rules.

### 15.3. Single-line comments

Single-line comments usually end at a newline. Strange characters inside comments are not lexical errors if the comment rule permits that text.

### 15.4. Multiline comments

Multiline comments end at a defined delimiter. If EOF appears before the delimiter, the lexer can report an unterminated comment.

### 15.5. Embedded languages

If embedded content has its own lexer, character errors inside that region should be reported according to the embedded language's rules with the source region noted. The host lexer should not label every unfamiliar SQL character as a DSL error.

## 16. Illustrative Scenarios

Suppose an order-rule DSL supports:

~~~text
rule "bulk_discount" {
    when order.quantity >= 10
    then order.discount = 5%
}
~~~

### 16.1. `@` character in an expression

~~~text
when order.quantity @ 10
~~~

If `@` is not a defined operator, the lexer reports an error at `@`. The parser can continue parsing remaining tokens if the lexer has a recovery strategy.

### 16.2. `@` character in a string

~~~text
message = "support@example.test"
~~~

If strings allow `@`, this is valid text. The lexer must not apply `DEFAULT`'s character set to `STRING` content.

### 16.3. Non-standard whitespace character

~~~text
when order.quantity >= 10
~~~

If the gap between `quantity` and `>=` is a NO-BREAK SPACE while the DSL accepts only ASCII spaces and tabs, the lexer reports an unsupported whitespace character. The message should display the Unicode code point since the character looks nearly identical to a regular space.

### 16.4. Identifier containing a disallowed character

~~~text
let customer@id = 10
~~~

If `@` is invalid in identifiers, the lexer can scan `customer`, report `@` as an error, and continue scanning `id`. The parser may emit follow-up errors because the declaration structure no longer matches. Tooling should prioritize surfacing the root error at `@` and limit cascading noise.

### 16.5. Valid character yet misplaced token

~~~text
when order.quantity >= , 10
~~~

The comma may be a valid token in the DSL yet invalid at this position per the grammar. This is a syntax error, not an invalid character.

## 17. Testing Invalid Character Handling

The lexer needs tests for valid input, invalid input, and recovery behavior.

### 17.1. Testing valid characters

Verify groups:

- Letters and digits in identifiers.
- Underscores.
- Single-character and multi-character operators.
- Braces, parentheses, and delimiters.
- Supported spaces, tabs, and newlines.
- Unicode characters in strings.
- Allowed characters in comments.

### 17.2. Testing invalid characters

Examples:

- `@` in `DEFAULT` if unsupported.
- `NUL` in source code.
- Disallowed control characters in strings.
- Non-existent escapes.
- Undecodable input bytes.
- Disallowed Unicode characters in identifiers.
- `BOM` appearing mid-file if disallowed by the DSL.

### 17.3. Testing by mode

Feed the exact same character into `DEFAULT`, `STRING`, `COMMENT`, and embedded regions. Verify that outcomes differ properly per the specification.

For example, `@` may raise an error in `DEFAULT` yet be accepted in `STRING` and `COMMENT`.

### 17.4. Testing source positions

Place offending characters:

- At the beginning of the file.
- At the end of a line.
- After multiple lines.
- After a tab.
- Next to multi-byte Unicode characters.
- Inside strings with escapes.

Verify offsets, lines, columns, and spans are reported accurately per convention.

### 17.5. Testing recovery

With input containing multiple invalid characters, verify:

- The lexer does not hang.
- The cursor always advances.
- No infinite loop occurs at the same position.
- Tokens after an error are recognized properly when recovery is possible.
- One error does not generate excessive duplicate diagnostics.

### 17.6. Fuzz testing

Fuzz testing can generate random character sequences, including Unicode, invalid bytes at the decoding layer, unclosed delimiters, and control characters. The goal is ensuring the lexer always terminates cleanly without crashing, hanging, or exceeding resource limits.

When fuzzing, save seeds and failing inputs so failures are reproducible.

### 17.7. Regression testing

When expanding the valid character set, re-run older examples. Newly permitted identifier characters can change how earlier code was tokenized. Determine whether that is an intentional change or a compatibility bug.

## 18. Common Implementation Mistakes

### 18.1. Skipping all unrecognized characters

A lexer that silently ignores strange characters can alter the intended meaning of source code. Always emit a diagnostic or apply a published recovery rule.

### 18.2. Consuming more characters than the error region

If the lexer drops the rest of a line for a single bad character, it can lose multiple valid tokens. Synchronize at newlines only when the grammar and mode guarantee that is a safe boundary.

### 18.3. Counting bytes as characters

In UTF-8, a single code point can span multiple bytes. Skipping a single byte inside a multi-byte sequence can corrupt the rest of the stream. The lexer must operate in decoded character units while keeping byte offsets separately if needed.

### 18.4. Not distinguishing invisible characters

Messages that simply print a whitespace character may not help users see the issue. Display `U+XXXX` or the character name.

### 18.5. Using the same character set for every mode

Characters valid in strings or comments may be invalid in expressions. Bind rules to the current mode.

### 18.6. Confusing lexer errors with parser errors

If a token has been recognized yet appears in the wrong place, that is usually a syntax error. Mislabeling error types confuses users and hinders tooling support.

### 18.7. Substituting characters without preserving positions

Normalizing or substituting input can cause offsets to no longer point to the right source locations. If transformation is needed, keep a mapping from transformed text back to the original source.

### 18.8. Not verifying progress during recovery

An error-reporting loop that consumes no input can run forever. Every recovery branch must advance, terminate, or transition state cleanly.

## 19. Process for Designing a Character Policy for a DSL

Follow these steps:

1. List lexical modes and token types in each mode.
2. Define allowed character sets for identifiers, numbers, strings, operators, whitespace, and comments.
3. Specify input encoding, BOM, newlines, and invalid-byte handling.
4. Define Unicode support, normalization, and invisible-character policies.
5. Determine which characters cause errors and which only produce warnings.
6. Define recovery strategies: stop, skip one code point, emit an error token, or sync at a delimiter.
7. Specify offset, line, column, and source span conventions.
8. Design error messages including character codes when needed.
9. Write tests for every character category and mode.
10. Document character-set changes as language changes to evaluate compatibility.

## 20. Self-Check Exercises

### Exercise 1: Classifying errors

Suppose a DSL does not support `@`, yet allows commas and semicolons as tokens. Classify:

~~~text
total = 10 @ 2
total = 10, 2
total = 10;
~~~

Which case is a lexical error? Which cases can be syntax errors depending on the grammar?

### Exercise 2: Characters by mode

A DSL has `DEFAULT`, `STRING`, and `COMMENT`. Describe how `@`, `#`, and double quotes can be handled in each mode.

### Exercise 3: Identifiers

With identifier rules starting with a letter or underscore, followed by letters, digits, or underscores, classify:

~~~text
order
_order
order2
2order
order-id
order@id
~~~

Explain the token boundaries that may be recognized.

### Exercise 4: Escape sequences

A DSL supports escapes for double quote, backslash, newline, and tab. Identify which escapes are valid and the error message for an undefined escape.

### Exercise 5: Unicode

A Vietnamese identifier looks right visually yet is rejected by the lexer. List possible causes related to Unicode category, combining marks, and normalization.

### Exercise 6: Invisible whitespace

A DSL line contains a `NO-BREAK SPACE` between two tokens. Propose an error message so the user can identify and fix the character.

### Exercise 7: Encoding

A file declared as UTF-8 contains invalid bytes. Distinguish a decoding error from a lexical error and specify what position information should be kept.

### Exercise 8: Recovery

Given source with two invalid `@` characters on two lines, describe how the lexer can report both errors while continuing to recognize valid tokens after each error.

### Exercise 9: Source code safety

An identifier mixes Latin and visually similar Cyrillic letters. Propose a warning or rejection policy without automatically renaming the identifier.

### Exercise 10: Test design

Create a test suite covering valid characters, invalid characters, invisible characters, Unicode, encoding errors, invalid escapes, EOF, and recovery. State the expected outcome for each group.

## Conclusion

An invalid character is a character that the lexer cannot accept at the current position and mode according to the DSL's lexical specification. To handle them properly, the language must clearly specify character sets for each region such as identifiers, numbers, strings, comments, and embedded languages. Unicode, encoding, invisible characters, and control characters require dedicated policies to avoid confusion and preserve accurate source data. When errors occur, the lexer must report appropriate locations and character codes, recover in a controlled manner, and guarantee progress. Distinguishing lexical errors from syntax, type, and business errors helps authors fix the true cause while allowing DSL tooling to process inputs consistently and reliably.
