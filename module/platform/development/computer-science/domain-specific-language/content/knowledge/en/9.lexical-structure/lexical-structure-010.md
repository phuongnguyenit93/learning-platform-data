# Source Location

In a Domain-Specific Language (DSL), a **source location** (or **source position**) indicates where a token, syntax node, declaration, or error originates inside a source document. This information lets tools pinpoint exact mistakes, take users to the right line in an editor, display quick fixes, trace structural origins, and link generated code back to the original DSL program.

For example, suppose a user writes:

~~~text
policy OrderPolicy {
    when order.totla > 1000 then approveOrder;
}
~~~

If the `Order` domain model has no `totla` property, the semantic checker must report the error right on that property name. Generic messages like "invalid program" force users to hunt for the mistake themselves. A helpful diagnostic points to the file, line, column, and relevant text snippet, potentially suggesting `total`.

To accomplish this, the lexer, parser, AST, semantic checker, and editor tools must share a unified location convention. If each component computes offsets, lines, and columns differently, error messages can point to the wrong character—especially when files contain Unicode, tabs, mixed line endings, macro expansions, or generated code.

## 1. What Is a Source Location?

A source location identifies the slice of input that produced a program element. That input is usually a textual DSL file, though it can also be a graphical document, database configuration, generated snippet, or payload received from a service.

For textual DSLs, a source location typically includes:

- **Source identifier:** file, URI, document name, or input source ID.
- **Start offset:** character or code-unit index where the source slice begins.
- **End offset:** position immediately after the last character of the slice, when using half-open intervals.
- **Line:** line number containing the position or source slice.
- **Column:** horizontal position within the line.
- **Source snippet:** original text represented by the token or syntax node.
- **Source version:** document version referenced by the location, useful in editors and incremental processing.

For example, token `totla` might be recorded as:

~~~text
Source: policies/order.dsl
Start offset: 37
End offset: 42
Start line: 2
Start column: 20
End line: 2
End column: 25
Text: "totla"
~~~

The numbers are purely illustrative; exact values depend on full file contents and the chosen counting convention.

### Source position vs. source range/span

Two concepts are typically used together:

- **Source position:** a single point in source, such as a cursor location or the start of a token.
- **Source range** or **source span:** a slice of source with start and end points, such as the entire name `totla` or the whole expression `order.total > 1000`.

A diagnostic usually needs a span to highlight the problematic segment. A navigation action may only need a position. In API design, distinguish them clearly so a point is never confused with a slice.

## 2. Where Are Source Locations Used?

Source locations do more than power error messages. They are foundational metadata across the entire DSL lifecycle.

| Component | How source locations are used |
|---|---|
| Lexer | Attaches start/end spans to each token; reports invalid characters. |
| Parser | Pinpoints syntactic constructs; reports missing tokens or malformed structures. |
| CST and AST | Links syntax nodes back to the source slices that created them. |
| Name resolver | Points to nonexistent variables, types, properties, or actions. |
| Type and semantic checker | Flags ill-typed expressions, rule violations, or invalid references. |
| Interpreter | Records which rule position was executing during runtime failures. |
| Code generator | Emits mappings from target code back to DSL source for debugging. |
| IDE and Language Server | Renders squiggles, go-to-definition, hover, completion, and syntax highlighting. |
| Formatter and refactoring | Preserves comments, formatting, symbol renames, or structural moves accurately. |
| Logging and auditing | Records which source rule triggered a given action or decision. |

If the lexer drops token spans, the parser cannot tell precisely where a construct started. If the AST discards all source info, the semantic checker can only report file-level errors or must reconstruct positions through fragile heuristics. Therefore, design source locations upfront instead of retrofitting them after building multiple compiler stages.

## 3. Common Coordinate Systems

One of the most bug-prone issues is that "offset 10" or "column 10" can mean different things. A system must define its measurement unit and conventions.

### Byte offset

Byte offset counts bytes from the start of a file's byte stream. In UTF-8, a single character can take one to four bytes. Byte offsets work well when the parser scans encoded bytes directly, maps into binary files, or wraps a parser library returning byte positions.

For example, the string `aéb` has three Unicode characters yet occupies four bytes in UTF-8: `a` takes one byte, `é` takes two bytes, and `b` takes one byte. The byte offset after `é` differs from the character index after `é`.

### Character/code point offset

Character offset usually denotes the count of characters from the start of a string. Still, "character" must be defined carefully. In Unicode, a code point is one Unicode code value; a user-perceived character can comprise multiple code points, such as a base letter plus a combining accent.

When counting code points, one visible character can occupy multiple units. This matters whenever a DSL permits Unicode in identifiers or strings.

### UTF-16 code unit offset

JavaScript, Java, and several editor APIs use UTF-16 code units in string representations or location protocols. A code point outside the Basic Multilingual Plane (BMP), such as certain emoji, is encoded as a surrogate pair and takes two UTF-16 code units.

Consequently, UTF-16 offsets can differ from UTF-8 byte offsets and code point offsets. If a Rust-based parser returns byte offsets while an IDE sends UTF-16 positions, translate explicitly between the two coordinate systems.

### Line and column

Lines and columns are human-readable yet also have competing conventions:

- Are line numbers 0-based or 1-based?
- Are column numbers 0-based or 1-based?
- Are columns counted in bytes, code points, UTF-16 code units, or display cells?
- Does a tab count as one character or expand to multiple display columns?
- How are combining marks and variable-width characters handled?

No single convention suits every interface. Document both internal conventions and API-boundary conventions clearly, and convert accurately when exchanging data with editors or external tools.

### Comparison table

| Coordinate system | Unit | Common use case | Notes |
|---|---|---|---|
| Byte offset | Byte | File I/O, UTF-8 parsers, low-level communication. | Diverges from character index with multibyte Unicode. |
| Code point offset | Unicode code point | String processing by Unicode scalar value. | Does not necessarily equal user-perceived character count. |
| UTF-16 offset | UTF-16 code unit | Java, JavaScript, and many editor APIs. | Non-BMP code points occupy two units. |
| Line/column | Line and defined column unit | Diagnostics and IDE navigation. | Requires base, column unit, and tab rules. |
| Visual column | Display cell | UI highlighting or alignment. | Depends on font, tab width, and Unicode rendering. |

## 4. Offset and Span Conventions

A widespread convention represents spans as *half-open intervals*: starting at `start` and ending immediately before `end`. The span is written `[start, end)`.

For example, given the string:

~~~text
approveOrder
~~~

if the token begins at offset `0` and has `12` units under the active counting scheme, its span is `[0, 12)`. Length is simply `end - start`, with no `+ 1` or `- 1` adjustments.

Advantages of half-open intervals:

- Empty spans can be represented cleanly with `start == end`.
- Adjacent spans `[0, 5)` and `[5, 9)` abut without overlapping.
- Length always equals `end - start`.
- Works naturally with standard slicing APIs that take an exclusive end index.

A span can be modeled as:

~~~java
public record SourceSpan(int startOffset, int endOffset) {
    public SourceSpan {
        if (startOffset < 0 || endOffset < startOffset) {
            throw new IllegalArgumentException("Invalid source span");
        }
    }

    public int length() {
        return endOffset - startOffset;
    }
}
~~~

This snippet illustrates a span under one uniform offset unit. In production systems, you must know which document, version, and unit the offsets belong to; avoid passing raw integer pairs across components without an explicit contract.

### Point locations and empty spans

A missing-token error often has no invalid characters to underline. Example:

~~~text
when order.total > 1000
~~~

If the grammar expects `then Action ;`, the parser detects the missing `then` at the end of the line. The error location can be represented as an empty span `[n, n)` right after the last token. An editor can display an insertion caret there along with the message "Expected keyword `then`".

Do not fabricate a fake span covering the preceding character just because a UI lacks empty-span rendering. The diagnostic layer should hold exact positions; the presentation layer decides how to render them.

### Token spans vs. AST node spans

Tokens usually have tight spans matching the exact slice of text forming the token. AST nodes can use spans encompassing the whole construct.

Given:

~~~text
when order.total > 1000 then approveOrder;
~~~

- Token `when` spans only the keyword.
- Token `order` spans the name `order`.
- Node `GreaterThan` spans `order.total > 1000`.
- Node `ConditionalRule` can span from `when` through `;`.

Define AST node spans consistently. Normally, a parent node's span covers the source text forming that construct, while child components retain narrower spans so errors can pinpoint specific sub-elements.

## 5. Computing Line and Column from Offsets

In a lexer or parser, storing offsets is usually simpler and faster than tracking line/column on every character. When producing diagnostics, the system converts offsets to line/column via a line-start offset table.

### The line-starts table

Suppose the source content is:

~~~text
policy OrderPolicy {
    when order.total > 1000 then approveOrder;
}
~~~

A source manager can record the starting offsets of each line:

~~~text
lineStarts = [0, 21, 68]
~~~

Numbers are illustrative for a concrete string. Given any offset, locate the largest entry in `lineStarts` not exceeding that offset to determine the line. The relative column is the offset minus that line's start offset, then converted to the column unit required by the UI.

Using binary search over `lineStarts`, conversion runs in `O(log n)` time, where `n` is the line count. For small files, linear scans may suffice; for IDEs handling large files and many diagnostics, a line table speeds up lookups.

### Line-ending styles

Text files can use:

- `LF` (`\n`), standard on modern Linux and macOS.
- `CRLF` (`\r\n`), standard on Windows.
- `CR` (`\r`), appearing in some legacy files.

If the lexer recognizes only `\n`, files with lone `CR` miscount lines. Treating `CRLF` as two line breaks shifts every subsequent line off by one. The source manager must explicitly define newline recognition rules and generally treat `CRLF` as a single logical line break.

### Tabs and display columns

A tab is stored as a single `\t` character, yet visually spans multiple cells depending on tab width. If a tab sits at column 1 with tab width 4, the next display position may be column 4 or 5 depending on column numbering. Thus, character offsets and display columns should never be conflated.

The parser should store positions in one stable unit. The editor or rendering layer calculates visual columns from tab width, font, and text layout.

### Unicode and combining characters

One visible character can consist of multiple code points. For example, `é` can be stored as a precomposed code point or as `e` plus a combining acute accent. Visually identical strings can contain different code-unit counts.

Therefore:

- Never assume one display column always equals one byte or one code unit.
- Decide upfront whether to normalize Unicode input.
- If normalizing, maintain a mapping back to the original text so error positions stay accurate.
- If not normalizing, ensure all components operate on the exact same original source string and offset unit.

## 6. Managing Source Text

A DSL program can be parsed across multiple files or documents. Consequently, a span is more than two integers; it must be tied to a specific source.

### Source identity

Source identity identifies the document a span refers to. It can be:

- A relative or absolute file path.
- A URI such as `file:///project/policy.dsl`.
- A document ID assigned by an IDE or server.
- An ID of content loaded from a database or service.
- A virtual source name like `generated://policy/compiled`.

Do not store only a bare display filename if multiple directories can contain identically named files. Separate stable internal IDs from friendly display names used in messages.

### Source files and `SourceText`

A common design uses a dedicated object managing source text:

~~~java
public record SourceId(String value) {}

public final class SourceText {
    private final SourceId id;
    private final String text;
    private final int[] lineStarts;

    public SourceText(SourceId id, String text, int[] lineStarts) {
        this.id = id;
        this.text = text;
        this.lineStarts = lineStarts.clone();
    }

    public SourceId id() { return id; }
    public String text() { return text; }
    public int[] lineStarts() { return lineStarts.clone(); }
}
~~~

This snippet illustrates the data structure; real implementations must build `lineStarts`, specify offset units, handle newlines, and manage content versions. Avoid letting different components re-read files from disk independently because contents could change between analysis and error rendering.

### Multiple sources in one program

A DSL project can span many files:

~~~text
project/
  main.dsl
  models/customer.dsl
  policies/order.dsl
  policies/shipping.dsl
~~~

`main.dsl` can import or include other files. When a rule in `shipping.dsl` references a type declared in `customer.dsl`, an error may arise in one file while triggered by a reference in another.

The system must retain source identity on every node rather than relying on global offsets alone. You can define `SourceSpan` with a `SourceId` and two offsets, or `SourceRange` with two `SourcePosition`s belonging to the same source.

### Virtual sources and in-memory content

Not every source has a file path. A DSL snippet might be entered into a web form, received via an API, or generated from a template. In that case, the source identity can be a session ID or virtual URI. Diagnostics still need positions so the UI knows which input region to highlight.

## 7. Attaching Source Locations to Tokens

The lexer is the first component with full information to attach exact spans to every token. Record the position before consuming characters and right after finishing the token.

A token can be modeled as:

~~~java
public enum TokenKind {
    IDENTIFIER, NUMBER, WHEN, THEN,
    DOT, GREATER_THAN, SEMICOLON, EOF
}

public record Token(
    TokenKind kind,
    String lexeme,
    SourceSpan span
) {}
~~~

With a lexer using one unified offset unit, the basic algorithm is:

1. Record `start = currentOffset` before scanning the token.
2. Read characters and consume the entire token per lexical rules.
3. Record `end = currentOffset` after the final character.
4. Construct the token with span `[start, end)`.

Pseudocode example:

~~~text
scanToken():
    start = currentOffset
    kind = scanNextTokenKind()
    lexeme = source.substring(start, currentOffset)
    return Token(kind, lexeme, Span(start, currentOffset))
~~~

The `EOF` token normally carries an empty span at the end of the source. This enables the parser to report an error when more tokens are expected after input ends.

### Store lexeme or only span?

A token can store both the `lexeme` string and span, or store only the token kind and span while slicing the original text when needed. The trade-off depends on performance, memory, and source lifetime:

- Storing `lexeme` makes access convenient, though it allocates many substrings.
- Storing only the span avoids copying, though it requires keeping the source text alive.
- Some runtimes copy substrings while others provide zero-copy slices/views. Measure instead of guessing costs.

If the lexer skips comments and whitespace, you can store them as trivia attached to preceding/following tokens or keep them in a CST so formatters and IDEs do not lose content.

## 8. Attaching Source Locations to CST and AST Nodes

The parser combines tokens into larger constructs. Each node can retain a span covering the source elements that produced it.

Example AST types:

~~~java
public sealed interface Expr
    permits NameExpr, NumberExpr, PropertyExpr, GreaterThanExpr {
    SourceSpan span();
}

public record NameExpr(String name, SourceSpan span) implements Expr {}

public record NumberExpr(long value, SourceSpan span) implements Expr {}

public record PropertyExpr(
    Expr target,
    String property,
    SourceSpan span
) implements Expr {}

public record GreaterThanExpr(
    Expr left,
    Expr right,
    SourceSpan span
) implements Expr {}
~~~

This example uses Java records for illustration. The AST node holds the span of the entire expression, while child nodes retain their own spans. When detecting a missing `property`, the checker can point to `NameExpr`'s span or the property-name span inside `PropertyExpr` instead of underlining the whole comparison.

### Parent node spans

Normally, a parent node's span begins at the start of its first syntactic child and ends immediately after its last child. Specify clearly whether surrounding parentheses, terminators, or keywords are included.

For example, `ConditionalRule`'s span may cover from `when` through `;`, while `condition`'s span covers only the expression. This allows structural errors to highlight the entire statement while property errors pinpoint just the property name.

### Synthetic nodes and nodes without direct source

Some AST nodes are synthesized during normalization or desugaring without mapping one-to-one to a discrete slice of text. For instance, shorthand `allowPaidOrders` might expand into a standard condition and action. Synthetic nodes can:

- Inherit the span of the source construct that generated them.
- Carry a distinct origin kind indicating which syntax expanded into them.
- Have no direct span while retaining a link to their parent node or original source.

Do not assign an arbitrary placeholder like offset `0` to sourceless nodes. That causes errors to appear at the top of the file and misleads users.

## 9. Diagnostics Based on Source Locations

A **diagnostic** is structured information describing an issue detected in a program. It typically includes severity, error code, message, primary location, and related locations.

Common fields:

| Field | Meaning |
|---|---|
| Severity | `Error`, `Warning`, `Information`, or `Hint`. |
| Code | Stable code for docs or filtering, e.g., `DSL1004`. |
| Message | Concise description of the problem in user-facing language. |
| Primary span | Main source slice to highlight. |
| Related spans | Relevant locations such as original declaration or conflicting references. |
| Notes | Further explanation or triggering condition. |
| Fixes | Suggestions or automated edits that can be applied. |

Example:

~~~text
policies/order.dsl:2:20: error DSL2003: Unknown property 'totla' on type 'Order'.
  2 |     when order.totla > 1000 then approveOrder;
    |                   ^^^^^
  help: Did you mean 'total'?
~~~

Displayed locations are typically 1-based lines/columns for human readability, whereas internal APIs may use 0-based indices. The presentation layer must convert accurately.

### Primary span vs. related spans

An error can involve multiple locations. For example, a duplicate identifier declaration:

~~~text
entity Customer { ... }
entity Customer { ... }
~~~

The primary span can point to the second declaration; a related span points to the first declaration. The message can state "`Customer` was already declared here" and jump the user to the original site.

For an undeclared reference, the primary span is the reference site; a related span can indicate the searched scope or be omitted if no matching declaration exists.

### Lexical, syntax, semantic, and runtime diagnostics

- **Lexical errors:** character or sequence fails to form a valid token.
- **Syntax errors:** tokens fail to combine under the grammar.
- **Structural errors:** AST violates metamodel constraints or misses required components.
- **Name-resolution errors:** name used without a matching declaration.
- **Type errors:** expression or argument has an incompatible type.
- **Domain rule violations:** structure or data violates business policies.
- **Runtime errors:** execution fails; link the error back to the source rule that triggered the operation.

Each error category should attach to an appropriate span. Avoid attaching every error to the entire line or whole file.

## 10. Error Messages and Quick Fixes

Accurate locations form the foundation for great fix experiences. A diagnostic can offer one or more suggested edits (*code actions* or *quick fixes*).

Example DSL:

~~~text
when order.totla > 1000 then approveOrder;
~~~

A diagnostic can offer replacing `totla` with `total`. To apply it safely, the tool needs the exact span of the property name. Knowing only line 2 could accidentally overwrite surrounding expressions or whitespace.

A quick fix should contain:

- Span to edit.
- Replacement text or structural edit.
- Human-readable title.
- Applicability conditions, if valid only in a specific context.

Illustrative data representation:

~~~text
Diagnostic:
  code: DSL2003
  message: Unknown property 'totla' on type 'Order'
  span: [37, 42)
  suggestion:
    title: Replace with 'total'
    span: [37, 42)
    newText: "total"
~~~

This is an illustrative layout, not a mandatory wire format for a specific protocol.

## 11. Source Locations in Language Servers and IDEs

A DSL typically integrates with editors to display errors and assist authors. The Language Server Protocol (LSP) is a popular standard decoupling language logic from IDEs.

In LSP, documents are identified by URI. Positions use 0-based `line` and `character`; `character` counts UTF-16 code units by default in the base protocol. Diagnostics carry ranges consisting of start and end positions.

This introduces a crucial requirement: if the lexer or parser stores UTF-8 byte offsets, the language server must convert byte offsets into lines and UTF-16 columns before sending diagnostics. Never pass raw byte offsets directly into the `character` field.

### IDE features powered by source locations

| Feature | How locations are used |
|---|---|
| Diagnostics | Underlines erroneous slices and displays messages. |
| Go to Definition | Navigates from a reference to the declaration span. |
| Find References | Lists spans of every reference to a definition. |
| Hover | Identifies the token or node under the cursor to show types and docs. |
| Completion | Determines cursor position and syntactic context for valid suggestions. |
| Rename | Finds and replaces exact reference spans. |
| Code Action | Replaces or inserts text at the target fix span. |
| Semantic Highlighting | Maps tokens or AST nodes to segments colored by semantic role. |

### Document synchronization and source versions

In an IDE, users can edit a document while the server is analyzing it. Diagnostics computed against an older version can point to shifted locations after edits earlier in the file.

The server must tag analysis results with the document version. When new edits arrive, it can cancel or discard stale results and re-analyze. Emitting diagnostics for an outdated version causes the UI to highlight the wrong text.

## 12. Handling Unicode, Encoding, and BOMs

Source locations must be designed alongside text decoding. DSL files may use UTF-8, UTF-16, or another encoding per project convention.

### Decode before parsing

A common architecture is:

1. Read bytes from file.
2. Determine encoding per convention or configuration.
3. Decode into internal strings.
4. Build a mapping between byte offsets and string offsets if needed.
5. Run the lexer in the chosen coordinate system.

If decoding encounters invalid byte sequences, report the error at the reader/decoder layer with a byte offset if possible. Do not silently swap invalid bytes for replacement characters and continue parsing as if original content were intact, unless the DSL explicitly defines recovery rules.

### Byte offsets and UTF-16 offsets are not interchangeable

For example, a UTF-8 file containing Vietnamese characters or emoji has more bytes than code points. If a library returns byte offset `20` while the IDE expects UTF-16 column `18`, convert using a mapping derived from the decoded text.

### Byte Order Mark

Some files start with a BOM. The system must decide whether the BOM counts as part of the text or purely as an encoding marker. If the lexer strips the BOM, source offsets must stay consistent with that rule; if tools preserve files on write, retain encoding/BOM metadata in the source manager.

### Unicode normalization

Two strings can look identical yet have different code point sequences due to Unicode representations. If the DSL normalizes names before comparison, specify the canonical form and retain a mapping back to original source text. Otherwise, error reporting and renaming must still operate on the verbatim text the user sees.

## 13. Source Locations in Macros, Includes, and Syntax Extensions

A DSL may support macros, templates, includes, imports, aliases, or shorthand syntax. When expanding a construct, the resulting AST may no longer map one-to-one to a single source slice.

Example:

~~~text
standardOrderPolicy;
~~~

Macro `standardOrderPolicy` might expand into multiple rules. If an expanded rule triggers an error, users need to know which macro invocation file and line caused it, and may also need to inspect the macro definition.

### Call site vs. definition site

For macros or templates, distinguish:

- **Call site:** where the user invokes the macro or uses the template.
- **Definition site:** where the macro or template is defined.
- **Expansion site:** the expanded structure, which may lack independent source text.

A diagnostic can make the call site its primary span while attaching the definition site as related info. For errors caused by passed arguments, the span can point directly to the argument at the call site.

### Source origin chain

When constructs undergo multiple transformations, preserve a *source origin chain* instead of overwriting a single final span. Example:

~~~text
Generated node
  <- expanded from macro invocation at main.dsl:12
  <- macro defined at macros/order.dsl:4
  <- argument supplied at main.dsl:12
~~~

This chain helps diagnostics explain both usage and definition sites. Not every error needs to render the entire chain; diagnostics can highlight the primary site and expose related origins on demand.

### Includes and imports

When one file includes another, every token or AST node must retain its own originating source. Never rewrite all positions to the root file, as that breaks navigation to the actual faulty content.

If a declaration in file A fails due to a conflict with a declaration in file B, the diagnostic can place the primary span in B and a related span in A, depending on where the conflict is detected and the DSL's reporting conventions.

## 14. Source Maps for Generated Code

Some DSLs do not execute directly but compile into Java, JavaScript, SQL, config, or another platform's code. When an error occurs in the target code, users typically want to know which original DSL line produced it.

A **source map** maps positions in generated or transformed artifacts back to positions in the original source. A source map can link:

- Location in the target code file.
- Location in the source DSL file.
- Source name and related identifier names.
- Transformation steps or extra metadata if supported by the format.

For example, the DSL snippet:

~~~text
when order.total > 1000 then approveOrder;
~~~

might translate into Java:

~~~java
if (order.getTotal().compareTo(new BigDecimal("1000")) > 0) {
    orderService.approve(order);
}
~~~

If the call `orderService.approve(order)` throws an exception, the Java stack trace points only to generated code. A source map lets debugging tools trace back to the original DSL statement.

### One-to-many and many-to-one mappings

One DSL statement can generate many lines of target code; multiple DSL statements can fold into a single block of target code. Thus, mappings are not necessarily one-to-one.

For example, one policy declaration can emit a Java class, validation helper, config entry, and registration code. When an error occurs in generated output, tooling must locate the most relevant DSL source.

### Synthetic locations and boilerplate generated code

Some target code does not map directly to any user statement, such as initialization or runtime plumbing. Tools can:

- Mark code as generated instead of fabricating fake source spans.
- Associate code with the enclosing DSL declaration that triggered generation.
- Provide origin metadata in source maps.
- Hide internal generated stack frames in user-friendly traces.

Do not pretend every line of target code came from a specific DSL line when no such correspondence exists.

## 15. Source Locations in Formatters and Refactoring

Formatters and refactorings alter code layout while preserving semantics and untouched user content.

### Formatters

A formatter reads a CST or AST plus source info to normalize whitespace, indentation, brackets, and line breaks. To preserve comments, the formatter needs a way to attach comments to nearby constructs or tokens.

Example:

~~~text
when(order.total>1000)then approveOrder;
~~~

can be formatted into:

~~~text
when order.total > 1000 then approveOrder;
~~~

The AST may stay unchanged, yet source text and token spans change. Once formatted, any spans stored from the prior version become invalid for the new text. Rebuild or update location tables afterward.

### Renaming symbols

When renaming `approveOrder` to `confirmOrder`, the tool must find all references resolving to that definition and edit their exact spans. Never do blind string replacement, because a string literal or comment may contain the same text without being a reference.

### Moving or restructuring constructs

When moving a declaration across files, its source identity and spans change. References, diagnostics, and navigation indices must update based on the refreshed semantic model.

## 16. Incremental Analysis and Document Editing

IDEs rarely re-parse an entire project on every keystroke. Instead, they accept edit ranges and update the lexer, parser, AST, and diagnostics incrementally.

For example, if a user inserts 5 characters at the top of a file, every offset after the insertion point shifts forward by 5 units in that coordinate system. Deleting a slice shifts subsequent positions backward.

An incremental analysis system must:

- Identify the edited span in the previous document version.
- Apply edits in protocol order and offset units.
- Update line tables and source metadata.
- Reuse unaffected tokens or AST nodes where possible.
- Invalidate spans and diagnostics belonging to stale versions.
- Publish fresh results tagged with the current document version.

Never retain a span indefinitely across text edits. A span belongs to one specific source version. To track positions persistently across edits, use dedicated mechanisms like anchors, syntax node identities, or version-to-version offset mappings.

## 17. Performance and Memory

Storing locations on every token and AST node increases memory usage, yet is typically a necessary cost for high-quality tooling. Common optimizations include:

- Store two integer offsets instead of repeating line and column on every node.
- Store `SourceId` at the document level or in a shared source table.
- Use compact structures for tokens when token counts are huge.
- Compute line/column lazily using the `lineStarts` table.
- Retain a full CST only when formatters or IDEs need it; simple compilers can keep AST plus spans.
- Share immutable source text across tokens instead of copying lexeme strings repeatedly.
- Use indices or node IDs for origin links instead of allocating duplicate wrapper objects.

Optimizations must not cripple diagnostics. You can keep detailed source info in IDE/debug modes and trim metadata in execution-only builds, provided behavior is clearly specified.

## 18. Testing Source Locations

Source locations must be tested independently from semantic tests. A program can parse cleanly yet report wrong line/column coordinates, especially with Unicode or mixed newlines.

Useful test categories:

| Category | Cases to verify |
|---|---|
| Basic tokens | Start/end spans of identifiers, numbers, operators, and keywords are exact. |
| Empty spans | `EOF` and missing-token locations are represented accurately. |
| Lines | LF, CRLF, CR, and files lacking a trailing newline. |
| Columns | Offsets at line start, line end, after tabs, and before/after Unicode. |
| Encoding | Multibyte UTF-8, UTF-16 surrogate pairs, and BOM per policy. |
| CST/AST | Parent spans enclose children, and child spans match exact source slices. |
| Multi-file | Diagnostics point to the right source identity across imports/includes. |
| Transformations | Macros, desugaring, and code generation preserve appropriate origins. |
| IDE | Accurate conversion between internal offsets and LSP/editor positions. |
| Incremental edits | Stale spans and diagnostics are never reused after document edits. |
| Refactoring | Renames or quick fixes modify only the exact target source slices. |

### Span test example

~~~java
@Test
void identifierTokenHasHalfOpenSpan() {
    SourceText source = source("order.total");
    Token token = lexer(source).nextToken();

    assertEquals(TokenKind.IDENTIFIER, token.kind());
    assertEquals("order", source.slice(token.span()));
    assertEquals(0, token.span().startOffset());
    assertEquals(5, token.span().endOffset());
}
~~~

This example illustrates a lexer using string-unit offsets. Full test suites must clearly define the `source` helper, tokenization rules, and offset units.

### Testing Unicode conversions

Suppose source contains a non-BMP character before a token triggering an error. Verify that:

1. The token's byte offset is exact in UTF-8 if the lexer uses bytes.
2. The UTF-16 offset is accurate when sent to an editor over LSP.
3. Rendered line and column point to the exact token.
4. Slicing the internal source text with the span still yields the exact lexeme.

Do not test solely with ASCII text, because all coordinate systems coincide on ASCII and hide conversion bugs.

## 19. Common Mistakes

**Leaving offset units undefined.** One component uses bytes while another uses UTF-16 code units, causing shifted columns or broken text slicing.

**Mixing 0-based and 1-based indices.** Internal APIs and user interfaces often use different bases. Convert explicitly at boundaries and write tests for them.

**Treating columns as visual character counts.** Unicode, tabs, and variable-width fonts cause visual columns to diverge from offsets.

**Counting CRLF as two lines.** Incrementing line count on both `\r` and `\n` shifts every subsequent location.

**Dropping source identity.** Offset 100 in `a.dsl` has no equivalence to offset 100 in `b.dsl`.

**Using parent-node spans for every error.** This makes editors underline an entire statement when the mistake sits on one property name or operator.

**Discarding locations when constructing the AST.** Semantic checkers and interpreters can no longer take users back to the offending source slice.

**Assigning fake locations to generated nodes.** Sourceless nodes should track origin or call/definition sites rather than pointing arbitrarily to file offset `0`.

**Retaining diagnostics from stale document versions.** After user edits, old spans can point to completely unrelated text.

**Skipping Unicode tests.** Tools working cleanly on ASCII often break once users write Vietnamese names or non-BMP characters.

## 20. Process for Implementing Source Locations in a DSL

A practical implementation workflow:

1. **Design the source model:** define `SourceId`, `SourceText`, `SourcePosition`, and `SourceSpan`.
2. **Choose the internal coordinate system:** standardize offsets as bytes, code points, or UTF-16 code units; define start and end conventions.
3. **Define encoding and newlines:** specify decoding, BOM, LF/CRLF/CR, and Unicode policies.
4. **Build the line table:** track line-start offsets and line/column conversion helpers.
5. **Attach spans to tokens:** have the lexer record positions before and after each token.
6. **Propagate spans to CST/AST:** attach parent spans enclosing children while keeping granular child spans.
7. **Preserve source origins:** define representation for macros, includes, shorthands, and generated code.
8. **Standardize diagnostics:** adopt a shared structure with severity, code, message, primary span, and related spans.
9. **Integrate editors:** translate accurately to IDE protocols and position APIs.
10. **Test boundaries:** test Unicode, newlines, EOF, multi-file projects, incremental edits, and source maps.
11. **Optimize carefully:** trim memory or speed up lookups without sacrificing diagnostic fidelity.

## 21. Sample Source Location Data Model

A conceptual model can include the following types:

~~~text
SourceDocument
  id: SourceId
  uri: URI
  version: DocumentVersion
  encoding: Encoding
  text: SourceText
  lineStarts: List<Offset>

SourcePosition
  sourceId: SourceId
  offset: Offset

SourceSpan
  sourceId: SourceId
  startOffset: Offset
  endOffset: Offset

SourceOrigin
  primarySpan: SourceSpan?
  relatedOrigins: List<SourceOrigin>
  kind: Direct | MacroCall | MacroDefinition | Generated | Included

Diagnostic
  severity: Severity
  code: DiagnosticCode
  message: String
  primarySpan: SourceSpan?
  relatedSpans: List<RelatedSpan>
  fixes: List<CodeFix>
~~~

This is a conceptual model, not a mandatory API. The `?` denotes optional fields. Some system-level diagnostics may not attach to a specific span, such as unreadable files or environment configuration errors.

When implementing, prevent a `SourceSpan` from referencing a different document version than the one that produced the diagnostic. Store versions inside `SourceDocument` and bind diagnostics to that version, or assign immutable IDs per source snapshot.

## 22. Source Locations Across Tools and Protocols

Different ecosystems follow different location conventions. When integrating, check each tool's contract rather than assuming shared units.

| Environment | Common location form | Key consideration |
|---|---|---|
| Custom compiler/parser | Byte or character offset; optionally line/column. | Document unit and span convention explicitly. |
| Java `String` | Indexed by UTF-16 code unit. | Account for surrogate pairs when mapping to code points or UTF-8. |
| JavaScript string | Indexed by UTF-16 code unit. | Diverges from code point counts and UTF-8 byte counts. |
| Language Server Protocol | 0-based `line` and `character`; `character` in UTF-16 code units by default. | Convert from parser coordinates if different. |
| UTF-8-based parser | Often returns byte offsets. | Needs mapping tables for editors or UTF-16 strings. |
| Graphical tools | Element IDs, coordinates, selections, or document positions. | Separate visual layout coordinates from semantic IDs and structures. |

If a DSL supports multiple editors or clients, establish one stable internal location model and write adapters for each protocol. Do not couple core language logic directly to a single UI's coordinate format.

## 23. Expected Deliverables from Source Location Design

A complete source-location design typically delivers:

1. **Coordinate conventions:** definitions of offsets, spans, line/column base, column units, and newlines.
2. **Source model:** document identity, text, encoding, version, and line-start table.
3. **Token and AST metadata:** how spans attach to tokens, CST, AST, and synthetic nodes.
4. **Origin tracking:** tracing macros, includes, desugaring, and generated code.
5. **Diagnostic model:** error codes, severities, messages, primary spans, related spans, and quick fixes.
6. **Coordinate converters:** mappings across bytes, code points, UTF-16, line/column, and IDE protocols.
7. **Test suite:** cases covering ASCII, Unicode, tabs, CRLF, EOF, multi-file setups, edits, and source maps.

Source locations bridge the internal structure of a DSL and the text or UI seen by users. When sources, coordinate units, spans, versions, and structural origins are clearly defined, the lexer, parser, AST, checkers, and IDEs point consistently to the same place. That makes error messages accurate, powers seamless editing, and makes the DSL far easier to use, debug, and maintain.
