# Incremental Lexers

In a Domain-Specific Language (DSL), the lexer turns source text into a sequence of tokens so the parser can recognize declarations, expressions, statements, and language structures. In a batch compiler, the lexer typically reads the entire file on every compilation. In an IDE or DSL editor, however, users edit text continuously: inserting a character, deleting a brace, renaming a property, or adding a line. If every edit forces the system to re-analyze the entire document from scratch, responsiveness can lag for large files or when many documents are open.

An **incremental lexer** (*incremental lexing*) is a mechanism that updates a token sequence after a small text edit by re-analyzing the potentially affected region and reusing tokens that remain valid. An incremental lexer needs to know the lexical state at restartable points, determine the range affected by an edit, and identify when the new output converges back to the old output. Once converged, downstream tokens can be reused with adjusted positions.

For example, suppose a DSL file has thousands of lines and the user simply changes `order.total` to `order.grandTotal` on line 120. The incremental lexer can restart from a checkpoint shortly before the edit, re-lex the affected part, and then reuse tokens from subsequent lines once the lexer state and token contents match again. If an edit opens a multiline string or comment extending to the end of the file, the region requiring re-analysis may be much larger, potentially reaching the end of the document.

The goal of an incremental lexer is to preserve results equivalent to running a full lexer on the new text version while reducing average work for localized edits. It is a performance and tooling-experience technique; it must never alter the tokenization rules defined by the DSL specification.

## 1. What is an Incremental Lexer?

### Standard lexer

A standard lexer reads text sequentially, recognizes lexemes, and creates tokens. A token usually carries a kind, a value or original text slice, and a source location.

DSL example:

~~~text
policy OrderPolicy {
    when order.total >= 1000 then approveOrder;
}
~~~

The lexer can produce the token sequence:

| Order | Token kind | Lexeme |
|---:|---|---|
| 1 | `POLICY` | `policy` |
| 2 | `IDENTIFIER` | `OrderPolicy` |
| 3 | `LBRACE` | `{` |
| 4 | `WHEN` | `when` |
| 5 | `IDENTIFIER` | `order` |
| 6 | `DOT` | `.` |
| 7 | `IDENTIFIER` | `total` |
| 8 | `GREATER_EQUAL` | `>=` |
| 9 | `NUMBER` | `1000` |
| 10 | `THEN` | `then` |
| 11 | `IDENTIFIER` | `approveOrder` |
| 12 | `SEMICOLON` | `;` |
| 13 | `RBRACE` | `}` |

With a full-scan approach, the lexer typically discards or replaces the old token list and re-scans the entire document after every user edit.

### Incremental lexer

An incremental lexer retains results from the previous analysis. When the document changes, it:

1. Receives the edited text range and the new document version.
2. Finds a safe checkpoint before the edited range.
3. Restores the lexical state at that checkpoint.
4. Scans the new text starting from the checkpoint.
5. Compares newly produced tokens and state against the shifted old tokens.
6. Stops when a safe convergence point is found.
7. Reuses valid old tokens after the convergence point.
8. Updates position tables, diagnostics, and related auxiliary data.

Crucially, the lexer does not merely re-scan the inserted or deleted characters. A tiny edit can alter how downstream characters are interpreted. For instance, adding an opening quote can turn semicolons and keywords across many subsequent lines into string content instead of standalone tokens.

### Local edit example

Before edit:

~~~text
let total = 100;
let tax = 8;
let payable = total + tax;
~~~

After changing `100` to `150`:

~~~text
let total = 150;
let tax = 8;
let payable = total + tax;
~~~

The literal token on the first line changes. If the lexical state at the end of the line and subsequent tokens stay unchanged, the lexer can keep the tokens of the remaining two lines, updating only offsets if text length changed.

## 2. Why Is an Incremental Lexer Needed?

### Fast responsiveness in IDEs

Users expect syntax errors, token highlighting, code completion, and hover info to update almost immediately as they type. Re-scanning a large document after every keystroke can introduce lag, especially when the editor manages multiple files or DSLs with nested strings, comments, and expressions.

### Reusing unaffected results

Most edits in an editor are local. When a user renames an identifier on one line, many tokens in other regions typically remain unchanged in meaning. Reusing tokens reduces scanning work, memory allocations, and downstream work for an incremental parser.

### Supporting continuous analysis

An IDE often maintains a lexer, parser, name resolver, type checker, and diagnostics for open documents. An incremental lexer can supply an updated token stream so the parser only reprocesses affected structural regions.

### Improving experience on large documents

DSLs describing workflows, domain models, rules, or configurations can span thousands to millions of characters. Incremental lexing keeps typical local edits from paying the cost of re-scanning the entire document.

### Reducing work for dependent services

When the lexer identifies which token range changed, the system can propagate that info to the parser, syntax highlighter, and other tools. Still, each component must determine its own dependency scope; unchanged tokens do not guarantee an unchanged AST or semantics.

## 3. Key Characteristics of an Incremental Lexer

An implementation must address the following concerns:

- **Edited region:** which slice of text was inserted, deleted, or replaced?
- **Checkpoints:** at which positions can the lexer restart with complete state?
- **Lexical state:** is the lexer in normal mode, inside a string, comment, interpolation, or another special mode?
- **Re-lexing scope:** how far must it re-scan to guarantee new tokens are accurate?
- **Convergence point:** when are new tokens and state sufficiently equivalent to old results to reuse the suffix?
- **Position shifting:** how do offsets, lines, and columns of old tokens change after an edit?
- **Document version:** do results of an analysis pass still match the text currently displayed in the editor?
- **Error recovery:** how does the lexer behave while the user is mid-way through typing an incomplete construct?

These concerns must be designed together. Storing only a list of tokens without storing lexer state or source versions is usually insufficient for safe re-lexing.

## 4. Data Models for an Incremental Lexer

### Versioned source text

An incremental lexer needs to operate on a consistent text snapshot. Every document version should carry an ID or monotonically increasing version number.

Conceptual model example:

~~~text
DocumentSnapshot
  documentId
  version
  textBuffer
  lineIndex
~~~

`textBuffer` can be an immutable string, rope, or piece table. `lineIndex` translates between offsets and lines/columns. `version` distinguishes tokens created from older content from tokens belonging to newer content.

### Tokens

A token can contain:

~~~text
Token
  kind
  startOffset
  endOffset
  lexemeOrSlice
  leadingTrivia
  trailingTrivia
  lexicalFlags
~~~

Exact fields depend on the lexer. Some lexers attach comments and whitespace to tokens as trivia; others keep them as standalone tokens. A token can store the lexeme directly or keep a span referencing the text buffer.

### Lexical state

Lexical state describes the information needed to resume tokenization accurately from a position. Example:

~~~text
LexerState
  mode
  stringDelimiter
  commentDepth
  interpolationDepth
  indentationStack
  atLineStart
  pendingTokenContext
~~~

Not every DSL needs all of these fields. A simple lexer with only a normal state can use a single state value. A DSL with string interpolation, nested comments, heredocs, indentation-sensitive syntax, or multiple modes may need richer state.

### Checkpoints

A checkpoint is a position where the lexer has saved state so scanning can resume from there:

~~~text
LexerCheckpoint
  sourceOffset
  tokenIndex
  stateBeforeNextToken
  documentVersion
~~~

Checkpoints are typically placed at line starts or convenient token boundaries. However, a checkpoint is safe only if the saved state suffices to reproduce exactly how the lexer continues.

## 5. Lexical State and Why It Must Be Saved

A lexer is not always in the same mode. Identical characters can produce different tokens depending on the current state.

### Multiline strings

Example DSL allowing multiline strings:

~~~text
let message = "Order is pending
and requires manual review";
let status = PENDING;
~~~

If the lexer is inside a string at the end of the first line, characters on the next line remain part of the string token until the closing quote. A checkpoint at the start of the second line must record `mode = STRING`; saving only the offset without saving the mode could cause the lexer to misread `and`, `requires`, or `PENDING` as regular keywords and identifiers.

### Multiline comments

~~~text
/*
  This is a long comment.
  The word when here is not a keyword.
*/
when order.isPaid then approveOrder;
~~~

If the user deletes `*/`, the remainder of the document can become a comment. The lexer must re-lex until comment state converges, or until end of file if the comment never closes.

### Nested comments

If the DSL allows nested comments:

~~~text
/* outer
   /* inner */
   still outer
*/
~~~

The lexer needs to store comment nesting depth, such as `commentDepth = 1` at the end of a line with an open comment. A boolean `insideComment` flag is insufficient when multiple nesting levels must be distinguished.

### String interpolation

A DSL may allow:

~~~text
let message = "Order ${order.id} has total ${order.total}";
~~~

The lexer can switch back and forth between string mode and expression mode upon encountering `${` and `}`. If an edit changes braces inside interpolation, downstream state can change. Checkpoints need to retain the mode stack or equivalent state.

### Indentation-sensitive syntax

For DSLs where indentation is significant, the lexer can emit `INDENT` and `DEDENT` tokens. State must store the indentation depth stack. Changing leading whitespace on one line can change structural tokens on subsequent lines if the stack does not return to its prior state.

### Multi-mode lexers

A DSL can use distinct modes for text regions, expressions, templates, queries, or embedded code blocks. State needs to record the active mode and transition context. If modes are chosen by the parser or external constructs, the lexer-parser boundary must be clearly designed so the incremental lexer has enough state upon restart.

## 6. Safe Checkpoints

Checkpoints prevent the lexer from rewinding to the beginning of the file after every edit. However, picking a checkpoint too close without saving complete state can produce wrong tokens.

### Checkpoints at line starts

A common strategy saves state at the beginning of each line. On an edit, the lexer locates the checkpoint on the line containing the edit start or an earlier line, restores state, and re-scans.

Advantages:

- Maps easily to editors because edits are typically reported by line/column range.
- Limits rewind distance when lexical constructs do not span far.
- Easy to store state for indentation, newlines, and string/comment modes.

Disadvantages:

- Files with very long lines may still require scanning many characters.
- A multiline construct can propagate state across many checkpoints.
- Creating checkpoints too densely increases memory and update overhead.

### Checkpoints at token boundaries

The lexer can save checkpoints every few tokens or at reliable boundaries. This reduces checkpoint count, though edits may require rewinding to an earlier token or farther back to ensure no tokens merge across the edit.

For example, before an edit:

~~~text
count + total
~~~

Inserting a character between `cou` and `nt` alters the identifier token. Inserting `/` right before `*` can join two characters into a `/*` comment delimiter. Hence, the lexer must restart early enough to catch multi-character delimiters and tokens that could merge across the edit position.

### A checkpoint is valid only with complete state

A checkpoint is not merely an offset. It is a pair of position and state:

~~~text
Checkpoint = (offset, lexicalState)
~~~

Two checkpoints at the same offset with different states are not equivalent. Restarting the lexer with the wrong state can alter the very first token and propagate errors forward.

### Choosing a checkpoint before the edited region

If an edit begins at `editStart`, a safe approach chooses the nearest checkpoint whose offset is no greater than `editStart`. For lexers with lookahead or multi-character delimiters, the checkpoint must precede any boundary that could be affected. If the checkpoint sits directly on a confirmed token boundary with complete state, scanning can start from there.

## 7. General Incremental Lexing Algorithm

Suppose the old version has text `S_old`, tokens `T_old`, and checkpoints `C_old`. The user applies an edit replacing `[a, b)` with new text `inserted`. The new version is `S_new`.

A simple post-edit offset shift is calculated as:

~~~text
delta = length(inserted) - (b - a)
~~~

Positions before `a` are unchanged. Positions at or after `b` shift by `delta` in the same coordinate system. Anything inside or overlapping `[a, b)` must be recomputed.

### Processing steps

1. Identify the edit range and the new text snapshot.
2. Locate the nearest safe old checkpoint before `a`.
3. Retain tokens completely preceding the checkpoint.
4. Initialize a new lexer at the checkpoint with its saved lexical state.
5. Scan tokens from the restart position on the new text.
6. Past the edit region, compare the new token sequence with shifted old tokens.
7. Declare convergence only when matching tokens and corresponding lexical state align at a safe boundary.
8. Combine new tokens with the old prefix and the position-shifted old suffix.
9. Update checkpoints, line index, and version metadata.

### Process flowchart

~~~mermaid
flowchart TD
    A[Receive edit and new snapshot] --> B[Find checkpoint before edit]
    B --> C[Restore lexical state]
    C --> D[Scan new token]
    D --> E{Past edit and convergence point found?}
    E -- No --> D
    E -- Yes --> F[Keep new tokens in affected region]
    F --> G[Reuse shifted old token suffix]
    G --> H[Update checkpoints and token cache]
    H --> I[Notify parser/editor of token delta]
~~~

The convergence condition must be defined carefully. Seeing one matching token is not enough; the lexer must verify that post-token state also matches so downstream tokens will be analyzed under the same rules.

## 8. Convergence Points

A **convergence point** is a position after the edited region where the new analysis has returned to the exact same lexical state and token sequence as the previous analysis, after adjusting positions for the edit. From there onward, the old suffix can be reused provided no other dependency alters tokenization.

### Why compare both tokens and state?

Consider two positions with identical characters `abc`. In normal mode, the lexer may produce `IDENTIFIER("abc")`; inside a string, it is merely `STRING_TEXT` content. Same lexeme, different token kind or mode.

Even when the current token matches, state after the token may differ. For instance, a string opener or interpolation delimiter can cause subsequent characters to be read in another mode. Therefore, convergence conditions should include:

- Identical token kind.
- Equivalent lexeme or token content.
- Identical lexical flags affecting subsequent tokenization.
- Identical lexer state after the comparison boundary.
- Unchanged lexer version or configuration dependencies.

### Comparing against offset-shifted old tokens

After an edit, downstream tokens usually change offsets even when their content does not. Hence, old and new spans cannot be compared directly. The lexer must map old positions to new positions using an edit map or `delta`.

For example, if 4 characters are inserted before `approveOrder`, an old token with start offset `100` corresponds to a new token at offset `104`. Comparison must compare content, token kind, and state; spans are checked after shifting.

### Is a single matching token enough?

Not necessarily. A lexer may use lookahead, modes, or line-dependent state. To be safe, require a sequence of consecutive matching tokens with matching start/end states, or compare at a checkpoint where full state is recorded. How many tokens to compare depends on lexer mechanics; there is no fixed number true for all DSLs.

### When convergence does not occur

If an edit alters lexical state all the way to the end of the file, no convergence point exists before EOF. For instance, deleting a multiline comment closer can turn the entire suffix into a comment. In that case, the lexer must scan to the end of the document and produce fresh tokens for the whole affected tail. This is a valid worst case, not an algorithm bug.

## 9. Example: Editing an Identifier and Reusing the Suffix

Before edit:

~~~text
let order = loadOrder();
let total = order.total;
let tax = calculateTax(total);
return total + tax;
~~~

The user changes `total` on line two to `grandTotal`:

~~~text
let order = loadOrder();
let grandTotal = order.total;
let tax = calculateTax(grandTotal);
return grandTotal + tax;
~~~

If the lexer has no contextual keywords dependent on variable names, renaming an identifier only affects that token and downstream offsets. The lexer can:

- Keep tokens from the first line.
- Re-tokenize the region containing the renamed identifier.
- Update offsets of subsequent tokens by the length difference.
- Reuse suffix tokens once state converges.

The parser and name resolver still need to process `grandTotal` references wherever relevant. Unchanged tokenization on a line does not imply its semantic bindings remain unchanged.

## 10. Example: An Edit Changing Multiline State

Before edit:

~~~text
let title = "Order summary";
when order.isPaid then approveOrder;
let status = PENDING;
~~~

The user deletes the closing quote on the first line:

~~~text
let title = "Order summary;
when order.isPaid then approveOrder;
let status = PENDING;
~~~

If DSL strings run until a closing quote, characters from `when` onward can become string content. Tokenization across multiple lines changes. The lexer cannot simply re-scan the first line and reuse the old suffix. It must keep scanning until it finds a closing quote and state returns to normal mode, or until EOF.

This case illustrates that the affected lexing scope is determined by lexical semantics, not merely by the count of edited characters.

## 11. Handling Tokens That Merge Across Edit Boundaries

A common implementation bug is starting the lexer right at the first inserted character and scanning only the new text. Tokens can be formed from characters on both sides of an edit.

Example before edit:

~~~text
count / value
~~~

Inserting `*` right after `/` can form a `/*` comment delimiter depending on DSL rules. Likewise, joining `=` with `=` can form `==`; joining letters and digits can form a different identifier or literal.

Therefore:

- Start from a checkpoint before any token or boundary that could merge.
- Let the lexer reprocess tokens on both sides if the edit touches a token boundary.
- Never reuse a token whose span overlaps the edit region.
- Apply the lexer's exact longest-match and lookahead rules.

Some lexers use maximal munch: choosing the longest matching lexeme. In such lexers, inserting a character can alter an adjacent token even if that token lies outside the inserted slice.

## 12. Trivia, Comments, and Whitespace

Lexers often distinguish syntactically significant tokens from **trivia** such as spaces, tabs, newlines, and comments. How trivia is stored affects incremental lexing and text preservation in editors.

### Trivia attached to tokens

One strategy attaches leading trivia to the following token. Example:

~~~text
Token: IDENTIFIER("order")
Leading trivia: newline + spaces
~~~

If a user edits only a comment or whitespace, the syntactic token may remain unchanged while its trivia changes. The lexer must report trivia changes to formatters or rendering tools if they care about them.

### Comments affecting state

Single-line comments usually end at a newline; multiline comments can span many lines. Editing a comment delimiter can affect every downstream token. Thus, even if the parser ignores comments as syntactic tokens, comment state remains part of lexical state.

### Preserving comments when reusing suffixes

If comments are stored separately, a suffix can be reused only when both tokens and corresponding trivia still match under the system's rules. Never keep old tokens while accidentally dropping new comments or attaching comments to the wrong token after insertions/deletions.

## 13. Incremental Lexers with Newlines and Indentation

A DSL may use newlines as statement terminators or use indentation to define block structure. In that case, editing one line can affect structural tokens on subsequent lines.

### Syntactically significant newlines

If newlines produce `NEWLINE` tokens, inserting or deleting a newline can alter statement boundaries. The lexer must update newline tokens and potentially line-continuation or automatic statement-terminator tokens.

### Indentation-sensitive lexers

A Python-style lexer can maintain an indentation depth stack:

~~~text
indentStack = [0]
~~~

At the start of a new line:

- If indentation exceeds the top of the stack, emit `INDENT` and push the new level.
- If equal to the top of the stack, emit no level-change token.
- If smaller, emit one or more `DEDENT` tokens until matching an existing level.
- If the indentation matches no valid level, report an error per DSL rules.

Example:

~~~text
workflow Order {
    validate;
    if paid:
        approve;
    archive;
}
~~~

If the user increases the indentation of `archive`, `INDENT`/`DEDENT` tokens can change and alter how the parser groups statements. Checkpoints must store the indentation stack, not just normal mode.

### Convergence of indentation state

Even when text tokens on a line look identical to before, the indentation stack might differ because an earlier line changed. The lexer should reuse the suffix only when the stack and all state affecting tokenization return to the prior state.

## 14. Incomplete Documents While the User Is Typing

In an editor, the lexer frequently has to handle programs in an incomplete state. The user may have just typed an opening quote, brace, or keyword without typing the rest yet.

Example:

~~~text
let message = "Order
~~~

At this moment, this may be an unclosed string. The lexer should create a recoverable state or error token rather than halting the entire language service. When the user types the closing quote on the next edit, the lexer updates the affected region.

### Error tokens and recovery states

The lexer can represent:

- Valid tokens.
- Error tokens holding invalid text slices.
- Incomplete states, such as an unclosed string.
- Diagnostics attached to appropriate positions or spans.

Exact policy depends on the lexer. What matters is that the lexer remains callable on the next edit and does not carry over stale error state once content is fixed.

### Error recovery

A lexer can recover by consuming invalid characters, emitting an error token, and continuing from a recognizable boundary. During incremental lexing, recovered regions must also be recomputed if an edit alters the delimiter or offending character.

## 15. Data Structures for Tokens and Checkpoints

An implementation can use a token list paired with a checkpoint index. Conceptual example:

~~~java
record Token(
    TokenKind kind,
    int startOffset,
    int endOffset,
    String lexeme
) {}

record LexerState(
    LexicalMode mode,
    int commentDepth,
    List<Integer> indentationStack
) {}

record Checkpoint(
    int sourceOffset,
    int tokenIndex,
    LexerState state,
    long documentVersion
) {}
~~~

This model is illustrative. In a production system, `LexerState` may need a mode stack, string delimiters, interpolation state, escape state, line info, and other fields. State structures must be immutable or safely copied when creating checkpoints; never let multiple checkpoints share references to a mutable stack that keeps changing.

### Save state before or after a token?

Checkpoints can store state right before the next token or right after the just-scanned token. Both work, provided the contract is consistent. For instance, if a checkpoint stores `stateBeforeNextToken`, upon restart the lexer must begin at `sourceOffset` and scan the next token from that state.

### State snapshots

If state contains stacks or lists, checkpoints must store independent snapshots or a persistent data structure. Holding references to a mutable stack lets later scans mutate older checkpoints and break restarts.

## 16. Pseudocode for Incremental Lexing

The pseudocode below outlines a simple edit on a document with one replacement region. It focuses on principles rather than a specific library API.

~~~text
applyEdit(oldDocument, oldTokens, oldCheckpoints, edit):
    newDocument = oldDocument.apply(edit)

    restart = nearestSafeCheckpointBefore(
        oldCheckpoints,
        edit.start
    )

    newTokens = copyTokensBefore(oldTokens, restart.tokenIndex)
    lexer = Lexer(
        source = newDocument,
        offset = restart.offset,
        state = restart.state
    )

    while not lexer.atEnd():
        token = lexer.nextToken()
        newTokens.append(token)

        if lexer.isPastEditedRegion(edit):
            oldPosition = mapNewOffsetToOldOffset(
                lexer.currentOffset,
                edit
            )

            oldCheckpoint = findComparableCheckpoint(
                oldCheckpoints,
                oldPosition
            )

            if oldCheckpoint exists
               and lexer.state == oldCheckpoint.state
               and recentTokensMatch(
                   newTokens,
                   oldTokens,
                   edit
               ):
                suffix = reuseOldSuffix(
                    oldTokens,
                    oldCheckpoint.tokenIndex,
                    edit.offsetDelta
                )
                newTokens.appendAll(suffix)
                break

    newCheckpoints = rebuildAffectedCheckpoints(...)
    return TokenSnapshot(newDocument.version, newTokens, newCheckpoints)
~~~

In a real implementation, `mapNewOffsetToOldOffset`, `findComparableCheckpoint`, and `recentTokensMatch` must accurately handle edit maps, token boundaries, state, and multiple edits. Do not copy this pseudocode into an algorithm without first specifying the contracts of those helper functions.

### Why compare a window of recent tokens?

Matching state at a single offset might not suffice if the token just created belongs to a modified region or if the lexer uses lookahead not yet reflected in the checkpoint. Some implementations compare a consecutive sequence of tokens along with checkpoint state; window count or length depends on design. The goal is proving the old suffix will still tokenize under the exact same state.

## 17. Mapping Offsets After Edits

When content changes, offsets of downstream text can shift. An incremental lexer needs an edit map to compare old and new tokens as well as update spans.

### Single edit

For an edit replacing old range `[a, b)` with `inserted`, let:

~~~text
delta = insertedLength - (b - a)
~~~

Mapping old positions to new positions:

- `p < a`: position unchanged.
- `p >= b`: new position is `p + delta`.
- `a <= p < b`: position lies inside the replaced region; cannot be mapped directly without special rules.

Spans lying completely before the edit stay untouched. Spans lying completely after the edit shift both endpoints. Spans overlapping the edit must be recreated.

### Multiple edits

Editors may submit one or multiple changes within a single update pass. With multiple edits, apply them in the order and coordinate system specified by the protocol. Some protocols send all ranges relative to the pre-edit text; others send sequential edits against the latest snapshot. The lexer must follow the exact input contract.

### Do not apply old offsets to new text

Old tokens belonging to version `v` must not be sliced directly from a version `v+1` text buffer using old offsets when edits have shifted positions. Keep the old snapshot, map offsets, or use token slices tied to the source version. This is a frequent source of bugs when reusing tokens.

## 18. Text Buffer Organization

Incremental lexing efficiency also depends on the text storage structure. If inserting one character near the start of a huge string copies the entire string, buffer overhead can outweigh lexer savings.

### Strings or contiguous character arrays

Advantages are fast offset access and simplicity. The disadvantage is that mid-document insertions/deletions may copy large chunks of text depending on the runtime.

### Piece tables

A piece table keeps original text and inserted text in separate buffers, while the current document is a list of spans referencing those buffers. Edits create or split pieces rather than copying the entire text.

### Ropes

A rope represents text as a tree of string chunks. Insertions/deletions modify only a handful of tree nodes rather than moving all characters. Ropes suit large documents and frequent edits, though offset, line, and column mappings must be implemented carefully.

### Choosing a data structure

Not every DSL needs a rope or piece table. For small files with infrequent edits, plain strings may suffice. For full-featured editors and large documents, edit-friendly data structures can be worthwhile. Measure end-to-end update latency across buffer, lexer, parser, and diagnostics.

## 19. Combining Incremental Lexing with Incremental Parsing

Incremental lexing updates only tokens. The parser needs to know which token range changed to update the syntax tree. Both components can be designed independently as long as they agree on versions, token identity, and change ranges.

### Token deltas

Instead of returning the full token list, the lexer can supply a delta:

~~~text
TokenDelta
  oldTokenRange: [startIndex, endIndex)
  newTokens: [...]
  documentVersion: 42
~~~

The parser can use the delta to locate potentially affected nodes or productions. If the parser does not support incremental updates, it can still re-parse the updated token list; incremental lexing still benefits highlighting and other services.

### Unchanged tokens do not mean an unchanged AST

An edit may leave token kinds unchanged while changing positions or bindings. For example, renaming an identifier from `limit` to `cap` still yields an `IDENTIFIER` token, yet while the parser might build the same AST shape, name resolution must update symbol references. Hence, downstream layers need visibility into both token contents and appropriate positions/versions.

### Contextual keywords

If a word acts as a keyword only in a specific syntactic context, the lexer can emit a generic `IDENTIFIER` token and let the parser interpret it contextually. This generally keeps the lexer simple and lowers semantic coupling. If the lexer classifies contextual keywords directly based on parser state, incremental restarts must save or restore enough of that context.

### Invalidation scope

The parser may need to re-parse beyond the changed token range due to nested syntactic structures. For instance, inserting an opening parenthesis may leave most lexer tokens intact while forcing the parser to re-group expressions up to the matching closing parenthesis. Thus, incremental parsing scope does not necessarily equal incremental lexing scope.

## 20. Incremental Lexing and Syntax Highlighting

A syntax highlighter classifies tokens for coloring. When the lexer updates tokens, the highlighter can update only affected spans.

### Reusing tokens for highlighting

If token kinds and lexical states remain unchanged, the corresponding highlight spans can normally be preserved. If a token kind switches from `IDENTIFIER` to `STRING_TEXT`, the highlighter must re-color that span and all affected portions.

### Semantic highlighting

Some colors depend on name resolution and types rather than token kinds alone. For instance, two tokens are both identifiers, yet one is a local variable and the other is a type name. An incremental lexer does not compute semantic highlighting on its own; the name resolver and type checker emit separate deltas.

### Tokenization in incomplete documents

An editor can style unclosed strings, unclosed comments, or partial tokens distinctly. As the user keeps typing, the lexer updates state and the highlighter updates affected regions. Incomplete errors should never make all highlighting vanish.

## 21. Constructs That Expand Re-Lexing Scope

Certain constructs can cause a small edit to affect a large portion of the document:

| Construct | Edit | Potentially affected range |
|---|---|---|
| Multiline string | Deleting closing quote | From edit position to next closing quote or EOF. |
| Multiline comment | Deleting `*/` | Potentially up to the next closing delimiter or EOF. |
| Nested comments | Changing delimiter at one level | Until comment depth returns to its prior value. |
| String interpolation | Changing `${`, `{`, or `}` | Can affect the mode stack until the next balanced point. |
| Indentation-sensitive syntax | Changing indentation | Until the indentation stack converges again. |
| Heredoc/template | Changing identifier delimiter | Up to the matching closing delimiter. |
| Escape sequence | Inserting/deleting `\\` | Can alter how the next character and subsequent text are parsed. |
| Multi-character operator | Inserting character at boundary | Adjacent tokens may merge or split. |

This is why incremental lexers rely on state and convergence rather than hardcoding re-scans to a fixed number of lines.

## 22. Optimizing Checkpoints and Token Reuse

Too many checkpoints increase memory usage; too few increase re-scan distance. Designs must balance state storage cost against restart cost.

### Line-based checkpoints

Suited for DSLs with clear newlines and small state. Can be stored on every line or every N lines depending on document size and edit frequency.

### Token-based checkpoints

Suited when lines are very long or tokenization offers frequent safe restart points. Ensure checkpoints never fall mid-token or mid-escape sequence.

### Adaptive checkpoints

The system can increase checkpoint density around frequently edited areas or multiline regions, provided state snapshots remain accurate. Implement adaptive optimizations only when benchmarks demonstrate a clear benefit.

### Structural reuse

When a token suffix is reused, old token objects can be reused if:

- Token content and kind are unchanged.
- Corresponding input state is identical.
- Tokens do not depend on source version in an un-updatable way.
- Spans and trivia can be shifted or expressed via valid source slices.
- Token-attached metadata remains valid.

If tokens store absolute offsets inside immutable objects, shifting positions may require wrappers or new token instances. Another option is storing tokens with relative offsets inside segments and relocating segments to new base offsets.

## 23. Multiple Edits and Continuous Updates

While the lexer is processing one snapshot, the user may keep editing the document. The system must prevent stale results from overwriting newer ones.

### Versioning

Every document change increments the version. Lexer results must be tagged with the input version. Before publishing results, verify that the version is still current.

### Canceling stale tasks

If lexing a huge document takes noticeable time and a new edit arrives, cancel or discard the stale task to prioritize the latest snapshot. However, a canceled task must never leave the token cache in a half-old, half-new state.

### Coalescing edits

When multiple rapid edits occur consecutively, the system can merge them into a larger changed range to reduce restarts. Merging must preserve order and offset mappings. Never merge edits from different versions without applying corresponding range transformations.

### Stale results

Diagnostics or token deltas belonging to older versions must be ignored or explicitly tagged. Otherwise, the editor might display errors at locations no longer matching current content.

## 24. Unicode and Coordinate Systems in Incremental Lexing

Lexers may use byte offsets, Unicode code points, or UTF-16 code units. Edit ranges from the editor may use a different coordinate system from the lexer. Convert accurately before computing restarts, deltas, and spans.

### Editing multi-byte characters

In UTF-8, a single code point can occupy multiple bytes. Never place a checkpoint inside the byte sequence of a single code point. If the editor sends UTF-16 positions, map them to valid byte boundaries.

### Surrogate pairs

In UTF-16, a non-BMP code point takes two code units. If an edit replaces only half of a surrogate pair, text can enter an invalid Unicode state under the system's string representation. The text buffer and editor protocol must define how to handle this.

### Combining marks

One displayed character can span multiple code points. Logical lexer offsets must still rely on the chosen code unit/point unit, not visual cell counts. When rendering errors, the editor maps spans to display columns itself.

### Newlines and tabs

CRLF has two code units or bytes yet normally acts as one logical newline. Tabs can span multiple display columns. Edit mappings and line indices must follow the same convention so checkpoints and diagnostics do not drift.

## 25. Incremental Lexers in Multi-Source DSLs

A DSL program can span multiple files, imports, or includes. Each document should maintain its own lexer state, token cache, and version.

When one file is edited:

- That file's lexer updates tokens for the new snapshot.
- Other files do not need lexical re-analysis if their content is unchanged.
- The parser or name resolver may need to update dependent modules if declarations or interfaces changed.
- If the lexer supports directives altering how other files tokenize, model that dependency explicitly.

For example, a DSL might have a directive configuring lexical mode for an entire module. If changing that directive alters tokenization rules across multiple files, re-lexing only the file containing the directive is insufficient. Good designs keep lexer configuration explicitly per document or module, avoiding hidden cross-file dependencies.

## 26. Distinguishing Incremental Lexing from Incremental Parsing

Both techniques frequently work together, yet they solve different problems.

| Criterion | Incremental lexing | Incremental parsing |
|---|---|---|
| Input | Source text and lexical state. | Token sequence and parser state/structure. |
| Output | New tokens and reused tokens. | New CST/AST and reused syntax nodes. |
| Primary dependencies | Delimiters, modes, escapes, comments, indentation, and token boundaries. | Grammar, nested structure, precedence, and parser state. |
| Impact scope | Can extend until lexical state converges. | Can extend until syntactic structure converges or to a safe production boundary. |
| Common bugs | Wrong token kind or span after an edit. | Wrong syntax tree or invalid node reuse. |

For instance, renaming `total` to `grandTotal` may only change an identifier token in the lexer while the parser reuses nearly the entire expression structure. Name resolution still updates symbol references. Conversely, inserting an opening brace may leave most lexer tokens unchanged while forcing the parser to re-parse a larger expression or block.

## 27. Complexity and Performance

For a full lexer, the cost of one scan is typically (O(n)), where `n` is the text length. For an incremental lexer, the cost of an edit is ideally close to the size of the affected region plus the convergence search window:

~~~text
incremental cost ≈ restart distance + relexed region + convergence check
~~~

When edits are local and state converges rapidly, work can be significantly less than `O(n)`. Still, the worst case remains `O(n)` when an edit alters lexical state all the way to the end of the file.

### Factors affecting performance

- Distance from the edit to the nearest checkpoint.
- Size of the region needing re-lexing before convergence.
- Cost of snapshotting and comparing lexical state.
- How tokens and trivia are stored.
- Text buffer structure and edit mapping.
- Checkpoint density.
- Number of documents and versions retained.
- Cost of emitting token deltas to the parser/editor.

### Measuring properly

Do not measure `nextToken()` alone. Measure the entire path from receiving an edit until token deltas and diagnostics can be displayed. Useful metrics include:

- Characters re-scanned.
- Newly created tokens.
- Reused tokens.
- Checkpoints queried or rebuilt.
- Mean and high-percentile update latencies.
- Memory footprint of token caches and checkpoints.
- Rate of edits scanning all the way to EOF.

Benchmark on realistic documents and common edit patterns before deciding whether complex optimizations are worthwhile.

## 28. Correctness Testing

An incremental lexer must be tested to guarantee results always match a full lexer on the same new snapshot. This is the most important verification because token-reuse bugs can be subtle.

### Differential testing against a full lexer

Process:

1. Create initial text and run the full lexer to get golden tokens.
2. Apply an arbitrary edit to the text.
3. Run the incremental lexer using the old token cache and checkpoints.
4. Independently run the full lexer on the entire new text.
5. Compare token sequences, lexemes, spans, trivia, lexical state, and related diagnostics.
6. Repeat across many edits and many constructs.

Incremental output must match full lexer output under the chosen contract. If internal token IDs differ due to reuse versus fresh allocation, compare token content and semantics rather than requiring identical object IDs.

### Property-based testing

Generate valid or near-valid DSL text, then randomly generate insertions, deletions, and replacements. After each edit, compare incremental results with full lexing. This uncovers tricky boundary cases such as multi-character delimiters, escapes, and Unicode.

### Test case categories

| Category | Examples |
|---|---|
| Intra-token edits | Changing one character inside an identifier or number. |
| Token boundaries | Inserting/deleting characters that form/split `=`, `==`, `/*`, `*/`. |
| Strings | Adding/removing quotes, escapes, multiline strings. |
| Comments | Opening/closing comments, nested comments. |
| Interpolation | Adding/removing `${`, `{`, or `}`. |
| Indentation | Changing tabs, spaces, or indentation levels. |
| Newlines | LF, CRLF, CR, inserting/deleting trailing EOF newline. |
| Unicode | Multi-byte UTF-8, surrogate pairs, combining marks. |
| EOF | Deleting last token, adding unclosed delimiter, adding trailing whitespace. |
| Multiple edits | Inserting and deleting at multiple positions within one version update. |
| Versioning | Discarding stale results when a newer snapshot already exists. |
| Error recovery | Incrementally fixing an error token into a valid token. |

### Testing state and checkpoints

Beyond comparing final tokens, verify state at corresponding checkpoints. A state bug might not manifest in the immediate next token yet break tokens many lines later.

## 29. Performance Testing and Worst-Case Scenarios

An incremental lexer can be correct yet deliver little benefit if it routinely re-scans most of the document. Benchmark representative cases:

- Changing one character in a short identifier.
- Inserting a line at the beginning, middle, and end of a file.
- Changing the delimiter of a multiline string.
- Deleting a comment delimiter near the top of a file.
- Edits inside files with indentation-sensitive syntax.
- Editing multiple regions in a single editor sync batch.
- Rapid continuous typing while a prior lexing task is still running.

In particular, test non-converging cases that scan to EOF. The system must remain correct without hanging or leaving a corrupted token cache, even though latency cannot match a purely local edit.

## 30. Common Design Mistakes

**Re-lexing only the inserted text slice.** Tokens can merge across edit boundaries, and state can affect the suffix. Restart from a safe checkpoint.

**Omitting lexical state from checkpoints.** The lexer could restart in normal mode even when actually inside a string or comment.

**Placing checkpoints mid-token or mid-Unicode code unit.** Restarting can produce corrupt lexemes or invalid byte sequences.

**Stopping upon seeing a single matching token.** Compare state and enough context to prove the old suffix remains valid.

**Comparing old and new offsets directly.** Edits shift downstream positions. Use an edit map or offset mapping.

**Reusing tokens with stale spans.** Old tokens can point to different text after buffer updates. Shift spans or use source slices tied to snapshots.

**Mishandling multiline constructs.** Deleting a quote or comment delimiter can change tokens all the way to EOF.

**Ignoring trivia.** Comments and whitespace may be needed by formatters, editors, or newline rules; the token cache must update them accurately.

**Mixing lexical state with parser semantics without a contract.** If the lexer relies on parser context, checkpoints must save enough state—or the architecture should move contextual interpretation to the parser.

**Letting stale results overwrite newer results.** Tag snapshots with versions and discard outdated outputs.

**Testing only ASCII and simple edits.** Unicode, CRLF, escapes, and nested delimiters are where position and state bugs hide.

## 31. Process for Implementing an Incremental Lexer

A practical workflow may include:

1. **Specify tokens and state:** list tokens, delimiters, lexer modes, comments, strings, interpolation, indentation, and newline rules.
2. **Build a full lexer as ground truth:** ensure the full lexer handles incomplete text per your chosen policy.
3. **Define snapshots and versions:** every document has consistent content, an ID, and an explicit version.
4. **Define the edit model:** specify ranges, edit ordering, coordinate systems, and delta calculation.
5. **Design checkpoints:** choose checkpoint placement and complete lexical state snapshots.
6. **Implement restart:** find a safe checkpoint before the edit and initialize the lexer with its state.
7. **Implement convergence:** compare new tokens and state against position-mapped old tokens.
8. **Reuse the suffix:** re-attach the old tail only after proving convergence; update spans, trivia, and metadata.
9. **Integrate token deltas:** emit changed token ranges to the parser, highlighter, and dependent services.
10. **Differential test:** compare incremental vs. full lexing after single edits and random edit sequences.
11. **Benchmark:** measure latency, characters re-scanned, token reuse, memory, and EOF worst cases.
12. **Handle versioning and cancellation:** ensure results are published only for the still-current snapshot.

## 32. Example Incremental Lexer Architecture for a Policy DSL

Suppose a DSL has the constructs:

~~~text
policy OrderPolicy {
    // rule comment
    when order.payment.status == ACCEPTED then approveOrder;
}
~~~

The lexer supports identifiers, keywords, operators, single-line comments, strings, and blocks. The architecture can look like:

~~~text
TextBuffer
  └── DocumentSnapshot(version, lineIndex)

IncrementalLexer
  ├── TokenCache(version, tokens)
  ├── CheckpointIndex(offset, state, tokenIndex)
  ├── EditMapper
  ├── RestartSelector
  ├── Scanner
  └── ConvergenceDetector

Output
  ├── TokenDelta
  ├── NewCheckpointIndex
  └── LexicalDiagnostics
~~~

When the user changes `ACCEPTED` to `DECLINED`, the lexer receives the edit, locates the checkpoint before the token, re-scans, and confirms normal state at the end of the token. If subsequent tokens and corresponding states match the old suffix, it reuses the rest. The parser then updates the syntax tree; the name resolver and semantic analyzer update dependent bindings.

If the user deletes `//` before `rule comment`, the following text can become regular tokens instead of a comment. The lexer must re-scan until the newline to determine the new state and tokens. If the DSL uses multiline block comments, the affected scope can span much farther.

## 33. Boundary Between Incremental Lexing and Semantic Analysis

The lexer should remain responsible for recognizing tokens based on lexical rules and lexical state. Some DSLs have contextual keywords or type-dependent tokens, yet putting too much semantic logic into the lexer complicates incremental lexing.

For instance, the word `order` can be an identifier everywhere, while whether it represents a variable, type, or entity name is decided during name resolution. This separation lets the lexer reuse tokens when only declarations in a scope change, while the name resolver updates bindings.

If a keyword carries special meaning only in one production, the lexer can emit an identifier token and let the parser interpret it contextually. If the lexer genuinely requires context from the parser, that context must become part of restart and convergence state. Avoid hidden state that causes identical text and identical lexical state to yield different tokens.

## 34. Deliverables When Designing an Incremental Lexer

A complete incremental lexer design typically produces:

- **Lexical specification:** tokens, longest-match, comments, strings, escapes, interpolation, newlines, and indentation.
- **Lexical state model:** modes and stacks needed to restart accurately.
- **Checkpoint model:** positions, token indices, state snapshots, and versions.
- **Edit model:** ranges, offset mapping, update ordering, and Unicode rules.
- **Convergence algorithm:** conditions comparing tokens, state, and suffix reuse.
- **Token cache:** how lexemes, spans, trivia, metadata, and identity are stored.
- **Versioning mechanism:** discarding stale results and handling rapid consecutive edits.
- **Token delta interface:** how changes are reported to the parser and editor.
- **Test suite:** differential, property-based, Unicode, multiline, error recovery, and worst-case tests.
- **Performance metrics:** re-scanned text volume, token reuse, latency, and memory usage.

Incremental lexers keep DSLs responsive in editors by re-analyzing only what is genuinely affected and reusing results that remain valid. To achieve this, the lexer must save complete state at checkpoints, track post-edit positions accurately, and stop only once the new state converges with the old state. Multiline constructs, comments, string interpolation, indentation, and Unicode can expand the re-analysis range; that is an inherent consequence of preserving lexical semantics. When an incremental lexer always matches a full lexer on the same snapshot and is verified against realistic edit sequences, it becomes a reliable foundation for incremental parsers, syntax highlighting, and IDE language services.
