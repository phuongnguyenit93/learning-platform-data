# Expected Tokens

When a parser reads a DSL program, it continuously checks whether the current token matches the grammar construct being parsed. If the grammar requires one token yet the input provides another, the parser needs to explain clearly what it was waiting for. That information is called the **expected token**.

"Expected token" diagnostics are a vital part of the DSL user experience. Instead of merely saying "syntax error", the parser can report that it needed `)`, `}`, the keyword `then`, `:`, or an expression, while actually encountering another specific token. Good messages also point out location, context, and likely fixes.

## 1. What is an expected token?

Parsers typically operate on a stream of tokens produced by the lexer. At each step, the parser is in a state or executing a grammar function. That state determines which tokens can validly appear next.

DSL example:

```text
let total price * quantity;
```

Suppose the variable declaration grammar is:

```text
VariableDeclaration -> "let" IDENTIFIER "=" Expression ";"
```

After reading `let` and `total`, the parser requires the `=` token. However, the current token is the identifier `price`. The diagnostic may state:

```text
Expected "=" after variable name "total".
Found identifier "price".
```

In this message:

- **Expected token:** `=` — the token required by the grammar at the current position.
- **Actual token:** `price` — the token the parser actually saw.
- **Context:** after variable name in a `let` declaration.
- **Source location:** the position of `price` or the span where the parser detected the error.

An expected token is not always a single token. Some grammar positions allow multiple alternatives—for instance, an expression can start with an identifier, number, string, opening parenthesis, or unary operator. In such cases, the parser should report a token set or express it in an intuitive concept like "Expected an expression".

## 2. Expected token vs. actual token

To describe syntax errors accurately, distinguish what the parser needs from what the input supplies.

| Component | Meaning | Example |
|---|---|---|
| Expected token | Valid token or token group at current position | `RIGHT_PAREN`, `SEMICOLON`, `IDENTIFIER` |
| Actual token | Current token in the input stream | `COMMA`, `NUMBER`, `EOF` |
| Lexeme | Concrete text producing the token | `)`, `42`, `customer` |
| Context | Grammar construct currently being parsed | Parameter list, entity declaration, rule condition |
| Source span | Location in source file related to the error | File, line, column, or offset |

Example:

```text
rule freeShipping {
    when order.total >= 1000000
    then shipping.fee = 0
```

The parser encounters EOF while still needing `}` to close the `rule` block. The expected token is `RIGHT_BRACE`; the actual token is `EOF`. The message should state that the `rule` block was not closed, rather than saying generically "unexpected end of file".

### 2.1. Token kind and lexeme

Parsers usually compare token kinds, not just raw text. For example, `let`, `if`, and `rule` may be classified by the lexer into distinct tokens `LET`, `IF`, and `RULE`. For an identifier, the token kind is `IDENTIFIER`, while the lexeme is the specific name like `customer`.

In diagnostics, use both when helpful: token kind helps describe structure, while lexeme helps the author recognize the exact offending text.

### 2.2. EOF is also a token

EOF (end of file) marks the end of input. It is not a character written by the user, yet the parser must treat it as a special token to handle incomplete constructs.

Example:

```text
entity Customer {
    name: String

```

When hitting EOF, the parser expects `}`. The diagnostic should say "Expected `}` to close entity `Customer`, but reached end of file."

## 3. How is the expected-token set determined?

The expected-token set is the set of tokens that can validly appear next given the grammar and current parser state. It should not be a list of common tokens from the whole language.

### 3.1. Starting token set of a rule

Example grammar:

```text
Primary -> NUMBER
         | STRING
         | IDENTIFIER
         | "(" Expression ")"
         | "true"
         | "false"
```

When the parser is in `parsePrimary`, the expected-token set may be:

```text
{ NUMBER, STRING, IDENTIFIER, LEFT_PAREN, TRUE, FALSE }
```

If the parser encounters `RIGHT_BRACE`, the message can say "Expected an expression" and detail a few appropriate choices. Conceptual phrasing is usually clearer than dumping all internal tokens.

### 3.2. FIRST set

In parsing theory, `FIRST(X)` is the set of terminals that can appear first in strings derived from symbol `X`. Given the grammar:

```text
Primary -> NUMBER | IDENTIFIER | "(" Expression ")"
```

`FIRST(Primary)` includes `NUMBER`, `IDENTIFIER`, and `LEFT_PAREN`.

A predictive parser can use FIRST sets to pick branches and construct the expected-token set when a construct must begin.

### 3.3. FOLLOW set and construct endpoints

`FOLLOW(A)` is the set of terminals that can appear immediately after nonterminal `A` in a valid derivation. This set is useful when the parser handles optional constructs or repeated lists.

Example:

```text
Block -> "{" Statement* "}"
```

Inside a block, the parser keeps reading statements until it meets `RIGHT_BRACE`. If it encounters a token that neither starts a statement nor is `RIGHT_BRACE`, the parser can report expected statement or `}` depending on context.

FOLLOW helps identify which tokens can end a construct. Thus, the expected-token set is sometimes the union of FIRST of the next construct and FOLLOW of the current construct.

### 3.4. Expected tokens depend on parser state

The same token may be valid in one place and invalid in another. `COMMA` is valid between two parameters, yet invalid right after `if` if the grammar requires `(`.

Therefore, diagnostics must be built from the parser's actual current position, not merely from a global list of supported language tokens.

## 4. `consume`/`expect` helpers in recursive descent parsers

In recursive descent, a helper function is commonly used to require a specific token. It may be named `consume`, `expect`, `matchRequired`, or similar.

Pseudocode example:

```text
consume(expectedKind, message):
    if check(expectedKind):
        return advance()

    raise ParseError(
        expected = { expectedKind },
        actual = peek(),
        message = message,
        span = peek().span
    )
```

When parsing a declaration:

```text
parseVariableDeclaration():
    name = consume(IDENTIFIER, "Expected variable name")
    consume(EQUAL, "Expected = after variable name")
    initializer = parseExpression()
    consume(SEMICOLON, "Expected ; after initializer")
    return VariableDeclaration(name, initializer)
```

Whenever `consume` fails, the parser knows the required token and can capture the current token for the diagnostic. Passing contextual messages makes errors much more specific.

### 4.1. Not every error should use `consume`

`consume` fits when the grammar demands a specific token at a definite spot. When choosing among multiple constructs, use `match`, lookahead, or a sub-parser to determine the choice. Calling `consume` too early can cause the parser to report an error in the wrong context.

### 4.2. Expected sets with multiple choices

A general helper can accept multiple token kinds:

```text
expectOneOf({IDENTIFIER, NUMBER, STRING}, "Expected a value")
```

If the current token is not in the set, the diagnostic can display "Expected a value (identifier, number or string), found `}`." In practice, the parser may prefer a conceptual label over internal token names.

## 5. Writing understandable error messages

A good error message must be concise, accurate, and actionable. It should answer three questions: what did the parser expect, what did it find, and how can the user fix it?

### 5.1. Basic message template

A template can be used:

```text
Expected <expected>, but found <actual>.
<context or hint>
```

Example:

```text
Expected ":" after property name "email", but found "String".
Use: email: String
```

This message tells the user `:` is missing after the property name, and supplies a valid syntax example.

### 5.2. Providing specific context

Saying "Expected `}`" is better than "Syntax error", yet saying "Expected `}` to close the `entity Customer` block" is even better because the user knows which construct the closing brace belongs to.

Context can include:

- Current declaration name, e.g., `Customer` or `freeShipping`.
- Position within a construct, e.g., after a property name or before an `else` branch.
- Name of the function or rule being parsed.
- Parameter or element list currently being read.
- Related import file or module if the error spans a multi-file construct.

### 5.3. Displaying the actual token properly

For identifiers or literals, display the lexeme in quotes. For punctuation tokens, display the symbol. For EOF, use "end of file" or "end of input".

Avoid printing raw internal enum names like `TOKEN_RIGHT_PAREN` to users when they can be rendered as `)` or "closing parenthesis".

### 5.4. Avoiding listing too many options

An expression might begin with dozens of tokens due to language extensions. Printing the entire list makes the message hard to read.

Options:

- Group tokens into conceptual categories such as "expression", "type name", or "statement".
- Display only a few representative choices.
- Put the detailed list into an expanded diagnostic field or IDE view.
- Use context to narrow down the expected set.

### 5.5. Distinguishing expected tokens from fix suggestions

An expected token is a deduction from the grammar. A fix suggestion is a guess about author intent. For example, when the parser needs `)` yet finds `{`, it can suggest the author forgot to close the condition. Suggestions must be presented as possibilities, not asserted as certainties when multiple repairs exist.

## 6. Error location and source span

Diagnostics must point to a meaningful spot. The parser can usually attach errors to the current token, though sometimes the best location is right before that token or at the opening token of an incomplete construct.

### 6.1. Current token position

When the parser hits an unexpected token, that token's location is the natural place to mark the error.

```text
let total price * quantity;
          ^
Expected "=" after variable name.
```

### 6.2. Missing token position

For a missing token, there is no actual lexeme to mark. The diagnostic can be placed at the current position—before the next token—or attached to the preceding token.

Example:

```text
let total = 10
              ^
Expected ";" after variable declaration.
```

### 6.3. Source span of the opening construct

For a missing `}`, the parser can save the span of `{` to report:

```text
Unclosed block. Expected "}" to match "{" opened at line 4, column 18.
```

This helps the user locate the matching opener instead of staring only at EOF at the bottom of the file.

### 6.4. Unicode and column calculation

Unicode text causes byte offsets, UTF-16 code units, code points, and visual columns to diverge. Lexer and parser must maintain source spans under a stable convention, then convert to the unit required by the editor or integration protocol.

Never assume one column per UTF-8 byte. With multibyte characters or multi-code-point graphemes, error markers will drift if systems disagree on counting.

## 7. Expected tokens in common grammar situations

### 7.1. Missing delimiter

Example:

```text
entity Customer {
    name String
}
```

If the grammar requires `name: String`, the parser encounters `String` while expecting `:`. Message:

```text
Expected ":" after property name "name", found type name "String".
```

### 7.2. Missing closing delimiter

Example:

```text
notifyCustomer(order;
```

The parser expects `RIGHT_PAREN` yet meets `SEMICOLON`. Diagnostic:

```text
Expected ")" to close the argument list, found ";".
```

### 7.3. Missing expression

Example:

```text
when order.total >= then
```

After the `>=` operator, the parser expects an expression. The `then` token is the keyword starting the next clause, so the error can be:

```text
Expected an expression after ">=", found "then".
```

### 7.4. Missing name after keyword

Example:

```text
entity {
```

After `entity`, the parser needs an identifier as the entity name. Diagnostic:

```text
Expected an entity name after "entity", found "{".
```

### 7.5. Missing token at end of file

Example:

```text
workflow fulfillOrder {
    step validateOrder
    step chargePayment
```

The parser needs `}` to close the workflow yet meets EOF:

```text
Unexpected end of file. Expected "}" to close workflow "fulfillOrder".
```

## 8. Expected tokens and error recovery

Reporting an error and recovering from an error are related yet distinct activities. The parser can detect a mismatched expected token, then decide whether to perform a temporary local repair to continue or stop.

Common strategies include insertion, deletion, panic-mode synchronization, and creating error nodes.

### 8.1. Single-token insertion

The parser can assume the author forgot a simple token such as `)` or `;`, insert a synthetic token into the parse stream, and proceed.

Example:

```text
notifyCustomer(order;
```

The parser can insert `)` before `;` to proceed:

```text
notifyCustomer(order);
```

However, the parser must mark the inserted token as synthetic and keep the diagnostic. Never silently fix the program and pretend there is no error.

### 8.2. Single-token deletion

If the current token looks extraneous and the next token matches the expected token, the parser can skip the current token.

Example:

```text
let total = = 10;
```

The parser can detect that the second `=` is redundant because after dropping it, `NUMBER` can start an expression. Still, this decision needs caution: the current token may not be extraneous, but a symptom of a larger mistake.

### 8.3. Panic-mode synchronization

When the parser cannot safely repair locally, it can skip tokens until reaching a synchronization point such as `;`, `}`, or a keyword starting the next declaration.

Pseudocode example:

```text
synchronize():
    advance()
    while not isAtEnd():
        if previous().kind == SEMICOLON:
            return
        if peek().kind in {ENTITY, RULE, WORKFLOW, LET, IF}:
            return
        advance()
```

Synchronization points must match the grammar. If the parser synchronizes too early, it may emit many secondary errors; if it skips too far, it may discard the next valid construct.

### 8.4. Error nodes

An IDE-oriented parser can emit `ErrorExpression`, `ErrorType`, or `ErrorStatement` to preserve tree shape and let downstream passes keep working on valid sections.

Error nodes need to carry source spans and error status. The semantic analyzer must avoid producing useless extra diagnostics from the same error node.

## 9. Distinguishing root errors and cascading errors

One syntax error can cause the parser to misread subsequent input and produce many unrelated messages. These are cascading errors.

Example:

```text
entity Customer {
    name: String
    email String
    age: Integer
}
```

Missing `:` after `email` is the root error. If the parser fails to recover properly, it may report extra errors on `age`, `}`, or later constructs even though they are valid.

To reduce cascading errors:

- Recover at appropriate structural boundaries.
- Retain error nodes for unparseable regions.
- Avoid running deep semantic checks on broken AST regions when that only generates secondary errors.
- Merge duplicate diagnostics or ones directly dependent on the same root error.
- Continue parsing independent declarations whenever possible.

## 10. Expected tokens in ambiguous grammars

When multiple grammar branches share a common prefix, the expected-token set may be large or depend on lookahead. The parser must avoid reporting one specific token too early.

Grammar example:

```text
Statement -> IDENTIFIER "=" Expression ";"
           | IDENTIFIER "(" Arguments ")" ";"
```

After reading `IDENTIFIER`, the parser cannot yet tell whether this is an assignment or a function call. The next token must be `=` or `(`. If the next token is `;`, the expected set at that point can be `{EQUAL, LEFT_PAREN}`.

Friendly message:

```text
Expected "=" for an assignment or "(" for a function call after "process".
Found ";".
```

If the grammar is left-factored, the parser can read the identifier first and choose the branch based on the next token. Diagnostics then accurately reflect the remaining choices.

### 10.1. Do not report expected tokens from eliminated branches

In backtracking parsers, a trial branch may fail before another branch is chosen. The final diagnostic should not simply take the first failure or union every token every branch ever expected.

The parser can keep the deepest failure (farthest failure), merge expected sets at that same position, or choose the message from the branch with the clearest context. Merging must avoid creating noisy token lists.

### 10.2. Expected sets at the farthest failure point

With backtracking, parsers often track the token index where a branch progressed farthest before failing. If multiple branches fail at that same index, their expected sets can be merged. This typically yields better diagnostics than reporting what the first branch wanted at the very beginning.

## 11. Fix suggestions (quick fixes)

Expected tokens can form the basis for fix suggestions, yet not every error has a single repair.

Examples:

| Situation | Possible suggestion |
|---|---|
| Missing `;` before next declaration | Insert `;` at end of previous statement |
| Missing `)` before `{` | Insert `)` to close condition |
| Missing `:` between property name and type | Insert `:` after property name |
| Keyword mistakenly used in identifier position | Rename or escape identifier if DSL supports it |
| Missing `}` at EOF | Insert `}` to close open block |

### 11.1. When can fixes be applied automatically?

A quick fix can be applied automatically when the missing token and position are nearly certain, such as a missing `;` right before a new declaration. For errors with multiple fixes, show suggestions for the user to choose from.

### 11.2. Never alter content silently

The parser or IDE should never rewrite source code without informing the user. If synthetic tokens are used to continue parsing, that state must be flagged and the diagnostic must remain visible.

## 12. Expected tokens in generated vs. hand-written parsers

Parsers may be hand-written with recursive descent or generated from a grammar by a parser generator. Both need expected-token information, though collection differs.

### 12.1. Hand-written parsers

With recursive descent, `consume` or `expect` knows the exact required token. For multi-branch choices, the parser can supply an explicit token set or conceptual description.

An advantage is ease of writing messages tied to business context, e.g., "Expected a currency code after `amount`". A drawback is that if each function builds diagnostics differently, messages can lack consistency.

### 12.2. Parser generators

Parser generators can typically derive expected-token sets from parser states and parse tables. Some tools provide the list of valid tokens at the failure point.

However, lists derived from state machines may contain internal tokens or overly granular alternatives. The DSL diagnostic layer should map them to display names, conceptual groups, and contextual messages.

### 12.3. Sharing a unified diagnostic layer

Whether the parser is hand-written or generated, there should be a unified diagnostic structure:

```text
Diagnostic
├── code: PARSE_EXPECTED_TOKEN
├── severity: ERROR
├── message: Expected ")" to close argument list
├── primarySpan: current token location
├── expected: { RIGHT_PAREN }
├── actual: SEMICOLON
├── context: CallExpression
└── relatedSpans: location of opening "("
```

This allows terminals, IDEs, formatters, and Language Servers to render the same error appropriately.

## 13. Expected tokens and DSL context

DSLs often have domain-specific terminology. Diagnostics should express expected tokens in concepts users understand, not purely in parser jargon.

For example:

```text
Expected an entity name after "entity".
```

is friendlier than:

```text
Expected IDENTIFIER token.
```

For a rule-description DSL:

```text
rule freeShipping {
    when order.total >=
    then shipping.fee = 0
}
```

An appropriate message could be:

```text
Expected a value or expression after ">=" in the rule condition.
Found keyword "then".
```

The parser knows it is inside a rule condition, so it can use the term "rule condition". This is a benefit of passing context into parse functions or tracking active open constructs.

## 14. Expected tokens in lists and commas

Parameter, property, or element lists typically follow delimiter rules.

Example:

```text
call notifyCustomer(order, customer);
```

Grammar might be:

```text
Arguments -> Expression ("," Expression)*
```

After reading an expression in the list, the next expected token can be `COMMA` to start another element or `RIGHT_PAREN` to close the list.

Error example:

```text
call notifyCustomer(order customer);
```

Diagnostic:

```text
Expected "," or ")" after the first argument, found identifier "customer".
```

If the parser knows parameter counts and function signatures, it can offer more specialized messages, though signature checks usually belong to semantic analysis after parsing completes.

## 15. Expected tokens and matching closing delimiters

Parentheses, brackets, and braces come in open/close pairs: `(` with `)`, `[` with `]`, `{` with `}`. The parser should retain the opening delimiter's position so missing closing delimiters can supply a related location.

Example:

```text
workflow processOrder {
    if (order.isPaid {
        dispatch(order)
    }
}
```

The parser sees `{` while expecting `)` to close the condition. The diagnostic can point to both the `(` position:

```text
Expected ")" after the condition, found "{".
The matching "(" is at line 2, column 8.
```

The opening location helps the user spot where to fix, especially in deeply nested code.

## 16. Designing the diagnostic structure

A parser system should store structured error data rather than building only a message string.

Example model:

```text
ParseDiagnostic
├── code
├── message
├── expectedTokenKinds
├── actualToken
├── primarySpan
├── parserContext
├── relatedSpans
├── notes
└── suggestedFixes
```

### 16.1. Stable error codes

Codes such as `PARSE_EXPECTED_TOKEN` can be used by IDEs or CI tools for filtering and handling. Messages may evolve across versions or display languages, while error codes should remain stable.

### 16.2. Structured expected sets

Keeping expected tokens as enums or sets of token kinds enables terminal renderers, IDEs, and tests to consume the same data. Never parse a formatted message string backward to extract expected tokens.

### 16.3. Related locations

For a missing closing delimiter, a related span can point to the opener. For a misspelled name, a related span can point to a similar declaration. These secondary positions provide context without bloating the main message.

### 16.4. Diagnostics are not AST

Error information can be stored separately from the AST or attached to error nodes. Separating them lets tools collect errors uniformly; error nodes preserve tree shape to continue analysis. Both approaches can be combined.

## 17. Common mistakes when generating expected-token messages

| Problem | Why it is confusing | How to improve |
|---|---|---|
| Saying only "Syntax error" | Does not state what was needed or found | State expected and actual tokens |
| Displaying internal enum names | Users do not know what `TOKEN_RPAREN` is | Use symbols or friendly names like `)` |
| Listing every token in the DSL | Expected set is too broad and irrelevant | Compute from parser state and group conceptually |
| Reporting error at start of statement | Hard for users to find the bad spot | Attach primary span to offending token or missing spot |
| Not handling EOF specially | "Found EOF" is cryptic | Use "unexpected end of file/input" |
| Reporting missing token without context | Unclear which construct is incomplete | Name the block, declaration, or list |
| Presenting a fix hint as fact | Can mislead users into a wrong edit | Distinguish expected token from suggested fix |
| Merging errors from all backtracking branches | Expected set is huge and noisy | Use farthest failure point and matching context |
| Recovering without marking synthetic tokens | AST can be mistaken as completely valid | Keep diagnostic and flag synthetic tokens/nodes |

## 18. Testing expected-token diagnostics

Diagnostic tests should verify that error data is produced properly for specific cases. Each test can assert error code, expected set, actual token, source span, and main message.

Cases typically needed:

- Missing `=` in variable declarations.
- Missing `:` in property declarations.
- Missing `)` in function calls or conditions.
- Missing `}` at block end or EOF.
- Missing expression after an operator.
- Invalid token at start of statement.
- Position with multiple valid expected tokens.
- EOF inside lists, expressions, or nested structures.
- Backtracking with multiple branches sharing a prefix.
- Error after multibyte Unicode characters to verify source location.
- Error recovery without generating excessive cascading diagnostics.

Tests should run on real DSL source and compare spans against the parser's conventions. If messages may be localized, tests can prioritize error codes and structured fields over relying entirely on exact phrasing.

## 19. Design principles for expected-token diagnostics

When building a DSL parser, apply these principles:

1. **Compute the expected set from the current grammar state.** Never use a global token list for the whole language.
2. **Distinguish expected from actual.** Clearly state what the parser needs and what it found.
3. **Include context in messages.** State which declaration, condition, parameter list, or block is active.
4. **Handle EOF as a dedicated case.** State which construct is unclosed or what element is missing.
5. **Use friendly token names.** Display `)` instead of internal enums.
6. **Keep source spans and related spans.** Enable IDEs to highlight errors and matching openers.
7. **Separate diagnostics from quick fixes.** Expected tokens are grammar facts; fixes are suggestions that may need confirmation.
8. **Manage backtracking.** Pick the most informative error, usually from the farthest failure point and matching context.
9. **Controlled recovery.** Insert/delete assumed tokens or synchronize only when justified; always preserve error state.
10. **Curb cascading errors.** Avoid emitting unhelpful secondary errors from an already broken syntax region.
11. **Use structured diagnostics.** Provide error code, expected kinds, actual token, span, and context to all tools.
12. **Test both content and location.** An accurate message pointing to the wrong line/column still frustrates users.

## 20. Conclusion

An expected token indicates which token or token group a parser needs at the current position according to the grammar. Combined with actual token, context, and source span, it forms a syntax diagnostic that helps authors understand and resolve errors.

The expected-token set should be derived from parser state, FIRST/FOLLOW sets, or active grammar alternatives. The parser should distinguish missing tokens, extra tokens, wrong tokens, and EOF, while applying suitable recovery strategies to prevent cascading errors. In backtracking parsers, expected sets must be aggregated carefully to avoid noisy lists.

A user-friendly DSL not only catches invalid input but also clearly explains the awaited construct, the spot to repair, and the valid options. Structured diagnostics, accurate source mapping, and controlled fix suggestions turn the parser into an effective part of the DSL development experience.
