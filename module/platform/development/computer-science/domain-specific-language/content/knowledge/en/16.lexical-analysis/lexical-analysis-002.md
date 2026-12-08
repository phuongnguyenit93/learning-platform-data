# Token Recognition

## 1. What is a Token?

In lexical analysis, a **token** is the smallest syntactic unit that a parser needs to recognize in order to analyze program structure. A token typically represents a group of characters sharing the same role, such as a keyword, variable name, number, string, operator, or delimiter.

For example, consider an expression in a DSL:

~~~text
when order.total >= 1000000 and order.status == "PAID"
~~~

The lexer (lexical analyzer) can recognize this text into tokens:

| Input text (lexeme) | Token kind |
|---|---|
| when | WHEN |
| order | IDENTIFIER |
| . | DOT |
| total | IDENTIFIER |
| >= | GREATER_EQUAL |
| 1000000 | INTEGER_LITERAL |
| and | AND |
| order | IDENTIFIER |
| . | DOT |
| status | IDENTIFIER |
| == | EQUAL_EQUAL |
| "PAID" | STRING_LITERAL |

The parser does not need to process individual characters one by one. It receives a sequence of tokens and uses the grammar to identify conditional expressions, comparisons, and inner components.

A token typically carries at least two pieces of information:

- **Token kind/type:** classifies the role of the unit, e.g., `IDENTIFIER` or `INTEGER_LITERAL`.
- **Lexeme:** the actual character sequence in the source code that forms the token, e.g., `order` or `1000000`.

In some compilers, a token also carries a converted value (literal value), source location, channel, or a reference to a symbol table. For instance, an `INTEGER_LITERAL` token has the lexeme `1000000` and the corresponding integer value.

## 2. Token, Lexeme, and Pattern

These three concepts often appear together but have distinct meanings:

| Concept | Meaning | Example |
|---|---|---|
| Token | The classified unit emitted by the lexer | IDENTIFIER |
| Lexeme | A specific character sequence in the source | orderTotal |
| Pattern | A rule describing the lexemes belonging to a token | A letter or underscore, followed by letters, digits, or underscores |

A single pattern can describe many lexemes. For example, an identifier pattern might be:

~~~regex
[A-Za-z_][A-Za-z0-9_]*
~~~

Under this pattern, `order`, `total_2`, and `_internal` are valid identifiers. The sequence `2total` is invalid because the first character is a digit.

A pattern for unsigned decimal integers might be:

~~~regex
[0-9]+
~~~

It recognizes one or more digits. However, if the DSL supports negative signs, thousand separators, hexadecimal numbers, or type suffixes, the pattern must be expanded according to the specification.

One token kind can have multiple different patterns. For example, `STRING_LITERAL` may allow double-quoted strings, single-quoted strings, or multiline strings. Conversely, a specific lexeme is typically assigned a single token kind within a given lexer context.

## 3. Role of the Lexer in the DSL Processing Pipeline

Lexical analysis is usually the first step after reading source code. General pipeline:

~~~mermaid
flowchart TD
    A["DSL Source Code"] --> B["Lexer / Scanner"]
    B --> C["Token List"]
    C --> D["Parser"]
    D --> E["AST"]
    E --> F["Semantic Analysis"]
    F --> G["Execution or Code Generation"]
~~~

The lexer is responsible for:

1. Reading the character stream from beginning to end.
2. Identifying boundaries between lexemes.
3. Determining the appropriate token kind for each lexeme.
4. Skipping or preserving whitespace, newlines, and comments according to the DSL's policy.
5. Converting literals into typed values when appropriate.
6. Recording source positions so the parser and developer tools can report errors accurately.
7. Detecting characters or character sequences that match no token.

The lexer usually does not decide whether a name like `customer` has been declared or whether two types are compatible. That is the job of the parser and semantic analysis phases. The lexer only determines that `customer` is an identifier according to lexical rules.

Separating the lexer from the parser makes the compiler easier to organize. The parser grammar can describe structure at the token level, while the lexer focuses on character details, escape sequences, and literal formatting.

## 4. Designing a Token Set for a DSL

Before writing a lexer, list the token groups the language needs to support. A declarative or expression-based DSL typically has the following groups:

| Group | Example tokens | Example lexemes |
|---|---|---|
| Keywords | RULE, WHEN, THEN, IMPORT | rule, when, then, import |
| Identifiers | IDENTIFIER | customer, calculateFee |
| Numeric literals | INTEGER_LITERAL, DECIMAL_LITERAL | 42, 19.95 |
| String literals | STRING_LITERAL | "hello" |
| Boolean literals | TRUE, FALSE | true, false |
| Null literals | NULL or NONE | null, none |
| Operators | PLUS, MINUS, EQUAL_EQUAL | +, -, == |
| Multi-character operators | GREATER_EQUAL, ARROW | >=, -> |
| Delimiters | LPAREN, RPAREN, LBRACE, RBRACE | (, ), {, } |
| Punctuation | COMMA, COLON, DOT, SEMICOLON | , : . ; |
| Comments | LINE_COMMENT, BLOCK_COMMENT | # note, /* note */ |
| Whitespace | WHITESPACE, NEWLINE | space, tab, newline |

Not every token is passed to the parser. Whitespace and comments can be skipped by the lexer, or kept on a separate channel for formatters, IDEs, and documentation tools.

### 4.1. Value-carrying tokens vs. structural tokens

Some tokens carry values needed for the AST:

- `INTEGER_LITERAL` holds an integer value.
- `DECIMAL_LITERAL` holds a decimal value.
- `STRING_LITERAL` holds the string after processing escapes.
- `IDENTIFIER` holds the name or a reference to the name slice in the source.

Tokens like `PLUS`, `COMMA`, or `LBRACE` primarily represent structure. They need no separate value beyond their token kind and source position.

Both the lexeme and the decoded value should be preserved when error reporting, source reconstruction, or displaying original content is needed. For example, the source string `"A\nB"` has a lexeme containing two characters, backslash and `n`, whereas the decoded string value contains a single newline character.

## 5. Recognizing Identifiers and Keywords

Identifiers are used to name variables, functions, types, rules, namespaces, or other components. A common rule is:

~~~regex
[A-Za-z_][A-Za-z0-9_]*
~~~

Valid examples: `order`, `order_2`, `_cache`, `calculateTotal`.

Invalid examples under the pattern above: `2order`, `total-price`, `customer.name`. The dot in `customer.name` is usually a `DOT` token between two identifiers, not part of an identifier.

### 5.1. Keywords as reserved identifiers

Words like `rule`, `when`, `then`, `import`, and `namespace` can be keywords. They usually share the same alphabetic form as identifiers but carry special syntactic meaning.

There are two common ways to handle them:

1. The lexer has dedicated rules for each keyword and prioritizes keywords on an exact lexeme match.
2. The lexer always emits `IDENTIFIER`, then looks up the lexeme in a keyword table to change the token kind if it matches a reserved keyword.

Example:

~~~text
rule discount {
    when customer.level == "GOLD"
    then applyDiscount()
}
~~~

Here, `rule`, `when`, and `then` are keywords; `discount`, `customer`, `level`, and `applyDiscount` are identifiers.

Keywords must not be classified by prefix alone. For example, `rulebook` is not the keyword `rule` if the entire lexeme is `rulebook`. The lexer must read the full identifier first and then compare it for an exact match against the keyword table.

### 5.2. Soft keywords

A DSL may have soft keywords: words that carry special meaning only in a certain syntactic context, while still usable as identifiers elsewhere.

For example, `match` might be a keyword when starting a pattern-matching expression, yet be a valid variable name in another DSL context. Soft keywords let a language extend its syntax with less breakage to existing code, though they increase the parser's responsibility because meaning depends on context.

If soft keywords are used, the specification must state clearly where the lexer or parser treats the word as a keyword and when it remains an identifier.

## 6. Recognizing Numbers and Literals

Numeric literals often take multiple forms:

~~~text
42
3.1415
1e6
0xFF
0b1010
~~~

A DSL does not necessarily have to support all of them. Specify precisely:

- Decimal points and thousand separators.
- Exponential notation.
- Binary, octal, or hexadecimal bases.
- Digit separators such as underscores.
- Type suffixes like `L`, `f`, or domain units.
- Whether a negative sign is part of the literal or a separate unary operator.

### 6.1. Negative signs and subtraction operators

In many languages, the minus sign is not part of the number token:

~~~text
total - 5
total * -5
~~~

The lexer can emit a `MINUS` token followed by `INTEGER_LITERAL`. The parser determines that `MINUS` is binary subtraction in the first expression and a unary operator in the second.

This approach keeps the lexer simple and cleanly separates operator syntax. If the lexer folds the minus sign into the literal, recognition can depend on the preceding token and easily cause ambiguity.

### 6.2. Decimal numbers and dots

A lexer needs to distinguish the number `12.5` from the number `12` followed by a property-access dot:

~~~text
12.5
order.total
12.toString()
~~~

Rules must be designed so that a dot belongs to a numeric literal only when followed by a valid fractional part. If the DSL allows trailing dots on numbers or special notations, describe them clearly to avoid inconsistent recognition.

### 6.3. Literals with unit suffixes

Business-domain DSLs may support units:

~~~text
timeout = 30s
distance = 12km
rate = 5%
~~~

`30s` can be treated as a single duration literal token, or the number `30` and identifier `s` can be recognized separately and combined by the parser. The first option is simpler for the parser but requires the lexer to understand units. The second option is more flexible and lets units be resolved through a symbol table, though the grammar must specify how they combine.

For currencies and measurement units, avoid ambiguous implicit conversions. The lexer only recognizes lexemes; checking whether a unit is valid and compatible with an expression belongs to subsequent stages.

## 7. Recognizing Strings and Escape Sequences

Strings are usually enclosed by quotes:

~~~text
"Hello"
'Hello'
"Line 1\nLine 2"
"She said \"OK\""
~~~

The lexer needs to recognize:

- Opening and closing quotes.
- Escape characters.
- Invalid string termination.
- Newline characters if strings do not allow multiple lines.
- Unicode escapes if supported by the DSL.

Example simplified rule for double-quoted strings:

~~~regex
"([^"\\]|\\.)*"
~~~

This rule illustrates a string starting and ending with double quotes, allowing ordinary characters or an escape pair. A production lexer must validate legal escapes according to the specification rather than accepting any character after a backslash.

### 7.1. Decoding escapes

Some common escapes:

| Escape | Value |
|---|---|
| `\n` | Newline |
| `\r` | Carriage return |
| `\t` | Tab |
| `\\` | Backslash |
| `\"` | Double quote |
| `\u0041` | Unicode character for the specified code, if supported by the DSL |

The lexer can preserve the raw lexeme while producing the decoded value. If an escape is invalid, it should report an error at the escape position rather than silently dropping the backslash or substituting an arbitrary character.

### 7.2. Multiline strings and raw strings

A DSL may support multiline strings:

~~~text
"""
This is a report.
It contains multiple lines.
"""
~~~

Or raw strings, in which escapes are not interpreted:

~~~text
r"C:\reports\2026\monthly"
~~~

These forms typically require separate lexical modes or pattern rules. Rules must specify how to handle delimiters appearing inside the content, indentation stripping, and newline normalization.

## 8. Recognizing Operators and Delimiters

A DSL may define single-character and multi-character operators:

~~~text
+  -  *  /  %
=  ==  !=  <  <=  >  >=
&&  ||  !
->  =>  ??
~~~

Common delimiters:

~~~text
( )  { }  [ ]
,  :  ;  .
~~~

The lexer needs to recognize the longest operator when multiple tokens share a prefix. For example, with `>` and `>=`, the input `>=` must be recognized as `GREATER_EQUAL` rather than `GREATER` followed by `EQUAL`.

### 8.1. The longest match rule

The longest match rule (also known as maximal munch) requires the lexer to choose the longest lexeme that can match at the current position.

For example:

~~~text
total >= threshold
~~~

At `>`, the lexer could recognize `GREATER` or `GREATER_EQUAL`. Because `>=` is longer and matches the input, it chooses `GREATER_EQUAL`.

Similarly:

~~~text
count++
value->result
left != right
~~~

If the DSL has `++`, `->`, and `!=`, the lexer must check multi-character tokens first or use an equivalent automaton algorithm to select the longest match.

### 8.2. Tie-breaking when lengths are equal

Two token rules may match the exact same character span. In that case, the DSL needs a precedence policy. For example, a keyword rule and an identifier rule can both match the string `rule`. The lexer usually selects the keyword if the lexeme exactly matches a reserved keyword.

The general rule is usually:

1. Select the longest lexeme.
2. If multiple rules match the same length, apply the documented precedence order.
3. For identifiers, check the keyword table after the full lexeme has been recognized.

Do not rely on arbitrary data structure iteration order or module load order to decide tokens.

## 9. Whitespace, Newlines, and Comments

Whitespace can include spaces, tabs, carriage returns, and newlines. In many DSLs, the lexer skips spaces and tabs because they only separate tokens:

~~~text
let total = price + tax;
~~~

and:

~~~text
let    total=price+tax;
~~~

can produce the same token sequence if the DSL does not use indentation or whitespace to represent structure.

### 9.1. When newlines are significant

Some DSLs use newlines to terminate statements or separate records. In that case, `NEWLINE` must be retained as a token:

~~~text
name = "monthly-report"
retries = 3
enabled = true
~~~

The parser can use `NEWLINE` to find boundaries between declarations. If the lexer drops all whitespace, the parser will no longer have this information.

### 9.2. Indentation-sensitive DSLs

Some languages use indentation levels to represent blocks. The lexer can emit `INDENT` and `DEDENT` when indentation increases or decreases:

~~~text
rule discount:
    when customer.level == "GOLD"
    then applyDiscount()
    otherwise reject()
~~~

In this case, the lexer must track a stack of indentation levels and compare at the start of each line. Tabs and spaces must have a clear policy; if mixed arbitrarily, two visually identical lines could produce different structures.

### 9.3. Comments

Comments are usually skipped or stored on a hidden channel:

~~~text
# Applies only to loyal customers
rule loyal-customer {
    ...
}
~~~

If comments need to be preserved for a formatter or IDE, the lexer can emit comment tokens on a separate channel. If they are only needed to be ignored by the parser, the lexer can skip them after updating line and column positions properly.

## 10. Recognition Order and Ambiguous Cases

A lexer needs consistent rules when multiple tokens can match the same input span.

### 10.1. Keywords vs. identifiers

Given input:

~~~text
when
whenever
~~~

If `when` is a keyword and `whenever` is an identifier, the lexer must recognize the entire identifier before comparing against the keyword table. It must not split `whenever` into the keyword `when` and the remainder `ever`.

### 10.2. Long operators vs. short operators

Given input:

~~~text
<=
<<=
==
===
~~~

If the DSL supports these operators, the lexer must pick the longest valid token. If a sequence is unsupported, such as `===` when only `==` and `=` exist, specify whether the lexer emits `==` then `=` or reports an error directly. This choice affects diagnostic quality and should be consistent.

### 10.3. Numbers vs. identifiers

Given:

~~~text
123abc
~~~

The DSL may treat this as the number `123` followed by the identifier `abc`, or treat the whole thing as an invalid lexeme. Many languages choose to report an error to prevent users from accidentally mistyping literals with suffixes. If the DSL supports suffixes like `10ms`, the lexer must define clear patterns and boundaries.

### 10.4. Dots and literals

Given:

~~~text
3.14
object.value
.5
5.
~~~

The lexer needs to know which numeric forms the DSL allows. If `.5` is a valid decimal, a leading dot may start a number literal. Otherwise, it may be a `DOT` token followed by an integer. These rules must be specified so that the lexer and parser do not interpret them differently.

## 11. Lexical State and Context-Sensitive Lexing

Not all tokens are recognized with a fixed set of patterns applied across the entire file. Some DSLs require the lexer to change state based on context.

For example, inside a string, `//` does not open a comment:

~~~text
url = "https://example.com/rules";
// This is an actual comment
~~~

A lexer can have states:

- `DEFAULT`: recognizes keywords, identifiers, operators, and literals.
- `STRING`: reads string content.
- `STRING_ESCAPE`: processes escape characters.
- `BLOCK_COMMENT`: reads until the comment-closing marker.
- `TEMPLATE`: reads the text portion of a template.
- `INTERPOLATION`: switches back to recognizing expressions inside a template.

Template example:

~~~text
message = "Hello, ${customer.name}!";
~~~

The lexer must transition from `STRING` to `INTERPOLATION` upon hitting the interpolation opener, recognize the expression `customer.name`, and return to `STRING` upon hitting the interpolation closer.

Context-sensitive lexing can make the lexer more complex. Whenever possible, keep most lexical rules independent of semantics. Avoid requiring the lexer to look up types or symbol tables to decide which token a name represents, unless the language genuinely requires a special mechanism.

## 12. Unicode and Character Rules

Modern DSLs often need to support Unicode in strings, comments, and sometimes identifiers. Distinguish between:

- **Character encoding:** how bytes are decoded into characters, typically UTF-8.
- **Code point:** the Unicode scalar/numerical value of an abstract character.
- **Code unit:** the storage unit of an encoding or runtime, e.g., a UTF-16 code unit.
- **Grapheme cluster:** a user-perceived character unit, which may consist of multiple code points.

An identifier might allow Unicode letters:

~~~text
khachHang = loadCustomer();
客户 = loadCustomer();
~~~

If supported, specify which Unicode categories are allowed at the start position and in continuation positions. Avoid using an overly broad rule for all characters because it might accept unwanted punctuation or control characters.

### 12.1. Unicode normalization

Two strings can look identical while having different code point representations. For example, an accented letter can be encoded as a precomposed code point or as a base letter plus a combining mark.

The DSL must decide whether to normalize identifiers, such as to NFC. If it does, normalization must be applied consistently on declarations and references, while preserving or reporting positions in terms of the original source text for accurate diagnostics.

### 12.2. Case sensitivity

A DSL may distinguish uppercase and lowercase:

~~~text
customer
Customer
CUSTOMER
~~~

or treat them as the same identifier. Keywords also need a clear policy. If keywords are case-insensitive, the lexer must normalize when comparing while keeping the original lexeme for display and source preservation.

## 13. Tokens and Source Positions

Each token should carry sufficient position metadata to report errors and support tooling:

| Attribute | Purpose |
|---|---|
| kind | Token type |
| lexeme or source span | Source slice that produced the token |
| start offset | Starting position in the source |
| end offset | Ending position |
| line | Source line |
| column | Source column |
| literal value | Decoded value if the token is a literal |
| channel | Token channel, if the lexer supports channels |

Example of a simple token structure:

~~~java
public record Token(
        TokenKind kind,
        String lexeme,
        Object literalValue,
        int startOffset,
        int endOffset,
        int line,
        int column) {
}
~~~

For large source files, instead of copying the lexeme string for every token, a source span pointing into the original text buffer can be stored. This reduces memory allocations and lets tools retrieve the exact content.

Column can be counted in bytes, code points, UTF-16 code units, or display columns. The specification and tools must agree on the unit. If the editor uses UTF-16 offsets while the lexer uses code points, convert properly when displaying diagnostics.

## 14. Lexical Errors and Recovery

A lexical error occurs when a character or character sequence matches no valid token, or when a token is incomplete.

Examples:

~~~text
let amount = 12@;
let title = "unfinished;
let value = 0xG1;
~~~

Possible errors:

- The `@` character is unsupported at this position.
- The string lacks a closing quote.
- The hexadecimal literal has an invalid digit.

A lexer should report errors with location and relevant lexeme:

~~~text
LEX-001: Unexpected character '@'.
  at pricing.dsl:1:17
  let amount = 12@;
                  ^
~~~

### 14.1. Stop immediately or continue?

There are two common strategies:

- **Fail-fast:** stop at the first lexical error. This is simple and suitable for some compilers or small validation tools.
- **Error recovery:** report the error and skip part of the input to keep looking for further errors. This is useful for IDEs and editors so users get multiple diagnostics in one analysis pass.

A recovery strategy can skip to a newline, delimiter, or the next valid token-start character. However, skipping too much can cause the parser to generate cascading errors. The lexer and parser must coordinate to keep recovery controlled.

### 14.2. Error tokens

Some lexers emit an `ERROR` token instead of only recording a diagnostic. The parser can consume this token and recover at a statement boundary. If this approach is used, specify whether error tokens are allowed to enter the AST or only exist temporarily in the analysis pipeline.

## 15. Lexer Implementation Approaches

There are several ways to build a lexer:

### 15.1. Hand-written lexer

A hand-written lexer uses a loop to read character by character, inspect the current character, and call the corresponding handler function. This suits small DSLs with simple lexical grammars that require fine-grained control.

Pseudocode:

~~~text
while not endOfInput:
    skip spaces and tabs

    if current is newline:
        emit NEWLINE or skip it
    else if starts a comment:
        scan comment
    else if starts a string:
        scan string literal
    else if starts a number:
        scan number literal
    else if starts an identifier:
        scan identifier and classify keyword
    else:
        scan the longest matching operator or delimiter

    if no rule matches:
        report lexical error
~~~

Advantages include easily attaching source locations, handling lexical states, and producing customized diagnostics. The disadvantage is that as the grammar grows, branches and precedence orders can become hard to manage without a clear design.

### 15.2. Lexers automatically generated from a grammar

Tools like ANTLR let you declare tokens in a grammar and generate the lexer:

~~~antlr
lexer grammar RuleLexer;

WHEN        : 'when';
THEN        : 'then';
AND         : 'and';
TRUE        : 'true';
FALSE       : 'false';

GREATER_EQ  : '>=';
EQUAL_EQ    : '==';
GREATER     : '>';
EQUAL       : '=';

INTEGER     : [0-9]+;
IDENTIFIER  : [a-zA-Z_] [a-zA-Z0-9_]*;
STRING      : '"' ( '\\' . | ~["\\\r\n] )* '"';

LINE_COMMENT: '#' ~[\r\n]* -> channel(HIDDEN);
WS          : [ \t\r\n]+ -> skip;
~~~

This is an illustrative grammar. Rule ordering and precedence mechanisms of the lexer tool affect token selection when multiple rules match. In ANTLR, the lexer typically applies the longest-match rule and uses rule order on ties; consult the exact tool version and how modes/channels are used in real grammars.

### 15.3. DFAs and automata

Many lexers are built on regular expressions and automata. A regular expression can be converted into an NFA and then a DFA to recognize patterns efficiently.

For example, an identifier matching the pattern:

~~~regex
[A-Za-z_][A-Za-z0-9_]*
~~~

can be represented by a state machine:

~~~mermaid
stateDiagram-v2
    [*] --> Start
    Start --> Identifier: letter or underscore
    Identifier --> Identifier: letter, digit or underscore
    Identifier --> [*]: other character / accept
~~~

The `Identifier` state is an accepting state. The lexer keeps reading as long as the next character belongs to the allowed set. When encountering another character, it ends the lexeme and leaves that character in the input stream for recognizing the next token.

For multi-pattern tokens, the lexer must combine automata or use a state transition table to find the longest lexeme. This approach scales well for large languages and can be auto-generated from token specifications.

## 16. End-to-End Example: Analyzing a DSL Snippet into Tokens

Consider the program:

~~~text
rule discount {
    when order.total >= 1000000 and order.status == "PAID"
    then applyDiscount(10);
}
~~~

The lexer can emit the following token sequence:

| Order | Token | Lexeme |
|---:|---|---|
| 1 | RULE | rule |
| 2 | IDENTIFIER | discount |
| 3 | LBRACE | { |
| 4 | WHEN | when |
| 5 | IDENTIFIER | order |
| 6 | DOT | . |
| 7 | IDENTIFIER | total |
| 8 | GREATER_EQUAL | >= |
| 9 | INTEGER_LITERAL | 1000000 |
| 10 | AND | and |
| 11 | IDENTIFIER | order |
| 12 | DOT | . |
| 13 | IDENTIFIER | status |
| 14 | EQUAL_EQUAL | == |
| 15 | STRING_LITERAL | "PAID" |
| 16 | THEN | then |
| 17 | IDENTIFIER | applyDiscount |
| 18 | LPAREN | ( |
| 19 | INTEGER_LITERAL | 10 |
| 20 | RPAREN | ) |
| 21 | SEMICOLON | ; |
| 22 | RBRACE | } |

Whitespace and newlines are skipped in this example. The parser takes the token sequence to build the rule, condition, and action structure. Then, semantic analysis steps check whether `order` exists, whether `total` has a numeric type, and whether `applyDiscount` takes an appropriate argument.

This example illustrates the boundary of responsibilities:

- The lexer determines `>=` is a single `GREATER_EQUAL` token.
- The parser determines `GREATER_EQUAL` appears in a comparison expression.
- The type checker confirms both sides have compatible types.
- The runtime evaluates the expression using actual order data.

## 17. Performance and Scalability

Lexers typically read source code sequentially, so they can run very fast. However, certain designs can increase cost:

- Overly complex regexes or heavy backtracking.
- Copying lexeme strings for every token.
- Recomputing line/column from scratch for each token.
- Loading entire large files into memory when streaming can be used.
- Converting Unicode repeatedly.
- Looking up keywords using an ill-suited data structure.

Good practices:

1. Maintain the current offset and update line/column as you advance.
2. Use a keyword table or trie/hash map suited to the number of keywords.
3. Store source spans instead of copying lexemes when memory efficiency matters.
4. Use a linear scanner or DFA for common patterns.
5. Set reasonable limits on string, comment, and literal lengths if the DSL processes untrusted input.
6. Benchmark on realistic files before optimizing.

For IDEs, the lexer may need to operate incrementally (incremental lexing): when the user edits a small region, the tool only re-analyzes the affected portion and whatever downstream portion is needed. This requires stable token positions and the ability to restore lexer state at a point in the file.

## 18. Testing Token Recognition

The lexer should be tested per token kind and on overlapping cases.

### 18.1. Individual token tests

Examples:

~~~text
42          -> INTEGER_LITERAL
3.14        -> DECIMAL_LITERAL
customer_1  -> IDENTIFIER
when        -> WHEN
>=          -> GREATER_EQUAL
"hello"     -> STRING_LITERAL
~~~

### 18.2. Boundary and precedence tests

Pairs such as `>` and `>=`, `=` and `==`, `/` and `//`, and identifiers vs. keywords need tests to verify longest match and tie-breaking rules.

### 18.3. String and comment tests

Test comment markers inside strings, valid and invalid escapes, unclosed strings, unclosed block comments, multiline comments, and newlines inside strings.

### 18.4. Unicode tests

Test non-ASCII characters in strings, comments, and identifiers if allowed by the DSL. Verify offsets and columns in diagnostics when multi-code-unit Unicode characters appear.

### 18.5. Error tests

Test unexpected characters, malformed literals, invalid escapes, and how the lexer recovers to continue recognizing tokens after an error.

A lexer test usually verifies token kind, lexeme, literal value, and source position together. Checking only the sequence of token kinds can miss bugs where the lexer recognizes the right kind but slices the wrong boundary or decodes the wrong value.

## 19. Common Design Mistakes

### Prefix-based keyword recognition

If the lexer splits `whenever` into `WHEN` and `EVER`, the program is misparsed. Recognize the entire identifier and classify keywords by exact match.

### Not applying longest match

Recognizing `>=` as `GREATER` and `EQUAL` forces the parser to handle an invalid structure. Prioritize the longest lexeme.

### Folding minus signs into all numeric literals

This forces the lexer to guess operator context and can create ambiguity. Usually, keep minus as a separate token and handle unary/binary in the parser.

### Losing source positions

If the lexer does not store offsets, lines, and columns, parser or type checker errors cannot point to the right code snippet. Preserve source spans from the start.

### Confusing comments with string content

Looking for comment markers without considering lexical state can cut off URLs or text strings. The lexer must know whether it is inside a string, comment, or default state.

### Using regexes for everything

Regexes work well for local patterns, but are insufficient for all nested structures or complex states. Multiline strings, template interpolation, and nested comments generally need a state machine.

### Leaving Unicode unspecified

If the lexer allows Unicode identifiers without normalization and comparison rules, two visually identical names may be treated as different. Specify encoding, character sets, and normalization policies.

### Ignoring lexical errors

Silently dropping unexpected characters can cause the program to be interpreted differently from what the user wrote. Emit diagnostics and recover using clear rules.

## 20. Process for Designing Token Recognition for a New DSL

When building a lexer, follow this sequence:

1. **List required tokens.** Group keywords, identifiers, literals, operators, delimiters, comments, and whitespace.
2. **Define patterns.** Specify allowed characters, lengths, escapes, suffixes, and limits for each token.
3. **Define precedence.** Specify longest match, tie-breaking, and keyword handling.
4. **Design lexical states.** Decide when string, comment, template, or interpolation states are needed.
5. **Define whitespace rules.** Decide whether newlines and indentation carry meaning.
6. **Define Unicode rules.** Choose encoding, identifier character sets, normalization, and source position units.
7. **Design token representation.** Store kind, lexeme/source span, literal value, and needed source location.
8. **Define errors and recovery.** Choose fail-fast or error recovery, and specify error tokens and diagnostics.
9. **Choose implementation approach.** Hand-written lexer, lexer generator, or DFA depending on complexity.
10. **Write the test suite.** Cover individual tokens, boundaries, ambiguities, Unicode, and errors.

## 21. Conclusion

Token recognition is the step that converts a DSL's character stream into lexically meaningful units for the parser to process. A token typically has a kind, lexeme, literal value, and source position. The lexer must accurately recognize keywords, identifiers, literals, operators, delimiters, comments, and whitespace according to published patterns and precedence rules.

Principles such as longest match, handling keywords after recognizing identifiers, lexical states for strings and comments, preserving source positions, and defining Unicode policies keep analysis consistent. Small DSLs can use hand-written lexers; larger languages can use auto-generated grammars, regexes, and automata.

When designing a DSL, clearly define which token each character group maps to, which cases may be ambiguous, and how the lexer should report errors. A token recognizer with clear rules forms the foundation for the parser, checker, IDE, and downstream development tools.
