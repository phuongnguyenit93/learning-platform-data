# Source Maps

When a Domain-Specific Language (DSL) is compiled or transformed into code in another language, users typically read and edit the DSL file, yet errors surface in the generated code. For instance, a user writes a rule in `workflow.dsl`, and tooling compiles that rule into JavaScript, Java, or deployment configuration code; at runtime, the stack trace points to `generated.js:120`. Without a way to relate positions in generated code back to positions in the original DSL, users must manually trace through multiple transformation layers.

A **source map** is data that maps positions in generated output back to positions in the original source. In DSL code generation workflows, source maps help IDEs, debuggers, runtime adapters, and diagnostic tools pinpoint errors at the line and column familiar to DSL authors. They also support navigation from generated code to the corresponding DSL construct, viewing source contents, and understanding why a piece of output was produced.

Source maps are part of source provenance during transformation. They do not replace parsers, ASTs, or domain models; they preserve relationships between representations after the code generator has restructured them. For accurate mapping, the pipeline must retain source locations from the lexer and parser, propagate them through AST or IR, and record output positions as each code snippet is generated.

## 1. Why Does Code Generation Need Source Maps?

A DSL is usually designed for users to express intent at the domain level. Generated code can be much longer, containing helper functions, temporary variables, control branches, and library calls. One short DSL construct can produce dozens of lines of target code.

DSL example:

```text
workflow "release" {
    task "compile" {}
    task "publish" {
        depends_on = ["compile"]
        retries = 3
    }
}
```

The code generator might produce JavaScript roughly like:

```javascript
const workflow = createWorkflow("release");
workflow.addTask(createTask("compile"));
workflow.addTask(
  createTask("publish", {
    dependencies: ["compile"],
    retries: 3
  })
);
registerWorkflow(workflow);
```

If the runtime reports an error initializing the `publish` task, the position in JavaScript might be line 3 or line 4. DSL users need to be directed to the `task "publish"` declaration or the `retries = 3` field, rather than having to read JavaScript they did not write directly.

Source maps are useful in these scenarios:

- **Debugging:** stack traces from generated code can be translated back to DSL lines.
- **Diagnostics:** runtime errors or target-library errors are attached to the relevant source constructs.
- **IDE navigation:** users can jump to original source from a position in the output, or vice versa.
- **Profiling:** some tools can aggregate execution costs by DSL construct if the runtime supplies matching data.
- **Code review:** reviewers of generated output can trace back to the DSL declarations that produced it.
- **Build and deployment:** errors in generated artifacts can be reported in the original configuration files.

## 2. What Does a Source Map Map?

A source map links at least two position spaces:

1. **Generated position:** position in output code, typically file, line, and column.
2. **Original position:** position in source files, such as the initial DSL file, template, or module.

A mapping can be visualized as:

```mermaid
flowchart LR
    A[workflow.dsl<br/>line 4, column 9] -->|source map| B[generated.js<br/>line 7, column 5]
    B --> C[Runtime error]
    C --> D[Diagnostic at workflow.dsl:4:9]
```

In this example, an instruction generated on line 7 of JavaScript originates from the `retries` field on line 4 of the DSL. When an error is detected in generated code, tooling looks up the source map to locate the DSL position.

A mapping typically contains:

- Original source file (source file or source URI).
- Source line and column.
- Generated output file.
- Line and column in output.
- Optionally, associated symbol names or identifiers.
- Optionally, information about the mapped source span or range.

A source map does not necessarily store the full contents of both files. It can store only positions and source indices. Some formats support embedding source contents so debuggers or tools can display original files even when those files are not deployed alongside artifacts.

## 3. Source Spans from the Parser Are the Foundation

To build a source map, the code generator must know where each AST or IR node originated. Therefore, tokens and ASTs should retain source spans from the very start of the pipeline.

DSL example:

```text
service "catalog" {
    replicas = 3
}
```

The AST might store:

```text
ServiceDeclaration
  name: "catalog"
  span: service.dsl:1:1-3:2
  properties:
    ReplicaProperty
      value: 3
      span: service.dsl:2:5-2:16
```

When the generator emits the `setReplicas(3)` call, it uses the span of `ReplicaProperty` or the literal `3` to create the corresponding mapping. If the AST does not retain source positions, the generator must attempt to infer them back from text—which is very difficult after the parser has stripped whitespace, comments, or normalized structure.

A position structure can be represented in Java:

```java
record SourceId(String uri) {}

record SourcePosition(int offset, int line, int column) {}

record SourceSpan(
    SourceId source,
    SourcePosition start,
    SourcePosition end
) {}
```

Line/column indices and offsets must follow explicit conventions. For example, offsets can use UTF-16 code units if sources are stored in Java `String`s; another source map format might require 0-based columns. Conversions between internal conventions and external formats should happen in adapters, not chosen ad-hoc by each generator.

## 4. Point Mapping vs. Range Mapping

### 4.1. Point Mapping

A point mapping links one output position to one source position. For example, the start of the `createTask` call links to the start of the `task` declaration in the DSL.

This suffices for many debuggers and standard source map formats. When tooling receives an error position, it finds the nearest matching mapping according to format rules.

### 4.2. Range Mapping

A range mapping links an output segment to a source span. For instance, the entire call:

```javascript
createTask("publish", { retries: 3 });
```

can originate from the entire task declaration in the DSL. Range mapping is useful for tools that need to select or highlight whole source constructs.

Some source map formats only store discrete mapping points. In those cases, tools can infer ranges using the next mapping or supplemental span information. If exact ranges are required, the pipeline can retain separate metadata or use a richer internal format.

### 4.3. Mapping Granularity

Granularity determines at what level mappings are recorded:

- Whole DSL file to whole generated file.
- One declaration to one generated code block.
- One property to one expression or call.
- One sub-expression to one operator or literal.
- One source token to one output token.

Finer granularity makes navigation and diagnostics more precise, yet increases source map size and requires the generator to record more metadata. Overly coarse mappings can cause every error in a file to point to the same line, reducing practical value.

A balanced choice is usually mapping at declaration levels and at expressions that can fail. Auto-generated syntactic punctuation such as braces or semicolons may not need separate mappings if they do not represent a specific source part.

## 5. Source Maps Across Transformation Steps

Code generation can span multiple steps instead of going straight from DSL to target code:

```mermaid
flowchart TD
    A[DSL source] --> B[AST]
    B --> C[Domain IR]
    C --> D[Lowered IR]
    D --> E[Target code]
    B -. source spans .-> C
    C -. origin metadata .-> D
    D -. generated mappings .-> E
```

For example:

1. DSL declares a task.
2. AST is converted into a workflow model.
3. The model is lowered into simpler IR.
4. IR is generated into JavaScript.
5. An optimizer merges or splits expressions before writing output.

Each step may create new nodes, combine multiple nodes, or remove old structures. If source metadata is not forwarded, mappings are lost before the final generator can emit them.

A useful rule is that every node created during transformation should carry origin metadata if it can be attributed to one or more source constructs. When a new node combines multiple source nodes, metadata can hold multiple origins or a covering span depending on diagnostic goals.

## 6. Retaining Source Origins in AST and IR

Origins can be attached directly to every node:

```java
sealed interface IrNode permits CallNode, LiteralNode, BlockNode {
    SourceSpan sourceSpan();
}

record CallNode(
    String functionName,
    List<IrNode> arguments,
    SourceSpan sourceSpan
) implements IrNode {}

record LiteralNode(
    Object value,
    SourceSpan sourceSpan
) implements IrNode {}
```

This is simple when each node has one primary source. However, an IR node can be produced from multiple DSL nodes. For instance, the generator lowers an expression `a and b` into control branches with multiple instructions. A richer origin structure may be needed:

```java
record Origin(
    List<SourceSpan> sourceSpans,
    String description
) {}
```

`description` can describe the relationship, such as “rule condition” or “inferred default value”. Not every external source map format supports multiple origins for one output position, yet internal metadata can retain them so diagnostics pick the right location.

Avoid attaching an arbitrary span to every node solely to avoid nulls. If compiler-generated helper code does not originate from a specific DSL construct, mark it as generated/synthetic instead of pointing inaccurately to a user line.

## 7. Code Generation That Records Output Positions

A code generator can use a dedicated writer to track output lines and columns. Before emitting code from an IR node, the generator records the current position and adds a mapping from that position to the node's source span.

Simplified Java example:

```java
final class CodeWriter {
    private final StringBuilder output = new StringBuilder();
    private int line = 0;
    private int column = 0;

    void write(String text) {
        output.append(text);
        for (int i = 0; i < text.length(); i++) {
            char ch = text.charAt(i);
            if (ch == '\n') {
                line++;
                column = 0;
            } else {
                column++;
            }
        }
    }

    GeneratedPosition position() {
        return new GeneratedPosition(line, column);
    }

    void writeMapped(String text, SourceSpan source, MappingBuilder mappings) {
        GeneratedPosition generated = position();
        mappings.add(generated, source);
        write(text);
    }

    String result() {
        return output.toString();
    }
}
```

This example only illustrates the principle. A real writer must handle CRLF, Unicode, and the column convention of the source map format. If the target format counts UTF-16 code units, `column++` per `char` may fit Java `String`s; if the format counts code points or bytes, a different calculation is needed.

A code generation API can be structured as:

```java
void emitExpression(ExpressionNode node) {
    writer.mark(node.sourceSpan());
    writer.write("evaluate(");
    emitChildren(node);
    writer.write(")");
}
```

`mark` records the current output position along with the node's origin. Some generators need `markStart` and `markEnd` to store ranges. Marking should be centralized in the writer or mapping builder so sub-generators do not compute columns inconsistently.

## 8. Example Mapping from DSL to JavaScript

DSL source:

```text
rule "large-order" {
    when order.total >= 1000
    then approve(order)
}
```

Generated code:

```javascript
registerRule("large-order", (context) => {
  if (context.order.total >= 1000) {
    approve(context.order);
  }
});
```

An illustrative mapping table:

| Generated position | Original position | Origin |
|---|---|---|
| `generated.js:1:1` | `rules.dsl:1:1` | Rule declaration |
| `generated.js:2:3` | `rules.dsl:2:5` | `when` expression |
| `generated.js:2:7` | `rules.dsl:2:10` | `order.total` access |
| `generated.js:3:5` | `rules.dsl:3:5` | `approve(order)` action |
| `generated.js:4:1` | `rules.dsl:1:1` | End of rule block or enclosing structure |

The table above is a conceptual example. A real source map may record only selected mapping points, use 0-based line/column indices, and encode segments according to a specific format.

When the runtime throws an error inside `approve`, the debugger can bring the user to the action line in the DSL. If the error stems from the condition, it can point to the `order.total >= 1000` expression.

## 9. Source Map v3 for JavaScript

In the JavaScript ecosystem, Source Map v3 is a widespread format for linking generated code to original sources. A source map file is typically JSON with fields such as:

```json
{
  "version": 3,
  "file": "generated.js",
  "sourceRoot": "",
  "sources": ["rules.dsl"],
  "sourcesContent": ["rule ..."],
  "names": ["large-order", "approve"],
  "mappings": "AAAA;EACA,..."
}
```

General meaning:

- `version`: source map format version.
- `file`: name of the mapped output file.
- `sourceRoot`: optional prefix for source paths.
- `sources`: list of original sources.
- `sourcesContent`: corresponding source contents if embedded.
- `names`: list of identifier names that can be referenced in mappings.
- `mappings`: encoded string of mappings between generated positions and source positions.

In Source Map v3, `mappings` is split by output line using `;`; segments within a line are separated by `,`. Each segment encodes delta fields using Base64 VLQ. Fields typically include generated column, source index, original line, original column, and an optional name index. Using deltas keeps the mapping string compact.

The JSON example above only illustrates field structure; `mappings` values must be produced strictly according to the Base64 VLQ algorithm and delta rules of the format. Do not manually assemble mapping strings in a production compiler. Use a tested, spec-compliant library or implementation.

Some source maps support comments or URLs referencing the `.map` file from the JavaScript file so browsers or debuggers know where to load mappings. Implementation details depend on build tooling and runtime environments.

## 10. Mapping Multiple Sources and sourceRoot

One output file can be generated from multiple DSL files or modules:

```text
main.dsl
modules/sales.dsl
modules/billing.dsl
```

The output JavaScript may contain code from all three sources. The source map must store the source list, with each segment pointing to its corresponding source.

Example:

```json
{
  "version": 3,
  "file": "application.js",
  "sources": [
    "main.dsl",
    "modules/sales.dsl",
    "modules/billing.dsl"
  ],
  "names": [],
  "mappings": "..."
}
```

`sourceRoot` can act as a shared prefix to avoid repeating paths. However, paths must be normalized consistently across build machines, developer machines, and deployment hosts. Avoid recording absolute paths containing usernames or internal directory layouts in release artifacts when unnecessary.

If two modules share the same filename in different directories, the source map must retain distinguishing URIs or paths. Using basenames alone can make debuggers open the wrong source.

## 11. Sources Generated from Templates or Intermediate Sources

A DSL may pass through templates before becoming target code. For example:

```text
DSL -> template engine -> JavaScript -> minifier -> bundle.js
```

If a source map is created only at the final step without keeping mappings from template to DSL, tooling may only point users to the template, not the original DSL.

Each transformation step should produce or forward source maps:

```mermaid
flowchart LR
    A[DSL] --> B[Template output]
    B --> C[JavaScript]
    C --> D[Minified bundle]
    A -. map 1 .-> B
    B -. map 2 .-> C
    C -. map 3 .-> D
```

Maps can be composed to create a direct mapping from the final bundle back to the DSL. Without composition, debuggers may have to step through multiple intermediate layers or see only the nearest transformation step's position.

## 12. Source Map Composition

Suppose:

- Map A links positions in JavaScript to positions in the template.
- Map B links positions in the template to positions in the DSL.

To map JavaScript directly back to the DSL, look up Map A to find the template position, then use that position to look up Map B for the DSL position.

```mermaid
flowchart LR
    A[Generated JavaScript position] --> B[Template position]
    B --> C[Original DSL position]
```

This process is called source map composition or chaining. It must handle cases where an intermediate position has no mapping, mappings only have nearest points, or multiple origins converge into one output segment.

When composing, do not merely concatenate two `mappings` strings. Decode each map into a mapping structure, resolve according to format rules, and generate a new map. If a transformation step drops positions or alters content without supplying a map, final accuracy will be limited.

## 13. Mappings Under Optimization and IR Transformations

Optimizers can transform code in many ways:

- Inlining a function.
- Folding constant expressions.
- Eliminating unreachable branches.
- Splitting an expression into multiple temporary variables.
- Merging multiple statements into one call.
- Emitting additional helpers or wrappers.

These transformations break one-to-one source-to-target relationships.

### 13.1. One Source Producing Multiple Output Snippets

A DSL expression may be duplicated in generated code, such as a condition used in both a check branch and an error message. Two output positions can map back to the same source span.

### 13.2. Multiple Sources Producing One Output Snippet

An output call may combine multiple source parts, such as a conditional expression built from two DSL expressions and a generator-inserted operator. An output position usually holds only one primary mapping in simple formats; internal metadata can retain multiple origins so diagnostics choose the right source.

### 13.3. Code Without Direct Source

Runtime helpers, imports, wrappers, or compiler-generated boilerplate may not correspond to a specific DSL snippet. Options include:

- Leaving that position unmapped.
- Mapping to the enclosing DSL declaration if an error in the helper is meaningful for that declaration.
- Labeling it as compiler-generated code so debuggers can skip or display it separately.

Do not arbitrarily map all boilerplate to line 1 of the file. That makes every internal error appear as if the user wrote a mistake on the first line.

## 14. Handling Unmapped Positions

Not every position in output has a mapping. When a debugger or diagnostic queries an unmapped position, the system needs a policy:

- Find the nearest preceding mapping on the same line if supported by the format.
- Find the nearest mapping per source map rules.
- Show the position in generated code if no source can be found.
- Emit a “compiler-generated code” notice if the position belongs to a helper.
- Use the enclosing parent construct's source span when a child position lacks its own mapping.

Policies should avoid creating a false sense of precision. If mappings exist only at the service level, do not highlight a specific column inside an expression as though it were recorded accurately.

## 15. Name and Identifier Mapping

Some source map formats include a `names` list to link output identifiers to source names. This helps when minifiers rename variables or compilers transform DSL names into target names.

Example:

```text
DSL:       task "publish"
Generated: const t_17 = createTask(...)
```

The source map can retain `publish` or the corresponding domain symbol name, helping debuggers display meaningful names. However, DSL names do not always correspond directly to JavaScript variables; one task might be represented by multiple variables or none at all.

If the DSL has a symbol table, the generator can attach stable symbol IDs alongside display names. Stable IDs are more helpful for navigation and refactoring than plain name strings, especially when users rename symbols or shadowing occurs.

## 16. Source Maps and Runtime Diagnostics

Runtimes usually report errors by generated code position, such as JavaScript stack traces with file, line, and column. An adapter can translate each frame through the source map to create a DSL-friendly stack trace.

Workflow:

1. Runtime throws an exception at a specific generated file and position.
2. Error adapter locates the source map matching the artifact and revision.
3. Adapter looks up mappings to find the source file and DSL position.
4. Diagnostic is created with runtime message, original source span, and frame info.
5. IDE opens the exact file and highlights the relevant DSL snippet.

The link between artifact and the exact version of the source map must be maintained. If JavaScript from revision A is deployed while the loaded source map belongs to revision B, stack traces can point to wrong places. Artifacts and maps should be generated, packaged, and released as a pair sharing an identifier or hash.

If an exception is thrown inside a library function with no mapping, the adapter can retain the original frame and add the nearest DSL frame above it. Do not discard all unmapped frames because they may be needed to diagnose bugs in the runtime or library.

## 17. Source Maps for Different Target Languages

The source map concept is not confined to JavaScript. Platforms can use their own debug mapping formats or mechanisms:

- **JavaScript:** Source Map v3 is widely used with transpiled, bundled, and minified code.
- **Java:** debug info inside class files, such as line number tables (LineNumberTable) and local variable tables when enabled, links bytecode to Java source. If a DSL generates Java and compiles it, ensure generated Java positions reflect DSL positions or provide an extra mapping layer.
- **JVM source debugging:** JSR-45 SMAP was designed to map transformed code back to sources such as JSP or other generated languages on supporting JVMs.
- **Web assets:** CSS and bundled assets can also use source maps to trace errors or style rules back to original sources.

Do not assume all debuggers understand the same format. The code generator must know which mapping target tools expect and produce compatible metadata.

## 18. Source Maps and Security

Source maps can contain original source contents, variable names, module names, file paths, and internal structures. This information is helpful when debugging, yet can expose details that should not be public in production artifacts.

Decisions to make:

- Whether to embed `sourcesContent`.
- Whether to publish source maps publicly or keep them internal.
- Whether to strip absolute paths or build machine details.
- Whether internal symbol names or sensitive information are retained.
- Who is authorized to download source maps and source contents.
- Whether source maps are stored with artifacts under access control.

Never put secrets or sensitive configuration values into source maps. If the source DSL contains tokens or passwords, sanitize sensitive data before embedding source content. Simply omitting `sourcesContent` does not automatically protect everything, because filenames and mappings can still reveal project layout.

## 19. Source Map Performance and Size

Overly granular mappings can bloat source maps, increasing code generation time, load times, and debugger memory usage. Optimizations include:

- Generating mappings only at points with diagnostic value.
- Using delta encoding or appropriate compression formats.
- Avoiding repeating source names and paths.
- Embedding source contents only when required by the environment.
- Separating development and production source maps.
- Keeping mappings at expression or declaration granularity rather than per-character when sufficient.
- Composing maps at build time instead of recomputing at runtime.

However, reducing mappings too aggressively makes debuggers less useful. Granularity should be chosen based on how users debug the DSL and practical artifact sizes.

## 20. Testing Source Maps

Source maps should be tested alongside the code generator. Do not merely assert that a `.map` file exists; verify mappings point accurately to the source.

### 20.1. Basic Mapping Tests

Create a small DSL with one declaration and assert output positions match expected source spans. Decoded mapping structures can be inspected directly.

### 20.2. Multi-Source Tests

Generate output from multiple modules and assert each snippet points to the exact source URI, even when two files share the same basename.

### 20.3. IR Transformation Tests

Test inlining, constant folding, helper generation, and split expressions. Ensure mappings still point to meaningful origins.

### 20.4. Position Round-Trip Tests

Given known source positions:

1. Select a source span in the DSL.
2. Generate code and source map.
3. Locate the corresponding mapping in output.
4. Look up back to source.
5. Assert file, line, column, or range fall within expected bounds.

Since source maps may store points rather than exact spans, test criteria must match the chosen granularity.

### 20.5. Runtime Error Tests

Introduce a deliberate error inside code generated from a DSL expression. Run the runtime, capture the generated stack frame position, and assert the adapter translates the error back to the exact DSL file.

### 20.6. Artifact and Revision Tests

Ensure source maps match the right generated code version without being cached or mismatched between two revisions. Verify hashes or build IDs stored alongside artifacts.

## 21. Workflow for Implementing Source Maps in a DSL Compiler

A practical workflow may include:

1. **Preserve source spans from the lexer:** every token has start and end positions.
2. **Pass spans into the AST:** syntax nodes store their corresponding source origins.
3. **Preserve origins through IR:** transformations must propagate, merge, or mark source metadata.
4. **Design a position-tracking writer:** the code generator tracks output lines and columns.
5. **Mark when emitting snippets:** before writing code from a node, record a mapping from generated position to source origin.
6. **Handle synthetic code:** distinguish compiler-generated helpers from DSL-derived code.
7. **Emit source maps:** use formats compatible with the target language and debugger.
8. **Compose across build steps:** chain mappings when templates, transpilers, bundlers, or minifiers exist.
9. **Package by revision:** ensure output and map share the same build ID or hash.
10. **Integrate diagnostics:** translate stack traces and runtime errors back to DSL sources.
11. **Test mappings:** test multi-source, Unicode, IR transformations, and unmapped positions.
12. **Apply security policies:** control published source contents and paths.

## 22. Design Principles

- **Keep source origins early:** do not wait until code generation to try guessing origins.
- **Use consistent source spans:** standardize offsets, lines, columns, and encoding conventions.
- **Choose appropriate granularity:** detailed enough to debug without bloating metadata.
- **Propagate origins across every transformation:** new IR must preserve or explain its origins.
- **Distinguish generated code from DSL code:** do not arbitrarily map boilerplate to a source line.
- **Support multiple sources:** keep full URIs or identifiers, avoiding confusion between same-named files.
- **Compose mappings properly:** decode and compose according to format rules rather than raw string concatenation.
- **Bind maps to artifacts:** source maps must exactly match the executed code version.
- **Keep contextual diagnostics:** runtime errors should preserve both DSL source frames and necessary library frames.
- **Protect source information:** do not unintentionally publish sensitive content or paths.
- **Test with real positions:** confirm stack traces and mappings return users to exact DSL snippets.

Source maps bridge generated code with the language users actually wrote. When source positions are retained from the lexer through AST and IR, the code generator records output positions consistently, build steps compose mappings accurately, and the runtime uses maps from the same revision as artifacts, errors in target code can be displayed directly in the original DSL. That makes code generation easier to debug, easier to integrate into IDEs, and more reliable when DSLs are deployed across multiple transformation layers.
