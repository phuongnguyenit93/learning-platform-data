# Lexer Modes in DSL Lexical Analysis

## Learning Objectives

After this lesson, learners can:

- Explain lexer modes and why a lexer needs multiple lexical modes.
- Distinguish lexical modes from internal scanner states and parser syntactic contexts.
- Describe how a lexer switches between modes when encountering delimiters or special constructs.
- Design dedicated modes for plain text, strings, comments, expression interpolation, and embedded languages.
- Understand how to use a mode stack to handle nested structures.
- Define the boundary between handling with lexer modes and handling with the parser.
- Design error recovery rules, preserve source positions, and test mode transitions.

## 1. What is a Lexer Mode?

A lexer (lexical analyzer) reads source text and divides it into tokens such as keywords, identifiers, literals, operators, and delimiters. For simple languages, a single set of lexical rules may suffice. However, many DSLs have regions of text where the exact same character carries different meanings depending on position.

For example, curly braces in a DSL might denote a statement block:

~~~text
rule "free_shipping" {
    when order.total > 500000
    then order.shippingFee = 0
}
~~~

Meanwhile, curly braces inside a template string might simply be text characters or open an interpolation region:

~~~text
message "Order {order.id} is ready"
~~~

If the lexer applies the exact same rule set everywhere, it could mistake braces inside a string for structural braces of the DSL. One solution is to let the lexer know what kind of region it is currently reading.

A **lexer mode** is a set of token recognition rules active at a given point in time. The lexer only applies the rules belonging to the current mode. When encountering a mode-switch trigger, it transitions to another rule set and can later return to the previous mode.

For example, a template DSL might have the modes:

- `DEFAULT`: reads keywords, identifiers, operators, and DSL structure.
- `STRING`: reads string content, escapes, and the string terminator.
- `INTERPOLATION`: reads a DSL expression inside an interpolation region.
- `COMMENT`: reads comment content until reaching the end marker.

Lexer modes clearly specify that the same character can be handled differently in different lexical contexts.

## 2. Why Multiple Lexical Modes Are Needed

A lexer mode is useful when how tokens are recognized depends on the region the lexer is reading. Common situations include:

### 2.1. Strings and text content

In DSL code, a double quote opens a string literal. Inside the string, words like `if`, `when`, or `order` are normally text, not DSL keywords or identifiers.

~~~text
when order.status == "when"
~~~

The first `when` is a keyword; the `when` inside quotes is string content. The `STRING` mode lets the lexer read the interior of the quotes under string rules, without applying keyword rules.

### 2.2. Expression interpolation

A template DSL may allow embedding expressions inside strings:

~~~text
message "Hello, ${customer.name}!"
~~~

The lexer needs to read `Hello, ` and `!` as text, but `customer.name` as a DSL expression. It must switch from `STRING` to `INTERPOLATION` at the interpolation opener and return to `STRING` when the expression ends.

### 2.3. Comments

In `DEFAULT`, `#` might start a comment:

~~~text
# Applies only to domestic orders
when order.destination == "domestic"
~~~

After `#`, keywords and operators are no longer classified as executable code. A `COMMENT` mode can consume everything until the end of the line.

### 2.4. Embedded languages

A DSL might embed SQL, regexes, formatting expressions, or another language snippet. Embedded regions require separate token rules because their syntax differs from the host DSL.

~~~text
query {
    sql """
        select id, total
        from orders
        where status = 'PAID'
    """
}
~~~

Inside the SQL region, `select` or `where` should not be recognized as host DSL keywords. An `SQL` mode can manage SQL keywords, strings, and comment markers.

### 2.5. Indentation-based syntax or special regions

Some DSLs use multiline text regions, code blocks, embedded documents, or heredoc-style syntax. The lexer may need to remember closing delimiters or indentation levels to know when to leave that region.

### 2.6. Contextual keywords

A word may be a keyword in one position yet a regular name in another. Lexer modes can solve certain cases, though they are not always the best approach. If classification depends on deep syntactic structure, the parser or name resolution step is usually a better fit.

## 3. How Do Modes, States, and Contexts Differ?

These three concepts are related but not identical.

| Concept | Meaning | Example |
|---|---|---|
| Lexer mode | The active set of token rules | DEFAULT, STRING, COMMENT |
| Lexer state | Internal information remembered by the scanner | Currently after an escape sign, current line number |
| Parser context | Current structural position in the grammar | Parsing function arguments or a rule body |

A mode usually determines which kinds of tokens can be recognized. State can track details during recognition, such as whether a string uses single or double quotes, or which delimiter a multiline region is waiting for.

Parser context describes the syntactic structure the parser is processing. The lexer does not necessarily need to know that entire structure. Maintaining this boundary keeps the lexer from becoming a second parser.

For example, the lexer can know it is in `STRING` mode. It does not need to know whether that string is an argument to `message`, a `title` property, or an item in a list. The parser determines the syntactic role of the `STRING` token afterward.

## 4. Mode Transition Models

A lexer normally reads source from left to right. Upon encountering a special token, the lexer can transition to another mode. Upon encountering a closing marker, it returns to the previous mode or transitions to a specified mode.

A simple model:

~~~text
              opening quote
    +------------------------------+
    |                              v
+---------+                    +---------+
| DEFAULT |                    | STRING  |
+---------+                    +---------+
    ^                              |
    +------------------------------+
              closing quote
~~~

A lexer may support operations such as:

- **Switch mode:** replace the current mode with a new mode.
- **Push mode:** save the current mode onto a stack and transition to a new mode.
- **Pop mode:** retrieve the previous mode from the stack and return to it.
- **Skip:** discard the current token, typically used for whitespace or comments not passed to the parser.
- **Emit token:** create a token and send it to the output stream.
- **More:** continue reading to merge the current match with the next into a single complete token, if the tool supports this behavior.

Exact operation names and syntax depend on the lexer library. What matters is understanding the state transition semantics and ensuring every entry path into a mode has a valid exit path.

### 4.1. Switch mode

Switch mode replaces the current mode with a new mode. This works well when the lexer knows the next mode with certainty and does not need to return to an arbitrary prior mode.

For instance, after the opening marker of a raw text block, the lexer switches to `RAW_TEXT`. Upon encountering the block closer, it switches straight back to `DEFAULT`.

### 4.2. Push and pop mode

Push/pop is appropriate when a region can be nested inside another region and the lexer needs to return to the exact mode it temporarily left.

Example:

~~~text
message "Hello ${format(customer.name, "upper")}!"
~~~

The lexer can traverse:

1. `DEFAULT` reads the keyword `message`.
2. Hits a quote, pushes `DEFAULT` and enters `STRING`.
3. Hits the interpolation opener, pushes `STRING` and enters `INTERPOLATION`.
4. Inside the expression, the function call contains a nested string, so the lexer pushes `INTERPOLATION` and enters `STRING`.
5. When the nested string closes, pops to return to `INTERPOLATION`.
6. When the interpolation closer is recognized, pops to return to the outer `STRING`.
7. When the outer string closes, pops to return to `DEFAULT`.

A stack lets the lexer return to the exact lexical context, rather than keeping only a single mode variable.

### 4.3. When is a single mode variable enough?

If the language does not allow nested constructs and every mode transition always ends with a fixed transition back, a single mode variable may suffice. A stack is only necessary when multiple paused modes must be remembered.

Do not add a mode stack if the syntax does not need one. A simpler structure is easier to test and understand.

## 5. Example: DEFAULT and STRING Modes

Suppose a DSL has the syntax:

~~~text
rule "welcome" {
    message = "Hello, customer"
}
~~~

In `DEFAULT`:

- `rule` is a `RULE` token.
- `welcome` is not read in `DEFAULT` because it is inside a string.
- `{` is `LEFT_BRACE`.
- `message` is `IDENTIFIER`.
- `=` is `EQUAL`.
- the opening quote starts `STRING`.

In `STRING`:

- `Hello, customer` is read as string content.
- the closing quote ends the literal.
- keywords such as `rule`, `when`, `then`, if appearing inside the string, are plain text.

A resulting token sequence can be:

~~~text
RULE
STRING("welcome")
LEFT_BRACE
IDENTIFIER("message")
EQUAL
STRING("Hello, customer")
RIGHT_BRACE
EOF
~~~

A lexer design can implement this in two ways:

1. Read the entire string inside a specialized `scanString` function, while conceptually treating the lexer as handling a `STRING` token.
2. Transition to a `STRING` mode with dedicated rules for regular characters, escapes, and closing quotes.

The second approach is often helpful when strings have many features such as interpolation, raw text, or multiple delimiter types.

## 6. Escape Sequences in String Mode

Strings often allow representing special characters via escape sequences.

~~~text
message "Line one\nLine two"
message "A quote: \" and a slash: \\"
~~~

In this example, the lexer needs to distinguish:

- A quote that terminates the string.
- An escaped quote belonging to the content.
- A backslash initiating an escape.
- The character `n` representing a newline if defined that way by the DSL.

A design typically has these rules in `STRING`:

| Encountered input | Action |
|---|---|
| Closing quote | End string, pop or switch to previous mode |
| Backslash | Transition to escape handling |
| Regular character | Append to string content |
| Disallowed newline | Report unclosed string or invalid newline error |
| End of file before closing quote | Report unterminated string error |

A substate `ESCAPE` can be used instead of a full mode if only a single character after the backslash needs handling. If escapes have complex syntax, a separate mode can be clearer.

### 6.1. Valid and invalid escapes

The DSL needs to define its list of escapes:

~~~text
\"  double quote
\\  backslash
\n  newline
\r  carriage return
\t  tab
\uXXXX  Unicode character, if supported
~~~

For example, if `\q` is undefined, the lexer should report an error at that escape. Do not silently strip the backslash and keep `q`, as that can hide typos.

### 6.2. Raw strings

Raw strings may skip interpreting escapes:

~~~text
path = r"C:\\temp\\orders"
~~~

One implementation recognizes the `r` prefix before the quote and transitions to `RAW_STRING`. In this mode, backslashes are ordinary characters; the closing delimiter must still be recognized according to delimiter rules.

If a DSL has multiple string types, clearly specify the prefixes, delimiters, and how to escape delimiters in each type.

## 7. Expression Interpolation in Strings

Interpolation allows inserting computed values into text. This is a classic case requiring multiple lexer modes.

Example:

~~~text
message "Order ${order.id} belongs to ${customer.name}"
~~~

The token stream can be modeled as:

~~~text
STRING_START
STRING_TEXT("Order ")
INTERPOLATION_START
IDENTIFIER(order)
DOT
IDENTIFIER(id)
INTERPOLATION_END
STRING_TEXT(" belongs to ")
INTERPOLATION_START
IDENTIFIER(customer)
DOT
IDENTIFIER(name)
INTERPOLATION_END
STRING_END
~~~

Exact token names depend on the design. Some lexers assemble the entire string into one structured token; others produce multiple tokens so the parser builds an AST consisting of text segments and expressions.

### 7.1. Mode transition steps

A simple flow:

1. `DEFAULT` encounters an opening quote and pushes `STRING`.
2. `STRING` reads text until encountering the interpolation opener.
3. The lexer emits `STRING_TEXT` for the text read so far.
4. The lexer pushes `STRING` and transitions to `INTERPOLATION`.
5. `INTERPOLATION` uses the DSL expression token set.
6. Upon encountering the interpolation closing delimiter at the matching nesting level, the lexer pops back to `STRING`.
7. `STRING` continues reading text.
8. The final quote ends the string and pops back to `DEFAULT`.

### 7.2. Why not use the same rules throughout the string?

In `STRING`, the `+` character may just be text. In `INTERPOLATION`, `+` may be the addition operator. Likewise, a dot may be a literal character in text or a property-access operator. The mode determines which rule set applies.

### 7.3. Interpolation closing delimiters and nested braces

Suppose the interpolation opener is `${` and the closer is `}`. Inside the expression there may be a block or object literal:

~~~text
message "Result: ${render({ name: customer.name })}"
~~~

If the lexer ends interpolation at the very first `}`, it will mistake the closing brace of the object literal for the interpolation closer. Several solutions exist:

- Track brace depth inside `INTERPOLATION` mode.
- Use the parser or an expression scanner to locate the outermost closing brace.
- Choose a different interpolation delimiter that conflicts less with expression syntax.

When encountering `{` inside the expression, increment nesting depth; when encountering `}`, decrement depth if depth is greater than 0. Only when depth equals 0 is `}` treated as `INTERPOLATION_END`.

### 7.4. Nested strings inside expressions

An interpolated expression may contain string literals:

~~~text
message "Customer: ${format(customer.name, "upper")}"
~~~

If the quotes inside the expression match the outer string's quote style, the lexer must know it is in `INTERPOLATION`. Then, the quote opens a child `STRING` for the expression, and the closing quote of that child `STRING` does not terminate the outer string.

This is why push/pop modes are useful: after the child string finishes, the lexer returns properly to `INTERPOLATION` rather than mistakenly returning to the outer `STRING`.

## 8. Comment Modes

Comments are usually ignored when constructing the AST, yet the lexer still needs to recognize them accurately.

### 8.1. Single-line comments

Suppose `#` opens a comment until the end of the line:

~~~text
# Free shipping for large orders
when order.total >= 500000 then order.shipping_fee = 0
~~~

`DEFAULT` recognizes `#` and transitions to `LINE_COMMENT`. This mode reads until a newline or EOF, then returns to `DEFAULT`.

If comments are not needed by the parser, the lexer can skip the tokens. If comments must be retained for a formatter or editor, the lexer can emit `COMMENT` tokens on a separate channel or store them as trivia.

### 8.2. Multiline comments

Suppose comments start with `/*` and end with `*/`:

~~~text
/*
  Rule applies only during business hours.
  May span multiple lines.
*/
when order.status == "NEW"
~~~

After `/*`, the lexer enters `BLOCK_COMMENT` and reads until `*/`. Upon hitting the closing marker, the lexer returns to the previous mode.

### 8.3. Nested comments

Some DSLs allow nested comments:

~~~text
/*
  Outer comment
  /* inner comment */
  continuing outer comment
*/
~~~

If supported, the lexer needs to track comment depth:

- Increment depth on `/*`.
- Decrement depth on `*/`.
- Return to the previous mode when depth reaches 0.

If nested comments are not supported, a `/*` inside a comment may just be text and the first `*/` closes the comment. Specify this clearly to prevent conflicting interpretations across tools.

## 9. Modes for Embedded Languages

A DSL may allow embedding another language to leverage existing syntax. For example:

~~~text
query "orders" {
    sql {
        select id, total
        from orders
        where status = 'PAID'
    }
}
~~~

Inside the `sql` region, the lexer needs to interpret keywords and strings according to SQL rules, not host DSL rules.

### 9.1. Embedded region boundaries

Before designing the mode, determine:

- Which token starts the embedded region?
- Which token or delimiter ends the region?
- Can the closing delimiter appear inside strings/comments of the embedded language?
- Are nested embedded regions allowed?
- Does the lexer need to tokenize the embedded content or store it verbatim?

If embedded content is processed by a separate parser, the host lexer can emit an `OPAQUE_BLOCK` token containing the verbatim text and position. This avoids re-implementing the entire embedded language's lexer.

### 9.2. Tokenize or keep verbatim?

| Approach | Suitable when | Characteristics |
|---|---|---|
| Tokenize with a dedicated mode | DSL needs highlighting, checking, or analysis of embedded content | Requires lexical rules of the embedded language |
| Keep verbatim as a single token | Content is handed off to another engine | Host lexer only needs to locate boundaries |
| Delegate to a specialized lexer/parser | Embedded language is complex or already has tooling | Separates responsibilities and reuses parsers |

There is no need to build a full SQL or regex lexer yourself if the DSL's goal is merely to store and forward the content to another engine.

### 9.3. Delimiters appearing inside content

If an embedded region ends with `}` while an SQL string also contains `}`, the lexer must not terminate the embedded region prematurely. It must know whether it is inside an SQL string/comment submode or in regular SQL state before checking the host DSL's closing delimiter.

One approach is for the embedded lexer to maintain submodes for SQL strings and comments; only in the default SQL mode is the host DSL's delimiter recognized.

## 10. Heredocs and Multiline Text Regions

A heredoc is a way to write multiline literals using opening and closing delimiters. Illustrative example:

~~~text
description = <<END_TEXT
Order has been confirmed.
Please prepare for delivery.
END_TEXT
~~~

After `<<END_TEXT`, the lexer enters `HEREDOC` and reads text until the closing delimiter line according to defined rules.

### 10.1. Fixed delimiter

If the DSL always uses a fixed delimiter like `END`, the lexer just searches for that closing line. However, the delimiter might appear in content, so rules must specify that it stands on its own line or have an escaping mechanism.

### 10.2. User-chosen delimiter

If the author chooses `END_TEXT`, the lexer must store the delimiter value after the opening token. When reading subsequent lines, it compares each line against that delimiter.

This is an example of lexer state: the `HEREDOC` mode determines the active rule set; the `heredocTerminator` variable remembers the specific delimiter.

### 10.3. Indentation

Some DSLs allow the closing delimiter to be indented. In that case, the lexer needs to specify:

- Is common leading indentation stripped from the content?
- Are tabs and spaces treated equivalently?
- Must the delimiter match strictly, or is surrounding whitespace allowed?
- How are source positions of the content preserved after stripping indentation?

Do not handle indentation indeterministically because it changes the literal's content.

## 11. Lexer Modes and Contextual Keywords

A contextual keyword is a word that has special meaning only in a certain position or construct.

For example, in a DSL:

~~~text
match order.status {
    case "NEW" -> process(order)
}
~~~

The word `match` may be a keyword initiating a pattern-matching construct. Elsewhere, a user might want to name a variable `match`:

~~~text
let match = "exact"
~~~

There are two design approaches:

1. The lexer always emits `IDENTIFIER` for `match`; the parser recognizes it as a keyword when in a position expecting a `match` construct.
2. The lexer uses a mode or state to classify `match` as a keyword token in certain contexts.

The first approach generally keeps the lexer simpler since meaning depends on grammar. The second approach can be useful if syntax has clear lexical boundaries and the parser supplies mode transitions in a controlled manner.

Avoid switching modes based on weak heuristics like "the previous word looked like a keyword." That easily makes the lexer and parser inconsistent.

## 12. Lexer Modes vs. Parser Modes

Lexer mode decides how characters are split into tokens. Parser context decides how tokens are combined into structures.

For example, in:

~~~text
call("hello", customer.name)
~~~

The lexer needs to recognize parentheses, comma, string, identifiers, and dot. The parser determines that this is a function call with two arguments.

If the lexer switches modes every time the parser enters a nonterminal, the design can become tightly coupled between the lexer and parser. That should only be done for concrete reasons, such as interpolation syntax or embedded languages.

A helpful rule of thumb:

- If the difference lies in how characters and delimiters are read, consider a lexer mode.
- If the difference lies in token structure and combination rules, use the parser.
- If the difference lies in name meaning or types, use name resolution or semantic analysis.

## 13. Designing a Mode Transition Table

Before writing code, list all modes, entry conditions, exit conditions, and actions.

Example for a DSL with interpolated strings:

| Current mode | Trigger | Action | Next mode |
|---|---|---|---|
| DEFAULT | Double quote | Emit `STRING_START`, push mode | STRING |
| DEFAULT | `#` sign | Emit or skip comment start, push mode | LINE_COMMENT |
| STRING | Regular character | Accumulate into `STRING_TEXT` | STRING |
| STRING | Escape character | Scan escape per rules | STRING |
| STRING | Interpolation opener | Emit `INTERPOLATION_START`, push mode | INTERPOLATION |
| STRING | Closing quote | Emit `STRING_END`, pop mode | DEFAULT or prior mode |
| INTERPOLATION | Closing brace at depth 0 | Emit `INTERPOLATION_END`, pop mode | STRING |
| INTERPOLATION | Opening brace in expression | Increment brace depth | INTERPOLATION |
| INTERPOLATION | Closing brace when depth > 0 | Decrement brace depth | INTERPOLATION |
| LINE_COMMENT | Newline | End comment, pop mode | DEFAULT |

This table helps spot missing transitions, such as EOF occurring while the lexer is still in `STRING` or `INTERPOLATION`.

### 13.1. Every mode needs an exit point

For each mode, define:

- Start trigger.
- End trigger.
- Tokens recognized inside.
- Escapes or nested delimiters.
- Behavior when EOF occurs.
- How to recover if content is malformed.

Without a defined exit point, the lexer could swallow the rest of the file.

### 13.2. Default mode

`DEFAULT` is typically the starting mode and the mode returned to after nested regions end. The lexer must ensure the mode stack is restored to its initial state after every complete construct.

## 14. Mode Stacks and Nested Structures

A single mode variable can only store one current mode. When there are multiple levels of nesting, a stack is required.

Example:

~~~text
message "Outer ${format("Inner ${customer.name}")}"
~~~

The mode flow can look like:

~~~text
DEFAULT
  push STRING
    push INTERPOLATION
      push STRING
        push INTERPOLATION
        pop -> STRING
      pop -> INTERPOLATION
    pop -> STRING
  pop -> DEFAULT
~~~

The stack saves the previous mode on each push. Pop retrieves the most recently saved mode and restores it.

### 14.1. Limiting nesting depth

A DSL can limit interpolation or nested comment depth to reduce the risk of abnormal inputs exhausting resources. If the limit is exceeded, the lexer should report a positioned error rather than overflowing the stack.

### 14.2. Ensuring balanced push/pop

Every push must have a corresponding pop path. If EOF is hit while unclosed modes remain on the stack, the lexer must report an unterminated construct and indicate the start position of the unclosed region.

### 14.3. Not popping the wrong mode

When a mode can nest the same type, only pop when the closing delimiter belongs to the right level. For instance, the closing quote of an inner `STRING` must return to `INTERPOLATION`, not skip past to exit the outer `STRING`.

## 15. Token Outputs from Modes

A lexer mode can emit tokens in several ways.

### 15.1. Emitting a single complete token

For simple strings, the lexer can emit one `STRING` token holding the entire decoded value:

~~~text
STRING("Hello")
~~~

The parser does not need to know which fragments formed the string.

### 15.2. Emitting multiple component tokens

For interpolated strings, the lexer can emit:

~~~text
STRING_START
STRING_TEXT("Hello ")
INTERPOLATION_START
IDENTIFIER(customer)
DOT
IDENTIFIER(name)
INTERPOLATION_END
STRING_END
~~~

The parser will build an AST containing text segments and expressions. This approach is helpful if tools need to analyze, highlight, or type-check expressions inside strings.

### 15.3. Token channels

Some frameworks allow classifying tokens by channel. Primary tokens are sent to the parser; secondary tokens like comments or whitespace can be kept on separate channels.

This keeps editor metadata intact without cluttering the main grammar with comments at every position.

### 15.4. Skipping vs. preserving trivia

If comments are purely explanatory for human readers, the lexer can skip them. If a formatter or code-editing tool is needed, preserve comments as trivia or secondary tokens. This decision affects round-tripping: parsing and printing back without losing non-semantic content.

## 16. Error Handling Within Each Mode

Errors in a mode can differ from lexical errors in `DEFAULT`.

| Mode | Possible error | How to report |
|---|---|---|
| DEFAULT | Invalid character | Indicate character and position |
| STRING | Unclosed string | Indicate opening quote position and EOF |
| STRING | Invalid escape | Indicate escape and supported rules |
| INTERPOLATION | Missing closing delimiter | Indicate interpolation start position |
| BLOCK_COMMENT | Missing closing marker | Indicate comment start position |
| HEREDOC | Closing delimiter not found | Indicate expected delimiter |
| EMBEDDED | Unclosed embedded region | Indicate start region and closing delimiter |

### 16.1. Mode-dependent EOF errors

EOF in `DEFAULT` is usually a normal termination. EOF in `STRING` can be an unclosed string error. EOF in `BLOCK_COMMENT` can be an unclosed comment error. EOF in `INTERPOLATION` can be a missing interpolation closer error.

Therefore, EOF behavior must be defined for every mode.

### 16.2. Recovering after errors

An IDE usually wants to keep analyzing the remainder to show multiple errors at once. The lexer can:

- Emit an error token containing the span and diagnostic info.
- Skip the invalid character and continue.
- Return to a safe mode upon detecting a closing delimiter or synchronization point.
- Keep the mode stack consistent after recovery.

For a configuration executor, if the lexer encounters an error in a critical construct, the tool should block execution until the source is fixed.

### 16.3. Preventing mode errors from causing excessive cascading errors

If an unclosed string keeps the lexer in `STRING` until EOF, the parser could report hundreds of missing tokens. One clear root diagnostic like "string starting on line 4 has no closing quote" is much more useful than dozens of subsequent syntax errors.

## 17. Source Positions and Mode Content

When switching modes, the lexer must still track offsets, lines, and columns of the original source. Tokens emitted from `STRING_TEXT` or `INTERPOLATION` must point to the exact original text slice.

Example:

~~~text
message "Order ${order.id}"
                 ^^^^^^^^^
~~~

The `IDENTIFIER` `order` and `DOT` tokens must keep their source positions, even though they lie inside a template string.

If the lexer decodes escapes or strips heredoc indentation, the token value can differ from the source lexeme. Store all of:

- Source span: character positions in the original file.
- Lexeme: raw original text.
- Value: decoded or normalized content if needed.

Do not store only the decoded value if tools need to display errors, format code, or reconstruct source text.

## 18. Implementing Lexer Modes with a State Machine

A lexer can be modeled as a finite-state machine. The current state and next character determine the action.

Simple example:

~~~text
DEFAULT:
  quote       -> emit STRING_START; push STRING
  hash        -> push LINE_COMMENT
  identifier  -> emit IDENTIFIER or KEYWORD
  digit       -> emit NUMBER
  operator    -> emit operator token

STRING:
  quote       -> emit STRING_END; pop
  backslash   -> scan escape
  other       -> append string text
  EOF         -> unterminated string error

LINE_COMMENT:
  newline     -> pop
  other       -> append or skip comment text
  EOF         -> pop or finish
~~~

### 18.1. General scanning loop

Pseudocode:

~~~text
function scanAll(source):
    while not atEnd():
        scanOneUnit()

    finishAtEndOfFile()
    return tokens

function scanOneUnit():
    mode = currentMode()

    if mode == DEFAULT:
        scanDefault()
    else if mode == STRING:
        scanStringContent()
    else if mode == INTERPOLATION:
        scanInterpolation()
    else if mode == LINE_COMMENT:
        scanLineComment()
    else if mode == BLOCK_COMMENT:
        scanBlockComment()
    else:
        reportUnknownMode(mode)
~~~

### 18.2. Mode transitions

~~~text
function pushMode(nextMode):
    modeStack.push(currentMode)
    currentMode = nextMode

function popMode():
    if modeStack is empty:
        reportInvalidModeTransition()
    else:
        currentMode = modeStack.pop()
~~~

The pseudocode is illustrative. A lexer framework may manage the stack and mode switches itself via actions attached to rules.

### 18.3. Tracking brace depth in interpolation

~~~text
function scanInterpolation():
    if nextTokenIsOpeningBrace():
        braceDepth = braceDepth + 1
        emit(LEFT_BRACE)
    else if nextTokenIsClosingBrace():
        if braceDepth > 0:
            braceDepth = braceDepth - 1
            emit(RIGHT_BRACE)
        else:
            emit(INTERPOLATION_END)
            popMode()
    else:
        scanDefaultExpressionToken()
~~~

In a real implementation, ensure braces inside nested strings or comments within the expression do not alter `braceDepth`. Therefore, child `STRING` and child `COMMENT` modes must be handled separately.

## 19. Organizing Mode Rules in Lexer Generators

Some lexer generators allow grouping rules by mode. General idea:

~~~text
DEFAULT mode:
  rule STRING_OPEN: '"' -> push STRING
  rule COMMENT_OPEN: '#' -> push LINE_COMMENT
  rule IDENTIFIER: ...
  rule NUMBER: ...

STRING mode:
  rule STRING_CLOSE: '"' -> pop
  rule INTERPOLATION_OPEN: delimiter -> push INTERPOLATION
  rule ESCAPE: ...
  rule STRING_TEXT: ...

INTERPOLATION mode:
  rule INTERPOLATION_CLOSE: delimiter -> pop
  rule IDENTIFIER: ...
  rule NUMBER: ...
  rule operators: ...
~~~

This is a conceptual illustration, not syntax you can copy verbatim into every lexer generator. Directive names, how modes are declared, and transition actions depend on the tool.

### 19.1. Longer rules need priority

Within each mode, rules can still overlap. For example, in `STRING`, the interpolation opener must be recognized before a general-character rule consumes `$` or `{`. If a text rule is too broad and matches first, the lexer may never switch modes.

Check the tool's priority mechanism: longest match, rule order, or both.

### 19.2. Mode-specific token kinds

A single character can produce different tokens depending on the mode. `{` in `DEFAULT` may be `LEFT_BRACE`; in `STRING` it may be text; in `INTERPOLATION` it may increase brace depth.

You do not necessarily have to use the same token kind in every case. Separate token kinds help the parser and AST know which role a delimiter plays.

## 20. Testing Lexer Modes

Mode tests should cover both output tokens and mode transition paths.

### 20.1. Testing each mode independently

`DEFAULT`:

- Keywords and identifiers.
- Numeric and string literals.
- Single-character and multi-character operators.
- Whitespace and comment openers.

`STRING`:

- Plain text.
- Closing quote.
- Valid escapes.
- Invalid escapes.
- Allowed or disallowed newlines.
- EOF before closing quote.

`INTERPOLATION`:

- DSL identifiers and operators.
- Closing brace at depth 0.
- Nested braces.
- Nested strings and comments.
- EOF when interpolation is unclosed.

### 20.2. Testing mode transitions

Example:

| Input | Expected mode path |
|---|---|
| `"hello"` | DEFAULT → STRING → DEFAULT |
| `"a ${x} b"` | DEFAULT → STRING → INTERPOLATION → STRING → DEFAULT |
| `"a ${f("b")} c"` | DEFAULT → STRING → INTERPOLATION → child STRING → INTERPOLATION → STRING → DEFAULT |
| `# comment + newline` | DEFAULT → LINE_COMMENT → DEFAULT |

### 20.3. Nesting tests

Create cases nesting strings, interpolations, comments, or blocks. Verify every pop returns to the proper mode and inner delimiters do not mistakenly close outer regions.

### 20.4. EOF tests

Test ending the file while in:

- `DEFAULT`.
- `STRING`.
- `INTERPOLATION`.
- `BLOCK_COMMENT`.
- `HEREDOC`.
- `EMBEDDED`.

The outcome must match the defined rules, and error messages must point to the opening location of the unclosed region.

### 20.5. Source location tests

Place interpolations and escapes after multiple lines, after tabs, and next to Unicode characters. Verify that child token spans still point to the exact position in the original source.

### 20.6. Regression tests

When adding a new mode or changing delimiters, re-run test cases for existing modes. A new rule in `DEFAULT` should not accidentally alter how `STRING` or `COMMENT` content is read.

## 21. Performance and Incremental Analysis

Multiple modes can make the lexer more complex, though they do not necessarily slow it down noticeably if each mode has a clear rule set.

### 21.1. Keep each mode small

Include only the necessary rules in a mode. For instance, `STRING` does not need to recognize all DSL keywords. Small rule sets make the lexer easier to optimize and avoid conflicts.

### 21.2. Avoid unnecessary backtracking

If the lexer has to try multiple ways to scan a long region, performance can degrade. Designing clear delimiters, favoring deterministic rules, and using a mode stack when needed help reduce backtracking.

### 21.3. Incremental analysis in editors

In an editor, users may be mid-way through typing a string or interpolation. The lexer needs to handle incomplete source without hanging or emitting excessive cascading errors.

An editor can store checkpoints containing:

- Source offset.
- Current mode.
- Mode stack.
- Brace or comment depth.
- State variables such as the heredoc delimiter.

When the user edits a segment, the lexer can restart from a checkpoint before the affected region. Implement this only when interactive requirements and source sizes warrant it.

## 22. Common Design Mistakes

### 22.1. Using one mode for all content types

If strings, comments, and embedded languages are processed by the same rules, the lexer can misrecognize keywords, delimiters, and operators inside those regions. Separate modes when lexical rules genuinely differ.

### 22.2. Creating too many modes

If every parser nonterminal gets its own lexer mode, the design becomes hard to follow and too tightly coupled to the grammar. Create modes only when how characters are read changes.

### 22.3. Forgetting to restore the prior mode

If you enter `STRING` with a switch yet exit with a pop, the stack could be empty or return to an unexpected mode. Standardize entry and exit mechanisms.

### 22.4. Recognizing delimiters in all contexts

A `}` inside an SQL string or comment must not close a DSL embedded block. Outer delimiters are only active in defined modes.

### 22.5. Not handling nested structures

If interpolation can contain an object literal, closing on the first `}` will fail. Track depth or use a parser to locate the outermost delimiter.

### 22.6. Leaving EOF behavior undefined

The lexer might reach the end inside `STRING` or `COMMENT` without reporting an appropriate error. Every mode needs explicit EOF rules.

### 22.7. Embedding business logic in the lexer

The lexer should not decide whether a customer has permission or whether an order can be canceled. That belongs to semantic analysis or runtime. Modes should only control token recognition.

### 22.8. Prefix-based keyword recognition

If a keyword mode or rule matches by prefix alone, names like `thenValue` can be split erroneously. Recognize the full identifier then look up in a keyword table, or use equivalent boundary rules.

## 23. Process for Designing Lexer Modes for a DSL

Follow these steps:

1. List lexical regions in the DSL: main code, strings, comments, templates, interpolation, and embedded content.
2. For each region, list the tokens that can appear and any special characters.
3. Define opening markers, closing markers, and mode transition conditions.
4. Identify which regions can nest and whether a stack is required.
5. Specify how to handle escapes, delimiters appearing in content, and EOF.
6. Choose token output format: single complete token, multiple component tokens, or secondary-channel tokens.
7. Clarify what belongs to the lexer, what belongs to the parser, and what belongs to semantic analysis.
8. Write a mode transition table and pseudocode before implementation.
9. Create tests for each mode, each transition, nesting, and errors.
10. Document rules clearly in the DSL specification so the lexer, parser, formatter, and editor share the same understanding.

## 24. Comprehensive Example: Notification Template DSL

Suppose a DSL supports:

~~~text
template "order_notice" {
    subject "Order ${order.id} confirmed"
    body """
        Hello ${customer.name},
        Your order total is ${formatMoney(order.total)}.
        Status: ${order.status}
    """
}
~~~

The lexer needs to support:

- `DEFAULT` for reading `template`, `subject`, `body`, and structural braces.
- `STRING` for single-line strings.
- `MULTILINE_STRING` for multiline content.
- `INTERPOLATION` for embedded expressions.
- Child `STRING` inside expressions if `formatMoney` or other expressions contain string literals.

### 24.1. A mode transition path

For `subject`:

~~~text
subject "Order ${order.id} confirmed"
~~~

The lexer can:

1. In `DEFAULT`, recognize `SUBJECT`.
2. Encounter the quote and push `STRING`.
3. Recognize `STRING_TEXT("Order ")`.
4. Encounter the interpolation opener and push `INTERPOLATION`.
5. Recognize `IDENTIFIER(order)`, `DOT`, `IDENTIFIER(id)`.
6. Encounter the interpolation closer at depth 0 and pop back to `STRING`.
7. Recognize `STRING_TEXT(" confirmed")`.
8. Encounter the closing quote and pop back to `DEFAULT`.

### 24.2. Multiline content

For `body`, the lexer enters `MULTILINE_STRING`. Newlines are preserved as content instead of terminating the token. Upon encountering the closing delimiter, the lexer emits the token or component sequence and returns to `DEFAULT`.

### 24.3. Interpolation in multiline content

Inside `MULTILINE_STRING`, interpolation can still transition to `INTERPOLATION`. Once the expression finishes, the lexer returns to `MULTILINE_STRING` to continue preserving text and newlines.

### 24.4. Type checking happens later

The lexer only produces tokens for `order.total` and the `formatMoney` call. The parser constructs the expression. The name resolver and type checker then determine whether `order` has type `Order`, `total` has type `Money`, and `formatMoney` accepts the appropriate argument type.

This example shows that lexer modes manage how different regions are read, whereas expression meaning is handled in subsequent stages.

## 25. Self-Check Exercises

### Exercise 1: Identifying modes

A DSL has the syntax:

~~~text
message "Hello ${customer.name}"
~~~

List the required modes and describe when the lexer transitions between them.

### Exercise 2: Distinguishing mode and parser context

In the call:

~~~text
sendEmail(customer.email, "Welcome")
~~~

Identify which responsibilities belong to the lexer and which belong to the parser. Explain how the parser knows this is a function call with two arguments.

### Exercise 3: Handling nested delimiters

Interpolation uses `${...}`, while expressions inside allow object literals with curly braces. Describe how the lexer determines which `}` terminates the interpolation.

### Exercise 4: Nested strings

Given:

~~~text
message "Result: ${format("done")}"
~~~

Describe the mode stack after encountering each quote and interpolation delimiter.

### Exercise 5: Multiline comments

A DSL uses `/*` and `*/` for comments. Decide whether the DSL allows nested comments, then describe the state to store and how to handle EOF.

### Exercise 6: Embedded languages

A DSL allows an SQL region ending with `}`. The SQL content can contain `}` inside a string literal. Propose how to prevent closing the embedded region too early.

### Exercise 7: Heredocs

Design rules for a multiline literal with a user-selected delimiter. Specify how to store the delimiter, how to match the closing line, and how to report an error if not found.

### Exercise 8: Mode transition table

Create a mode transition table for `DEFAULT`, `STRING`, `INTERPOLATION`, and `LINE_COMMENT`. Each row must include current mode, trigger, action, and next mode.

### Exercise 9: Error testing

Propose at least five test cases for EOF or malformed delimiters across different modes. State the expected error messages.

### Exercise 10: Boundary of responsibilities

An expression inside interpolation references `order.unknownField`. Identify what the lexer, parser, name resolver, and type checker are each responsible for.

## Conclusion

Lexer modes divide lexical rules by content region so that the same character can be recognized differently depending on context. Common modes include `DEFAULT`, `STRING`, `COMMENT`, `INTERPOLATION`, and embedded language regions. The lexer switches modes when encountering delimiters, using either direct switches or a push/pop stack to handle nested constructs. A solid design clearly specifies opening/closing markers, escapes, EOF, token outputs, and error recovery. Lexer modes only govern how characters are read into tokens; the parser remains responsible for organizing tokens into structures, while name resolution and semantic analysis determine their meaning. When this boundary is clear, a DSL can support rich syntax while keeping the lexer understandable and testable.
