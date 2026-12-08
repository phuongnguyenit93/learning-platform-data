# Tracing Back to Source Code

## 1. The Role of Source Tracking in Syntax Trees

In a Domain-Specific Language (DSL) tool, the parser converts source text into a syntax tree so later stages can validate, analyze, transform, or execute the program. However, a syntax tree is only useful to users if the tool still knows which part of the original text each node was created from.

**Tracing back to source code (source tracking or source mapping)** means maintaining the link between the internal program structure and the corresponding position in the DSL source file. Thanks to this link, the tool can report errors at the exact expression, display warnings in an IDE, navigate from an AST node back to the text, explain where generated code came from, and map runtime or backend errors back to the DSL line the user wrote.

For example, consider a hypothetical DSL:

~~~text
pipeline "daily-revenue" {
    source "orders.csv"
    filter status == "PAID"
    aggregate total = sum(amount)
}
~~~

The parser might create a FilterStatement node containing a comparison expression node. If semantic checking discovers the status field does not exist, the tool needs to know the position of that field reference in the file to report a helpful error. If only the AST is kept without storing source locations, the tool can know the expression is wrong yet cannot point out exactly what the user needs to fix.

Source tracking is also vital when a DSL is translated into another language. One DSL statement can generate multiple SQL or Java statements. When the backend reports an error, the user needs to know which DSL statement caused the error, rather than having to read auto-generated code.

## 2. Source Information That Needs Tracking

A DSL tool may need to retain several kinds of information related to source text:

| Information | Meaning | Use case |
|---|---|---|
| Source file / source ID | File or text source containing the code snippet | Distinguishing multiple files, string inputs, or in-memory sources |
| Start position | Starting position of the construct | Placing error cursor or highlighting code |
| End position | Ending position of the construct | Identifying the entire corresponding snippet |
| Line and column | Position by line and column | Displaying error messages in editors |
| Character offset | Position by offset in the text | Slicing source snippets, mapping tokens, and text edits |
| Token range | Range of tokens forming the node | Linking CST, AST, and token stream |
| Origin / provenance | Origin of a node after transformation | Tracking macros, syntactic sugar, or generated code |
| Related locations | Associated positions | Pointing to original declaration, reference site, or block opener |

Not every tool needs to store all this information. A small interpreter may only need file, line, and column. An IDE or compiler with refactoring, macros, and multi-stage code generation may need offsets, token ranges, multiple source locations, and provenance relationships across transformation steps.

## 3. Source Span: The Source Segment of a Node

A **source span** is the segment of text in a source represented by a token or syntax node. Typically, a span has a start position and an end position.

For example:

~~~text
filter status == "PAID"
       ^^^^^^^^^^^^^^^^
       source span of the condition expression
~~~

A conceptual representation:

~~~text
SourceSpan
    sourceId = "daily.pipe"
    startOffset = 31
    endOffset = 48
    startLine = 3
    startColumn = 12
    endLine = 3
    endColumn = 29
~~~

The open/closed range convention must be defined. A common choice is the half-open range `[start, end)`: the start position is included in the span, and the end position sits right after the last character. With this convention, the span length is `end - start` and can be used directly to slice strings in the corresponding offset unit.

### 3.1. Token Spans and Node Spans

Tokens usually have small spans corresponding to a keyword, brace, identifier, or literal. An AST node can span multiple tokens.

For example:

~~~text
filter status == "PAID"
       ^^^^^^    ^^^^^^
       Field     StringLiteral

filter status == "PAID"
       ^^^^^^^^^^^^^^^^
       EqualExpression
~~~

The FieldReference node has the span of the field name. The StringLiteral node has the span of the string. The EqualExpression node can have a span covering the left operand, operator, and right operand. The FilterStatement node can have a wider span, including the filter keyword.

A parent node's span usually covers its child nodes, though it is not always simply their union. It may include keywords, delimiters, or syntactic parts not represented as separate AST nodes.

### 3.2. Exact Spans vs. Covering Spans

One can distinguish:

- **Exact span:** the text segment that directly produced the node.
- **Covering span:** the smallest range enclosing all related components, potentially including intervening whitespace or delimiters.

For example, a declaration might have a covering span from its opening keyword to its closing delimiter, while the identifier name's span covers only the name part. Spans should be kept granular enough for diagnostic and navigation needs.

### 3.3. Absent or Discontiguous Spans

A synthetically created node might not correspond to a contiguous text segment. For instance, a transformer creates a default node from implicit configuration or merges info from multiple positions. In this case, one should not pretend the node has a single exact span.

One can represent:

- An unknown/absent span for tool-generated nodes.
- Multiple source spans for nodes synthesized from multiple segments.
- One primary source location along with related locations.
- Provenance metadata indicating the transformation step that created the node.

## 4. Offsets, Lines, and Columns

Systems typically display errors by line and column, while parsers usually work more conveniently with offsets.

### 4.1. Character Offsets

An offset is the character's position in text counted from the beginning. Given start and end offsets, tools can retrieve the corresponding text segment.

However, the offset unit must be defined:

- Bytes in UTF-8 encoding.
- Unicode code points.
- UTF-16 code units, such as Java's string indexing.

These three ways of counting do not always agree. A character outside the Basic Multilingual Plane can occupy multiple UTF-8 bytes and two UTF-16 code units yet be a single Unicode code point. If the lexer uses UTF-16 offsets while an editor or another library uses code points, highlighting can drift.

### 4.2. Line and Column

Lines typically start at 1 in user-facing messages. Columns can start at 1 or 0 depending on protocols and libraries. Alignment is required when converting between parser, diagnostics, and IDEs.

Additionally, some systems count columns by code units, Unicode code points, or visual display columns on screen. A tab may count as one character yet display several columns wide; a Unicode combining character may consist of multiple code points yet render as one character. Thus, the column computed by the parser may not match the visual column in an editor. IDE-integrated tools should convert according to the editor protocol's convention.

### 4.3. Line-Ending Rules

Files may use LF (`\n`), CRLF (`\r\n`), or other line endings. The source reader needs to normalize or store original info under a consistent rule. If line endings are normalized before parsing, post-normalization offsets will no longer map directly to byte offsets in the original file.

A simple approach is having the parser operate on the normalized string and having all source spans use offsets in that string. When needing to edit the original file, the source manager must know how to convert or keep a mapping between normalized and original positions.

## 5. Storing Source Locations in the AST Model

There are several ways to attach source spans to a syntax tree.

### 5.1. Attaching Spans Directly to Each Node

A straightforward way is giving every AST node a location field:

~~~java
record SourceSpan(
    String sourceId,
    int startOffset,
    int endOffset,
    int startLine,
    int startColumn,
    int endLine,
    int endColumn
) {}

interface AstNode {
    SourceSpan span();
}
~~~

Records representing nodes can store the span:

~~~java
record NameExpr(
    String name,
    SourceSpan span
) implements AstNode {}

record BinaryExpr(
    AstNode left,
    String operator,
    AstNode right,
    SourceSpan span
) implements AstNode {}
~~~

The advantage is each node carries its own source info, easy to use in visitors and diagnostics. The drawback is every node must carry metadata, even when some synthetic nodes have no natural source location.

### 5.2. Using Wrappers or Node Metadata

Another design separates node content from location info:

~~~java
record LocatedNode<T extends AstNode>(
    T node,
    SourceSpan span
) {}
~~~

This approach is useful when wanting to reuse node models for data without textual sources, or when a node can have multiple origins. However, it forces node-accessing code to go through wrappers.

### 5.3. Storing Locations in a Side Table

If the AST is immutable and reducing per-node metadata is desired, tools can assign node IDs and store spans in a table:

~~~text
Node ID       Source span
------------------------------------
node-001      daily.pipe:1:1-4:2
node-002      daily.pipe:2:5-2:24
node-003      daily.pipe:3:12-3:28
~~~

This approach decouples metadata from syntactic structure and can be convenient when managing many kinds of analysis data. In exchange, every lookup requires querying the table and node IDs must stay stable within the scope where the table is used.

### 5.4. Choosing a Representation

| Approach | Benefits | Costs |
|---|---|---|
| Span directly on node | Simple access, easy to pass through visitors | Increases node size, metadata tightly coupled to AST |
| Wrapper | Separates content and location | Adds access layer, requires managing wrappers across transforms |
| Side table by node ID | Compact AST, metadata can vary independently | Requires managing IDs and lookups, easy to lose links if nodes are replaced |

For small DSLs, storing spans directly is usually easy to understand. For IDEs or compilers with many metadata types, a side table or wrapper may be more suitable. Regardless of choice, ensure spans are not lost when the AST is transformed.

## 6. From Tokens to AST: Preserving Source Locations

For accurate tracing, locations must be recorded starting from the lexer stage and propagated through the parser to the AST builder.

### 6.1. Tokens Hold Spans

A token can contain:

~~~text
Token
    kind = IDENTIFIER
    lexeme = "status"
    startOffset = 37
    endOffset = 43
    line = 3
    column = 12
~~~

The lexer knows the exact start and end positions when recognizing a token. This is the right moment to record the source span because the AST may discard token details later.

### 6.2. Parser Combines Spans for Parent Nodes

When the parser creates an expression node from multiple tokens or child nodes, it can combine spans:

~~~text
FieldReference span: [37, 43)
Operator token:      [44, 46)
StringLiteral span:  [47, 53)

EqualExpression span: [37, 53)
~~~

The parent span is computed from the start of the first component to the end of the last component, per grammar rules. If a construct has an opening keyword or closing delimiter to include in the span, the parser must pull positions from the corresponding tokens.

### 6.3. Do Not Recompute Positions by String Searching

An unreliable approach is parsing the AST first and then searching for names or literals in text to guess positions. A name can appear multiple times:

~~~text
filter status == "PAID" or previousStatus == "PAID"
~~~

Searching for the string PAID or status may return the first occurrence instead of the position of the node being processed. Tokens and the parser already have exact info, so pass locations along the parse flow rather than searching text afterward.

## 7. Diagnostics and Linking Back to Source

A diagnostic is information about an error, warning, or note detected by a tool. A helpful diagnostic needs to link to a source span and can include additional related locations.

### 7.1. Diagnostic Structure

A general model:

~~~text
Diagnostic
    severity = ERROR
    code = "UNKNOWN_FIELD"
    message = "Field 'status' does not exist in source orders.csv"
    primarySpan = daily.pipe:3:12-3:18
    relatedSpans = [...]
~~~

Common fields:

- Severity: error, warning, information, or hint.
- Stable error code for IDEs and automated tools to recognize.
- User-facing message.
- Primary location to highlight.
- Related locations, e.g., declaration site or block-opening site.
- Fix suggestion if the tool can determine one safely.

### 7.2. Primary Location and Related Locations

Example of a DSL referencing an undeclared variable:

~~~text
pipeline "report" {
    filter amount > threshold
}
~~~

The diagnostic can mark threshold as the primary location. If there is a nearby declaration that is out of scope, the tool can attach the declaration's location as a related location and explain why it cannot be referenced.

For a missing closing brace error, the primary location might be the end of the file, while the related location is the block-opening brace:

~~~text
daily.pipe:8:1: error: missing '}' to close pipeline block
daily.pipe:1:24: block opened here
~~~

### 7.3. Diagnostics Should Not Depend on Error Text

IDEs and automated tools should rely on error codes, severity, and source spans rather than parsing message strings. Message text can be translated or reworded; stable error codes maintain compatibility across tool versions.

## 8. Tracing Through AST Transformations

After parsing, the AST can be normalized, desugared, optimized, or lowered into IR. Each transformation may create new nodes, merge nodes, or delete nodes. Without managing provenance, location info will be lost or become misleading.

### 8.1. Nodes Preserving Original Source

If a transformer only creates a wrapper or alters structure while still representing the same DSL snippet, the new node can inherit the original node's span.

For example, syntactic sugar:

~~~text
is_paid(order)
~~~

can be expanded into:

~~~text
order.status == "PAID"
~~~

The nodes created by expansion can all link back to the span of the is_paid(order) call. Thus, errors in the expanded expression can still be reported at the call the user sees.

### 8.2. Nodes Synthesized from Multiple Sources

A node can be constructed from multiple source locations, such as when a DSL supports config merging or inheritance:

~~~text
base_config "common"
service "billing" extends "common" {
    replicas 4
}
~~~

The effective value of the service config can combine attributes from the base config and overrides at the service. A resulting node can have:

- Primary origin at the service declaration.
- Related location at the inherited attribute.
- Merge rules determining which source wins on conflict.

Multiple locations should not be merged into one continuous span if they reside in different files or text segments.

### 8.3. Nodes Without a Direct Source

Some compiler-generated nodes such as default values, hidden runtime calls, or conversion instructions may not correspond to user text. A SYNTHETIC origin kind can be attached while storing the location of the construct that triggered node creation.

When reporting errors, the tool can:

- Point to the DSL construct that produced the synthetic node.
- Point to the default config location if any.
- Report a system-level error if no user location fits.

What matters is distinguishing real positions from inferred positions. Assigning an arbitrary span to a synthetic node can send users to the wrong place.

### 8.4. Source Origin or Provenance

A node's origin can be represented as:

~~~text
Origin
    kind = DESUGARED
    primary = daily.pipe:3:12-3:25
    related = common.rules:8:1-8:16
    transformation = "expand-is-paid"
~~~

Provenance can be a tree or graph because one result node can be created from multiple input nodes, and one input node can yield multiple result nodes. The provenance structure must hold enough info to trace back while avoiding circular links or retaining unnecessary full history.

## 9. Source Maps in Code Generation

Many DSLs are not executed directly. Tools can translate a DSL into SQL, Java, JavaScript, configuration, or another backend format. In such cases, a **source map** links positions in the target code back to positions in the DSL source code.

For example:

~~~text
DSL:
    filter amount > 100

Generated SQL:
    WHERE amount > 100
~~~

If the backend reports an error on the segment amount > 100, the compiler needs to know which filter statement in the DSL generated that SQL segment.

### 9.1. Segment-Based Mapping

A source map can store multiple entries:

| Target code | DSL source | Meaning |
|---|---|---|
| SQL line 4, cols 7-20 | daily.pipe line 3, cols 12-25 | Filter expression |
| SQL line 5, cols 1-18 | daily.pipe line 4, cols 5-22 | Aggregate expression |
| SQL line 6, cols 1-35 | daily.pipe line 5, cols 5-29 | Output declaration or target config |

Mappings can be based on character ranges, tokens, node IDs, or source spans. If a target code segment is assembled from multiple sources, the source map needs to represent multiple origins or choose one primary location with related locations.

### 9.2. Multi-Stage Mapping

A compiler pipeline might include:

~~~text
DSL source
   |
   v
AST
   |
   v
Normalized IR
   |
   v
SQL IR
   |
   v
Generated SQL
~~~

Each stage can alter structure. For backend errors to return to the right DSL line, location info must be propagated through stages or kept in mapping tables. If a stage drops node IDs and source spans, later stages struggle to restore the link.

### 9.3. One-to-Many and Many-to-One Origins

- **One-to-many:** one DSL statement generates multiple backend statements. All target snippets can map back to the same source span.
- **Many-to-one:** multiple DSL constructs are merged into one backend expression or statement. The source map can store multiple origins.
- **No origin:** target code is generated from defaults or runtime mechanisms. It can be marked synthetic.

A source map is not necessarily a one-to-one mapping. The model must support real-world compiler transformations.

## 10. Tracing Through Macros, Includes, and Imports

Some DSLs support structure reuse via macros, templates, includes, or imports. In those cases, a node can originate from an imported file or expanded content.

### 10.1. Include or Import

For example:

~~~text
import "common/pipeline.rules"

pipeline "daily" {
    use common_filters
}
~~~

When analyzing, tools may read multiple files. Every source span must attach to the right source ID, not just line and column. Line 5 in the current file differs from line 5 in the imported file.

A source manager typically handles:

- A unique ID for each source.
- Source content and display path.
- Content version or checksum if caching is needed.
- Mapping between source ID and text.
- Include/import relationships between sources.

### 10.2. Macros or Templates

Suppose a DSL has a macro:

~~~text
macro paid(order) {
    order.status == "PAID"
}

filter paid(currentOrder)
~~~

After expansion, the comparison expression comes from the macro body yet is triggered by the paid(currentOrder) call. If an error arises inside the macro body, users may need to see both the call site and the macro definition site.

A good diagnostic can provide:

- Primary location at the erroneous expression inside the macro body.
- Related location where the macro was invoked.
- Macro name or expansion step.

If a macro is expanded multiple times, one definition site can relate to multiple call sites. Provenance needs to keep the expansion chain so tools do not confuse one call with another.

### 10.3. Provenance Chains

A node after multiple transformations can have a history:

~~~text
IR node
  <- created from desugared AST
  <- expanded from macro "paid"
  <- macro call at daily.pipe:8
  <- macro definition at common/rules.dsl:2
~~~

Not every error needs to display this entire chain. Tools should pick the most helpful position as the primary location and keep the remaining steps as related info or debug details.

## 11. Tracing in IDEs and Developer Tools

Source tracking is the foundation for many IDE features:

### 11.1. Error and Warning Highlighting

The IDE receives diagnostics with source ranges to underline expressions or display gutter icons. When users edit text, tools need to update ranges against the new content.

### 11.2. Go to Definition

When a user selects a reference, the semantic model determines which symbol it points to. The declaration's source span lets the IDE open the right file and place the cursor at the definition.

### 11.3. Find References

Conversely, starting from a declaration, the IDE can locate referencing nodes across analyzed ASTs or modules. Every reference needs a source span for the editor to highlight the location.

### 11.4. Hover and Contextual Documentation

When hovering over a node or name, the IDE can show data types, descriptions, declaration origins, or analysis results. This relies on links between nodes, symbols, and source locations.

### 11.5. Quick Fixes and Code Actions

A diagnostic can suggest replacing a text segment:

~~~text
Unknown field "custmer_id".
Suggested correction: "customer_id"
~~~

A code action needs the source range to replace the exact segment. If a tool only stores the wrong field name without a span, an automated fix could mistakenly replace another occurrence.

### 11.6. Refactoring

Renaming a variable or domain field requires updating the declaration and all valid references. Semantic references identify the right symbol; source spans edit each segment in files. Blindly replacing strings by name can accidentally alter comments, string literals, or another symbol sharing the same name.

## 12. Tracing in Incremental Analysis

IDEs typically do not re-parse an entire project on every keystroke. An incremental parser tries to reuse unaffected parts of the tree.

When text changes:

1. The editor sends the edited region or new content.
2. The source manager updates the document version.
3. The lexer/parser identifies affected structural regions.
4. Old nodes can be reused if still valid.
5. Spans of nodes after the edited region may need offset shifting.
6. Semantic analysis updates affected links.
7. Diagnostics and source maps are refreshed for the new source version.

### 12.1. Why Can Old Offsets Become Invalid?

If a user inserts 5 characters before a node, that node's offset in the new text increases by 5 in the chosen offset unit. Reusing an old AST without updating spans will cause diagnostics to highlight wrong positions.

### 12.2. Source Versioning

A source span should be interpreted within the context of the content version it was created from. A source ID can be paired with a revision or version. If text has changed, old spans are not necessarily valid anymore.

This is especially important when handling asynchronous tasks: analysis results from a previous version may arrive after the user has edited the file. The IDE must discard or translate stale results instead of applying outdated ranges onto new text.

## 13. Editing Source Code Based on Source Spans

Beyond displaying locations, tools can use spans to replace or insert text.

For example, a quick fix renaming a field:

~~~text
filter custmer_id == "C-01"
       ^^^^^^^^^^^
~~~

If the span pinpoints the misspelled name, the tool can replace that segment with customer_id. When applying multiple edits simultaneously, offset ordering must be handled. Typically, edits are applied from the end of the file toward the beginning so length changes in earlier segments do not shift offsets of later segments.

An edit model might include:

~~~text
TextEdit
    sourceId
    range
    replacementText
~~~

Before applying, confirm the edit still corresponds to the text version it was generated for. If the file has changed, the tool should recompute or request re-analysis.

## 14. Java Example: Attaching Spans and Creating Diagnostics

The following example illustrates a small model for attaching source locations to nodes and producing diagnostics. It is not a complete parser.

~~~java
record SourcePosition(int offset, int line, int column) {}

record SourceSpan(
    String sourceId,
    SourcePosition start,
    SourcePosition end
) {}

record Diagnostic(
    String code,
    String message,
    SourceSpan primarySpan
) {}

record FieldReference(
    String name,
    SourceSpan span
) {}
~~~

When the semantic analyzer validates a field:

~~~java
void validateField(
    FieldReference field,
    java.util.Set<String> knownFields,
    java.util.List<Diagnostic> diagnostics
) {
    if (!knownFields.contains(field.name())) {
        diagnostics.add(new Diagnostic(
            "UNKNOWN_FIELD",
            "Field '" + field.name() + "' does not exist",
            field.span()
        ));
    }
}
~~~

The FieldReference node carries the span from the parser. The semantic analyzer does not need to search for the field name in text again; it simply creates the diagnostic based on the preserved span.

In a real system, one should use a stable source ID type, a clear offset convention, documented error codes, and a mechanism to group multiple related locations.

## 15. Testing Traceability

Testing source tracking should verify both span values and span-usage behavior.

| Case | What to verify |
|---|---|
| ASCII tokens on one line | Offsets, lines, and columns are exact |
| Multiple lines | Lines/columns are computed accurately after newlines |
| CRLF and LF | Consistent normalization or mapping rules |
| Unicode characters outside BMP | No drift between UTF-16, code points, and editor positions |
| Strings containing quotes/braces | Lexer does not mistake characters inside strings for structure |
| Comments | Spans and subsequent tokens do not drift |
| Parent and child nodes | Parent span covers structure per convention |
| Semantic errors | Diagnostic points to exact offending name or expression |
| Macros or includes | Definition and call sites are distinguished |
| Code generation | Backend errors map back to exact DSL segment |
| Text edits | Spans are updated or invalidated by revision |
| Quick fixes | Only intended text segment is replaced |

Small source examples with clearly defined expected positions should be constructed. Snapshot tests for diagnostics can be used, provided snapshots accurately reflect the tool's offset and column conventions.

## 16. Common Mistakes

### 16.1. Storing Only Line and Column

Line and column are useful for display yet insufficient for slicing snippets, replacing text, or mapping across transformations. Offsets or token ranges should generally be kept alongside display positions.

### 16.2. Failing to Define Offset Units

Bytes, code points, and UTF-16 code units can differ. If components in the system use different conventions, error positions will drift, especially with Unicode.

### 16.3. Re-Searching Locations After Creating the AST

Searching for names or literals in text can return the wrong occurrence. Locations should be recorded right in the lexer/parser and propagated along with nodes.

### 16.4. Losing Spans When Transforming Trees

A transformer creating new nodes without propagating provenance prevents later-stage errors from tracing back to the DSL. Every transformation must define how spans are inherited, combined, or marked.

### 16.5. Assuming Source Maps Are Always One-to-One

One node can generate many code segments; many nodes can merge into one segment; a synthetic node may have no direct source. The mapping model must support multiple origins and synthetic origins.

### 16.6. Using the Parent Span for All Child Errors

If every diagnostic points to an entire statement, users struggle to tell which part is wrong. Keep spans granular enough for identifiers, operators, literals, and expressions when the parser can determine them.

### 16.7. Not Attaching Source Versions

In IDEs or async tasks, spans created from old content may be applied onto new content. Revisions must be attached or versions checked before using spans.

## 17. Workflow for Implementing Source Tracking

A workflow applicable to a DSL:

1. **Identify tracking needs.** List features requiring source locations: diagnostics, IDE, refactoring, macros, code generation, or debugging.
2. **Choose a source ID model.** Define how files, direct string inputs, and imported resources are identified.
3. **Choose location units.** Define offsets, lines, columns, and half-open range conventions.
4. **Record spans in the lexer.** Every token gets start and end positions.
5. **Propagate spans through the parser.** AST nodes derive spans from tokens and child nodes per grammar.
6. **Preserve provenance through transformations.** Transformers define inherited spans, multiple origins, or synthetic origins.
7. **Design diagnostics.** Use stable error codes, primary locations, and related locations.
8. **Create source maps for backends.** Link target code segments to DSL sources across stages.
9. **Integrate with editors.** Convert ranges to protocol conventions and update per revision.
10. **Test with representative sources.** Cover Unicode, multiple files, macros, errors, and incremental edits.

Not every small DSL needs multi-layer source maps. One can start with source IDs and spans on tokens/AST, then expand provenance when macros, code generation, or IDE needs arise.

## 18. Self-Check Questions

1. What role does tracing back to source code play in a DSL tool?
2. What is a source span? Why is it necessary to clearly define open/closed range conventions?
3. Distinguish a token span, an AST node span, and a covering span.
4. How do byte offsets, Unicode code points, and UTF-16 code units differ?
5. Why should locations be recorded in the lexer/parser instead of searching for strings after building the AST?
6. What information does a diagnostic need for an IDE to underline errors and display related locations?
7. How must a transformer creating new nodes handle source spans and provenance?
8. How do source maps help map errors from SQL or generated code back to a DSL?
9. Why might a source map need to represent one-to-many or many-to-one relationships?
10. Describe how source tracking supports Go to definition, Find references, and quick fixes.
11. When text changes in an IDE, why might old spans no longer be valid?
12. Propose a source span and diagnostic model for a DSL you know, stating the offset convention and how provenance is tracked across a transformation step.
