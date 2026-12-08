# Tokens and Lexemes in DSL Lexical Analysis

## Learning Objectives

After this lesson, learners can:

- Explain the role of lexical analysis in the processing pipeline of a domain-specific language (DSL).
- Distinguish between token, token kind, lexeme, pattern, and token attribute value.
- Read a DSL snippet and identify which character sequences form which tokens.
- Explain how a lexer handles keywords, identifiers, numbers, strings, operators, delimiters, whitespace, and comments.
- Understand token selection rules such as longest match, precedence order, and keyword handling.
- Recognize the boundary between lexical errors, syntax errors, and semantic errors.
- Design and test a basic lexer for a DSL.

## 1. Where Tokens and Lexemes Fit in the DSL Pipeline

A DSL is typically written as text or read from a configuration file. Before a tool can understand the meaning of an expression, it must split the character sequence into small units that are meaningful to the language. That job belongs to **lexical analysis**.

For example, a hypothetical DSL rule might be written as follows:

~~~text
rule "free_shipping" {
    when order.total >= 500000
    then order.shipping_fee = 0
}
~~~

A human reader sees keywords, field names, operators, numbers, strings, and braces. The lexer also needs to recognize those units so that the next step can analyze the statement structure.

Typical pipeline:

~~~text
Source text
     |
     v
Lexical Analysis (Lexer)
     |
     v
Token stream
     |
     v
Syntax Analysis (Parser)
     |
     v
Syntax tree (AST)
     |
     v
Name resolution and semantic checking
     |
     v
Interpretation / code generation / execution
~~~

The lexer processes the character sequence and produces tokens. The parser consumes the token stream to determine how they combine into expressions, statements, or larger structures. Subsequent steps determine which object a name refers to, whether data types match, and whether domain rules are valid.

For example, the lexer can recognize the word `order` as an identifier. The parser can recognize `order.total` as a property access expression. The name resolver then checks whether `order` is declared in the current context and whether it has a `total` field.

## 2. Token, Lexeme, Token Kind, and Pattern

These terms are closely related but not synonymous. Distinguishing them helps when reading a lexer specification and understanding the data a lexer returns.

### 2.1. A lexeme is the actual character sequence in source code

A **lexeme** is a contiguous sequence of characters in the source text recognized by the lexer as a lexical unit. It is the concrete piece of text that appears in the program.

In the expression:

~~~text
order.total >= 500000
~~~

The lexemes can be `order`, `.`, `total`, `>=`, and `500000`. A lexeme preserves the actual spelling from the source. If the author changes `500000` to `500_000` in a DSL that allows underscores as digit separators, the lexeme changes even though the numeric value the program intends to represent may still be `500000`.

### 2.2. A token is the lexical unit produced by the lexer

A **token** is an output unit of the lexer representing a lexically meaningful element. A token usually has at least a token kind and may also carry the lexeme, converted value, and source location.

For example, the lexeme `order` is classified as a token of kind `IDENTIFIER`; the lexeme `>=` is classified as a token of kind `GREATER_EQUAL`; the lexeme `500000` is classified as a token of kind `INTEGER`.

In much literature, the word token is used in two ways:

1. Referring to the **token kind**, such as `IDENTIFIER`, `INTEGER`, or `PLUS`.
2. Referring to **a specific token object** in the output stream, having a kind, lexeme, value, and location.

When reading a specification or API, check the context to know which meaning the author is using. In this lesson, a token object is a specific element; token kind is the classification of that element.

### 2.3. A pattern describes valid lexemes

A **pattern** is a rule describing which character sequences can be recognized as a token kind. A pattern is usually expressed using a regular expression, lexical grammar, or dedicated recognizer code.

For example:

| Token kind | Illustrative pattern | Example lexemes |
|---|---|---|
| IDENTIFIER | A letter or underscore, followed by letters, digits, or underscores | order, customer_id |
| INTEGER | One or more digits | 0, 42, 500000 |
| DECIMAL | Digits, a dot, digits | 3.14, 0.5 |
| STRING | Characters inside quotes following escape rules | "hello", "free shipping" |
| PLUS | Plus sign | + |
| GREATER_EQUAL | Greater-than sign followed by equals sign | >= |
| LEFT_BRACE | Opening curly brace | { |

A pattern describes the shape of a lexeme, not necessarily its full meaning. A number pattern might recognize a very large digit sequence, while the target numeric type or business limit might not allow that value.

### 2.4. Attribute value of a token

A lexeme and its value can differ. For numbers and strings, the lexer often converts the text into a typed value for later stages to use.

| Lexeme | Token kind | Possible stored value |
|---|---|---|
| 0042 | INTEGER | Integer 42, if the DSL allows leading zeros |
| "hello" | STRING | String hello, excluding quotes |
| "\\n" | STRING | A newline character after escape processing |
| >= | GREATER_EQUAL | Usually no separate value needed |
| customerId | IDENTIFIER | Identifier name customerId |

Not every lexer converts values immediately. Some lexers store only the lexeme and location; the parser or a later stage performs the conversion. What matters is that the specification is consistent about where escapes, digit separators, and literal conversion are handled.

### 2.5. Quick comparison table

| Concept | Question answered | Example |
|---|---|---|
| Lexeme | Which character sequence appears in source? | >= |
| Token kind | Which lexical category does it belong to? | GREATER_EQUAL |
| Token object | What element does the lexer produce with what info? | GREATER_EQUAL, lexeme >=, location line 2 column 17 |
| Pattern | Which strings are allowed in this category? | > followed by = |
| Value | What data does the literal represent? | 42 or decoded string |

## 3. Example of Turning Text into a Token Stream

Consider the expression:

~~~text
order.total >= 500000
~~~

A lexer can produce the token stream:

| Order | Lexeme | Token kind | Value or info |
|---:|---|---|---|
| 1 | order | IDENTIFIER | Name order |
| 2 | . | DOT | None |
| 3 | total | IDENTIFIER | Name total |
| 4 | >= | GREATER_EQUAL | None |
| 5 | 500000 | INTEGER | Integer 500000 |
| 6 | EOF | END_OF_FILE | End-of-source location |

Whitespace between lexemes is usually ignored in this DSL. The lexer still has to read it to determine boundaries, but does not necessarily emit a `WHITESPACE` token.

For the full rule:

~~~text
rule "free_shipping" {
    when order.total >= 500000
    then order.shipping_fee = 0
}
~~~

The token stream can be represented concisely as:

~~~text
RULE
STRING("free_shipping")
LEFT_BRACE
WHEN
IDENTIFIER("order")
DOT
IDENTIFIER("total")
GREATER_EQUAL
INTEGER(500000)
THEN
IDENTIFIER("order")
DOT
IDENTIFIER("shipping_fee")
EQUAL
INTEGER(0)
RIGHT_BRACE
EOF
~~~

Specific token names depend on the DSL design. One DSL uses the keyword `THEN`; another might use an arrow symbol. The lexer does not decide statement grammar on its own; it only produces the specified token kinds.

## 4. How Does a Lexer Work?

A lexer typically reads the source from left to right, maintains the current position, and tries to recognize the next lexeme. At each step, it:

1. Skips or preserves whitespace and comments according to the rules.
2. Determines which token kinds the first character can start.
3. Reads more characters until the lexeme boundary is reached.
4. Selects the token according to precedence and longest-match rules.
5. Creates a token object with kind, lexeme, value, and location.
6. Continues until the end of source or an unrecoverable error.

A lexer can be implemented using conditional branches, state transition tables, regular expressions, finite-state machines, or a lexer generator library from a grammar.

### 4.1. Dispatching on the first character

For a small DSL, the lexer can inspect the current character:

- Letter or underscore: can start an identifier or keyword.
- Digit: can start a numeric literal.
- Quote: starts a string literal.
- Plus, minus, equals, or comparison sign: starts an operator.
- Brackets, comma, semicolon: delimiters or grouping symbols.
- Character outside the valid set: lexical error.

This branching approach is simple, though each branch must still handle full lexeme-ending rules, escapes, and ambiguous cases.

### 4.2. Longest match (maximal munch)

When multiple tokens can start with the same sequence, the lexer usually chooses the longest matching lexeme. This rule is commonly called maximal munch or longest match.

For example, suppose a DSL has operators `>`, `>=`, `=`, and `==`. When the source contains `>=`, the lexer should produce one `GREATER_EQUAL` token rather than two tokens `GREATER` and `EQUAL`. Similarly, `==` should be recognized as a single token if the language defines a double-equals operator.

If the lexer always picks the shortest match first, it can split a valid operator into wrong pieces. Therefore, implementations usually try longer operators first or use an automaton mechanism that guarantees longest match.

### 4.3. Precedence order when multiple patterns match

Longest match does not resolve every case. Two token kinds can match the same lexeme with the same length. In that case, the lexer needs precedence rules.

For example, the string `if` can match the `IDENTIFIER` pattern and is also the keyword `IF`. DSLs typically prioritize recognizing keywords first or scan an identifier and then look it up in a keyword table.

A word like `iffy` must be `IDENTIFIER`, not `IF` followed by `IDENTIFIER` `fy`. Hence, keyword recognition must check the entire lexeme and its boundary, not just a prefix match.

### 4.4. Example of keywords and identifiers

Suppose a DSL has keywords `rule`, `when`, `then`, and `true`. The names `order`, `orderTotal`, and `thenValue` are identifiers.

A common implementation approach:

1. The lexer recognizes a sequence using the identifier pattern.
2. After obtaining the lexeme, the lexer looks it up in a keyword table.
3. If the lexeme matches a defined keyword, emit the corresponding keyword token kind.
4. If it does not match, emit `IDENTIFIER`.

| Lexeme | Token kind |
|---|---|
| rule | RULE |
| when | WHEN |
| then | THEN |
| true | TRUE |
| order | IDENTIFIER |
| thenValue | IDENTIFIER |
| ruleName | IDENTIFIER |

This keeps the identifier pattern simple and reduces bugs caused by a keyword being a prefix of a longer name.

## 5. Common Token Categories in DSLs

A DSL does not need all the categories below, but these are the kinds that commonly appear.

### 5.1. Keywords

Keywords have fixed meaning in DSL syntax, such as `rule`, `when`, `then`, `and`, `or`, `not`, `true`, `false`, or `null`.

Keywords normally cannot be used as ordinary identifiers unless the DSL supports an escape mechanism or quoted names. The keyword list is part of the language specification and must be managed carefully because adding a keyword can change how old code is parsed.

### 5.2. Identifiers

Identifiers are author-chosen names for variables, fields, types, functions, rules, or resources. Examples: `order`, `customerId`, `shipping_fee`.

An identifier specification must define:

- Which characters are allowed at the start and in subsequent positions.
- Whether it is case-sensitive.
- Whether Unicode or Vietnamese diacritics are allowed.
- Whether underscores or digits are allowed.
- Whether there is a length limit.
- Whether keywords can be used as names via escaping.

Do not assume every DSL allows only ASCII. If Unicode is allowed, character normalization and comparison rules must be specified to prevent two visually identical strings with different code representations.

### 5.3. Numeric literals

Numeric literals represent numeric values written directly in source. A DSL may support:

- Integers: `0`, `42`, `500000`.
- Decimals/floats: `3.14`, `0.5`.
- Digit-grouped numbers: `500_000` if allowed.
- Scientific notation: `1.2e3` if needed by the domain.
- Unit suffixes: `15%`, `10ms`, `5kg` if explicitly defined by the DSL.

The lexer needs rules for the decimal point, grouping separators, exponents, plus/minus signs, and suffixes. Do not let the same character serve as both a grouping separator and a decimal point without an explicit convention.

Usually, a minus sign is recognized as a separate `MINUS` token; the parser decides whether it is binary subtraction or unary negation. A DSL may choose to fold the sign into the numeric literal, but must specify this consistently because the choice affects how expressions are parsed.

### 5.4. String literals

String literals are usually enclosed in single or double quotes. The lexer must define:

- Which quote styles are supported.
- Escape characters such as quotes, backslashes, newlines, and tabs.
- Whether multiline strings are valid.
- How Unicode is handled.
- Whether variable or expression interpolation is supported.
- How errors are reported for unclosed strings or invalid escapes.

A string lexeme may include the quotes, whereas the decoded string value does not. For example, a lexeme containing the `\n` escape sequence can produce a two-line value if the DSL defines that escape as a newline character.

### 5.5. Operators

Operators are symbols or keywords representing operations. Examples:

| Lexeme | Possible token kind | Common meaning |
|---|---|---|
| + | PLUS | Addition |
| - | MINUS | Subtraction or unary minus |
| * | STAR | Multiplication |
| / | SLASH | Division |
| = | EQUAL | Assignment or comparison depending on context |
| == | EQUAL_EQUAL | Equality comparison |
| != | NOT_EQUAL | Inequality |
| > | GREATER | Greater than |
| >= | GREATER_EQUAL | Greater than or equal |
| && | AND_AND | Logical AND |
| \|\| | OR_OR | Logical OR |

Some DSLs use the keywords `and`, `or`, `not` instead of symbols. The lexer needs to produce a distinct token for each operator; the parser and type checker determine which types an operator applies to.

### 5.6. Delimiters and grouping symbols

These tokens divide structure:

- Parentheses: `(` and `)`.
- Square brackets: `[` and `]`.
- Curly braces: `{` and `}`.
- Comma: `,`
- Dot: `.`
- Colon: `:`
- Semicolon: `;`

The lexer recognizes each symbol. The parser decides whether they open a group, end a list, separate arguments, or represent property access.

### 5.7. Whitespace and newlines

Whitespace may serve only to separate tokens, or it may carry syntactic meaning. In many DSLs, spaces and tabs are ignored between tokens; newlines are also ignored unless they terminate a statement.

An indentation-based DSL may require the lexer to emit `INDENT` and `DEDENT` tokens when indentation levels change. A line-oriented configuration DSL may emit a `NEWLINE` token so the parser recognizes statement boundaries.

Do not strip all whitespace upfront if it is still needed for strings, error messages, code formatting, or indentation syntax.

### 5.8. Comments

Comments are intended for humans and do not affect execution semantics. For example:

~~~text
# Free shipping for large orders
when order.total >= 500000 then order.shipping_fee = 0
~~~

The lexer can ignore comments, but still needs to update line and column positions. Some tools keep comments as trivia to support formatters, automatic documentation, or code editing without losing author content.

### 5.9. End-of-file token

Many lexers emit an `EOF` (end of file) token once the source is exhausted. `EOF` lets the parser know no more tokens remain and report errors if constructs are left unfinished, such as an unclosed brace.

`EOF` is not a lexeme typed by the author. It is a signal generated by the lexer at the end of the source.

## 6. Whitespace, Comments, and Trivia

In many implementations, the lexer discards whitespace and comments because the parser does not need them to understand structure. However, a DSL tool may need to retain this information.

Elements that do not affect semantics but are useful to tools are often called **trivia**. Examples:

- Whitespace between two tokens.
- Blank lines.
- Single-line or multiline comments.
- Newlines and indentation.

There are two common strategies:

1. **Discard trivia:** the lexer omits them from the token stream, while still updating source locations.
2. **Keep trivia:** the lexer attaches trivia to the preceding or following token, or stores it in a secondary stream for formatters and IDEs.

If a DSL is only used to execute configuration, discarding whitespace and comments may suffice. If the DSL has an editor, formatter, refactoring, or formatting-preservation requirements, keeping trivia is more useful.

## 7. Source Location of a Token

A token should carry location information so tools can point out errors where the author can fix them. This information typically includes:

- Source file or document name.
- Start and end offset in the text.
- Start line and start column.
- End line and end column, if needed.

For example, a `GREATER_EQUAL` token might store:

~~~text
kind: GREATER_EQUAL
lexeme: >=
start: line 4, column 22
end: line 4, column 24
~~~

Column conventions must be defined. Some tools count UTF-8 bytes, some count Unicode code points, and some count UTF-16 code units. If the editor and compiler use different conventions, error underlines can shift when the source contains Unicode characters.

It is good practice to store a stable source offset and convert it to the line/column format required by the UI. For languages supporting tabs or wide characters, define how display columns are calculated.

## 8. Lexical Errors and How to Handle Them

A lexical error occurs when the lexer encounters a character sequence that cannot form a valid token according to the specification.

Examples:

- A `@` character not supported by the DSL.
- A string opened with a quote without a closing quote.
- An invalid escape sequence.
- A malformed numeric literal.
- An identifier starting with a disallowed character.
- A multiline comment without a closing delimiter.

Lexical errors differ from syntax errors. With a lexical error, the lexer cannot classify part of the source into a valid token. With a syntax error, the lexer has already produced tokens, but the parser cannot combine them according to the grammar.

### 8.1. Example of distinguishing errors

Suppose a DSL allows the statement:

~~~text
set order.total = 100
~~~

Cases:

| Source | Error class | Explanation |
|---|---|---|
| set order.total = 100 | No lexical error | All lexemes have corresponding tokens |
| set order.total = @ | Lexical error if @ is unsupported | Character @ cannot be recognized |
| set order.total = | Syntax error | Valid tokens, but missing expression after equals sign |
| set unknown.total = 100 | Possible name resolution error | Valid syntax, but `unknown` does not exist in context |
| set order.total = "many" | Possible type error | String is incompatible with the type of field `total` |

### 8.2. Helpful error messages

A lexical error message should indicate:

- File or source name.
- Line and column.
- Offending lexeme or character.
- Rule expected at that position.
- Possible fix if determinable.

Example:

~~~text
Lexical error at rules.dsl:8:19
Unexpected character '@'.
Expected an identifier, number, string, or operator.
~~~

For an unclosed string:

~~~text
Unterminated string literal at rules.dsl:12:7.
The string starts here and reaches the end of the line without a closing quote.
~~~

### 8.3. Error recovery

A lexer can stop immediately on the first error, or record the error and continue from a determinable position. For interactive editors, continuing analysis is often useful because users want to see multiple errors at once.

Recovery must be designed carefully. The lexer can skip the invalid character and look for the next token, but skipping too much can produce a misleading token stream and cause cascading errors in the parser.

For tools running critical configurations, execution may be disallowed whenever lexical or syntax errors remain. For an IDE, the tool can emit an error token to preserve the structure of the rest of the file and continue providing suggestions.

## 9. Boundary Between Lexer and Parser

The lexer and parser cooperate, but solve two different problems.

| Aspect | Lexer | Parser |
|---|---|---|
| Input | Character stream | Token stream |
| Output | Tokens | Syntax tree or syntactic structures |
| Concern | Does the lexeme have a valid shape? | Do the tokens combine according to the grammar? |
| Example | Recognize `>=` as `GREATER_EQUAL` | Determine that the comparison is inside a conditional expression |
| Errors | Unexpected characters, unclosed strings, malformed numbers | Missing operands, unbalanced brackets, wrong token order |

For example, the lexer turns an expression into:

~~~text
IDENTIFIER DOT IDENTIFIER GREATER_EQUAL INTEGER
~~~

The parser might use the grammar:

~~~text
comparison     ::= expression comparator expression
comparator     ::= GREATER | GREATER_EQUAL | LESS | LESS_EQUAL
expression     ::= propertyAccess | literal
propertyAccess ::= IDENTIFIER DOT IDENTIFIER
literal        ::= INTEGER | STRING | TRUE | FALSE
~~~

This grammar illustrates how the parser recognizes a comparison. It does not yet check whether `order` exists or whether `total` has a numeric type; those tasks belong to name resolution and semantic checking.

### 9.1. Do not put every rule into the lexer

The lexer should focus on recognizing lexical units. Do not let the lexer decide issues that require deeper structure or context.

Examples:

- The lexer recognizes a minus sign as `MINUS`; the parser determines whether it is binary subtraction or unary negation.
- The lexer recognizes `IDENTIFIER`; the name resolver determines whether that identifier is declared.
- The lexer recognizes `INTEGER`; the type checker or runtime determines whether the value fits the target type or domain bounds.
- The lexer recognizes keywords; the parser determines which syntactic positions allow that keyword.

Some DSLs may use a context-sensitive lexer or multiple lexical modes, but that is an intentional design decision and must be clearly documented.

## 10. Context-Sensitive Lexers and Lexical Modes

Not every language can recognize tokens with a single rule set. Some DSLs allow embedding expressions, template strings, or code from another language.

For example, a template DSL might allow expression interpolation inside a string. Text outside the interpolation region is plain text; content inside the delimiters must be parsed as a DSL expression. The lexer can switch between modes:

- Text mode.
- String mode.
- Interpolated expression mode.
- Embedded code or query mode.

Each mode can have different token rules. The lexer must know when to enter a new mode and when to return to the previous mode.

Some DSLs use contextual keywords. For instance, the word `match` is only a keyword inside a pattern-matching construct, but can be used as an identifier in another context. In such cases, the lexer can emit an `IDENTIFIER` token and let the parser interpret it by position, or the lexer can receive state from the parser.

Context-sensitive lexers increase complexity. Use them only when the syntax truly requires it, and write tests for every mode transition point.

## 11. Lexicon and Unicode

If a DSL lets users use Vietnamese or other languages in identifiers and strings, the lexer must clearly specify how Unicode is handled.

Key questions:

- Can an identifier start with a Unicode letter?
- Are Vietnamese diacritics allowed in variable or field names?
- Is it case-sensitive?
- Is Unicode normalized before comparison?
- How are combining marks handled?
- Do error messages display positions in bytes, code points, or UTF-16 code units?

Two visually identical strings can have different Unicode representations: an accented character can be a precomposed code point or a base letter followed by a combining mark. If a DSL uses Unicode names, specify normalization, such as NFC, when processing identifiers.

For string contents, normalization must be weighed against intent. Do not automatically alter string contents if semantics require preserving the exact user input.

## 12. Designing Token Patterns

A good lexical specification balances clarity, extensibility, and predictability.

### 12.1. Example of a simple lexical grammar

~~~text
IDENTIFIER  := [A-Za-z_][A-Za-z0-9_]*
INTEGER     := [0-9]+
DECIMAL     := [0-9]+ "." [0-9]+
WHITESPACE  := [ \t\r\n]+
STRING      := '"' (escaped-char | non-quote-char)* '"'
~~~

This illustrative notation resembles regex, not the exact syntax of every lexer tool. An actual specification must decide escapes, newlines, Unicode, and conflicts between `INTEGER` and `DECIMAL`.

### 12.2. Avoiding unruled overlapping patterns

Suppose `INTEGER` is one or more digits and `DECIMAL` is digits, a dot, digits. The string `12.5` might start with `INTEGER` `12` and then hit a dot if the lexer picks `INTEGER` too early. Longest match or precedence rules must ensure the whole `12.5` is recognized as `DECIMAL`.

Similarly, if a DSL has operators `>` and `>=`, the longer token must take priority. If there are keywords and identifiers, keyword-table lookup after scanning the full identifier must be defined.

### 12.3. Literals with unit suffixes

A physical or financial domain DSL might support literals carrying units:

~~~text
timeout = 250ms
distance = 12km
discount = 15%
~~~

There are two common approaches:

1. The lexer produces `NUMBER` followed by a separate unit token, e.g., `INTEGER(250)`, `IDENTIFIER(ms)`.
2. The lexer recognizes the whole sequence as one suffixed literal token, e.g., `DURATION(250, ms)`.

The second approach is convenient if suffixes are a fixed part of the literal. The first is more flexible if units can be user-defined names. Regardless of the choice, unit conversion and compatibility checks usually belong in semantic or type checking.

### 12.4. Negative signs and negative numbers

`-12` can be defined as a single negative-number token, or two tokens `MINUS` and `INTEGER(12)`. Keeping them separate usually helps the parser handle unary and binary operators uniformly:

~~~text
a - 12
-12
~~~

In both cases, the lexer can emit `MINUS` and `INTEGER(12)`. The parser uses position to decide whether the minus sign is subtraction or negation.

## 13. Token Data Structure

A token object can be modeled as follows:

~~~text
Token {
    kind: TokenKind
    lexeme: String
    literalValue: Optional<Value>
    startOffset: Integer
    endOffset: Integer
    startLine: Integer
    startColumn: Integer
}
~~~

In some implementations, the token does not store the lexeme string, only offsets into the source. That reduces string copying, but requires the original source to remain alive while tokens are used.

Example:

~~~json
{
  "kind": "INTEGER",
  "lexeme": "500000",
  "literalValue": 500000,
  "startLine": 2,
  "startColumn": 24,
  "endLine": 2,
  "endColumn": 30
}
~~~

The JSON above only illustrates one representation. An actual API might use an enum, class, record, or tagged union.

### 13.1. Token kinds are usually represented as an enum

Example list of token kinds:

~~~text
RULE
WHEN
THEN
IDENTIFIER
INTEGER
DECIMAL
STRING
TRUE
FALSE
PLUS
MINUS
STAR
SLASH
EQUAL
EQUAL_EQUAL
GREATER
GREATER_EQUAL
LEFT_PAREN
RIGHT_PAREN
LEFT_BRACE
RIGHT_BRACE
COMMA
DOT
EOF
~~~

An enum helps the parser handle token kinds cleanly. When adding a new token, update the grammar, parser, formatter, error messages, and related tests.

## 14. A Simple Lexer Algorithm

A basic lexer can maintain:

- `source`: source text.
- `start`: starting position of the current lexeme.
- `current`: position currently being read.
- `line` and `column`: current position.
- `tokens`: list of produced tokens.

Pseudocode:

~~~text
function scanTokens(source):
    while not atEnd():
        start = current
        scanToken()

    addToken(EOF)
    return tokens

function scanToken():
    c = advance()

    if isWhitespace(c):
        return

    if isLetter(c) or c == "_":
        scanIdentifierOrKeyword()
        return

    if isDigit(c):
        scanNumber()
        return

    if c == '"':
        scanString()
        return

    if c == ">":
        if match("="):
            addToken(GREATER_EQUAL)
        else:
            addToken(GREATER)
        return

    if c == "{":
        addToken(LEFT_BRACE)
        return

    reportUnexpectedCharacter(c)
~~~

This is illustrative pseudocode. A production lexer needs additional operators, comments, string escapes, decimals, source locations, error recovery, and Unicode rules.

### 14.1. Scanning identifiers and keywords

~~~text
function scanIdentifierOrKeyword():
    while isLetterOrDigit(peek()) or peek() == "_":
        advance()

    text = source[start:current]

    if keywordTable contains text:
        addToken(keywordTable[text])
    else:
        addToken(IDENTIFIER, text)
~~~

The lexer reads the entire identifier first and then checks the keyword table. This ensures a name like `thenValue` is not split into `THEN` and `IDENTIFIER`.

### 14.2. Scanning numbers

~~~text
function scanNumber():
    while isDigit(peek()):
        advance()

    if peek() == "." and isDigit(peekNext()):
        advance()
        while isDigit(peek()):
            advance()
        addToken(DECIMAL, parseDecimal(source[start:current]))
    else:
        addToken(INTEGER, parseInteger(source[start:current]))
~~~

This pseudocode only accepts decimal numbers with digits on both sides of the dot. If the DSL allows `.5` or `5.`, extend the rule and specify how to avoid confusing the dot with property access.

### 14.3. Scanning strings

~~~text
function scanString():
    while not atEnd() and peek() != '"':
        if peek() == "\":
            advance()
            scanEscape()
        else:
            advance()

    if atEnd():
        reportUnterminatedString()
        return

    advance()
    raw = source[start:current]
    value = decodeEscapes(raw)
    addToken(STRING, value)
~~~

Escape handling must match the specification. If the lexer skips the character after a backslash without checking, it may silently accept invalid escapes.

## 15. Testing a Lexer

The lexer should be tested independently of the parser. The goal is to confirm each input produces the exact expected token stream, lexemes, values, and locations, while detecting errors at the right position.

### 15.1. Single-token tests

| Input | Expected result |
|---|---|
| order | IDENTIFIER |
| when | WHEN if it is a keyword |
| 42 | INTEGER(42) |
| 3.14 | DECIMAL(3.14) |
| "hello" | STRING("hello") |
| >= | GREATER_EQUAL |
| { | LEFT_BRACE |
| } | RIGHT_BRACE |

### 15.2. Boundary and precedence tests

Pairs to test:

- `>` and `>=`
- `=` and `==`
- `!` and `!=` if both are supported
- `if` and `iffy`
- `rule` and `ruleName`
- `12` and `12.5`
- `1e3` and `1e` if scientific notation is supported

These tests catch maximal-munch bugs, precedence errors, and keyword-boundary bugs.

### 15.3. Whitespace and comment tests

Test the same expression with a single space, multiple spaces, tabs, newlines, end-of-line comments, and blank lines. If the DSL is whitespace-insensitive, the meaningful token sequence must be identical. If the DSL is indentation- or newline-based, the output must reflect the defined rules.

### 15.4. Literal and escape tests

Test empty strings, strings with escaped quotes, strings with backslashes, multiline strings if supported, unclosed strings, invalid escapes, integers at representation limits, and numbers with invalid unit suffixes.

### 15.5. Source-location tests

Place errors at the start of the file, mid-line, after multiple lines, and next to Unicode characters. Verify that error messages point to the right lexeme, line, and column per the tool's convention.

### 15.6. Property-based testing

With a stable lexer, you can randomly generate valid token sequences and join them with whitespace or comments. If those elements have no syntactic significance, the lexer must yield an equivalent token sequence.

You can additionally check that:

- Every token has a span inside the source.
- Tokens do not overlap improperly.
- A token's lexeme matches the corresponding slice of source.
- The lexer always terminates or reports a controlled error.
- Every input has a deterministic result, without hanging or looping infinitely.

## 16. Lexical Design Decisions That Impact the DSL

### 16.1. Adding keywords can break old code

If a DSL previously allowed users to name a variable `match`, turning `match` into a keyword can keep old code from parsing as before. This is a compatibility change that must be evaluated.

This can be partially avoided using contextual keywords, identifier escaping, or versioning rules. However, each option makes the specification and lexer more complex.

### 16.2. Case sensitivity

If a DSL is case-sensitive, `Order` and `order` are two different lexemes. If it is case-insensitive, the lexer or a later step must normalize comparisons. Decide clearly for both keywords and identifiers.

Do not silently convert the casing of every lexeme if casing can carry meaning in strings or identifier names.

### 16.3. Number separators and regional formats

A DSL used across multiple countries can encounter differences in decimal points and grouping separators. For example, `1,234` can mean different things depending on convention. The DSL specification should pick one stable format or specify locale explicitly; do not let the same source be interpreted differently depending on the host machine.

### 16.4. Tokenizing literals with units

Units like `ms`, `s`, `kg`, or `%` can be treated as literal suffixes or separate identifiers. This decision affects the ability to add custom units, type inference, and conversion checking.

### 16.5. Retaining information for tooling

A lexer built only for execution can discard comments and whitespace. But if the DSL needs a formatter, IDE, meaningful diff, or structural editing, retain trivia, lexemes, and sufficiently detailed source spans.

## 17. Self-Check Exercises

### Exercise 1: Token classification

Given the DSL snippet:

~~~text
when customer.age >= 18 and customer.active == true
~~~

List each lexeme, token kind, and value (if any) in order. Identify which whitespace can be ignored.

### Exercise 2: Distinguishing tokens and lexemes

A file contains two occurrences of the lexeme `order` and one occurrence of the lexeme `customer`. Explain why two `IDENTIFIER` tokens can share the same token kind yet be two distinct token objects at different locations.

### Exercise 3: Longest match

A DSL supports operators `>`, `>=`, `=`, and `==`. Describe how the lexer needs to process `>=` and `==` so it does not produce wrong shorter tokens.

### Exercise 4: Keywords and identifiers

A DSL has the keyword `if`. Determine the token kinds of `if`, `iffy`, and `customer_if` if identifiers allow underscores. Explain why the lexer must read the full identifier before looking up the keyword table.

### Exercise 5: Distinguishing error kinds

Classify the errors in the following inputs into lexical error, syntax error, name resolution error, or type error:

- `set order.total = @`
- `set order.total =`
- `set unknown.total = 10`
- `set order.total = "ten"`

State assumptions about the schema and data types so the answer makes sense.

### Exercise 6: Designing string literals

Propose rules for strings with double quotes, backslashes, newlines, and Unicode. Write three valid examples and two invalid examples, along with the expected tokens or error messages.

### Exercise 7: Designing a small lexer

List the token kinds and patterns needed for a shipping-fee calculation DSL containing variables, numbers, percentages, comparison operators, `AND`/`OR`, parentheses, and `WHEN`/`THEN` keywords. Define precedence rules when patterns overlap.

## Conclusion

A lexeme is the actual character sequence in source; a token is the lexical unit produced by the lexer; a token kind classifies that unit; a pattern describes valid lexemes. The lexer reads text, recognizes keywords, identifiers, literals, operators, and delimiters, and produces a token stream for the parser. Rules such as longest match, keyword precedence, whitespace handling, comments, Unicode, and source locations directly affect how the DSL is interpreted. Clearly distinguishing lexical errors from syntax, type, and business errors makes the pipeline easier to test and error messages more accurate.
