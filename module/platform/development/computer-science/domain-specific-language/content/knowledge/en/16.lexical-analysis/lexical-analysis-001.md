# Lexer Pipeline

## 1. The Lexer in a DSL Architecture

A lexer (*lexical analyzer*) is the component that reads source text and splits it into a sequence of lexically meaningful tokens. In a Domain-Specific Language (*DSL*), the lexer is the first step that turns user-entered characters into units that the parser can process.

For example, for a DSL that describes rules:

~~~text
rule "gold-customer" {
    when customer.tier == "GOLD" and order.total >= 1000000
    then discount.percent = 10
}
~~~

The lexer can produce a conceptual token sequence:

~~~text
RULE
STRING("gold-customer")
LBRACE
WHEN
IDENTIFIER("customer")
DOT
IDENTIFIER("tier")
EQUAL_EQUAL
STRING("GOLD")
AND
IDENTIFIER("order")
DOT
IDENTIFIER("total")
GREATER_EQUAL
NUMBER("1000000")
THEN
IDENTIFIER("discount")
DOT
IDENTIFIER("percent")
EQUAL
NUMBER("10")
RBRACE
EOF
~~~

The parser receives these tokens and applies the grammar to determine how they form rules, conditions, and assignments. The lexer does not need to understand that `customer` is a customer or `discount` is a discount; its job is to recognize tokens according to lexical rules.

A common pipeline:

~~~text
Source text
     |
     v
Character reading / encoding decoding
     |
     v
Lexer: token recognition
     |
     v
Token stream + source positions
     |
     v
Parser: apply grammar
     |
     v
CST / Parse tree
     |
     v
AST and semantic analysis
~~~

The boundary between the lexer and the parser must be clear. The lexer recognizes units such as identifiers, numbers, strings, operators, delimiters, and keywords. The parser determines whether those tokens appear in a valid structure. A sequence can be valid tokens and still appear in an invalid syntactic position.

## 2. Inputs and Outputs of a Lexer

### 2.1. Input: source text

The input is usually DSL text read from a file, editor, request, or memory. Before scanning tokens, the system needs to determine:

- File encoding, usually UTF-8 for text-based DSLs.
- How to handle a byte order mark if present.
- Line break rules: LF, CRLF, or CR.
- How Unicode characters are represented.
- Whether tabs, control characters, or non-printable characters are allowed.
- Whether a source file can consist of multiple documents or multiple concatenated sections.

The lexer usually operates on an already decoded character sequence. If the encoding is wrong, errors can occur before the tokenization phase; undecodable bytes should not be reported as if they were an ordinary DSL token.

### 2.2. Output: tokens

A token typically contains the following information:

| Field | Meaning |
|---|---|
| Type / kind | Token type, e.g., IDENTIFIER, NUMBER, PLUS |
| Lexeme / text | Original character sequence forming the token |
| Start offset | Starting character position |
| End offset | Ending position |
| Line / column | Line and column for displaying diagnostics |
| Channel | Token channel, e.g., default or hidden |
| Value | Decoded value, if the token has a literal value |
| Flags | Additional information such as synthetic token or error token |

For example, a number token can retain both the original text and the parsed value:

~~~text
Token {
    type: NUMBER,
    lexeme: "1_000",
    value: 1000,
    startOffset: 12,
    endOffset: 17
}
~~~

Keeping the lexeme is useful when a formatter, editor, or refactoring tool needs to preserve how the user wrote the code. The parsed value is useful for the parser and subsequent stages. Not every token needs a value field; identifiers usually need to keep their original name so that name resolution can be performed during semantic analysis.

### 2.3. EOF and synthetic tokens

The EOF (*end of file*) token marks the end of the input. The parser typically needs this token to confirm that the entire text has been consumed, rather than only parsing an initial prefix.

Some lexers/parsers also have synthetic tokens for error recovery, such as a hypothetically inserted closing brace token. Synthetic tokens need to be flagged so tools can distinguish them from real characters in the source.

## 3. Left-to-Right Scanning Process

A basic lexer scans text from beginning to end. At each position, it determines the next token based on the current character, the following characters, and the lexer state.

General process:

1. Initialize the read position at the start of the file and the initial state.
2. Skip or record whitespace and comments according to policy.
3. Look at the next character to determine which token groups can start at that position.
4. Consume the longest character sequence matching a token rule.
5. Check keywords or classify special tokens if needed.
6. Create a token with its lexeme, value, and source location.
7. Repeat until the end of input.
8. Emit the EOF token.

Simplified pseudocode:

~~~text
function lex(source):
    cursor = 0
    tokens = []

    while not atEnd(source, cursor):
        if isWhitespace(currentChar()):
            consumeWhitespace()
            continue

        if startsComment():
            consumeComment()
            continue

        token = scanNextToken()
        tokens.append(token)

    tokens.append(makeEOF())
    return tokens
~~~

In a real implementation, `scanNextToken` must handle ambiguity, escape sequences, multiline comments, lexer modes, and character errors. Line/column positions must be updated on every character consumption operation.

## 4. Token Recognition and Matching Rules

### 4.1. Token patterns

Each token type has a pattern. For regex-based lexers or lexer generators, patterns are typically described using regular expressions.

For example:

~~~text
IDENTIFIER = [A-Za-z_][A-Za-z0-9_]*
INTEGER    = [0-9]+
WHITESPACE = [ \t\r\n]+
~~~

The patterns above only illustrate ASCII identifiers and simple decimal integers. A DSL may support Unicode, digit separators, decimals, scientific notation, or quoted names with different rules.

### 4.2. Longest match

When multiple patterns can match at the same position, the lexer typically uses the *longest match* rule: selecting the longest valid sequence.

For example, with operator tokens:

~~~text
=    EQUAL
==   EQUAL_EQUAL
>    GREATER
>=   GREATER_EQUAL
!    BANG
!=   NOT_EQUAL
~~~

If the lexer reads the first character `=`, it needs to look at the next character to decide whether the token is `=` or `==`. Similarly, `>=` must be recognized as a single token rather than `>` followed by `=`.

Longest match is also important for identifiers and keywords. If `if` is a keyword, the sequence `ifReady` should normally be a single identifier, not split into the keyword `if` and the identifier `Ready`.

### 4.3. Tie-breaking and rule ordering

Two patterns can match the same number of characters. In that case, the lexer needs precedence rules, usually based on rule order or the lexer generator's policy.

For example, both the keyword `when` and the identifier pattern match the string `when`. This can be resolved by:

- Recognizing an identifier first, then looking it up in a keyword table.
- Placing keyword rules at a higher priority than identifiers.
- Using contextual keywords in the parser if required by the language.

You need to understand the exact precedence rules of the tool being used. Do not assume every lexer generator handles tie-breaking the same way.

### 4.4. Tokens with common prefixes

For operators such as `<`, `<=`, `<<`, and `<<=`, the lexer may need to look ahead multiple characters. A DFA (*Deterministic Finite Automaton*) can represent the state transitions for these common prefixes.

Lookahead does not necessarily make the lexer complex if the patterns are clearly designed. However, if a DSL has many overlapping special sequences, you should document precedence and write tests for each prefix pair.

## 5. Common Token Categories in a DSL

A DSL typically has the following token groups:

| Category | Examples | Notes |
|---|---|---|
| Keyword | rule, when, then, import | Reserved or contextual words |
| Identifier | customer, orderTotal | Variable, property, function, type names |
| Number literal | 42, 10.5 | May include integer, decimal, exponent |
| String literal | "GOLD" | Has escape and string-closing rules |
| Boolean / null | true, false, null | May be keywords or literal tokens |
| Operator | +, ==, >=, and | Used in expressions |
| Delimiter | (, ), {, }, [, ], comma | Structural separators |
| Punctuation | ., :, ; | Dot, colon, terminator |
| Comment | // note, /* note */ | May be skipped or kept as trivia |
| Whitespace | space, tab, newline | May be significant in a DSL |
| EOF | end of input | End of the token stream |

This categorization is a starting point. A configuration DSL may use many delimiter tokens; a workflow DSL may have tokens for arrows and events; a query DSL may have dedicated tokens for table names, wildcards, or parameters.

## 6. Handling Whitespace and Newlines

### 6.1. Syntactically insignificant whitespace

In many languages, spaces and tabs are only used to separate tokens. The lexer skips them:

~~~text
let total = 10
~~~

and:

~~~text
let    total=10
~~~

can produce the same token stream if the DSL does not specify special whitespace rules.

Even when skipped, whitespace positions may still be needed for formatters and diagnostics. If comments or whitespace must be preserved, keep trivia tokens or store the source text separately.

### 6.2. Significant newlines

Some DSLs use newlines to terminate statements or separate elements. In that case, a newline must be emitted as a token, such as `NEWLINE`, instead of being skipped.

~~~text
set customer = "An"
set active = true
~~~

If each line is a statement, the parser can rely on `NEWLINE` to detect boundaries. Rules must specify how to handle blank lines, line continuations with a continuation character, and newlines inside parentheses or brackets.

### 6.3. Semicolon insertion

Some languages automatically insert statement terminators when encountering a newline under certain conditions. If a DSL chooses this approach, the rules must be clearly defined:

- Which newlines terminate a statement?
- Does a newline after an operator continue the expression?
- Are newlines inside parentheses or braces ignored?
- Do end-of-line comments affect it?
- Can multiple statements be written on one line?

Semicolon insertion can make documents cleaner, but it makes the lexer/parser more context-dependent.

## 7. Recognizing Comments and Trivia

Comments usually do not participate in execution semantics, but they are useful for authors and tools.

A DSL may support:

~~~text
// Single-line comment

/*
   Multiline comment
*/
~~~

The lexer needs to know where a comment begins and ends. For multiline comments, it must be decided whether nested comments are supported. If not, a comment-opening marker appearing inside a comment usually does not open a new comment.

There are three common strategies:

1. Drop comments completely from the token stream.
2. Emit comments on a hidden channel so the parser ignores them while tools can still access them.
3. Keep comments and whitespace as trivia attached to tokens or nodes.

If a DSL has inline documentation in the source, a formatter, or refactoring tools, comments should not be dropped before determining those tools' requirements.

## 8. Handling Identifiers and Keywords

### 8.1. Recognizing identifiers

An identifier usually starts with a letter or an underscore, followed by letters, digits, and underscores:

~~~text
IDENTIFIER = [A-Za-z_][A-Za-z0-9_]*
~~~

Valid examples under this rule:

~~~text
customer
_order
order2
discount_rate
~~~

Invalid examples:

~~~text
2order
customer name
order-total
~~~

Names with hyphens or spaces can be supported via quoted identifiers. If Unicode is allowed, use rules based on appropriate Unicode properties rather than arbitrarily extending a few code ranges.

### 8.2. Keyword table

After scanning an identifier, the lexer can look up the lexeme in a keyword table:

~~~text
KEYWORDS = {
    "rule": RULE,
    "when": WHEN,
    "then": THEN,
    "and": AND,
    "or": OR
}
~~~

If the name is in the table, emit a keyword token; otherwise, emit an `IDENTIFIER` token.

This approach lets keywords and identifiers share the same character rules while avoiding the lexer splitting a long name into a keyword plus the remaining part. However, with contextual keywords, the parser may need to decide based on syntactic position rather than the lexer always emitting a keyword token.

### 8.3. Case sensitivity

If the DSL is case-sensitive, `Rule` and `rule` can be two different tokens. If it is case-insensitive, the lexer needs to normalize for keyword lookup, while still potentially preserving the original lexeme for display.

Case policy must be consistent across the lexer, symbol table, imports, and rename tools.

## 9. Handling Literals

### 9.1. Number literals

The lexer needs to define numeric syntax, for example:

~~~text
INTEGER  = [0-9]+
DECIMAL  = [0-9]+ "." [0-9]+
EXPONENT = [0-9]+ ("." [0-9]+)? [eE] [+-]? [0-9]+
~~~

A DSL may support digit separators like `1_000` or unit suffixes like `5s`, `10MB`. When designing, avoid ambiguity between a decimal point and a property-access dot.

You also need to decide whether a negative sign belongs to the number token or is a separate unary minus token. Many lexers emit `-` separately, letting the parser handle negation as a unary operator. This keeps precedence descriptions consistent.

### 9.2. String literals

String literals usually start and end with quotes:

~~~text
"hello"
'hello'
~~~

If escapes are allowed:

~~~text
"line 1\nline 2"
"She said: \"Hello\""
~~~

The lexer must determine:

- Opening and closing quote characters.
- Supported escape sequences.
- Whether newlines are allowed inside strings.
- How to handle unclosed quotes.
- How to handle invalid escapes.
- Whether the token value is the raw lexeme or the decoded string.

It is good practice to store the source span and optionally store both the lexeme and decoded value so error messages and formatters work properly.

### 9.3. Booleans, null, and domain literals

Values like `true`, `false`, and `null` can be emitted as dedicated tokens. A DSL may also have domain literals:

~~~text
100 VND
5 minutes
2026-11-15
~~~

There are two design approaches:

- The lexer recognizes the whole value together with its unit as one specialized token.
- The lexer emits basic tokens and the parser combines them into a domain literal.

The second approach is usually more flexible if units have a rich grammar. Type semantics and unit conversion normally belong to stages after the lexer.

## 10. Lexer State and Lexical Modes

Not every position in the source uses the same set of token rules. A lexer can have states or modes to change how recognition works.

### 10.1. String mode

When encountering a string-opening quote, the lexer switches to string-reading mode until it encounters a valid closing quote. In this mode, symbols like braces or keywords are usually just string content.

For example:

~~~text
message = "if order.total > 0 then"
~~~

The word `if` inside the string must not be emitted as a keyword.

### 10.2. Comment mode

After recognizing a multiline comment opener, the lexer enters comment mode and continues until the closing marker. If the file ends before the comment closes, emit an appropriate diagnostic.

### 10.3. Templates and interpolation

A template DSL may allow embedding expressions inside strings:

~~~text
"Hello, <%= customer.name %>"
~~~

The lexer needs to switch back and forth between text mode and expression mode. In the text part, regular DSL characters are treated as content; inside interpolation, the lexer recognizes tokens according to the expression grammar.

### 10.4. Mode stack

For nested structures, the lexer can use a stack of modes:

~~~text
DEFAULT
  -> STRING
      -> INTERPOLATION
          -> NESTED_STRING
      <- INTERPOLATION
  <- STRING
<- DEFAULT
~~~

A stack helps restore the exact previous mode when a nested construct finishes. Depth should be bounded if untrusted input could create very deep nesting.

## 11. Lookahead and Lexer Algorithms

### 11.1. Lookahead

Lookahead is inspecting one or more upcoming characters without consuming them in order to choose the right token.

For example, with `=`:

- If the next character is not `=`, emit `EQUAL`.
- If the next character is `=`, emit `EQUAL_EQUAL`.

For longer operators like `>>=`, the lexer may need to look ahead multiple characters or use an automaton generated from token patterns.

### 11.2. Finite automata

A lexer can be implemented using finite automata:

- An NFA (*Nondeterministic Finite Automaton*) describes multiple possible state transitions.
- A DFA (*Deterministic Finite Automaton*) has a single unique next state for each state and input character.
- Regular expressions can be converted into automata to scan tokens efficiently.

Lexer generators usually perform most of this work from patterns declared by the designer. For hand-written lexers, a switch on the first character and specialized scan functions can be easier to read for small DSLs.

### 11.3. Hand-written lexer

A hand-written lexer can have the structure:

~~~java
Token nextToken() {
    skipIgnoredInput();

    if (isAtEnd()) {
        return eofToken();
    }

    char c = peek();

    if (isIdentifierStart(c)) return scanIdentifier();
    if (isDigit(c)) return scanNumber();

    return switch (c) {
        case '+' -> single(PLUS);
        case '-' -> single(MINUS);
        case '{' -> single(LBRACE);
        case '}' -> single(RBRACE);
        case '=' -> match('=') ? token(EQUAL_EQUAL) : token(EQUAL);
        case '"' -> scanString();
        default -> errorToken(c);
    };
}
~~~

This is abbreviated Java pseudocode. A real implementation needs to manage offsets, lines/columns, CRLF, Unicode, comments, modes, and diagnostics. Separating `scanIdentifier`, `scanNumber`, and `scanString` keeps each token type's rules easy to understand.

### 11.4. Lexer generators

For large grammars or many modes, a lexer generator can reduce manual code. ANTLR, Flex, and similar tools allow describing token patterns and generating scanning code.

Example simplified ANTLR-style lexer grammar:

~~~antlr
RULE   : 'rule';
WHEN   : 'when';
THEN   : 'then';
AND    : 'and';

EQUAL_EQUAL : '==';
EQUAL       : '=';
GREATER_EQUAL : '>=';
GREATER       : '>';

NUMBER
    : [0-9]+ ('.' [0-9]+)?
    ;

IDENTIFIER
    : [a-zA-Z_] [a-zA-Z_0-9]*
    ;

STRING
    : '"' ('\\' . | ~["\\\r\n])* '"'
    ;

LINE_COMMENT
    : '//' ~[\r\n]* -> skip
    ;

WS
    : [ \t\r\n]+ -> skip
    ;
~~~

This is an illustrative example, not a complete production grammar. In ANTLR, rule order, longest match, and `channel`/`skip` commands affect the token stream; you must follow the rules of the tool version in use.

## 12. Source Locations and Unicode

### 12.1. Offset, line, and column

Every token should have a start and end position. Offsets can be stored in bytes, UTF-16 code units, or Unicode code points, depending on the ecosystem and editor protocol.

If an editor uses UTF-16 while the lexer counts Unicode code points, positions must be converted properly when sending diagnostics. A character outside the BMP may take two UTF-16 code units but one Unicode code point.

### 12.2. Line and column

When consuming a newline, the lexer increments the line counter and resets the column. With CRLF, avoid counting it as two lines. A tab can be counted as one code unit or one tab stop depending on display conventions; the specification and editor integration must agree.

### 12.3. Unicode identifiers

If a DSL supports Unicode identifiers, it should rely on properties such as `XID_Start` and `XID_Continue`, and define a normalization policy. Watch out for homoglyphs and bidirectional text control characters to prevent names that look identical but differ in code points.

The lexer should usually keep the original lexeme. Name normalization for comparison can be done during symbol resolution, according to the published language policy.

## 13. Lexical Error Handling and Recovery

### 13.1. Common errors

- A character not belonging to any token pattern.
- Unterminated string literal.
- Invalid escape sequence.
- Unclosed multiline comment.
- Malformed number literal.
- Identifier exceeding length limit.
- Disallowed control character.
- Token invalid in the current lexical mode.

### 13.2. Diagnostics

A lexical diagnostic should indicate:

- File and error location.
- Offending lexeme or character if safe to display.
- Stable error code.
- Cause.
- Suggested fix if it can be determined reliably.

Example:

~~~text
rules.dsl:7:19: error LEX-STRING-001
Unterminated string literal.
Add a closing double quote before the end of the line.
~~~

Avoid putting full sensitive string data into logs or diagnostics if the source may contain secrets.

### 13.3. Recovery strategy

The lexer can choose to:

- Stop immediately upon encountering a fatal error.
- Skip the offending character and continue scanning.
- Emit an error token so the parser can continue.
- Switch to an appropriate synchronization state, such as end of line or a delimiter.

For a CLI compiler, stopping early may be appropriate. For an editor, continuing to scan is usually more helpful to show multiple errors and keep features like completion working while the user is mid-typing.

Recovery must avoid producing a severely misleading token sequence. If the lexer skips characters, it must emit a diagnostic so users know text was skipped during analysis.

## 14. Token Streams and Parser Integration

The lexer usually supplies a token stream to the parser instead of building the full parse tree. A token stream may support:

- Fetching the next token.
- Looking ahead one or more tokens.
- Buffering read tokens so the parser can backtrack if the algorithm requires it.
- Accessing hidden-channel tokens.
- Marking a position to rewind to.
- Reading source spans and lexemes.

The parser may need token lookahead to choose a production. However, the lexer should not resolve grammar-level decisions itself unless there is a special lexical requirement. For example, the lexer can recognize `IDENTIFIER`, while the parser decides whether that identifier is a variable name, function name, or type name based on position.

Some DSLs have syntax-dependent lexical rules, such as distinguishing type names from variable names or automatically inserting statement terminators. In such cases, clearly document which part belongs to the lexer, which belongs to the parser, or whether a token filter step sits between them.

## 15. Incremental Lexing for Editors

In an editor, users modify text continuously. Re-scanning the entire file after every keystroke can be expensive for large documents.

An incremental lexer only re-scans the affected region and the following portion until the lexical state re-synchronizes. To do this, the system needs to:

- Save lexer state at checkpoints.
- Know which tokens are affected by the edited range.
- Handle edits that invalidate downstream tokens, such as inserting a string-opening quote.
- Update source positions when text length changes.
- Synchronize the token stream with an incremental parser if present.

Tree-sitter provides an incremental parser based on a concrete syntax tree; in that architecture, lexical/syntax analysis and updates are integrated according to the tool's model. Do not assume every traditional lexer supports incremental scanning.

## 16. Performance and Resource Limits

A lexer is usually linear in input size with well-designed patterns, though certain patterns or backtracking strategies can cause abnormally slow behavior.

Points to keep in mind:

- Avoid regexes with catastrophic backtracking on untrusted input.
- Set reasonable limits for string and identifier length if the domain allows.
- Avoid copying substrings too many times; store offsets into the source buffer where possible.
- Consider streaming for large files.
- Limit nesting depth of lexical modes or interpolation.
- Handle empty input and very large inputs.
- Do not log entire sensitive sources on error.
- Measure scan times on representative data and worst-case inputs.

If the lexer is used on a server accepting user-supplied DSLs, time and memory consumption are also part of the attack surface. Limits should be enforced before the parser and runtime begin processing.

## 17. Testing the Lexer

The lexer should be tested independently from the parser. Each test should specify the source text and expected token sequence, including types, lexemes, and positions if positions are part of the contract.

### 17.1. Basic token tests

~~~text
Input:
total = 42

Expected:
IDENTIFIER("total")
EQUAL("=")
NUMBER("42")
EOF
~~~

### 17.2. Longest match tests

~~~text
Input:
a == b >= c != d

Expected:
IDENTIFIER("a")
EQUAL_EQUAL("==")
IDENTIFIER("b")
GREATER_EQUAL(">=")
IDENTIFIER("c")
NOT_EQUAL("!=")
IDENTIFIER("d")
EOF
~~~

### 17.3. Keyword and identifier tests

~~~text
Input:
if ifReady IF

Expected when keywords are case-sensitive:
IF("if")
IDENTIFIER("ifReady")
IDENTIFIER("IF")
EOF
~~~

Results must match the DSL's case sensitivity and keyword policies.

### 17.4. Literal and escape tests

Tests should cover:

- Empty strings.
- Strings with escaped quotes and backslashes.
- Invalid escapes.
- Unclosed strings.
- Integers, decimals, and exponents.
- Numbers with digit separators.
- Values exceeding representation limits.
- Domain literals such as dates, durations, and currencies.

### 17.5. Whitespace, comment, and newline tests

Test spaces, tabs, LF, CRLF, blank lines, end-of-line comments, multiline comments, and unclosed comments. If newlines are significant, verify that `NEWLINE` tokens are emitted properly.

### 17.6. Property-based and fuzz testing

Random strings or grammar-generated strings can be generated to verify that the lexer does not crash, does not loop infinitely, and always advances its read cursor or terminates. Fuzzing is useful for escape sequences, Unicode, nested comments, and unusually long tokens.

Another useful test is ensuring token spans do not overlap improperly and that a token's lexeme matches the corresponding slice of the source.

## 18. Process for Building a DSL Lexer

An implementation process may include:

1. **List tokens:** keywords, identifiers, literals, operators, delimiters, comments, and whitespace.
2. **Write the lexical specification:** define patterns, precedence, longest match, and case sensitivity.
3. **Define encoding and Unicode:** specify decoding, normalization, and source coordinates.
4. **Choose implementation approach:** hand-written lexer or lexer generator based on grammar scale and tooling requirements.
5. **Design lexical modes:** strings, comments, templates, interpolation, and nested structures.
6. **Define the token model:** type, lexeme, value, source span, channel, and flags.
7. **Design errors and recovery:** error codes, locations, continuation strategy, and limits.
8. **Integrate with the parser:** token stream, lookahead, hidden tokens, and EOF.
9. **Integrate with the editor:** trivia, diagnostics, incremental lexing, and position mapping.
10. **Write tests:** basic tokens, common prefixes, literals, Unicode, errors, large inputs, and fuzz cases.
11. **Measure performance:** confirm time and memory fit target document sizes.

A clear lexical specification helps hand-written lexers, lexer generators, and editor tools recognize the exact same language.

## 19. Common Design Mistakes

- **Letting the lexer do the parser's job:** trying to determine full statement structure while scanning characters makes the lexer overly coupled to the grammar.
- **Not applying longest match properly:** the token `>=` gets split into `>` and `=`.
- **Keywords splitting long identifiers:** `ifReady` gets misclassified as `IF` plus `Ready`.
- **Dropping comments too early:** formatters and refactoring tools lose information users need to preserve.
- **Not specifying newlines:** the same document is parsed differently depending on whitespace or operating system.
- **Not preserving source positions:** diagnostics do not point to the right locations.
- **Inconsistent Unicode handling:** the lexer and symbol resolution treat the same name under different rules.
- **Not checking for unclosed strings:** the parser receives a token stream that cannot clearly explain the root error.
- **Using uncontrolled regexes:** unusual inputs can make the lexer drastically slow.
- **Not testing recovery:** a single bad character drops all diagnostics for the rest of the document.

## 20. Conclusion

The lexer pipeline turns DSL text into a token stream that the parser can consume. It comprises reading and decoding the source, scanning characters, applying token patterns, resolving longest match and precedence, handling keywords/literals/comments/whitespace, recording source locations, detecting errors, and supplying tokens to the parser.

A good lexer needs a clear lexical specification, a consistent token model, well-defined Unicode and newline rules, a recovery mechanism suited for CLI or editor use, and a test suite covering both valid and abnormal inputs. When the lexer-parser boundary is properly designed, the parser, semantic analysis, and DSL development tools can rely on a stable and maintainable token stream.
