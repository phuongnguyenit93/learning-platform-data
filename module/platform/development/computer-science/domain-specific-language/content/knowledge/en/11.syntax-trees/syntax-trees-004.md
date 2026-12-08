# Source Location Information

In a DSL (*Domain-Specific Language*), tools typically convert source text into tokens, syntax trees, and intermediate representations for analysis or execution. Throughout that process, the tool needs to know which segment in a file each token or syntax node originated from. This information is called **source location information** (or **source span**).

Source location information helps tools pinpoint where errors occur, attach warnings to relevant code segments, support navigation in an IDE, generate clear explanatory messages, and trace results back after transformation steps. If source locations are lost or inconsistent, users may receive only a generic error at the end of compilation or execution without knowing which line to fix.

Location information is not program semantics. It is metadata attached to the text and syntactic structure, yet it plays a vital role across the entire DSL user experience.

## 1. What Is Source Location?

Source location describes where a program element appears in the input text. A single position can include file, line, column, or offset. A *source span* (or *source range*) describes the start and end segment.

DSL example:

```text
service "catalog" {
    replicas = 3
    port = 8080
}
```

If the `replicas` value is invalid, the tool should report the error right at `3`, such as line 2, column 16. To do that, the lexer needs to store the location of token `3`, the parser needs to attach the location to the literal node, and the semantic analyzer needs to retain the location when checking domain rules.

A source span typically looks like:

```text
SourceSpan {
    sourceFile: "config.dsl",
    start: 31,
    end: 32
}
```

In the example, `start` and `end` are illustrative offsets. The exact convention for units and whether the end character is inclusive must be defined consistently within the tool.

## 2. Components of Source Location

### 2.1. Source File Identifier

A DSL program can consist of multiple files. Therefore, storing only line and column is insufficient: line 5, column 10 can appear in dozens of different files.

Source information should have a stable identifier for the file, for example:

- Relative path within the project.
- URI of the document or file.
- Internal source ID assigned by the compiler.
- Resource name if the DSL is loaded from a database or configuration management system.

Example structure:

```java
record SourceFileId(String uri) {}

record SourcePosition(
    SourceFileId file,
    int line,
    int column,
    int offset
) {}
```

This is only an illustrative structure. A system can store a separate `SourceFile` object to manage content, version, path, and the offset-to-line/column mapping table.

### 2.2. Line and Column

**Line** indicates the vertical position in the text. **Column** indicates the horizontal position on that line.

The specification needs to define the numbering convention:

- Whether lines start at 0 or 1.
- Whether columns start at 0 or 1.
- Whether columns are counted in bytes, Unicode code points, UTF-16 units, or display columns.
- Whether a tab counts as one character or expands to the next tab stop.

In error messages shown to users, lines and columns are usually displayed starting at 1 because this numbering is familiar. In internal structures and editor APIs, 0-based indexing is also commonly used. The key is not mixing conventions.

### 2.3. Offset

An offset is the position measured from the beginning of the source content. It is convenient for the lexer because lexers typically read the string from left to right and can store the start/end indices of each token.

For example:

```text
name = "Ada"
```

If offsets are measured in character units of the string, the token `Ada` lies within a specific offset range. Tools can use offsets to extract the text segment, highlight the error region, or replace a code snippet.

An offset is only meaningful when the unit of measurement is defined. A UTF-8 byte offset is not the same as a Unicode code point offset or a UTF-16 code unit offset.

### 2.4. Start and End Source Spans

Rather than storing only a single position, tokens and nodes usually store both a start point and an end point. A common convention is a *half-open range*:

\[
[start, end)
\]

`start` is included in the segment, while `end` is the position immediately after the last character. For example, the string `cat` at offsets 4 to 7 has the range `[4, 7)` and length `3`.

Advantages of half-open ranges:

- Length is computed directly as `end - start`.
- Two adjacent segments can share a boundary, e.g., `[0, 3)` and `[3, 5)`.
- An empty segment can be represented by `start == end`.
- Easy to use with string slicing operations in many programming languages.

Some APIs or formats use an *inclusive end*. Neither choice is automatically right in every system; one convention must be chosen and documented clearly in data types and API docs.

## 3. Why Do Syntax Trees Need Source Location Information?

An AST (*Abstract Syntax Tree*) stores the meaningful structure of a program. Each node can represent a literal, expression, declaration, statement, or entire program.

If the AST does not store provenance, later stages only know the internal structure without knowing where in the file that structure came from. This makes it difficult to:

- Report syntax and semantic errors at exact locations.
- Attach warnings or fix suggestions to code segments.
- Navigate from an AST node to the source file.
- Highlight expressions or declarations in an IDE.
- Trace errors arising after optimization or code generation.
- Produce source information for debuggers and stack traces.

For example, the AST of the expression:

```text
price * quantity + shipping
```

can be represented as follows:

```text
Add [span: 0..29]
├── Multiply [span: 0..16]
│   ├── Name("price") [span: 0..5]
│   └── Name("quantity") [span: 8..16]
└── Name("shipping") [span: 19..27]
```

The offsets in the diagram are illustrative. The AST retains both the calculation structure and the corresponding source region of each node.

## 4. Attaching Source Locations from Lexer to AST

Location information is typically collected right in the lexer and propagated through the parser to the AST.

### 4.1. Lexer Records Token Positions

The lexer reads character by character and tracks offset, line, and column. When it finishes recognizing a token, it creates the token along with its source span.

Java structure example:

```java
record SourceSpan(
    SourceFileId file,
    int startOffset,
    int endOffset
) {}

record Token(
    TokenType type,
    String lexeme,
    Object literalValue,
    SourceSpan span
) {}
```

The lexer can capture `startOffset` before beginning to recognize a token, then advance the cursor until the token ends and construct the span `[startOffset, currentOffset)`.

### 4.2. Parser Attaches Spans to Nodes

The parser uses tokens to build the AST. A node can take its span from the first token to the last token that formed that node.

For example:

```java
record BinaryExpression(
    Expression left,
    Token operator,
    Expression right,
    SourceSpan span
) implements Expression {}
```

The parser creates `BinaryExpression` after parsing the left side, operator, and right side. The node's span can start at `left.span.startOffset` and end at `right.span.endOffset`.

Keeping the operator token separately is also useful: if an error needs to be reported on the operation itself, the tool can point to the `+` symbol instead of highlighting the entire expression.

### 4.3. Parent Nodes and Child Nodes

Usually, a parent node's span covers its child nodes and the tokens comprising it. However, a parent span is not always just the union of child spans: syntax may contain parentheses, keywords, or delimiters that are not stored as separate AST nodes.

For example:

```text
if (age >= 18) { approve() }
```

The `IfStatement` node may span from `if` to the final `}` brace. The condition expression node covers only `age >= 18`. The `approve()` node covers only the function call. Which span to choose should be defined consistently so error messages and editor tools can rely on it.

## 5. Source Locations in CST and AST

A **CST** (*Concrete Syntax Tree*) typically retains more details of the original syntax such as parentheses, commas, keywords, comments, or whitespace depending on the parser. An **AST** omits unnecessary formatting details and focuses on meaningful structure.

| Characteristic | CST | AST |
|---|---|---|
| Syntactic details | Usually retains extensive detail | Usually omits punctuation and unnecessary details |
| Whitespace/comments | May retain as trivia or nodes | Usually not retained directly, unless needed for tooling |
| Source locations | Can attach to terminals and syntax nodes | Can attach spans to meaningful nodes |
| Purpose | Reformatting, precise refactoring, concrete syntax analysis | Semantic analysis, optimization, and execution |

Source location information is useful for both. A CST helps tools know exactly where parentheses or comments lie. An AST helps the semantic analyzer know which code segment corresponds to a business node.

If the DSL needs a formatter that preserves comments and layout, a CST or a token/trivia model accompanying the AST may be needed. If only execution and basic error reporting are required, an AST with spans is usually sufficient.

## 6. Text Coordinate Systems and Unicode Issues

One common source of bugs is failing to standardize the unit for offsets and columns. A single visible character on screen can be represented by multiple bytes or multiple code units.

### 6.1. Bytes, Code Points, and UTF-16 Code Units

With Unicode text, one must distinguish:

- **Byte:** storage unit. In UTF-8, a character can occupy 1 to 4 bytes.
- **Unicode code point:** the Unicode code point of an abstract character.
- **UTF-16 code unit:** a 16-bit unit; some code points outside the BMP require two code units (a surrogate pair).
- **Display column:** visible position on screen; can be affected by tabs, combining characters, and glyph widths.

For example, the character `😀` is encoded as 4 bytes in UTF-8, one Unicode code point, and two UTF-16 code units. Thus, byte offsets, code point offsets, and UTF-16 offsets at positions after this character will differ.

### 6.2. Choosing an Internal Unit

A DSL tool should pick a standard internal unit and document it clearly in the API. For example:

- If the source is stored as a UTF-8 byte array, byte offsets can be used to slice the raw data.
- If the lexer processes Java strings, UTF-16 code unit offsets usually align with Java string indices.
- If working by Unicode code points is required, code point offsets can be stored or converted as needed.

A `column` field should never be used without stating what unit it counts in.

### 6.3. Logical Columns and Display Columns

Tabs can make the visual cursor jump to the next tab stop. A combining Unicode character can render together with the preceding character; emojis or East Asian characters can occupy two display cells depending on the environment.

Therefore, parsers should generally store offsets and logical positions, while the editor or display UI converts them to screen columns according to its presentation rules. If a tool computes display columns itself, it must use the same tab width and character width rules as the editor.

## 7. Newlines and Source Locations

Files may use LF (`\n`), CRLF (`\r\n`), or the legacy line ending CR (`\r`). If a lexer counts CRLF as two lines, error messages will be misaligned.

A common strategy is to treat CRLF as a single logical line terminator. The lexer needs to update line, column, and offset according to the chosen source representation.

For example:

```text
service "catalog" {\r\n
    replicas = 3\r\n
}\r\n
```

In the snippet above, each CRLF pair must increment the logical line count once. Offsets must still reflect the exact number of units in the original content if the tool uses offsets to slice or highlight text.

If a formatter normalizes CRLF to LF, the spans of the old AST will no longer match the new text. In that case, re-parsing or creating a position mapping between the pre- and post-formatting versions is needed.

## 8. Propagating Locations Through Processing Steps

Location information is not only used in the lexer and parser. It needs to be preserved across semantic analysis, lowering, optimization, and code generation at an appropriate level.

A general pipeline:

```text
Source text
   |
   v
Lexer -- token + source span
   |
   v
Parser -- AST node + source span
   |
   v
Semantic analysis -- resolved symbol/type + source span
   |
   v
IR / lowering -- node + origin metadata
   |
   v
Optimizer -- transformed node + origin mapping
   |
   v
Backend / runtime -- diagnostic or source map
```

Each step may create new nodes or merge multiple old nodes. Without defining how provenance is propagated, location information can be lost once the program leaves the AST.

### 8.1. Semantic Analysis Retains Expression Spans

When checking names or types, the analyzer should attach errors to the relevant node. For instance, if the field `salary` does not exist, the diagnostic can point to the identifier token `salary`. If an entire condition is incompatible, it can point to the comparison expression.

### 8.2. Lowering Creates New Nodes

A high-level DSL command can be lowered into multiple IR nodes. For example:

```text
repeat 3 times { send("hello") }
```

might be lowered into a loop and a function call. The new nodes do not appear verbatim in the source. They can carry the span of the `repeat` statement that created them, or an `origin` relationship pointing to the source node.

### 8.3. Optimization Merges or Removes Nodes

An optimizer can merge two expressions, fold constant computations, or reorder operations if semantics allow. After transformation:

- A new node may correspond to multiple source segments.
- Old nodes may be eliminated.
- A retained node may represent only part of the original expression.

Therefore, a single simple span field is sometimes insufficient. *Origin metadata* or a list of related spans may be required.

## 9. Source Mapping and Auto-Generated Nodes

In some DSLs, programs undergo macro expansion, code generation, or translation into another language. In such cases, the executed code may not resemble the source text the user wrote.

A **source map** is a mechanism that maps positions in the output or transformed code back to positions in the original source.

For example, a template DSL might generate JavaScript:

```text
template "welcome" {
    print("Hello, " + user.name)
}
```

The generated JavaScript may contain helper functions and conversion code that do not appear directly in the DSL. When the runtime reports an error on a JavaScript line, a source map helps the tool point back to the `print` statement or the `user.name` expression in the template file.

### 9.1. Synthetic Nodes

A synthetic node is a node generated by the compiler or transformation tool, not corresponding directly to a source text segment. For example:

- Automatically inserted null-check nodes.
- Helper function call nodes generated when expanding syntax.
- Type-conversion nodes added during lowering.
- Nodes representing default values not explicitly written by the user.

One should not assign a fake source location as though the user had written that node. Instead, one can:

- Mark the node as synthetic.
- Store the source node or span that caused the node to be generated.
- Store multiple origins if the synthetic node stems from several expressions.
- Provide appropriate error reporting, possibly pointing to the original statement or stating that the error arose in generated code.

### 9.2. Macros and Syntax Expansion

Macros can expand a concise construct into many nodes. Expanded nodes should retain information about the macro call site and, if available, the macro definition site.

When an error arises inside the expansion, the IDE can show both locations: where the user invoked the macro and where the macro was defined. This helps determine whether the bug lies in the usage or in the definition itself.

## 10. Designing Data Types for Source Spans

A simple model might include:

```java
record SourceFileId(String uri) {}

record SourceSpan(
    SourceFileId file,
    int startOffset,
    int endOffset
) {
    SourceSpan {
        if (startOffset < 0 || endOffset < startOffset) {
            throw new IllegalArgumentException("Invalid source span");
        }
    }
}

record SourceOrigin(
    SourceSpan primary,
    List<SourceSpan> related,
    boolean synthetic
) {}
```

In this model:

- `file` identifies the source file.
- `startOffset` and `endOffset` define a half-open range.
- `primary` is the main location to display.
- `related` stores related source segments when a node is constructed from multiple places.
- `synthetic` indicates the node was auto-generated.

This is only an illustrative design. A small system might need only `SourceSpan`; a system supporting macros, templates, or code generation may need a more sophisticated source map.

### 10.1. Offset-to-Line/Column Mapping Table

If offsets frequently need converting to line/column, a table storing the starting offset of each line can be built:

```text
lineStarts = [0, 18, 42, 57, ...]
```

For a given offset, find the line with the largest `lineStart` not exceeding the offset. The column is calculated from `offset - lineStart` in the chosen unit.

If conversions by code point, UTF-16, or display column are needed, additional mapping tables can be stored or computed inside the source file manager class. This avoids forcing every node to redundantly store both line and column when offsets are enough to recover them.

### 10.2. Store Spans or Store Line/Column Positions?

Both approaches have pros and cons:

| Storage approach | Advantages | Limitations |
|---|---|---|
| Start/end offsets | Compact, easy to slice text and form ranges | Needs the source file to convert to line/column |
| Start/end lines/columns | Easy to display in error messages | Hard to manipulate strings and edit text accurately |
| Both offsets and lines/columns | Fast access across many contexts | Consumes more memory and must be kept in sync |

A common choice is storing offsets in tokens/nodes and using `SourceFile` to convert when display is needed. For IDEs or systems requiring heavy position queries, caching line/column can improve performance.

## 11. Location Information in Diagnostics

A diagnostic is a message about an error, warning, or information detected by a tool in a DSL program. A useful diagnostic typically has:

- A message code or kind.
- Explanatory content.
- Severity: error, warning, or info.
- Primary span to highlight.
- Related spans if needed to explain the cause.
- A fix suggestion or corrective action if possible.

For example:

```text
config.dsl:2:16: error DSL102: replicas must be a positive integer
    replicas = -3
               ^^
```

The span can cover `-3`, while the message text explains the violated domain rule.

### 11.1. Primary Span and Related Spans

An error can involve multiple locations. For example, a variable name declared twice:

```text
let region = "asia"
let region = "europe"
```

The diagnostic can place the primary span on the second declaration and add related info pointing to the first declaration. The user sees both where the conflict arose and where the name was previously declared.

### 11.2. Fix-Its and Replacement Ranges

Some tools can suggest automatic fixes. To do so, the diagnostic needs to specify the source region to be replaced and the replacement text.

For example, if the DSL requires a `;` and the user forgot it, the tool can suggest inserting the character at an empty position after the statement. An empty span `[p, p)` can represent an insertion point.

Fix-its require caution: suggest them only when the tool determines the fix with certainty, and avoid causing unintended semantic changes.

## 12. Integration with IDEs and the Language Server Protocol

IDEs use source locations to display errors, highlight tokens, navigate, suggest fixes, and support refactoring.

A DSL with a Language Server can send diagnostics consisting of a file URI and range. The editor uses that range to underline code or show a message when the user hovers.

Features commonly relying on source locations:

- **Diagnostics:** underlining errors and warnings.
- **Go to definition:** jumping from a reference to its declaration site.
- **Find references:** finding places where an identifier is used.
- **Hover:** displaying type or documentation at the cursor position.
- **Rename:** replacing names across appropriate references.
- **Code actions:** suggesting error fixes or syntax transformations.
- **Semantic highlighting:** coloring tokens by their semantic role.

To support these features, the AST or symbol table typically stores references to spans of declarations and each usage. When a document is edited, spans must be updated or recomputed so they do not point to stale text.

## 13. Source Locations in Multi-File Environments

Large DSLs may support imports, includes, modules, or references to other files.

For example:

```text
import "network.dsl"

service "catalog" {
    network = network.default
}
```

If an error occurs in `network.dsl`, the diagnostic needs to point to that exact file. If the error is an invalid reference in `config.dsl`, the primary span should be on the `network.default` expression, possibly accompanied by info about the referenced declaration or module.

A multi-file system should:

- Use a distinct source identifier for each file.
- Manage document content and versions.
- Retain spans together with source file identity in the AST and symbol table.
- Support cross-file diagnostics.
- Handle relative paths and URIs consistently.
- Refresh analysis when a dependent file changes.

Absolute paths alone should not be stored if projects need to move across machines or environments. Project-relative paths or normalized URIs are usually easier to manage.

## 14. Source Locations When Documents Change

In an IDE, users can edit a file while the parser and analyzer still hold an old AST. The offsets of the old AST may no longer match the new content.

There are several ways to handle this:

- Re-parse the entire file after every change.
- *Incremental parsing* updating only the affected region.
- Use document versions to ensure diagnostics are sent for the matching editor content.
- Use an edit map to translate spans from an old version to a new version if nodes must be retained.

For small DSLs, re-parsing the whole file is usually simple and fast enough. For large files or IDEs requiring instant feedback, incremental parsing can save time, though it demands more complex dependency and span management.

### 14.1. Source Versions

Each time a document changes, a *document version* number can be incremented. Diagnostics computed from an older version must not be applied onto newer text if offsets have shifted.

### 14.2. Edit Maps

If a text insertion or deletion occurs before a span, offsets of subsequent spans may shift. An edit map records changes to translate old positions to new positions. However, if an edit falls inside a node's range or alters structure, that node may need to be re-parsed rather than merely having its offset shifted.

## 15. Preserving Source Locations in Formatters and Refactoring

A formatter changes layout yet usually intends to preserve semantics. Refactoring intentionally alters code structure, such as renaming or extracting an expression.

If the tool uses a CST or tokens/trivia, it can preserve comments and whitespace when modifying part of the text. If using only an AST, the tool may need to reconstruct syntax from nodes and source spans.

Some principles:

- Do not use old spans after source content has changed without updating or re-parsing.
- When creating new nodes during refactoring, determine appropriate spans and origins.
- When deleting or moving nodes, update source references and diagnostics.
- Preserve comments if the tool commits to comment preservation.
- Verify that the formatter does not alter the AST or semantics.

## 16. Comprehensive Example: Detecting a Data Type Error

Suppose a DSL declares a service:

```text
service "catalog" {
    replicas = "three"
    port = 8080
}
```

Domain rules require `replicas` to be a positive integer. The processing flow might proceed as follows:

1. The lexer creates tokens `IDENTIFIER("replicas")`, `EQUALS`, and `STRING("three")`, each with a span.
2. The parser creates a `Property` node with the property name and string literal node, keeping the span of the entire declaration.
3. The semantic analyzer looks up the `service` schema and knows `replicas` must be an integer.
4. The analyzer detects that the literal has type String, incompatible with the expected type.
5. The diagnostic uses the span of the `"three"` literal to highlight the exact region, and can also include the span of the `replicas` name as related info.

The message might be:

```text
service.dsl:2:16: error: property "replicas" expects an integer, found a string
    replicas = "three"
               ^^^^^^^
```

If the AST did not store source locations, the analyzer could still know the type is wrong, yet could not pinpoint the exact code snippet to fix. This shows that source spans must be propagated all the way from the lexer to the semantic steps.

## 17. Common Mistakes

**Storing only line and column without the file.** In a multi-file project, a position cannot identify the source if file identity is missing.

**Not standardizing offset units.** Bytes, code points, and UTF-16 code units differ; mixing them shifts ranges when Unicode is present.

**Confusing logical columns with display columns.** Tabs and characters of varying widths mean screen position does not always equal the number of characters read.

**Using an unclear end-point convention.** Inclusive end and exclusive end produce different ranges; the API must state this explicitly.

**Losing spans when creating a new AST or IR.** Diagnostics in later stages can no longer point back to source code.

**Assigning fake locations to synthetic nodes.** Compiler-generated nodes should carry synthetic metadata and origin relationships rather than pretending the user wrote them.

**Using diagnostics from an old document version.** After the editor changes content, old offsets can highlight the wrong positions.

**Treating source maps as decorative information.** With macros, templates, or code generation, a source map may be the only way to trace runtime errors back to the original DSL.

## 18. Takeaways

- Source location information describes the file and text segment that produced a token or syntax node.
- A source span typically consists of a file identifier together with start and end offsets; units and start/end conventions must be specified.
- The lexer attaches spans to tokens; the parser passes spans into the AST; semantic and transformation steps must preserve or map provenance.
- A CST can preserve more syntactic details than an AST, useful for formatters and refactoring.
- Unicode, tabs, and CRLF require consistent rules for calculating offsets, lines, and columns.
- Synthetic nodes and generated code need origin metadata or source maps.
- Diagnostics, IDEs, Language Servers, formatters, and debuggers all rely on source location information.
- When a document changes, spans must be updated or recomputed to avoid using stale positions.

## 19. Self-Check Questions

1. What is source location information and why does an AST need to store it?
2. How does a source span differ from a single position?
3. Why is the half-open range `[start, end)` often convenient for representing source regions?
4. Distinguish byte offset, Unicode code point, and UTF-16 code unit.
5. What roles do the lexer and parser play in attaching spans to tokens and AST nodes?
6. Why does a synthetic node need origin metadata instead of a fake location?
7. How does a source map help trace errors when a DSL generates JavaScript or another target code?
8. In what cases might a diagnostic use multiple spans?
9. Why can diagnostics produced from an old document version point to the wrong place after a user edits the file?
10. Describe how location information flows from the `"three"` token to the data type error message in the service example.
