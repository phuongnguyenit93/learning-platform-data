# Recovery to Report Multiple Errors

When parsing a DSL program, the parser may encounter input violating the grammar: a missing `}`, missing value after `=`, wrong delimiter, or misplaced declaration. The simplest approach is to stop immediately at the first error. However, authors then have to fix errors one by one and re-run the tool repeatedly. For DSLs used in IDEs, configuration files, or build pipelines, a better experience is when the parser can **recover after an error to keep parsing and report multiple errors in a single pass**.

Syntax error recovery is the mechanism enabling a parser to skip or temporarily patch an invalid portion of input, returning the parse state to a point where analysis can resume. The goal is to find additional independent errors further down while preserving the structure of valid sections. Recovery serves diagnostics and partial syntax-tree construction only; the parser must never treat temporarily patched input as a valid program ready for execution without validation.

## 1. Why is error recovery needed?

Suppose a user writes a configuration file:

```text
service "catalog" {
    replicas =
    port 8080
    image = "catalog:2.0"
}

service "billing" {
    replicas = 2
    port = 9090
```

The document has several issues: a missing value after `replicas =`, a missing `=` before `8080`, and a missing closing brace for service `billing`. If the parser stops at the first error, the user sees only one message even though multiple errors could be fixed at once.

Recovery enables the parser to:

- Report the first error at the exact spot.
- Skip the unparseable fragment or create a representative error node.
- Find the next synchronization point such as a newline, `}`, or keyword `service`.
- Continue parsing subsequent declarations.
- Collect multiple diagnostics in one run.

This capability is especially valuable in IDEs, where documents are routinely incomplete while typing. In configuration checkers or build tools, it also reduces edit-compile cycles.

## 2. Distinguishing error detection from error recovery

Error detection determines that the current token or construct is invalid per the grammar. Error recovery decides what the parser does next to keep going.

For example, the grammar requires:

```ebnf
Property = IDENTIFIER, "=", Expression ;
```

Yet the input is:

```text
port 8080
```

The parser detects that `=` is required after `IDENTIFIER`, whereas the next token is `INTEGER`. Next, the parser can:

- Report an error and skip to the newline.
- Assume `=` was omitted, insert a synthetic token, and try parsing `8080` as the value.
- Delete `8080` if treated as an extra token, though that may not preserve author intent.
- Emit an `ErrorProperty` node and continue at the next property.

Error detection is mandatory; recovery is a policy depending on the DSL type, parser architecture, and desired tooling experience. A parser may employ different strategies at different grammar positions.

## 3. Fail-fast vs. multi-error parsing

### 3.1. Stopping at the first error

A fail-fast parser halts as soon as it meets a syntax error. This is simple—parser state needs no extra recovery branches, and error messages typically reflect the direct cause.

Fail-fast suits scenarios like network inputs requiring immediate rejection, small internal parsers, or cases where continuing risks misinterpretation. However, for human-edited documents, users must fix errors one by one across multiple runs.

### 3.2. Continuing past errors

Multi-error parsing aims to collect multiple errors in one pass. The parser does not need to recover every mistake by perfectly guessing author intent; it only needs a safe point to resume and preserve independent constructs downstream.

For instance, if a property inside a `service` block has bad syntax, the parser can skip to the next newline or `}` and continue at the next property. If a block fails to close properly, the parser can synchronize at the keyword starting the next top-level declaration.

### 3.3. Partial parse results

After recovery, the parser can return:

- An AST containing valid nodes.
- Error nodes or placeholders in unparseable regions.
- A list of diagnostics.
- A status indicating the document has errors and cannot execute.

Having an AST does not mean the program is valid. Runtime or code generation must demand a model that has passed required validation steps.

## 4. Panic-mode recovery

Panic-mode recovery is a common strategy: upon hitting an error, the parser discards tokens until reaching a synchronization token where parsing can safely continue.

For example, in a DSL using semicolons to terminate statements, the synchronization token set might be:

```text
;  }  EOF
```

In a declarative DSL, synchronization points might include:

```text
service  workflow  rule  module  }
```

The parser skips tokens until one of these points, then returns control to the matching grammar rule.

### 4.1. Synchronization token sets

Synchronization sets must be chosen by context. A `}` can close the current block; `service` can start a new top-level declaration. Inside a parameter list, `,` or `)` can be suitable synchronization points.

Examples:

| Error context | Usable synchronization tokens | Reason |
|---|---|---|
| Property inside a block | newline, `;`, `}` | Ends property or block |
| Parameter list | `,`, `)`, `}` | Finds element or call boundary |
| Top-level declaration | declaration-starting keywords, EOF | Starts next independent construct |
| Conditional expression | `then`, `)`, `{`, `;` | Returns to expression/statement boundary |
| Entire document | EOF | Definite end point |

If the synchronization set is too narrow, the parser may skip large valid sections. If too broad, it may stop at a token that cannot reliably restore context. Define tailored synchronization sets for each major grammar rule.

### 4.2. Panic-mode example in a property block

Suppose the parser reads:

```text
service "catalog" {
    replicas = 3
    port 8080
    image = "catalog:2.0"
    enabled = true
}
```

After detecting the missing `=`, the parser can skip `port 8080` up to the next newline. Then it resumes at `image` and `enabled`, retaining valid properties.

If the DSL permits multiline expressions, newline is not always a safe synchronization point. In that case, the parser can use `;`, block closing braces, or tokens starting the next property based on the grammar.

### 4.3. Guaranteeing parser progress

A frequent recovery bug is returning to the same spot without consuming a token, causing an infinite loop on the same error. Every recovery branch must guarantee at least one of:

- Consuming at least one token.
- Transitioning to another rule able to handle the current token.
- Terminating parsing at EOF.
- Flagging error state and returning control to a caller with a clear synchronization point.

A progress guarantee prevents infinite loops on malformed input.

## 5. FIRST, FOLLOW, and synchronization points

In grammar theory, FIRST and FOLLOW sets assist in selecting synchronization tokens.

- `FIRST(A)` is the set of tokens that can appear first in strings derived from symbol `A`.
- `FOLLOW(A)` is the set of tokens that can appear immediately after symbol `A` in a valid derivation.

When the parser is analyzing construct `A` and hits an error, tokens in `FOLLOW(A)` are good candidates to stop skipping, as they likely mark where `A` ends.

For instance, if `Property` sits inside `ServiceBody`, tokens starting the next property belong to `FIRST(Property)`, while `}` belongs to `FOLLOW(Property)` since it ends the property list. Practical synchronization sets often combine FOLLOW tokens with sibling-construct starters.

Do not apply FIRST/FOLLOW mechanically. If the grammar has many alternatives or complex expressions, consider calling context and delimiter state. A token can be a safe synchronization point in one rule yet unsafe in another.

## 6. Phrase-level recovery

Phrase-level recovery tries a local fix for a small error rather than discarding everything up to a distant synchronization point. The parser can hypothesize a simple edit such as insertion, deletion, or substitution.

Three basic operations:

- **Insertion:** assume the author forgot a required token, e.g., inserting `=` or `)`.
- **Deletion:** drop an extra token, e.g., duplicate commas.
- **Substitution:** treat the current token as another token when an obvious local repair exists.

Example input:

```text
replicas 3
```

If the grammar expects `replicas = INTEGER`, the parser can insert a synthetic `=` token before `3` and parse the rest. The diagnostic must still report the missing `=`; the synthetic token serves recovery only.

### 6.1. Inserting synthetic tokens

A synthetic token does not appear in source text, yet is created temporarily by the parser to continue. It should be flagged `synthetic` with an empty span at the insertion spot.

Example:

```text
Token(type=EQUALS, synthetic=true, span=[offset, offset))
```

This keeps the AST in its expected shape while letting diagnostics and formatters know the token was absent from source.

### 6.2. Deleting extra tokens

If input is:

```text
replicas = = 3
```

The parser can drop the second `=` and proceed to parse `3`. Yet if the dropped token actually belonged to a valid construct in another context, automatic deletion can distort intent. Phrase-level recovery should be reserved for simple, low-surprise edits.

### 6.3. Choosing local repairs

A common heuristic inspects the current and next tokens:

- If the next token fits the current slot, consider deleting the current token.
- If the current token fits after inserting one required token, consider inserting that token.
- If both seem plausible, avoid guessing and fall back to panic mode.

This is only a heuristic. The parser must emit a diagnostic and never silently treat patched text as authoritative source.

## 7. Error productions

Error productions are grammar rules added intentionally to recognize common error patterns and allow parsing to continue.

Normal grammar example:

```ebnf
Property = IDENTIFIER, "=", Expression, ";" ;
```

An error branch can be added to recognize a missing expression:

```ebnf
Property = IDENTIFIER, "=", Expression, ";"
         | IDENTIFIER, "=", ERROR, ";" ;
```

Here `ERROR` is a special parser or generator symbol, not necessarily a lexer-emitted token. Upon encountering `name = ;`, the parser builds an error property, reports a missing expression, and continues after `;`.

Error productions are valuable when common mistakes have clear patterns—missing values, missing delimiters, or incomplete declarations. However, adding too many error branches clutters the grammar and can create new conflicts. Only model cases with clear diagnostic benefits.

## 8. Recovery in recursive descent parsers

In recursive descent, each parse function can take or define its own synchronization set. When a function fails to find an expected token, it emits a diagnostic and skips tokens until reaching a sync point.

Simplified Java example:

```java
void parseProperty() {
    if (!check(TokenType.IDENTIFIER)) {
        reportError("Expected property name", peek());
        synchronizeProperty();
        return;
    }

    Token name = advance();

    if (!match(TokenType.EQUALS)) {
        reportError("Expected '=' after property name", peek());
        synchronizeProperty();
        return;
    }

    Expression value = parseExpression();
    consume(TokenType.SEMICOLON, "Expected ';' after property");
    properties.add(new PropertyNode(name, value));
}

void synchronizeProperty() {
    while (!isAtEnd()) {
        if (previous().type() == TokenType.SEMICOLON) {
            return;
        }

        if (check(TokenType.RIGHT_BRACE)) {
            return;
        }

        if (check(TokenType.IDENTIFIER) && looksLikePropertyStart()) {
            return;
        }

        advance();
    }
}
```

This is an illustrative example, not a complete parser. `looksLikePropertyStart()` must reflect the actual grammar to avoid mistaking an identifier inside an expression for a new property. Synchronization functions must be context-aware and ensure callers know whether the current token was consumed.

### 8.1. Who owns consuming the synchronization token?

A classic loop bug happens when neither recovery nor the caller consumes the token at the synchronization point. A common convention:

- `synchronize` stops *before* the synchronization token without consuming it.
- The caller resumes by parsing that token as the next element.

Or alternatively:

- `synchronize` consumes the terminating token like `;`.
- The caller resumes from the token after the terminator.

Either convention works if applied consistently. Never let individual parse functions pick different conventions arbitrarily.

## 9. Recovery in LR parsers

LR parsers typically rely on a state stack and lookahead token. Many parser generators support a special `error` token in grammar rules. Upon hitting an error, the parser can:

1. Emit a diagnostic at the unexpected token.
2. Pop states from the stack until finding a state able to shift the `error` token.
3. Shift the `error` token onto the stack.
4. Discard input tokens until finding one the parser can continue processing.
5. Resume parsing per the grammar.

Exact mechanics depend on the parser generator. Some tools require several consecutive valid tokens to be parsed before raising another error, preventing duplicate messages for one mistake.

Grammar rules may include forms like:

```text
statement : error ';'
```

This rule lets the parser skip broken tokens up to a semicolon, then continue at the next statement. Synchronization points must fit the DSL structure; if `;` is used everywhere yet the DSL omits semicolons, choose another token like `}` or declaration-opening keywords.

## 10. Tracking delimiters during recovery

Open and close delimiters such as `(`, `)`, `[`, `]`, `{`, `}` form nested structures. While skipping tokens, a parser may encounter a `}` belonging to a child or parent block. Without tracking depth, it can synchronize prematurely and discard downstream code.

One strategy maintains a delimiter stack or depth counter:

- When skipping `(`, increment parenthesis depth; on `)`, decrement depth.
- Do the same for `[` / `]` and `{` / `}`.
- Treat a closing delimiter as a synchronization point only at the matching nesting level.

For example, while recovering inside a list:

```text
values = [1, broken(2, 3, 4]
next = 10
```

`]` appears while `broken(` is still open. The parser must decide whether to insert `)` before `]` or skip to a safe spot. Stopping blindly at `]` without understanding delimiter state causes subsequent structures to misparse.

Not every parser needs a separate delimiter stack; recursive descent parsers may already reflect depth on the call stack. Still, whenever recovery skips tokens, nesting state must be handled consistently.

## 11. Limiting cascading errors and duplicate diagnostics

A syntax error can desynchronize the parser. Subsequent tokens get misinterpreted and generate floods of diagnostics that do not reflect independent mistakes.

Example:

```text
service "catalog" {
    replicas =
    port = 8080
}
```

If the parser misses that `replicas`'s expression is absent and treats `port` as part of the expression, it could emit errors on `port`, `=`, `8080`, and `}`. Yet the sole root cause is the missing value after `replicas =`.

Techniques to curb cascading errors:

- Synchronize at reliable structural boundaries.
- After an error, require the parser to consume a few valid tokens before emitting another error.
- Cap diagnostics within a source region.
- Merge errors sharing the same cause or span.
- Distinguish root errors from recovery-induced errors.
- Avoid emitting multiple diagnostics on the same token simply because several rules failed.

### 11.1. Error distance

Some parsers apply error distance: after emitting an error, the parser must successfully parse a number of tokens before reporting the next error. For instance, only allow a new error after three valid tokens are consumed.

This reduces duplicate messages, though it can hide an independent error immediately following the first. Tune error distance to the DSL structure and diagnostic priorities.

### 11.2. Error limits

On heavily corrupted files, a parser can emit thousands of errors and consume excessive time or memory. Cap diagnostics—e.g., stop after 100 errors and report "maximum error limit reached". Limits should be configurable and must never cause the parser to claim the document is valid.

## 12. Error nodes in ASTs and partial syntax trees

To preserve structure past an error, the AST can support error nodes or missing nodes.

Example:

```java
sealed interface Expression
    permits NumberLiteral, NameExpression, BinaryExpression, ErrorExpression {
}

record NumberLiteral(String text) implements Expression {}
record NameExpression(String name) implements Expression {}
record BinaryExpression(
    Expression left,
    TokenType operator,
    Expression right
) implements Expression {}
record ErrorExpression(SourceSpan span, String message) implements Expression {}
```

If the expression after `=` is missing, the parser can emit an `ErrorExpression` at that location. The rest of the AST can still contain valid properties and declarations.

Error nodes should carry enough metadata for IDEs to highlight broken regions and prevent later passes from emitting secondary errors. The type checker can assign a special error type to `ErrorExpression` to halt useless diagnostic propagation. Code generators and runtimes must reject models containing error nodes.

### 12.1. Missing tokens vs. error tokens

These can be distinguished:

- **Missing node/token:** the parser assumes a required element is absent and creates a zero-width placeholder at the spot.
- **Error node/token:** the parser encountered an uninterpretable input region and preserves that slice as an error.

For example, missing `)` can produce `MissingToken(RIGHT_PAREN)`; a sequence of invalid tokens between two delimiters can produce an `ErrorNode` spanning the skipped slice.

Keeping accurate spans lets formatters and quick fixes propose inserting tokens in the exact spot without disturbing other content.

## 13. Error recovery from the lexer

The lexer can also encounter errors such as unclosed strings, invalid escapes, or disallowed characters. If the lexer halts immediately, the parser cannot report later errors.

The lexer can emit an error token or diagnostic and continue searching for a safe boundary. Example:

```text
message = "unterminated
port = 8080
```

If the grammar forbids multiline strings, the lexer can report an unclosed string at line end and continue on the next line. However, if the DSL permits multiline strings, newline is not a safe recovery point; the lexer must seek the closing quote or EOF per string literal rules.

Error tokens should carry the error category and source span. The parser must recognize that the token represents a broken region already handled by the lexer, avoiding emitting a redundant generic syntax error for the same cause.

## 14. Recovery in incomplete IDE documents

While a user types, states like missing `}`, unclosed quotes, or unfinished expressions are normal. An IDE parser must tolerate temporarily invalid documents and still provide useful information.

Example of user typing:

```text
workflow "release" {
    task "compile" {
        retries =
```

The parser can produce a partial tree:

```text
Workflow
  name: "release"
  Task
    name: "compile"
    retries: ErrorExpression / MissingExpression
```

It can continue displaying recognized structure, suggesting appropriate value types, and flagging the missing expression slot. As the user keeps typing, the parser updates the tree and diagnostics.

An IDE may use an incremental parser, yet recovery must guarantee results belong to the current revision. Diagnostics from an older text version must never linger after the user fixes the error.

## 15. Good diagnostics when multiple errors exist

A diagnostic should hold structured data instead of just a message string. Helpful fields:

- Stable error code, e.g., `DSL-PARSE-EXPECTED-EQUALS`.
- Severity: error, warning, or information.
- Explanatory message.
- Source ID and primary span.
- Expected token or construct.
- Related locations, if any.
- Quick fix suggestion if safely determinable.
- Flag indicating whether detected directly or during recovery.

Example output:

```text
config.dsl:3:10: error DSL-PARSE-EXPECTED-EQUALS
Expected '=' after property name 'port'.
    port 8080
         ^^^^

config.dsl:8:1: error DSL-PARSE-EXPECTED-RIGHT-BRACE
Expected '}' to close service 'billing'.
```

Diagnostics should be sorted by source location, even though internal detection order might differ. If multiple parsers or modules run in parallel, the aggregation layer must sort deterministically so users do not see error ordering shuffle across runs.

## 16. Comprehensive example: recovery in a configuration DSL

Consider the input:

```text
service "catalog" {
    replicas =
    port 8080
    image = "catalog:2.0"
}

service "billing" {
    replicas = 2
    port = 9090
```

A parser can proceed as follows:

1. Read `service "catalog" {` and create the service node.
2. See `replicas =` then encounter `port`; emit a missing-expression error.
3. Recover to the start of the next property, creating `ErrorProperty` for `replicas`.
4. Encounter `port 8080`; emit a missing-`=` error. Insert a synthetic `=` token if the grammar allows local repair; otherwise skip to newline.
5. Parse `image = "catalog:2.0"` normally.
6. Close service `catalog` at `}`.
7. Parse service `billing` and its valid properties.
8. Reach EOF with block `billing` still open; emit missing `}` at EOF and create a missing token.

The resulting AST retains both services, valid properties, and error nodes in broken slots. The diagnostics list contains the independent errors. The system still flags the document invalid and refuses to execute the config until errors are resolved.

## 17. Designing synchronization points for a DSL

Good synchronization points lie at clearly recognizable structural boundaries. When designing a DSL, consider:

- Does each statement have an explicit terminator?
- Do blocks have dedicated closing tokens or rely purely on indentation?
- Do top-level declarations start with distinct keywords?
- Do lists have explicit separators and closing delimiters?
- Do expressions have terminators or delimiters so the parser knows where to stop?
- Can nested structures recover using delimiter depth?

For example, DSLs using `;` to end every statement are typically easier to synchronize than DSLs relying strictly on newlines, especially when expressions span lines. Likewise, declarative DSLs with curly braces and clear keywords recover cleanly at `}` or declaration-opening keywords.

There is no need to force delimiters into every DSL purely for easier recovery. Balance syntactic naturalness and user expectations. Still, clear structural boundaries benefit parsers, formatters, and error reporting alike.

## 18. Common mistakes

- **Skipping too few tokens:** the parser hits the exact same error and loops forever.
- **Skipping too many tokens:** one local mistake wipes out many valid declarations downstream.
- **Using one sync set for every rule:** stopping points mismatch context.
- **Not tracking delimiters:** stopping at a closing brace belonging to a child or parent at the wrong nesting level.
- **Inserting unmarked tokens:** the AST appears valid and users do not realize the parser patched it temporarily.
- **Executing erroneous ASTs:** recovered data gets mistaken for a valid program.
- **Reporting cascading errors:** one root mistake spawns numerous duplicate diagnostics.
- **Omitting spans:** users do not know where the error lives.
- **Not capping error counts:** heavily broken files generate excessive messages and exhaust resources.
- **Failing to separate lexer and parser errors:** the same mistake gets reported twice at two layers.
- **Nondeterministic recovery:** identical inputs produce different outputs due to unstable state or traversal order.

## 19. Workflow for implementing multi-error recovery

Recovery can be built through these steps:

1. **Identify structural boundaries:** list opening tokens, block closers, delimiters, and EOF.
2. **Design per-rule sync sets:** base them on FOLLOW tokens and sibling-construct starters.
3. **Select recovery strategies:** panic mode, phrase-level, error productions, or a hybrid.
4. **Define sync-token ownership:** decide whether recovery consumes or preserves the stopping token.
5. **Guarantee progress:** every recovery pass must consume tokens, advance state, or terminate.
6. **Build partial ASTs:** use error nodes or missing nodes to retain structure.
7. **Control diagnostics:** limit duplicate errors and distinguish root errors from derived ones.
8. **Preserve source locations:** every synthetic token and error node needs an accurate span.
9. **Block execution on errors:** pass only validated models to runtime or backend.
10. **Synchronize with IDEs:** bind diagnostics and ASTs to the active document revision.

## 20. Design principles

- **Prefer recovering at safe boundaries:** retain as much valid structure as possible.
- **Choose sync points by context:** avoid a single skip rule everywhere.
- **Combine FIRST/FOLLOW with delimiters:** use grammar and nesting state to find continuation points.
- **Use local repairs sparingly:** insert or delete tokens only when the fix is clear.
- **Flag synthetic content:** never hide temporary parser repairs.
- **Maintain controlled partial ASTs:** error nodes keep tools working without pretending the program is valid.
- **Prevent cascading errors:** separate root causes and apply error distance or diagnostic caps when fitting.
- **Guarantee progress:** recovery must never loop infinitely at the same position.
- **Protect the runtime:** never execute models containing syntax or semantic errors.
- **Keep results deterministic:** identical input and grammar must yield identical diagnostics and sync points.

Recovering to report multiple errors gives DSL authors fuller feedback in a single analysis pass. The mechanism combines fitting synchronization points, controlled local repairs, partial ASTs, and diagnostic governance so parsing proceeds without scrambling downstream structures. When every recovery branch guarantees progress, preserves source locations, and separates temporary models from valid ones, a DSL delivers effective error remediation across both CLIs and IDEs.
