# Whitespace and Comments

## Role of Whitespace and Comments in DSL Syntax

When designing a domain-specific language (DSL), teams often focus on keywords, expressions, data types, and statement structures. However, whitespace and comments are also part of the overall syntax. They affect how the lexer recognizes tokens, how the parser determines statement boundaries, source readability, error messages, and the overall language experience.

**Whitespace** refers to characters used to separate or lay out content, typically spaces, tabs, newlines, and carriage returns. A **comment** is text placed in source code to explain intent, provide documentation, or leave notes for readers. In many DSLs, comments do not directly participate in execution semantics, though certain comment forms may be consumed by tools as metadata or directives.

A DSL specification should clearly answer:

- Which whitespace characters are accepted?
- Does whitespace serve solely to separate tokens, terminate statements, or define block structure?
- Are multi-line constructs and blank lines allowed everywhere?
- Are tabs treated like spaces or given distinct meaning?
- Are comments single-line, multi-line, or documentation comments?
- Where can comments appear, and can they nest?
- Are comments stripped completely or retained for documentation and tooling?
- Can a formatter modify line breaks and indentation while preserving meaning?

These rules should be settled before implementing the lexer and parser. If each component handles whitespace differently, the same DSL file may be parsed or displayed inconsistently.

## What Is Whitespace?

In source text, whitespace consists of characters that normally do not render as visible symbols when read. Common characters include:

| Character | Name | Common Use |
|---|---|---|
| Space (` `) | Space | Separates keywords, identifiers, literals, and operators |
| Tab (`\t`) | Horizontal tab | Indentation or aligning content |
| LF (`\n`) | Line Feed | Line ending on many modern systems |
| CR (`\r`) | Carriage Return | Commonly paired with LF in CRLF |
| CRLF (`\r\n`) | Windows line ending | Represents a single line break |
| Form feed (`\f`) | Page break | Rare in modern DSLs; document explicitly if accepted |

Unicode defines additional whitespace characters, such as non-breaking spaces. A DSL may accept only ASCII whitespace to avoid confusion, or support a clearly specified Unicode subset. Behavior should never depend arbitrarily on whether a runtime library happens to classify a character as whitespace.

### Whitespace Between Tokens

In most languages, whitespace separates tokens. For example:

```text
WHEN order.total >= 1000000
```

The lexer recognizes `WHEN`, `order`, `.`, `total`, `>=`, and `1000000` via lexical rules and delimiters. Multiple consecutive spaces usually behave identically to a single space:

```text
WHEN    order.total    >=    1000000
```

If the DSL defines inter-token whitespace as insignificant, both forms share identical structure and semantics. A formatter can normalize them to a uniform layout.

However, whitespace may be required to separate two character sequences that would otherwise merge into one token. For instance, `order total` represents two identifiers, whereas `ordertotal` is a single identifier. Similarly, `>=` is one operator, while `> =` may be two separate tokens or a syntax error depending on the grammar.

### Whitespace Inside Literals

Whitespace inside string literals is normally data and must be preserved verbatim:

```text
message = "Payment is waiting for confirmation"
```

The string has single spaces between words. If a lexer or preprocessor blindly strips all whitespace, the value collapses into `Paymentiswaitingforconfirmation`, corrupting data.

Whitespace in numeric, date, or unit literals must be specified separately. For example, a DSL might allow `1000 VND` as a currency literal while disallowing `1 000 VND` if the number grammar does not permit spaces as thousands separators. Designers should never assume all whitespace can be ignored.

### Whitespace Around Operators and Delimiters

A DSL may permit or recommend whitespace around operators to improve readability:

```text
order.total >= minimumTotal
```

Compared with:

```text
order.total>=minimumTotal
```

Both can be equivalent if the lexer recognizes `>=` and the identifiers on either side. The specification should clarify whether spacing is a mandatory syntax rule or merely a formatting convention. Separating those two concerns keeps the parser independent of layout style.

## Two Models for Handling Whitespace

An important design choice is whether whitespace is purely presentational or structurally significant.

### Structurally Insignificant Whitespace

In this model, spaces, tabs, and most newlines are treated as separators or trivia. The parser relies on brackets, keywords, statement terminators, and other tokens to determine structure.

For example:

```text
RULE "VIP discount" WHEN customer.segment IS VIP THEN discount.rate = 10%
```

Can be formatted across multiple lines:

```text
RULE "VIP discount"
WHEN customer.segment IS VIP
THEN discount.rate = 10%
```

If the grammar permits it, both forms express the same rule. This model is easy to reformat, convenient for code generation, and largely insensitive to how authors break lines.

However, the DSL still needs an explicit statement termination rule. Without newlines, `;`, or block boundaries to separate them, the parser may not know where one expression ends.

### Structurally Significant Whitespace

Some DSLs use newlines to terminate statements or indentation levels to define blocks. In that case, whitespace is not merely formatting—it is part of the syntax.

Example of a hypothetical indentation-based DSL:

```text
RULE "VIP discount":
    WHEN customer.segment IS VIP:
        discount.rate = 10%
        shipment.fee = 0
```

When indentation determines block scope, the final line must align properly with the line opening its block. Mis-indenting a line can alter structure or trigger a parse error.

When adopting this model, specify:

- Can tabs and spaces be used interchangeably?
- Is a fixed number of spaces required per level?
- Are mixed tabs and spaces allowed?
- Do blank lines affect current indentation tracking?
- Can comments stand alone inside a block?
- How are multi-line expression continuations recognized?
- On bad indentation, how do error messages indicate line and block level?

Indentation-based models yield clean, concise syntax, yet require the lexer or parser to track line structure. Formatters must also respect indentation relationships rather than re-aligning arbitrarily as in whitespace-insensitive languages.

## Role of Newlines

Newlines are a special case because they can function both as whitespace and as statement separators. Several common design options exist.

### Newlines Purely as Whitespace

In DSLs using explicit statement terminators or braces, newlines act just like spaces:

```text
SET order.priority = "HIGH";
SET shipment.fee = 0;
```

Authors can wrap lines mid-expression if the grammar allows it. The lexer can skip newlines like ordinary whitespace.

### Newlines Terminating Statements

A DSL may treat each line as a statement unless continued via explicit symbols or constructs:

```text
SET order.priority = "HIGH"
SET shipment.fee = 0
```

The lexer may emit `NEWLINE` tokens or the parser may use line boundaries to delimit statements. Define handling for blank lines, trailing comments, and multi-line expressions.

### Newlines Terminate Only Complete Expressions

Some DSLs allow expressions to continue across lines when a construct remains open, such as after an operator or inside parentheses:

```text
WHEN order.total >= minimumTotal
  AND customer.segment IS VIP
THEN shipment.fee = 0
```

The grammar must define exactly which cases allow continuation. Relying solely on lexer heuristics can surprise users when splitting a single-line expression across multiple lines.

## Tabs, Indentation, and Alignment

Tabs are often used for indentation, yet their rendered width varies across editors. One tab may span 2, 4, or 8 columns depending on configuration. In indentation-sensitive DSLs, this discrepancy causes confusion.

### Choosing an Indentation Policy

For DSLs that do not use indentation syntactically, teams can recommend 2 or 4 spaces per level and let a formatter normalize code. Tabs may be accepted as whitespace without counting as structural levels.

For indentation-sensitive DSLs, pick one consistent policy. For example:

- Use spaces only to define indentation levels.
- Each level equals exactly 4 spaces.
- Leading tabs are rejected or normalized according to a published rule.
- Mixing tabs and spaces within the same block is forbidden.
- The formatter always emits canonical indentation.

Exact policies may vary, but avoid cases where a file looks identical in an editor yet parses differently.

### Alignment Is Not Structure

If the DSL does not use indentation syntactically, authors may align `=` signs or values for readability:

```text
name        = "VIP"
discount    = 10%
freeShipping = true
```

Extra internal spaces serve only visual layout. The parser should determine structure from tokens and delimiters, never from alignment column numbers. A formatter can regenerate alignment without affecting semantics.

## Comment Rules in DSLs

Comments help readers grasp a rule's purpose, document business decisions, or record related notes. Comment syntax should be simple, easy to spot, and free of collisions with operators or literals.

### Single-Line Comments

A common style begins comments with `#` or `//` and runs to the end of the line:

```text
# Apply promotion for VIP customers
RULE "VIP discount"
WHEN customer.segment IS VIP
THEN discount.rate = 10%  # Discount rate under current policy
```

If the DSL uses `#`, the lexer can skip from `#` up to the newline. If using `//`, watch for conflicts with division operators or URLs inside literals. Avoid choosing comment markers that users frequently need in expressions unless escaping is clear.

### Multi-Line Comments

Block comments typically begin with an opening marker and end with a closing marker:

```text
/*
  This rule applies to the VIP customer segment.
  Excludes items in clearance campaigns.
*/
RULE "VIP discount"
WHEN customer.segment IS VIP
THEN discount.rate = 10%
```

Multi-line comments are helpful for explaining a block of rules or temporarily commenting out multiple lines. The spec must define whether block comments span lines, whether they nest, and how unclosed comments are handled.

### End-of-Line Comments

Comments can follow a statement:

```text
SET retry.limit = 3  # Maximum retry attempts
```

If newlines terminate statements, the lexer must recognize the comment before consuming the rest of the line. Trailing comments must never swallow the statement terminator or alter how the parser groups preceding tokens.

### Documentation Comments

Some DSLs need structured comments to generate docs or show tooltips in IDEs. For example:

```text
/// Grant free shipping to VIP customers.
/// Condition: order total meets the minimum threshold.
RULE "VIP shipping"
WHEN customer.segment IS VIP
THEN shipment.fee = 0
```

Doc comments can attach to the immediately following declaration. If supported, define which declarations (rules, properties, modules) they attach to, whether blank lines sever attachment, and what content doc tools extract.

### Comments Carrying Tool Directives

Some systems use comments to pass special directives, such as suppressing a warning, marking TODOs, or guiding code generators. Hypothetical example:

```text
// dsl:ignore RULE-UNREACHABLE -- Condition provided from external configuration
RULE "Legacy fallback"
WHEN legacyMode IS true
THEN route = "compatibility"
```

When comments hold machine-readable directives, they are no longer purely freeform text. The spec must define directive syntax, scope, permissions, and how invalid directives are reported. Ordinary comment text that happens to resemble a directive should never accidentally change behavior.

## Can Comments Nest?

Nested comments occur when a block comment encloses another block comment. For example:

```text
/* Outer description
   /* Inner note */
   Continue outer description
*/
```

If the DSL supports nesting, the lexer must track comment depth. Each opener increments depth and each closer decrements it; the comment ends when depth reaches 0. Cap depth or handle deeply nested inputs safely to prevent abnormal resource usage.

If the DSL forbids nesting, a second opener can be treated as plain text inside the comment, or flagged as an error per defined rules. Document this clearly, because users often comment out a block that already contains block comments while debugging.

A simple choice is supporting only single-line comments and non-nested block comments. This is easy to implement, provided users understand how to disable sections containing existing block comments.

## Whitespace and Comments in the Lexer

The lexer converts a character stream into tokens. It must distinguish meaningful tokens from whitespace and comments that are skipped or stored.

### Trivia and Token Streams

Whitespace and comments are collectively referred to as *trivia*: auxiliary information that does not directly participate in semantic structure. A lexer may strip trivia when producing a token stream for the parser, while retaining it if needed by formatters, doc generators, or IDEs.

Example source:

```text
RULE "VIP"  # priority segment
WHEN customer.segment IS VIP
THEN discount.rate = 10%
```

The parser's token stream might include only `RULE`, string `"VIP"`, `WHEN`, the expression tokens, and `THEN`. The `# priority segment` comment and whitespace can be stored as trivia attached to adjacent tokens or source spans.

### Comments Must Not Merge Adjacent Tokens

When stripping comments, the lexer or preprocessor must preserve token boundaries. For example:

```text
customer/* note */segment
```

If a comment were deleted into an empty string, the result would collapse into `customersegment`, a completely different identifier. Safe handling treats comments as separators equivalent to whitespace, or handles comments inside the lexer while keeping surrounding tokens distinct.

The spec should state whether comments may appear between any two tokens or only at token boundaries. For typical DSLs, allowing comments anywhere whitespace is allowed is easiest to use.

### Recognition Order for Comments and String Literals

Comment markers can appear inside strings. For example:

```text
url = "https://service.example/api"
message = "Use // to start a comment in this example"
```

The lexer must tokenize string literals per string rules so `//` or `/*` inside strings is not misread as starting a comment. Likewise, escaped quotes and raw strings must be handled accurately before checking for comment markers.

Never implement comments by running a blind text search-and-replace from `//` to end-of-line without understanding string states. Doing so corrupts URLs, text payloads, and expressions containing similar characters.

## Retaining Comments in AST, CST, and Tooling

Comments rarely affect execution outcomes, yet hold real value for readers and developer tools. Whether to retain them depends on the DSL's goals.

### Discarding Comments After Parsing

For a simple configuration DSL that only loads data, the lexer can drop comments before parsing. This keeps the AST compact and lowers memory usage. However, tools cannot reconstruct comments when reformatting or writing back to files.

### Retaining Comments as Trivia

A common pattern stores comments and whitespace in auxiliary structures attached to the nearest token or node. The parser still operates on semantic tokens, while formatters and IDEs read trivia to display or rewrite source.

### Using a Concrete Syntax Tree

A Concrete Syntax Tree (CST) preserves syntactic details such as brackets, delimiters, comments, and whitespace. From a CST, the system can derive a leaner AST for semantic analysis.

This architecture benefits IDEs, refactoring tools, formatters, and source editors because it preserves fidelity to original source text. In exchange, a CST is larger and more complex than an AST.

### Attaching Doc Comments to Declarations

When doc comments attach to rules or modules, the frontend must define binding rules. A common convention attaches contiguous doc-comment lines immediately preceding a declaration with no blank line between them. Another approach uses dedicated annotations or metadata.

Avoid ambiguous nearest-neighbor guessing. If a comment sits between two declarations or after a block, tools must know unambiguously which declaration it documents.

## Formatting Rules and Writing Style

A syntax specification defines what is valid; a style guide defines recommended formatting. Keep these two layers distinct.

For example, the parser may accept both forms:

```text
WHEN order.total>=minimumTotal AND customer.segment IS VIP
```

```text
WHEN order.total >= minimumTotal
  AND customer.segment IS VIP
```

The style guide may recommend spaces around operators, one condition per line for long expressions, and fixed indentation. An automated formatter can normalize expressions to the canonical form.

A style guide typically covers:

- Spaces per indentation level.
- Line-break placement in long expressions.
- Spacing around operators and after commas.
- Placement of opening and closing brackets.
- Casing for keywords, identifiers, and literals.
- Placement of standalone and trailing comments.
- Recommended line-length limits if needed.
- Grouping of rules, declarations, and configuration sections.

A formatter should be stable and idempotent: running it repeatedly on already formatted source makes no further changes. For indentation-sensitive DSLs, the formatter must preserve block structure rather than aligning purely for aesthetics.

## Impact on the Parser and Grammar

Lexers normally process most whitespace and comments before the parser receives tokens. However, if newlines or indentation carry meaning, the parser must receive that information.

### Ignoring Ordinary Whitespace

A lexer can skip spaces and tabs between tokens while preserving newlines if newlines terminate statements. For instance, a grammar might describe:

```ebnf
program      = { statement, NEWLINE } ;
statement    = assignment | ruleDeclaration ;
assignment   = identifier, "=", expression ;
```

This is illustrative EBNF. If newlines are insignificant, `NEWLINE` drops out of the grammar and another delimiter must mark statement boundaries.

### Indentation-Sensitive Lexers

For indentation-based DSLs, a lexer can emit `INDENT` and `DEDENT` tokens as indentation grows or shrinks. The parser then handles them just like block opening and closing delimiters.

For example:

```text
RULE "VIP":
    WHEN customer.segment IS VIP:
        discount.rate = 10%
    ELSE:
        discount.rate = 0%
```

Conceptual token stream:

```text
RULE STRING COLON NEWLINE
INDENT
WHEN ... COLON NEWLINE
INDENT
IDENTIFIER DOT IDENTIFIER ASSIGN NUMBER NEWLINE
DEDENT
ELSE COLON NEWLINE
INDENT
IDENTIFIER DOT IDENTIFIER ASSIGN NUMBER NEWLINE
DEDENT
DEDENT
```

Exact token details depend on the lexer and grammar. Handle blank lines, leading comments, line continuations, and end-of-file carefully so spurious `INDENT` or `DEDENT` tokens are never emitted.

### Comments in the Grammar

Ordinary comments usually do not appear in the grammar as semantic constructs. The lexer recognizes and either skips them or saves them as trivia. Doc comments or directive comments, if supported, may be emitted as dedicated tokens or metadata for the parser and downstream stages.

Make sure to define which comment kinds influence the AST or tooling. If all comments are stripped before parsing, later passes cannot recover doc comments or directives from source unless the lexer stored them elsewhere.

## Unicode and Confusable Characters

Unicode whitespace can introduce differences invisible to the naked eye. For instance, a normal space and a non-breaking space look identical yet have distinct code points. Zero-width characters are invisible altogether yet often sneak into text copied from the web or documents.

A DSL must decide:

- Which code points count as whitespace.
- Whether control characters or zero-width characters are rejected.
- Whether Unicode normalization (e.g., NFC) applies to identifiers or only literals.
- How invalid characters are displayed in diagnostics.
- Whether a formatter normalizes Unicode whitespace to canonical spaces.

Do not silently normalize content inside string literals, as those characters may be meaningful data. Keep identifier normalization rules distinct from string literal rules.

## Interaction Between Comments, Preprocessing, and Directives

A DSL may include a preprocessor handling `include`, macros, or environment conditionals. If comments are stripped before preprocessing, directives inside comments lose effect. If a preprocessor transforms raw text before the lexer understands strings, it may inadvertently alter literal contents.

Thus, establish an explicit stage order:

1. Detect encoding and normalize source headers if permitted.
2. Recognize string literals, comments, and directives per lexical rules.
3. Process directives or includes in proper context.
4. Preserve source maps and token boundaries after transformations.
5. Pass tokens to the parser and subsequent analysis passes.

Exact order varies by design. For instance, directives may be regular syntactic tokens handled by the parser rather than a separate preprocessor pass. Avoid naive string-replacement passes that do not distinguish comments, strings, and tokens.

Comments may also contain directives for formatters or linters. Specify which tools read them and whether they affect build outcomes. A `TODO` comment is usually just a note; an `ignore` directive changes static checking results. Both need clear policies and scopes.

## Example Design of Whitespace and Comment Rules for a DSL

Suppose we are building a DSL to declare order rules. A compact specification might choose:

- Spaces and tabs between tokens are insignificant.
- Newlines terminate statements at top level.
- Expressions can continue across lines after logical operators or inside unclosed parentheses.
- Indentation is purely cosmetic and does not define block scope.
- Single-line comments begin with `#` and run to the end of the line.
- Block comments use `/* ... */` and do not support nesting.
- Doc comments begin with `///` and attach to the following declaration if no blank line intervenes.
- Comments are retained in trivia for formatters and IDEs.
- String literals preserve all internal whitespace verbatim.

For example:

```text
/// Free shipping for qualifying VIP customers.
RULE "VIP shipping"
WHEN order.total >= 1000000 VND
  AND customer.segment IS VIP
THEN shipment.fee = 0 VND  # Excludes oversized items
```

Another version might place the entire rule on one line or indent differently. Since the grammar ignores indentation, both layouts share the same meaning. The doc comment stays attached to the rule, and the trailing comment explains the action.

Abbreviated example grammar:

```ebnf
program          = { docComment | statement | NEWLINE } ;
docComment       = DOC_COMMENT, NEWLINE ;
statement        = ruleDeclaration ;
ruleDeclaration  = "RULE", STRING, NEWLINE,
                   "WHEN", expression, NEWLINE,
                   "THEN", action, NEWLINE ;
```

The grammar above illustrates only top-level structure. The lexer discards ordinary whitespace and normal comments while emitting doc comments as tokens or metadata. Real grammars must add continuation rules, trailing comments, and multi-line expressions.

## Error Messages Related to Whitespace and Comments

Whitespace errors are hard to see because offending characters may be invisible or look like valid characters. Diagnostics should name the character and location clearly.

Example message:

```text
rules.dsl:8:1: error DSL-LEX-012
Unexpected indentation: expected 4 spaces, found a tab.
Replace the tab with spaces or run the DSL formatter.
```

Or:

```text
rules.dsl:14:1: error DSL-LEX-021
Unterminated block comment. Expected '*/' before end of file.
```

If a disallowed Unicode character appears, tools can display its character name or code point so users can spot it. For unclosed comments, diagnostics should point to the comment opener and optionally note end-of-file.

For indentation-sensitive DSLs, indentation errors should state the current level and expected level instead of merely reporting "syntax error." If tabs and spaces are mixed, messages should help users locate the invisible characters.

## Testing Whitespace and Comments

Whitespace and comment rules need lexer, parser, formatter, and integration tests. Never rely solely on clean, single-space happy-path inputs.

### Formatting Equivalence Tests

If whitespace is structurally insignificant, create layout variants of the same program and verify they produce identical ASTs or outcomes:

```text
WHEN order.total >= 1000 AND customer.active
```

```text
WHEN    order.total>=1000
    AND customer.active
```

```text
WHEN order.total >= 1000
AND customer.active
```

Only variants permitted by the grammar should be treated as equivalent. If newlines terminate statements, the third example may be invalid, and that behavior must be tested explicitly.

### Literal and Token Boundary Tests

Test spaces inside strings, numbers, identifiers, comments between tokens, and comment markers inside strings:

```text
message = "A  B"
url = "https://service.example/path"
name = customer/* note */segment
```

Verify the string keeps both spaces between `A` and `B`, `//` in the URL does not start a comment, and a comment between two tokens does not fuse them into one token.

### Comment Tests

Cover leading comments, trailing comments, multi-line block comments, empty comments, unclosed comments, comment markers inside strings, and nested comments if supported.

If doc comments exist, verify attachment to declarations, handling of blank lines, and behavior across consecutive comment lines.

### Line Ending and Unicode Tests

Run identical inputs with LF and CRLF if both are supported. Test BOMs, tabs, Unicode spaces, zero-width characters, and error positions following multi-byte characters. Ensure line/column coordinates stay consistent across editors and diagnostics.

### Formatter Tests

Verify the formatter preserves semantics, keeps comments in the right places, and leaves string literals untouched. For indentation-sensitive DSLs, verify block relationships remain unchanged. Running the formatter a second time on already formatted output must yield zero changes.

## Practical Design Principles

When establishing whitespace and comment rules, prioritize consistency and predictability. Useful principles include:

1. **Separate syntax from style:** make whitespace syntactically significant only when it genuinely clarifies the language model.
2. **Keep rules simple:** minimize special cases for tabs, line continuations, and comments.
3. **Preserve literal content:** never apply blind whitespace stripping or normalization.
4. **Preserve token boundaries:** comments and source transformations must maintain necessary separation.
5. **Preserve source locations:** errors after preprocessing must trace back to original files and positions.
6. **Separate normal comments from directives:** only specially marked comments should act as tool directives.
7. **Support a formatter:** provide a canonical style so teams can share and review code smoothly.
8. **Test invisible characters:** test tabs, Unicode whitespace, line endings, and comment markers in strings explicitly.
9. **Document behavior:** users need to know whether comments are kept, stripped, or exported as docs, and where whitespace matters.

A readable DSL does not need to accept every kind of Unicode whitespace or comment syntax. What matters is choosing rules deliberately, documenting them clearly, and enforcing them consistently across tools.

## Conclusion

Whitespace and comments are essential parts of overall DSL syntax. Whitespace may serve purely to separate and lay out code, or carry structural meaning through newlines and indentation. Comments may be plain notes, declaration docs, or tool directives; each kind requires explicit rules.

The lexer and parser must handle token boundaries, string literals, comments, and newlines accurately. The frontend should preserve trivia, source locations, and source maps whenever needed for diagnostics, formatters, and IDEs. A clear specification paired with thorough tests for whitespace, comments, Unicode, and formatting keeps a DSL consistent, readable, and maintainable.
