# Keeping or Discarding Trivia

When building a parser and syntax tree for a **Domain-Specific Language (DSL)**, not every character in a source file carries business meaning. Whitespace, blank lines, and comments usually help humans read or organize code, yet do not directly determine what the program does. Such elements are commonly called **trivia**.

The decision to keep or discard trivia affects how the parser stores information, how the Abstract Syntax Tree (AST) is constructed, the ability to reformat source code, displaying comments in an IDE, and performing transformations while preserving user-written content. If only running the program is needed, most trivia can be discarded from the semantic model. If a formatter, refactoring, review tools, or source-to-source transformations are needed, discarding trivia too early can cause unrecoverable loss of information.

## 1. What Is Trivia?

During lexical analysis, the lexer reads a stream of characters and produces tokens. Some tokens represent elements meaningful to the grammar, such as keywords, identifiers, numbers, strings, braces, or operators. Some text segments primarily serve formatting or annotation, for example:

- Whitespace between tokens.
- Tabs used for indentation.
- Newlines and blank lines in languages where line breaks do not determine structure.
- Single-line or multi-line comments.
- Certain separator or formatting characters having no semantic meaning in a specific context.
- BOM or leading/trailing whitespace at the start/end of a file, if the DSL format specifies they carry no meaning.

For example:

```text
service "orders-api" {   # order processing service
    replicas = 3

    image = "example/orders:2.4"  # deployed version
}
```

The keywords `service`, `replicas`, `image`, service name, number `3`, image string, and braces play roles in the DSL structure. Spaces, blank lines, and comment contents can be treated as trivia if the DSL grammar assigns no special meaning to them.

**Trivia does not mean unimportant data.** Comments can explain the rationale behind a decision, whitespace can reflect how configurations are grouped, and newlines can aid change reviews. They merely do not usually participate directly in determining execution semantics.

## 2. Distinguishing Trivia from Syntactically Significant Tokens

A character is only considered trivia when the grammar and semantics of the DSL specify that it does not alter how the program is understood. One should not assume all whitespace, punctuation, or newlines can be discarded.

For example, in a block-style DSL using curly braces, newlines might serve only formatting:

```text
set replicas = 3
set image = "orders:2.4"
```

If `;` is optional, spaces and line breaks can be ignored between declarations. However, in a DSL where a line break terminates a statement, newline is a syntactically significant token:

```text
set replicas = 3
set image = "orders:2.4"
```

In this case, discarding newlines before parser processing can lose statement boundaries.

Some other examples:

| Element | Can be trivia when... | Is significant when... |
|---|---|---|
| Whitespace | Only separating tokens or indenting | The DSL uses whitespace to distinguish structure or values |
| Newline | Only formatting | Newline terminates statements or defines blocks |
| Comma | Not trivia in typical lists | Usually a delimiter token separating elements and must be kept when parsing |
| Semicolon | Optional and used only for formatting by convention | Terminates statements or separates declarations |
| Comment | Only notes for human readers | Is a directive, annotation, or documentation consumed by tools |
| Whitespace in strings | Not applicable: string content is data | Can always affect the string value |

For example, the following two expressions can differ in meaning:

```text
name = "New York"
name = "NewYork"
```

Whitespace inside a string literal is data, not trivia. Similarly, whitespace inside heredocs, templates, regular expressions, or embedded code snippets may need to be preserved verbatim.

## 3. Why Must We Decide to Keep or Discard Trivia?

A parser typically needs a compact model to analyze and process program meaning. Meanwhile, editors and formatters need enough information to reconstruct or edit the source. These two goals are not identical.

If trivia is discarded early:

- The AST is smaller and easier to traverse for semantic analysis, interpreters, or code generators.
- Processing steps do not have to care about regular whitespace and comments.
- Memory can be saved if only the semantic model needs to be retained.
- However, formatters struggle to accurately restore the original layout.
- Author-chosen comments, blank lines, and whitespace can be lost.
- Refactoring can generate new source yet fail to preserve notes or formatting around the edited area.

If trivia is kept:

- Source can be reformatted or reconstructed nearly verbatim.
- IDEs can display, move, and preserve comments.
- Review or migration tools can retain untouched content.
- The syntax model is more complex and requires managing positions and relationships between trivia and tokens or nodes.
- Semantic processing steps must distinguish trivia from actual program elements.

Therefore, the decision is not merely "whether whitespace is needed". It is necessary to identify which tools will consume the source after parsing and the level of preservation they require.

## 4. Trivia in the Lexer and Parser Pipeline

A lexer can handle trivia in several ways. The simplest way is discarding trivia segments after recognizing them. Another way is keeping trivia in the token stream while marking them on a separate channel so the main parser only reads syntactically significant tokens.

```mermaid
flowchart TD
    A[Source text] --> B[Lexer]
    B --> C[Significant tokens]
    B --> D[Trivia: spaces, comments, newlines]
    C --> E[Parser]
    E --> F[AST]
    D --> G[Trivia store or token metadata]
    F --> H[Semantic analysis / Runtime]
    F --> I[Formatter / IDE]
    G --> I
```

Source example:

```text
replicas = 3  # number of replicas
```

The lexer can produce the significant tokens:

```text
IDENTIFIER("replicas")
EQUALS
INTEGER(3)
```

At the same time, the lexer records trivia:

```text
WHITESPACE(" ")
WHITESPACE(" ")
WHITESPACE("  ")
COMMENT("# number of replicas")
NEWLINE
```

The parser can receive only syntactically significant tokens, while trivia is stored at corresponding positions. The actual organization depends on the lexer framework: trivia can live in a hidden channel, auxiliary tokens, leading/trailing trivia attributes, or a separate source structure.

## 5. Strategies for Keeping or Discarding Trivia

### 5.1. Discard Trivia Immediately in the Lexer

The lexer recognizes whitespace and comments and does not emit them into the token stream consumed by the parser.

Pseudocode example:

```text
while not endOfSource:
    if currentCharacter is whitespace:
        consumeWhitespace()
    else if startsComment():
        consumeComment()
    else:
        emit(nextSignificantToken())
```

The advantage is a simple token stream, an easy-to-implement parser, and an AST free of formatting details. This is a reasonable choice when the application only needs to validate, interpret, or generate code and has no requirement to reconstruct the original source.

The limitation is that once the lexer discards trivia, later steps cannot accurately recover exact comment contents, blank line counts, or original indentation style without another copy of the source for reference.

### 5.2. Keep Trivia in the Token Stream but Hide It from the Parser

The lexer emits both significant tokens and trivia tokens. Trivia tokens are placed on a separate channel or marked so the parser skips them when fetching the next token.

Conceptual example:

```text
DEFAULT_CHANNEL:
    IDENTIFIER("replicas")
    EQUALS
    INTEGER(3)

TRIVIA_CHANNEL:
    WHITESPACE(" ")
    WHITESPACE(" ")
    COMMENT("# number of replicas")
    NEWLINE
```

The parser reads `DEFAULT_CHANNEL`, while the formatter or IDE can access `TRIVIA_CHANNEL`. This approach separates the semantic processing stream from layout details while still keeping source data.

### 5.3. Attach Trivia to Tokens or Syntax Nodes

Another strategy is attaching trivia before or after a token, or linking it to a node in the syntax tree. For instance, the token `INTEGER(3)` can keep an end-of-line comment as trailing trivia; the token `IDENTIFIER("replicas")` can keep preceding whitespace as leading trivia.

```text
Token:
  kind: INTEGER
  value: 3
  leadingTrivia: "  "
  trailingTrivia: "  # number of replicas"
  span: line 1, columns 12-13
```

This model is convenient for formatters and source transformations because trivia travels with syntactic positions. However, clear rules are needed for comments between two nodes, comments at the start of a file, comments at the end of a file, or comments that could reasonably attach to multiple nodes.

### 5.4. Keep a Concrete Syntax Tree or Lossless Syntax Tree

A **Concrete Syntax Tree (CST)** usually retains more syntactic details than an AST, including tokens, delimiters, braces, and potentially trivia. A **Lossless Syntax Tree** aims to keep enough information to reconstruct the original source without losing managed characters.

For example, source:

```text
service "orders" {  # order configuration
    replicas = 3
}
```

A CST or lossless tree can retain nodes for `service`, the string name, braces, the `replicas` declaration, spaces, comments, and newlines. A semantic AST might keep only a `Service` node with a name and `replicas` attribute.

Keeping a CST/lossless tree is useful for IDEs, formatters, refactoring, and source transformation tools. In exchange, the tree structure has more nodes and transformations must ensure trivia outside the edited region is not lost.

## 6. AST and CST Have Different Goals

An AST usually focuses on structure and meaning needed by subsequent processing steps. It can discard unnecessary parentheses, delimiters, and trivia. A CST preserves many details about how the source was written.

For example, with the expression:

```text
total = (price * quantity)  # subtotal
```

An AST can represent:

```text
Assignment
  target: Name("total")
  value: Multiply
    left: Name("price")
    right: Name("quantity")
```

The AST above does not need to keep parentheses if the tree structure already expresses the proper operation grouping. It may also omit the `# subtotal` comment if used solely for execution.

A CST can keep:

```text
Assignment
  NameToken("total")
  Whitespace(" ")
  EqualsToken("=")
  Whitespace(" ")
  OpenParen("(")
  NameToken("price")
  Whitespace(" ")
  StarToken("*")
  Whitespace(" ")
  NameToken("quantity")
  CloseParen(")")
  Whitespace("  ")
  Comment("# subtotal")
```

This difference does not mean an AST always drops trivia or a CST always keeps everything. These are models with different goals; a specific design can add source spans, comment attachments, or metadata to an AST when needed.

| Criterion | AST | CST / Lossless Syntax Tree |
|---|---|---|
| Goal | Represent semantic structure | Represent source details |
| Whitespace and comments | Usually discarded or stored as selective metadata | Can be preserved in full |
| Parentheses and delimiters | May be simplified | Usually retained |
| Semantic analysis | Usually convenient | May require stepping through more detailed nodes |
| Formatter and refactoring | Hard to preserve verbatim if metadata is missing | Better suited for source-preserving edits |
| Size and complexity | Usually smaller | Usually larger |

An architecture can keep a CST for source tools and generate a separate AST for semantic analysis/runtime. The two trees can be linked by source spans or node references to map analysis results and diagnostics back to exact positions in the file.

## 7. Source Locations and Trivia Information

Even when dropping trivia from the AST, **source locations** should usually still be kept for important tokens and nodes. Source locations can include:

- File name or document identifier.
- Start and end offsets in the source.
- Start/end lines and columns.
- Length of the source segment.
- Provenance info if content was assembled from multiple files or macros.

Source spans help validators report errors at the right spot, IDEs select the corresponding code region, and formatters know which part to replace. They do not replace trivia: knowing a node is on line 5 does not tell you whether the user used a tab or four spaces, or what comment was written at the end of the line.

Metadata example:

```text
Node: IntegerLiteral(value = 3)
SourceSpan:
  file = "service.dsl"
  startOffset = 42
  endOffset = 43
  startLine = 4
  startColumn = 16
  endLine = 4
  endColumn = 17
```

If a parser drops comments yet still retains source spans, it can report errors accurately. However, if a tool needs to reprint comments or preserve formatting, additional trivia or the original source must be stored.

## 8. Comments Are Not Always Pure Trivia

Comments normally do not affect program semantics, yet there are kinds of comments read and processed by other tools. For example:

- Documentation comments attached to declarations, used to generate reference documentation.
- Directives enabling/disabling lint rules or warnings.
- Build instructions or tool configurations.
- Special annotations placed inside comments for compatibility with legacy syntax.
- Markers used for code generation or identifying tool-managed regions.

For example:

```text
# lint: disable=deprecated-option
service "legacy-adapter" {
    old_option = true
}
```

If the lexer drops this comment as ordinary trivia, the linter may lose the directive and produce results contrary to the author's intent.

One approach is classifying comments:

| Comment kind | Typically appropriate handling |
|---|---|
| Regular explanatory comment | Keep for editor/formatter; can be omitted from execution AST |
| Documentation comment | Attach to declaration or convert into documentation metadata |
| Compiler/linter directive | Parse into a structured directive or keep in the corresponding tool stream |
| Generator-managed marker | Preserve and define clear editing rules |
| Unsupported comment | Keep as trivia or report an error per specification |

If a comment affects tool behavior, its syntax and scope should be explicitly defined rather than relying on an implicit convention that is hard to validate.

## 9. When Should Trivia Be Kept?

Keeping trivia or a lossless representation is especially useful in the following scenarios:

### 9.1. Building a Formatter

A formatter needs to know comment positions, blank lines, and layout structure to produce new source. There are two different goals:

- A **canonical formatter** standardizes source into a single style. It does not necessarily keep the exact original number of spaces or blank lines, yet must preserve comments and program meaning according to defined rules.
- A **preserving formatter** tries to keep style and trivia unrelated to edited regions, reformatting only the parts that require it.

A canonical formatter can operate from an AST if there is a comment attachment mechanism. A preserving formatter usually needs a CST or lossless tree to avoid rewriting the entire file when a user only modifies one property.

### 9.2. Building IDEs and Editors

Editors typically need to display comments, keep cursors and selections stable, support partial edits, and update the syntax tree as the user types. If trivia is discarded, the editor must recover info from source text or re-parse the whole file. A lossless tree helps update individual regions without losing unchanged source parts.

### 9.3. Refactoring and Source-to-Source Transformations

A tool that renames a property or migrates old syntax to new syntax needs to keep surrounding comments and formatting. With only an AST, the tool might regenerate the whole source yet lose comments or alter style. With a CST/lossless tree, the tool can replace just the relevant node and keep the rest.

### 9.4. Documentation and Comments Attached to Declarations

Documentation comments may need to attach to the following declaration or a specific node. Preserving positions and attachment rules helps generate API documentation or display help tooltips in an IDE.

### 9.5. Round-Trip and Source Preservation

Some tools need to read source and write it back without changing parts the user did not edit. This is a round-trip requirement. If the goal is verbatim preservation, enough tokens and trivia must be kept, or the original source along with edited spans must be retained.

## 10. When Can Trivia Be Discarded?

Dropping trivia from the processing model is usually reasonable when:

- The DSL is only used for validation, interpretation, or code generation.
- Reconstructing the file in its original style is unnecessary.
- Comments are not used as documentation or directives.
- The original source is still kept separately if needed for logs or diagnostics.
- The priority is a small, simple, and easy-to-process AST.

For example, a service receives a DSL file in a CI pipeline, parses it into a deployment model, checks constraints, and generates configuration for the target platform. If there is no need to edit the DSL file back, the AST can drop regular whitespace and comments after the lexer determines they do not affect semantics.

Even when discarding trivia, source spans should not be dropped if the validator needs to point out errors. One must also verify that no comment directives or significant newlines are mistakenly dropped.

## 11. Attaching Comments to Nodes: Leading, Trailing, and Dangling Trivia

When keeping comments in a tree, an important question is which node a comment belongs to. Some common conventions:

- **Leading trivia** precedes a token or node, potentially containing comments explaining the next declaration.
- **Trailing trivia** follows a token or node on the same line, usually an end-of-line comment.
- **Dangling trivia** sits within a node's scope yet does not clearly attach to any child node, such as a comment inside an empty block or between two braces.

For example:

```text
# replica count for production environment
replicas = 3  # do not reduce below 3

resources {
    # resource limits per instance
}
```

The first comment can be attached as leading trivia of the `replicas` declaration. The same-line comment can be trailing trivia of the value `3` or of the entire declaration. The comment inside the `resources` block is dangling trivia of the block if there is no other child node to receive it.

There is no single attachment algorithm suited for every DSL. It can rely on line distance, same-line placement, block boundaries, and documentation rules. What matters is that the result is stable, explainable, and used consistently by the formatter/IDE.

## 12. Example: Storing Trivia Separately from the AST

Suppose a DSL has the declaration:

```text
replicas = 3  # number of parallel instances
```

The semantic AST can be:

```text
Assignment
  name: "replicas"
  value: IntegerLiteral(3)
```

A trivia store can store:

```text
TriviaEntry
  kind: COMMENT
  text: "# number of parallel instances"
  placement: TRAILING
  ownerSpan: [0, 13)
  sourceSpan: [15, 45)
```

When the formatter regenerates the file, it takes structure from the AST and reattaches comments from the trivia store. When the semantic analyzer runs, it only needs to read the `Assignment` node and the value `3`.

In a real implementation, offsets and spans must be calculated under the same convention, such as UTF-8 byte offsets or UTF-16 character offsets. Two offset kinds must not be mixed because positions after multi-byte Unicode characters or surrogate pairs can drift.

## 13. Designing a Lexer to Retain Trivia in a Controlled Manner

The lexer needs to clearly distinguish syntactically significant tokens from trivia, yet must not overlook special cases.

A general workflow:

1. Read the next character and determine the current lexical context.
2. If inside a string, template, or raw block, apply literal rules; do not classify internal whitespace or symbols as ordinary trivia.
3. If encountering whitespace outside a literal, identify its kind and record its span if retention is needed.
4. If encountering a comment, identify the comment kind and check whether it is a directive or documentation comment.
5. If encountering a newline, check whether the DSL uses newlines as statement terminators or delimiters.
6. Emit significant tokens onto the parser channel and store trivia according to the chosen strategy.
7. Retain source locations for error reporting and linking trivia to tokens/nodes.

Pseudocode:

```text
while not endOfSource:
    if insideStringOrRawBlock():
        emit(readLiteralContent())
    else if isSignificantNewline():
        emit(NEWLINE)
    else if isWhitespace():
        trivia = readWhitespace()
        if preserveTrivia:
            saveTrivia(trivia)
    else if startsComment():
        comment = readComment()
        if isDirective(comment):
            emit(parseDirective(comment))
        else if preserveTrivia:
            saveTrivia(comment)
    else:
        emit(readSignificantToken())
```

The pseudocode emphasizes that classification depends on context. For instance, `#` can start a comment outside a string, yet is a data character if inside a string. With templates or embedded languages, the lexer may need to switch between multiple lexical modes.

## 14. Impact on Formatters

A formatter can operate on an AST, a CST, or a hybrid model. The choice impacts the degree of source preservation.

**AST-based formatters** typically regenerate the entire text according to a canonical rule set. This approach is simple when the AST contains sufficient semantic info and comments are attached to nodes. However, if comments were dropped completely, the formatter cannot restore them on its own.

**CST/lossless-tree-based formatters** can keep tokens and trivia unchanged, replacing only regions needing formatting. This approach suits editors and partial-formatting tools. In exchange, the formatter has to deal with more syntactic details.

A good formatter should ensure:

- Program semantics are not altered.
- Supported comments and their relative positions are preserved according to policy.
- Whitespace, newlines, and indentation are handled consistently.
- Results are stable when run repeatedly.
- Contents inside strings, templates, or raw blocks are not corrupted.
- Well-defined behavior when source contains syntax errors.

If the DSL has comment directives, the formatter needs to preserve them accurately or understand how to move them. Moving a directive out of its applicable scope can change lint or build results even though the business AST has not changed.

## 15. Impact on Refactoring and Migration

Refactoring is transforming program structure while preserving desired behavior. For example, renaming the property `replicas` to `instances` or migrating old syntax to new syntax.

With only an AST, a tool can find every node referencing the property name and regenerate the source. However, regenerated source may lose comments, blank lines, and indentation styles. With a CST or trivia metadata, the tool can replace just the identifier token and preserve unrelated parts.

Example before:

```text
service "orders" {
    replicas = 3  # number of instances
}
```

After rename refactoring:

```text
service "orders" {
    instances = 3  # number of instances
}
```

The comment and formatting remain intact. This is a practical benefit of preserving trivia in source-editing tools.

## 16. Performance and Memory Impact

Keeping trivia increases the amount of data the lexer and syntax tree must manage. For small files, this cost is usually negligible compared to the benefits for formatters and IDEs. For very large files or editors needing continuous parsing as users type, efficient storage needs consideration.

Some optimization techniques:

- Store spans into the source buffer rather than copying full trivia strings repeatedly.
- Use indexed token streams or slices referencing the original source.
- Create trivia objects only when tooling needs them; for runtimes using only the AST, trivia retention can be disabled.
- Use incremental parsing to update changed regions rather than re-parsing the whole file.
- Avoid allocating a separate object for every whitespace character if consecutive runs can be grouped into a single span.
- Set limits on comment size and structure depth when processing untrusted input.

One should not sacrifice source preservation based solely on the assumption that trivia consumes huge resources. Measure with realistic file sizes and usage patterns. Two modes can be offered: lightweight parsing for runtime and lossless parsing for editors/formatters.

## 17. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Dropping all whitespace regardless of context | Loses significant newlines or indentation | Distinguish trivia from syntactic tokens per specification |
| Dropping comments before recognizing directives | Linter or compiler ignores instructions | Classify directives before discarding ordinary trivia |
| Assuming comments always belong to the next node | Comments may be moved wrongly when formatting | Define leading, trailing, and dangling trivia |
| Keeping only an AST when round-trip source is needed | Loses formatting and comments | Keep source buffer, CST, or trivia metadata |
| Attaching source spans without storing trivia text | Have positions yet cannot recover comments/whitespace | Store both spans and necessary source data |
| Failing to protect literal contents | Strings or templates get altered | Lexer must track state and lexical modes |
| Mixing byte offsets with character offsets | Diagnostics point to wrong positions with Unicode | Use a single consistent offset convention |
| Formatter reorders comments out of scope | Directives or notes attach to wrong declarations | Preserve relationships between comments and nodes |
| Keeping trivia in semantic AST unnecessarily | Processing model becomes complex and hard to traverse | Separate semantic AST from source data |

## 18. Process for Deciding to Keep or Discard Trivia

A strategy can be chosen through the following steps:

1. **List consumers of the DSL**: runtime, validator, formatter, IDE, refactoring, migration, documentation generator, or review tools.
2. **Classify elements that may be considered trivia**: whitespace, newlines, comments, BOM, and other formatting characters.
3. **Identify special meanings**: do newlines terminate statements; do comments have directives; must whitespace inside literals be preserved?
4. **Determine required preservation level**: semantic AST only, comment preservation, or nearly verbatim source reconstruction?
5. **Choose where to store it**: discard in lexer, keep on a separate channel, attach to tokens/nodes, store in a trivia store, or use a CST/lossless tree.
6. **Specify comment attachment rules**: leading, trailing, dangling, or documentation metadata.
7. **Define source spans and offset conventions**: ensure diagnostics and transformations point accurately.
8. **Test round-trip and editing**: parse then format, rename a node, add/delete nodes, and verify comments are preserved properly.
9. **Measure cost**: evaluate memory, parse speed, and tooling complexity.

Some reference scenarios:

| Primary need | Typically suitable strategy |
|---|---|
| Only validating or executing config files | Drop ordinary trivia from AST; keep source spans if diagnostics are needed |
| Generating docs from comments | Retain documentation comments and attach to declarations |
| Formatter normalizing entire file | Retain comments; AST may suffice if comment attachment is stable |
| Editor partial formatting and refactoring | CST or lossless tree with source spans |
| Comments containing directives | Parse into metadata/directives or retain separately for relevant tools |
| Round-trip must preserve unedited text | Retain original source and trivia or use a lossless syntax representation |

## 19. Testing Keeping and Discarding Trivia

Testing should cover both cases where trivia must not alter semantics and cases where trivia plays a special role.

- Two sources differing only in ordinary whitespace must produce equivalent ASTs if the DSL specifies whitespace has no meaning.
- Ordinary comments must not change execution results.
- Documentation comments or directives must be retained and processed accurately per specification.
- Syntactically significant newlines must be kept as tokens and the parser must parse statement boundaries accurately.
- Whitespace inside strings, templates, or raw blocks must be preserved.
- Formatters must preserve comments and produce stable output across repeated runs.
- Refactoring one node must preserve trivia of unrelated nodes.
- Sources containing Unicode must produce diagnostics at accurate positions under the chosen offset convention.
- Sources with comments at the start of a file, end of a file, between two declarations, and inside empty blocks must be handled consistently.

For lossless trees, the round-trip property can be tested: parsing source and serializing without edits must reconstruct the original source accurately within supported formatting bounds. If the formatter normalizes whitespace, checks should compare under the canonical policy rather than requiring identical strings.

## 20. Conclusion

Trivia usually does not participate directly in DSL semantics, yet holds great value for authors and tools working with source code. Discarding trivia keeps the AST compact and convenient for semantic processing. Keeping trivia supports formatters, IDEs, documentation, refactoring, and round-trip editing. Comment directives, significant newlines, whitespace in literals, and template contents need to be handled under dedicated rules.

A good DSL architecture cleanly separates the semantic model from source information. One can use an AST for the validator and runtime, while keeping a CST or trivia metadata for editing tools. The right decision depends on source-preservation requirements, the kinds of tools to support, and operational cost; the crucial point is classifying trivia accurately before discarding it from the pipeline.
