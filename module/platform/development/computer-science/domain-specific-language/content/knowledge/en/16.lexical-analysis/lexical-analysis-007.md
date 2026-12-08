# Line and Column Tracking

During lexical analysis, the lexer reads source text and turns character sequences into tokens such as keywords, identifiers, numbers, strings, and operators. Besides the token kind and its value, the lexer needs to record where the token appears in the document. **Line and column tracking** is the mechanism that updates source positions as each character is read, allowing the parser, semantic checker, IDE, and error messages to point accurately to the relevant code slice.

Source position may seem like secondary metadata, yet it directly shapes the DSL user experience. When authors encounter errors such as a missing brace, an undeclared name, or passing the wrong type, a message saying "syntax error" is not useful enough. Tooling needs to pinpoint the file, line, column, and offending text range. To do this consistently, every phase must share conventions for positions, token lengths, newline handling, Unicode, and tabs.

## 1. Source Positions During Lexical Analysis

A DSL document is a sequence of characters. The lexer typically maintains a cursor indicating the position of the next character to be read. As the cursor advances, the lexer updates position metadata:

- **Offset:** position in the source string, typically measured in code units or bytes per the chosen convention.
- **Line:** current line number.
- **Column:** current column position within the line.
- **Source ID:** identifier of the file or document containing the snippet, if a project has multiple sources.

Example:

```text
service "catalog" {
    replicas = 3
    port = 8080
}
```

The `replicas` token starts on line 2, column 5 if lines and columns are 1-based. The token `3` is on line 2, column 16. If the author writes `replicas =` and omits the value, the lexer or parser can report an error at line 2, column 15 or at EOF, depending on where the parser detects the missing token.

The start position is typically recorded right when scanning a token begins. After the lexer finishes recognizing the token, it records the end position as well. Subsequent stages can use this span without recomputing positions from the start of the file.

## 2. Offset, Line, Column, and Source Span

### 2.1. Offset

An offset is an index marking a position in the source. There are several conventions:

- **Byte offset:** position counted in bytes inside the encoded file, e.g., UTF-8.
- **Code-unit offset:** position counted in string code units, e.g., UTF-16 code units in a Java `String`.
- **Code-point offset:** position counted in Unicode code points.

These three do not always have the same value. For ASCII characters, each character takes one UTF-8 byte, one UTF-16 code unit, and one code point. For characters outside the BMP, one code point can take two UTF-16 code units and four UTF-8 bytes.

Java `String` uses UTF-16. Thus, `String.length()` and indices used for `substring()` count UTF-16 code units, not user-perceived characters. If the lexer stores offsets to slice strings via `substring`, UTF-16 offsets are convenient because they align directly with the Java API.

### 2.2. Line and column

Line identifies the text line. Column identifies the position inside the line. Typically, both are 1-based to match how editors display them: the first line is 1 and the first character on a line is column 1.

However, "column" must be clearly defined. It can be:

- Number of code units from the start of the line.
- Number of Unicode code points from the start of the line.
- Display column after tab expansion.
- Display column based on grapheme or terminal width.

A DSL should pick a stable convention and publish it for tooling. Code-point columns are easy to compute and do not split a non-BMP Unicode character; display columns work better when drawing underlines in UIs, though they must account for tabs, combining characters, and font character widths.

### 2.3. Source span

A source span is the source range occupied by a token or syntax node. A common convention is a half-open interval: inclusive of the start offset and exclusive of the end offset.

\[
span = [startOffset, endOffset)
\]

For example, the `port` token in `port = 8080` can have a span starting at offset 4 and ending at offset 8 if substrings are indexed in UTF-16 and the line begins with `port`. Token length is computed as `endOffset - startOffset`.

Half-open intervals offer several benefits:

- An empty token can be represented as `startOffset == endOffset`.
- Two adjacent tokens can have contiguous spans without overlapping.
- Text can be extracted with `source.substring(startOffset, endOffset)`.
- The end offset is the exact position immediately after the token, convenient for parsers and editors.

A position and span structure can be represented in Java:

```java
record SourcePosition(int offset, int line, int column) {}

record SourceSpan(SourcePosition start, SourcePosition end) {}
```

In multi-file projects, a span should carry a `SourceId` or document reference, since offset 25 in two different files does not refer to the same location.

## 3. Line and Column Numbering Conventions

Choose a consistent convention before implementing the lexer. A common choice for DSLs is:

- Lines start at 1.
- Columns start at 1.
- Offsets use UTF-16 code units if source is stored in a Java `String`.
- Columns count Unicode code points or display columns per a published tab stop.
- Spans use half-open intervals `[start, end)`.
- EOF position is the point immediately after the last character of the document.

No single column convention suits every editor or protocol. If the DSL integrates with the Language Server Protocol (LSP), convert according to the position encoding negotiated between client and server. Some older protocols or APIs use UTF-16 code units; other systems may use UTF-8 bytes or Unicode code points.

What matters is not mixing conventions. If the lexer computes columns in code points while the IDE interprets columns as UTF-16 code units, error positions will drift after encountering non-BMP characters.

## 4. Handling Line Break Styles

Text files can use several line break conventions:

| Form | Name | Common representation |
|---|---|---|
| Line Feed | LF | `\n` |
| Carriage Return | CR | `\r` |
| Carriage Return + Line Feed | CRLF | `\r\n` |

LF is common on modern Linux and macOS; CRLF is common in Windows files; CR appears in some legacy formats. A lexer that increments the line counter only on `\n` may mishandle files using standalone CR.

### 4.1. Treating CRLF as a single line break

In CRLF, two code units `\r` and `\n` form one logical line break. If the lexer increments the line counter twice, all subsequent positions shift off by one line. Standard handling is:

- On `\r`, increment line once, reset column to 1, and if the next character is `\n`, consume it as part of that same line break.
- On standalone `\n`, increment line once and reset column to 1.
- On standalone `\r`, likewise increment line once and reset column to 1.

Example source with CRLF:

```text
first\r\nsecond
```

The `s` of `second` starts at line 2, column 1, not line 3.

### 4.2. Normalize or preserve line breaks?

The lexer can normalize CRLF and CR to a single logical newline during analysis. However, if exact text preservation is required, formatters or editing tools need the original offsets and text. Do not mutate the source string before saving spans if later offsets must point back to the original file.

A safe approach is keeping the raw source intact while letting the cursor handle all newline forms as the same logical event. When extracting tokens, use the original offsets to obtain the exact text written.

### 4.3. Unicode line separators

Unicode defines other line separators such as Line Separator (`U+2028`) and Paragraph Separator (`U+2029`). A DSL may support them as newlines or accept only LF/CRLF/CR. Document the decision in the lexer specification because it affects line tracking, multiline strings, and error messages.

## 5. Updating Positions While Reading Characters

A lexer usually has a single function to advance the cursor and update positions. Every character consumption operation should go through this function, including reading whitespace, comments, multiline strings, or escape characters.

A cursor can store:

```java
final class Cursor {
    private final String source;
    private final int tabWidth;
    private int offset;
    private int line = 1;
    private int column = 1;

    Cursor(String source, int tabWidth) {
        this.source = source;
        this.tabWidth = tabWidth;
    }

    boolean atEnd() {
        return offset >= source.length();
    }

    int peekCodePoint() {
        return atEnd() ? -1 : source.codePointAt(offset);
    }

    SourcePosition position() {
        return new SourcePosition(offset, line, column);
    }

    int advance() {
        if (atEnd()) {
            return -1;
        }

        int codePoint = source.codePointAt(offset);

        if (codePoint == '\r') {
            offset++;
            if (offset < source.length() && source.charAt(offset) == '\n') {
                offset++;
            }
            line++;
            column = 1;
            return '\n';
        }

        if (codePoint == '\n') {
            offset++;
            line++;
            column = 1;
            return codePoint;
        }

        offset += Character.charCount(codePoint);
        if (codePoint == '\t') {
            column = ((column - 1) / tabWidth + 1) * tabWidth + 1;
        } else {
            column++;
        }
        return codePoint;
    }
}
```

In this example, `offset` matches Java `String` UTF-16 indices; `line` and `column` are 1-based; CRLF counts as one newline; and tabs advance to the next tab stop. Columns count regular code points, while tabs expand according to `tabWidth`.

This is an illustrative cursor. A production implementation must validate `tabWidth > 0`, decide how to handle `U+2028`/`U+2029`, define display columns for combining characters, and support saving/restoring state if the parser uses backtracking.

## 6. Tracking Positions When Creating Tokens

When starting to scan a token, the lexer saves the current position. After consuming the full token, it saves the end position and creates the span.

Pseudocode example:

```java
Token scanIdentifier() {
    SourcePosition start = cursor.position();
    StringBuilder text = new StringBuilder();

    while (isIdentifierPart(cursor.peekCodePoint())) {
        int cp = cursor.advance();
        text.appendCodePoint(cp);
    }

    SourcePosition end = cursor.position();
    return new Token(
        TokenType.IDENTIFIER,
        text.toString(),
        new SourceSpan(start, end)
    );
}
```

Using `appendCodePoint` preserves non-BMP characters in identifiers if allowed by the grammar. The `isIdentifierPart` predicate must also accept a code point rather than assuming every character fits in a single Java `char`.

A token can store:

```java
record Token(
    TokenType type,
    String lexeme,
    SourceSpan span
) {}
```

In an optimized lexer, a token can store only its kind and span, retrieving the lexeme from the source when needed. This avoids copying many strings, though it requires keeping the source around and ensuring spans remain valid.

## 7. Tracking Positions in Lexers with Lookahead

A lexer often needs to look ahead one or more characters to choose a token. For example, on `=`, the lexer checks the next character to tell `=` apart from `==`.

There are two common ways:

- **Non-consuming peek:** read characters at the current or upcoming offset without mutating the cursor. This is usually the simplest approach.
- **Mark and reset:** save the full cursor state before trying a branch, then restore it if that branch fails.

When resetting, restore every component of position: `offset`, `line`, `column`, and any auxiliary state such as tab state or CRLF state. Restoring only `offset` while forgetting `line`/`column` will corrupt later token positions.

Example state that can be saved:

```java
record CursorState(int offset, int line, int column) {}

CursorState mark() {
    return new CursorState(offset, line, column);
}

void restore(CursorState state) {
    offset = state.offset();
    line = state.line();
    column = state.column();
}
```

For lexers with bounded lookahead, `peek` is usually less error-prone than `reset`. If the parser or lexer uses complex backtracking, manage cursor state as an immutable object or explicit snapshot.

## 8. Tabs and Display Columns

A tab (`\t`) does not necessarily occupy one display column. Editors usually expand tabs with spaces up to the next tab stop. If the lexer simply increments `column` by 1, reported error columns may not match what the user sees visually.

Suppose tab width is 4 and columns are 1-based:

| Column before tab | Column after tab |
|---:|---:|
| 1 | 5 |
| 2 | 5 |
| 3 | 5 |
| 4 | 5 |
| 5 | 9 |

The update formula in the cursor example is:

\[
nextColumn = \left\lfloor\frac{column - 1}{tabWidth}\right\rfloor \cdot tabWidth + tabWidth + 1
\]

This formula moves the position to the start of the column right after the next tab stop. If the editor lets users configure tab width per project, the lexer or display layer must use the same setting.

Another option is storing a logical column as a code-point count and computing display columns only in the diagnostic rendering layer. This decouples position semantics from editor presentation. However, when drawing `^` markers under errors in a terminal, the rendering layer must expand tabs the same way the terminal displays text.

## 9. Unicode and the Notion of "One Character"

Unicode makes column counting more complex than incrementing a counter on every `char`.

### 9.1. Code units and code points

A Java `char` is a UTF-16 code unit. Some Unicode characters outside the Basic Multilingual Plane (BMP) are represented as a surrogate pair—two `char`s yet one code point.

Example:

```java
String text = "A😀B";
System.out.println(text.length());          // 4 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 3 code points
```

If the lexer increments `column` for every `char`, the position of `B` is counted as column 4 in UTF-16 code units, while the number of preceding code points is only 2. Both conventions are fine if documented, as long as they are not mixed.

### 9.2. Grapheme clusters

A user-perceived character is sometimes built from multiple code points, such as a base letter combined with diacritics. Emoji can also consist of multiple code points joined by variation selectors or zero-width joiners. Hence, the code-point count can still differ from the visible character count.

Lexers normally do not need to compute grapheme clusters to recognize tokens. You can keep offsets in code units and logical columns in code points, letting the editor compute display columns. If precise underlines at display positions are needed, the UI layer must use a grapheme segmentation algorithm and appropriate character-width rules.

### 9.3. Unicode normalization

Two strings can look identical while represented by different code-point sequences—for example, an accented letter encoded as one precomposed code point versus a base letter plus a combining mark. If the DSL normalizes Unicode when comparing identifiers, maintain a mapping from normalized names back to original spans so error messages still point to the text the user wrote.

Do not silently normalize the source string and then apply offsets from the modified string back to the original file. If normalization is performed, preserve a source map or relationship between pre- and post-normalization offsets.

## 10. Positions in Multiline Strings and Comments

A string can contain newlines if the DSL permits multiline strings:

```text
message = "First line
Second line"
```

The lexer must call the same position-updating function when reading inside strings. When the token ends, its span crosses multiple lines; the final line/column must reflect the position right after the closing quote.

Comments can also span multiple lines:

```text
/*
  Configuration for production environment.
  Operators must verify before running.
*/
```

If the lexer skips comments without updating line/column, every subsequent token will have wrong positions. Thus, even when whitespace and comments are not emitted as primary tokens, the lexer must still consume them through the shared cursor.

Some DSLs preserve comments as trivia so formatters and IDEs can keep them. In that case, trivia should carry source spans just like ordinary tokens.

## 11. Token Positions and Error Messages

Token spans enable the parser to report accurate errors. For example, if the grammar requires `=` after a property name yet encounters an integer:

```text
replicas 3
```

The parser can report:

```text
config.dsl:2:14: expected '=' after property name
replicas 3
         ^
```

The column in the example is illustrative for the chosen tab/Unicode convention. A useful diagnostic typically contains:

- File name or source URI.
- Start and end positions of the offending region.
- A stable error code so tools can categorize it.
- A clear message.
- Expected token or construct.
- A suggested fix if it can be determined safely.
- Related locations, such as where a duplicate name was first declared.

Store spans rather than only a single line/column pair. Offsets help editors select the exact text range; lines/columns help display to humans. If the file is edited, old lines/columns may become stale, whereas a span tied to a source revision identifies which document version the diagnostic belongs to.

## 12. Positions in ASTs and Semantic Errors

Source positions are not only for tokens. Every AST node or intermediate model element should retain the span of its corresponding construct whenever possible.

Example:

```text
service "catalog" {
    replicas = -2
}
```

The parser can construct a valid AST for the `replicas` property. The semantic analyzer detects an invalid count and reports an error at the span of the `-2` literal or the entire property. If the domain model keeps links back to AST nodes, error messages can pinpoint the exact source region even when checks run much later.

A composite node can have a span encompassing its child nodes. For instance, the span of `ServiceDeclaration` starts at the `service` keyword and ends right after the closing `}`. The span of `replicas` covers only its corresponding property declaration.

For errors involving multiple locations, diagnostics can include one primary location and secondary locations. For example, a duplicate declaration can point to the second declaration along with the location of the first declaration.

## 13. EOF and Missing-Token Positions

When the parser expects a token yet reaches the end of the document, errors are typically placed at EOF. EOF is not an actual character in the source, yet it still has a valid position: the point immediately after the final character.

Example:

```text
service "catalog" {
    replicas = 3
```

The parser expects `}` yet runs out of input. If the document has two lines and the last line ends after `3`, the EOF position is the column right after `3` on line 2. If the document ends with a newline, the EOF position lies on the next line, column 1 under the cursor convention described above.

Unify how EOF is computed so the parser, editor, and diagnostics do not report differing positions. An EOF token can have an empty span `[n, n)` at the final offset.

## 14. Multi-File Sources and Source Maps

A DSL project may import multiple files or generate configurations from templates. In such cases, source positions must identify both the file and the text slice.

A source location structure can include:

```java
record SourceId(String uri) {}

record SourceLocation(
    SourceId source,
    SourceSpan span
) {}
```

If a file is assembled from multiple sources, or a DSL is generated from a template, a source map maps positions in the generated text back to positions in the original source. This ensures runtime or parser errors in generated files still point back to the template or configuration that users can edit.

For example, the template `service.template` might generate `generated.dsl`. If a token at offset 120 in `generated.dsl` originated from line 8 of the template, the source map tracks that relationship. Do not assume offsets in the two documents match.

## 15. Synchronizing Positions with IDEs and LSP

IDEs need positions for token highlighting, cursor placement, hover tooltips, go-to-definition, and error squiggles. Protocols such as LSP represent positions by line and character, normally using 0-based indices in wire messages. Meanwhile, user-facing docs and CLI diagnostics usually use 1-based numbering.

Therefore, the integration layer needs explicit conversions:

- The lexer can use UTF-16 offsets and 1-based lines/columns.
- Internal APIs can retain half-open spans.
- The LSP adapter converts to 0-based line/character coordinates and the negotiated position encoding.
- User interfaces can convert back to 1-based display formatting.

Do not change internal conventions solely to match one protocol. Adding a conversion layer at the boundary keeps the lexer independent of specific editors.

## 16. Incremental Analysis and Positions After Edits

In an IDE, users may edit a small snippet of a document. Tokens and AST nodes after the edited region may need updated positions because offsets, lines, or columns shifted.

An incremental lexer system can:

1. Determine the edited text range and the new revision.
2. Find a safe starting point to re-scan, usually a token boundary or stable lexical state before the change.
3. Re-scan affected tokens.
4. Shift or recompute spans of tokens following the edited region.
5. Continue until the lexer state and token sequence match a previous synchronization point.
6. Update diagnostics attached to the new revision.

If an edit inserts a newline, the line numbers of all downstream tokens increase. If an edit replaces a single character on the same line, downstream offsets and columns may shift while line numbers remain unchanged. Use revisions to avoid applying stale analysis results onto a newer document.

For small DSLs, re-analyzing the entire file is usually simple and fast enough. Incremental lexing is needed only when documents are large or interactive tools require fast responsiveness.

## 17. Common Mistakes When Tracking Positions

Some common implementation mistakes:

- Incrementing lines only on LF, thus mishandling standalone CR.
- Counting CRLF as two line breaks.
- Forgetting to update positions when skipping whitespace or comments.
- Incrementing columns per `char` in Java, causing drift after surrogate pairs.
- Using one column convention in the lexer and another in the IDE without conversion.
- Counting tabs as one regular character while the editor expands tabs.
- Storing byte offsets yet passing them directly to `String.substring()`.
- Resetting the cursor on backtracking while forgetting to restore line/column.
- Storing only line/column without storing offsets or source spans.
- Generating diagnostics from an old revision after the document has changed.
- Normalizing Unicode or newlines before recording a source map.

An effective way to prevent bugs is centralizing cursor movement in a single API, clearly defining units for every position field, and testing across diverse texts rather than only single-line ASCII examples.

## 18. Testing Line and Column Tracking

The test suite should cover cases prone to shifting positions:

| Case | Input or scenario | What to verify |
|---|---|---|
| Single-line ASCII | `a = 1` | Offsets and columns advance properly |
| LF | Two lines separated by `\n` | Second line starts at next line, column 1 |
| CRLF | Two lines separated by `\r\n` | Line increments only once |
| Standalone CR | Two lines separated by `\r` | Newline recognized per specification |
| Tab | Line containing `\t` | Column aligns with tab width |
| Non-BMP characters | Name or string with emoji | UTF-16 offset and code-point column stay consistent |
| Combining marks | Letter plus combining mark | Column convention applied properly |
| Multiline comments | Block comment across lines | Token after comment has accurate position |
| Multiline strings | Literal containing newlines | Span and end position are accurate |
| EOF | File ending right after token or newline | EOF position matches convention |
| Backtracking | Lexer marks then restores | Entire cursor state is restored |

Check both token spans and diagnostic positions. For instance, for the `port` token, verify `source.substring(startOffset, endOffset)` returns the exact lexeme and line/column match the display position.

Property tests can verify general invariants: offsets never decrease; line numbers never decrease; columns reset to 1 after a newline; end offset is never less than start offset; token spans do not overlap unless permitted by grammar; and offsets stay within source bounds.

## 19. Implementation Process in a Lexer

You can implement in this order:

1. **Choose position conventions:** decide whether offsets are bytes, UTF-16, or code points; whether lines/columns are 0- or 1-based; and whether spans are closed or half-open.
2. **Build a shared cursor:** provide `peek`, `advance`, `position`, `mark`, and `restore` if needed.
3. **Handle newlines:** recognize LF, CRLF, CR, and any DSL-supported line separators.
4. **Handle Unicode:** read code points properly and define how columns are counted.
5. **Handle tabs:** agree on tab stops or separate logical columns from display columns.
6. **Attach spans to tokens:** capture start and end positions directly during scanning.
7. **Preserve positions in the AST:** link syntax nodes and domain models back to source so diagnostics point backward accurately.
8. **Create tool adapters:** convert to position formats required by IDEs or protocols.
9. **Test edge cases:** cover multiple newline styles, Unicode, comments, multiline strings, EOF, and backtracking.
10. **Track revisions:** if supporting interactive editing, ensure analysis results match the right document version.

## 20. Design Principles

- **Single source of position updates:** every character consumption operation goes through a shared cursor.
- **Explicit units:** do not share one `offset` field across bytes, code units, and code points.
- **Half-open spans:** use `[start, end)` for convenient slicing and combining of source ranges.
- **Consistent newlines:** CRLF counts as one line break; standalone CR and LF are handled per specification.
- **Intentional Unicode:** distinguish code units, code points, and grapheme clusters.
- **Editor-aligned tabs:** define tab width or compute display columns in the presentation layer.
- **Keep provenance:** tokens, ASTs, and diagnostics need to know their corresponding file and revision.
- **Do not lose position on backtracking:** snapshots must store full cursor state.
- **Decouple internals from protocols:** convert positions in adapters instead of coupling the lexer to an IDE.
- **Test varied text inputs:** do not rely solely on single-line ASCII strings.

Line and column tracking is a core part of a lexer because it connects program structure to the locations authors see. When offsets, lines, columns, and source spans are consistently defined; newlines, tabs, and Unicode are intentionally handled; and positions are preserved across the AST, semantic analysis, and IDE tools, a DSL can deliver accurate diagnostics and reliable editing support.
