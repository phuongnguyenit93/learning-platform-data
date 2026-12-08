# Source Annotations in DSL Code Generation

When a DSL (*Domain-Specific Language*) is compiled or transformed into a target language, the generated code often differs structurally from the source text. One DSL statement may produce many lines of code, multiple target statements, or intermediate code snippets. When errors appear in the generated code, users need to know which part of the DSL caused them.

**Source annotations** are metadata attached to generated constructs or code snippets to preserve their origin. This information may include DSL file, line, column, text span, AST node, code generation rule, or a chain of transformation steps. Compilers, runtimes, debuggers, and editors use this information to relate target code back to DSL source code.

For example, a user writes:

```text
rule "free-shipping" {
    when order.total >= 500000
    then shipping.fee = 0
}
```

The compiler may generate JavaScript code:

```javascript
if (order.total >= 500000) {
    shipping.fee = 0;
}
```

If the assignment line in JavaScript causes an error, source annotation information helps tooling direct the user to the assignment line in the DSL file. Without this information, users might only see temporary file names or line numbers in generated JavaScript, which do not reflect the structure they wrote.

Source annotations are an important part of code generation. They support diagnostics, debugging, stack traces, profiling, coverage, tracing, and explainability of target code behavior.

## 1. What Are Source Annotations?

A **source annotation** is metadata describing the relationship between an element in generated code and the source that produced it. It can be stored in an AST, IR, a separate mapping table, debug information, or emitted as directives or comments in target code.

A source annotation typically answers the questions:

- Which DSL file generated this target code element?
- Which line, column, or text span does it correspond to?
- Which AST node or DSL rule produced it?
- Was it generated directly, or via a macro, template, or transformation?
- If the target code was generated from multiple source locations, which locations are involved?
- If the target code was synthesized by the compiler, what synthetic origin does it have?

For example, a node in the IR might carry metadata:

```text
GeneratedInstruction {
    operation: "assign"
    target: "shipping.fee"
    value: 0
    source: {
        file: "shipping.dsl"
        startLine: 3
        startColumn: 10
        endLine: 3
        endColumn: 27
    }
}
```

This metadata does not necessarily appear in executable code. The compiler may keep it in memory, write it to a source map, or translate it into debug symbols depending on the target.

### Source Annotations Are More Than Comments

A comment like:

```javascript
// Generated from shipping.dsl, line 3
shipping.fee = 0;
```

can help human readers of generated code understand its origin, yet comments are just plain text. Debuggers or runtimes cannot automatically interpret them without dedicated parsing tools.

Structured source annotations can be machine-processed, validated, transformed, and exported into formats understood by debuggers. Generated comments are merely one of many ways to present source metadata.

## 2. Why Does Code Generation Need to Preserve Source Information?

DSL code is written in terms close to the business domain, whereas target code is organized to fit the runtime or platform. That gap breaks the direct correspondence between source lines and target lines.

Source annotations help:

### Displaying Errors Where the User Wrote Code

If generated code throws an exception, the compiler or runtime can map the error location back to the DSL rather than showing only a position in the generated file.

### Debugging in DSL Concepts

Users can set breakpoints at DSL rules, expressions, or actions. The debugger maps those breakpoints to the corresponding locations in target code.

### Understanding Generated Behavior

When one DSL statement produces multiple target instructions, source mappings help explain which instructions belong to which source statement.

### Supporting Coverage and Profiling

Coverage metrics or execution times can be aggregated by DSL rule rather than solely by target functions or code lines.

### Supporting Analysis Tools

Editors, linters, debuggers, tracers, and security checkers can use the same metadata to report findings in the source language.

### Maintaining the Compiler

When code generation algorithms change, source metadata helps identify which transformation produced a piece of code and why a target location relates to a source location.

## 3. Distinguishing Source Location, Source Span, and Source Origin

These three concepts are related but not identical.

### Source Location

A location identifies a single point in text, typically containing source or file identifier, line, column, and character offset in the source string.

Example: file shipping.dsl, line 3, column 10.

### Source Span

A span identifies a text segment starting and ending at two positions. It is suited for marking an entire expression or statement.

For example, in the expression:

```text
when order.total >= 500000
```

the span can cover the entire conditional expression or only the token 500000, depending on which node carries the metadata.

A common convention uses half-open intervals: the start offset is inclusive, while the end offset lies immediately past the region. Region length equals endOffset minus startOffset.

### Source Origin

Origin describes where a generated element came from and through which steps. It can contain a primary span, multiple related spans, macro expansions, templates, or synthetic nodes.

For example, an audit statement may emit permission checks and log statements. Those instructions have no direct tokens in the DSL, yet still carry the origin of the audit statement that triggered them.

| Concept | Answers Question | Example |
|---|---|---|
| Source location | At which point? | File A, line 8, column 4 |
| Source span | Which segment? | From offset 30 to 48 |
| Source origin | Created from where and via what steps? | RuleAction node after macro expansion |

A good code generation system should distinguish exact positions from traceable provenance. A piece of target code can have a primary source span for display and an origin chain to explain how it was produced.

## 4. How Source Annotations Flow Through the Pipeline

For source metadata to survive through to target code, every stage must preserve or forward it.

```mermaid
flowchart TD
    A["DSL source + file identity"] --> B["Lexer: token + source span"]
    B --> C["Parser: AST + source span"]
    C --> D["Semantic analysis: resolved nodes + origin"]
    D --> E["IR: instruction + source metadata"]
    E --> F["Code generation"]
    F --> G["Generated code + source map/debug info"]
    G --> H["Runtime / debugger / editor"]
    H --> I["Display original DSL location"]
```

A typical flow:

1. **Lexer** attaches source spans to tokens.
2. **Parser** combines tokens into AST nodes and determines node spans.
3. **Semantic analysis** enriches symbols, types, or origins as needed.
4. **Lowering** converts AST to IR and propagates metadata to new nodes.
5. **Optimization** transforms structure while preserving or combining appropriate origins.
6. **Code generator** records target positions corresponding to origins.
7. **Source maps or debug information** are emitted alongside artifacts.
8. **Runtime/tooling** uses mappings to display DSL locations.

If metadata is dropped at any step, later steps may fail to recover accurate links. Therefore, source annotations must be treated as first-class data flowing through the pipeline, not an afterthought appended at the end.

## 5. Storing Source Metadata in AST and IR

An AST node can hold a source span as soon as the parser constructs it.

Conceptual model example:

```text
BinaryExpression {
    operator: ">="
    left: MemberAccess("order", "total")
    right: NumberLiteral(500000)
    sourceSpan: SourceSpan(
        file = "shipping.dsl",
        start = 42,
        end = 66
    )
}
```

When lowering this node to IR, the compiler can retain metadata:

```text
CompareInstruction {
    operator: GREATER_OR_EQUAL
    left: LoadField("order.total")
    right: Constant(500000)
    origin: SourceOrigin(
        primarySpan = "shipping.dsl:2:10-2:35",
        nodeKind = "Condition"
    )
}
```

### Attaching Metadata Directly to Nodes

Advantages:

- Metadata always travels with the node.
- Transformations receive both node and origin in a single object.
- Easy to emit diagnostics from AST or IR.

Limitations:

- Nodes hold more data.
- Equality and hashing must specify whether metadata participates.
- A node may need multiple origins while a simple field stores only one span.

### Using a Side Table

Another option is storing node IDs or node identities in a separate table mapped to source metadata.

Advantages:

- AST semantic structure depends less on tooling.
- Multiple kinds of metadata can be stored per stage.
- Avoids copying metadata into every node.

Limitations:

- The table needs a lifecycle aligned with the AST.
- Transformations creating new nodes must update mappings.
- If nodes are removed or IDs reused, the table can retain stale data.

The choice depends on compiler architecture. What matters is that every transformation has clear rules for metadata.

## 6. What Is a Source Map?

A **source map** is data mapping positions in a generated file back to positions in the original source file. It is commonly used when code is transpiled or minified, such as JavaScript/TypeScript, CSS, or languages compiled to JavaScript.

Example:

- shipping.dsl is the source file.
- rules.generated.js is the generated code.
- rules.generated.js.map stores mappings between JavaScript positions and DSL positions.

When a runtime or debugger reports an error at a JavaScript position, tools look up the source map to display the corresponding position in shipping.dsl.

### Mappings Are Not Necessarily One-to-One

One DSL statement can generate many lines of code. Multiple target positions can point back to one source span.

Conversely, one DSL expression can be split across multiple target snippets. Thus, one source span can relate to multiple target regions.

Source maps usually store mapping points or segments rather than an exact bijection.

### Source Maps Are Not Source Code

A source map does not replace the DSL file or target code. It is supplementary metadata. If a source map is missing, incorrect, or unloaded by runtime/tooling, errors may appear only in generated code.

## 7. Types of Source Mapping

Depending on the compiler and target, different levels of mapping granularity can be chosen.

### Line Mapping

Each line of target code is associated with a DSL line. This is simple and sufficient for some small compilers, yet cannot pinpoint a specific token on a long line.

### Column Mapping

Mappings include both line and column. This lets debuggers or editors highlight smaller fragments.

### Segment Mapping

Each target code segment can link to a specific source span. Useful when one target line contains multiple expressions generated from different DSL positions.

### Node Mapping

Target code links to an AST or IR node. Tooling can use node IDs to display rule, action, or expression names in addition to text positions.

### Origin-Chain Mapping

Mappings preserve multiple intermediate steps, such as:

```text
DSL expression
    -> macro expansion
    -> template expansion
    -> IR instruction
    -> generated JavaScript
```

This is especially useful when the DSL features macros, templates, includes, or multi-stage code generation.

## 8. Source Maps for JavaScript Code

In the JavaScript ecosystem, source maps are typically emitted as JSON files containing metadata about the target file, source files, and mappings.

Abbreviated structure example:

```json
{
  "version": 3,
  "file": "rules.generated.js",
  "sourceRoot": "",
  "sources": ["rules.dsl"],
  "names": [],
  "mappings": "AAAA;AACA"
}
```

This is a minimal illustrative example; the actual mappings field uses a compact encoded format rather than plain line-by-line descriptions.

Common fields:

- version: source map format version.
- file: target code file.
- sourceRoot: root used to resolve source paths.
- sources: list of source files.
- names: list of symbol names if any.
- mappings: encoded position mapping data.
- sourcesContent: embedded source content, if the tool chooses to provide it.

### How Are Mappings Encoded?

Common source map versions use segments encoded with Base64 VLQ. Mappings typically encode fields such as:

- Generated column: column in the target file.
- Source index: index of the source file.
- Original line: line in source.
- Original column: column in source.
- Name index: index of name, if present.

Many values are delta-encoded relative to the previous segment to reduce size. Implementers should use standard libraries or spec-compliant formats rather than crafting incompatible mapping strings manually.

### Attaching Source Maps to Target Files

A JavaScript file can include a trailing comment:

```javascript
//# sourceMappingURL=rules.generated.js.map
```

This comment tells tooling where the source map resides. It does not magically make the runtime understand the DSL; supporting tools must read the map and resolve corresponding sources.

## 9. Line Directives in Target Code

Some target languages support directives instructing the compiler or runtime that subsequent lines originate from another file and line.

Example in C/C++:

```cpp
#line 25 "shipping.dsl"
shipping_fee = 0;
```

The `#line` directive can make the compiler attach diagnostics to shipping.dsl, line 25, even though the actual statement sits in a generated file. Exact syntax and semantics depend on the target language.

C# also supports `#line` directives to control source locations used by the compiler for diagnostics and debug information.

### Advantages

- Easy to integrate when the target already supports line directives.
- Can improve locations in compiler diagnostics without a separate source map.
- Useful for code generated from templates or DSLs.

### Limitations

- Primarily maps by line; column precision may be limited.
- Directives can affect how the compiler displays file names and lines.
- Not all target languages support them.
- A generated line derived from multiple source spans cannot be fully represented by a single directive.
- Directives do not automatically store origin chains for macros or transformations.

Line directives are a target-language mechanism. Do not assume the same syntax can be inserted into every target.

## 10. Debug Information and Symbol Information

A native compiler can emit **debug information** so debuggers relate machine instructions or addresses to source files, lines, variables, and lexical scopes.

For example, when a DSL compiles to native code:

```text
shipping.dsl
    -> DSL AST
    -> IR
    -> LLVM IR
    -> machine code + debug information
```

Debug information may include:

- Source file names.
- Lines and columns.
- Lexical scopes.
- Variable names and storage locations.
- Data types.
- Relationships between instructions and source locations.
- Information about inlining or generated functions.

Across platforms, debug information can be stored in formats like DWARF or PDB. Compilers usually rely on their corresponding backends and toolchains to produce this data.

### Source Annotations vs. Debug Symbols

Source annotations represent source provenance at the compiler model or pipeline level. Debug information is a concrete data format consumable by debuggers/toolchains. The compiler can translate annotations into debug information, yet the two concepts are not identical.

## 11. Source Annotations as Comments or Headers

Some compilers insert comments into generated code to help readers see where the file came from.

Example:

```javascript
// Generated from rules.dsl. Do not edit this file directly.
function evaluateShipping(order) {
    return order.total >= 500000 ? 0 : 25000;
}
```

This header is useful to:

- Identify the file as a generated artifact.
- Indicate the source or code generation command.
- Warn users not to edit generated files directly.
- Help trace the generator or DSL version.

However, header comments are insufficient for mapping individual code snippets back to the DSL. They only provide file-level or human-readable information.

### When Should Comments Be Used?

Comments are appropriate when the goal is explaining general origin or noting generation procedures. When precise debugger, coverage, or diagnostic support is needed, use source maps, line directives, or debug metadata.

Do not insert comments on every node if doing so bloats target code or creates noise. Choose a detail level suited to the goal.

## 12. One Source Generating Multiple Code Snippets

In code generation, a single DSL node can produce multiple target code snippets.

Example:

```text
audit order
```

can generate:

```javascript
checkPermission("order.read");
const value = loadOrder();
writeAuditLog("order.read", value);
```

All three statements may share the origin of the single audit order node, even though only part of the content appears directly in the DSL.

The compiler can attach the same source span to all three snippets, or distinguish:

- checkPermission: generated from action semantics.
- loadOrder: linked to the order name.
- writeAuditLog: auto-generated to perform auditing.

Classifying origins helps debuggers or diagnostics explain which code was written directly and which code was added by the compiler.

## 13. Multiple Sources Forming One Code Snippet

The converse case is also common: a single target code snippet is constructed from multiple nodes or multiple source files.

For example, a template might combine:

- A service name from service.dsl.
- Configuration values from environment.dsl.
- Conditional expressions from policy.dsl.

The generated code may contain one combined function call from all three sources. A single source location cannot describe this completely.

It can store:

```text
GeneratedNode {
    primaryOrigin: policy.dsl:12:5-12:30
    relatedOrigins: [
        service.dsl:4:1-4:18,
        environment.dsl:8:3-8:22
    ]
}
```

The primary origin sets the main location in diagnostics; related origins help explain other components contributing to the result.

The compiler must define how primary origins are selected. Typically, it is the expression or declaration directly responsible for the generated behavior; remaining sources are retained as related locations.

## 14. Macros, Templates, and Includes

A DSL may support macros, templates, or includes to reuse structures. These mechanisms introduce additional provenance layers.

### Macro Expansion

A macro is called at location A while its body is defined at location B. Target code may be generated from both.

Example:

```text
macro logAction(action) {
    writeLog(action)
}

rule "publish" {
    logAction("release")
}
```

When an error occurs inside writeLog, users may need to know:

- Call site of macro logAction.
- Definition site of the macro.
- Location of the action argument passed in.

An origin chain can retain both the macro call site and the macro definition site.

### Template Expansion

Templates can mix fixed text with DSL expressions. Each generated part can have a different origin: literals from the template, values from the DSL.

### Source Includes or Imports

When one DSL file includes another, the compiler must preserve each node's original file name. Do not attribute every node to a single root file just because compilation started from that file.

### Call Site and Definition Site

These two locations serve distinct purposes:

- **Call site:** where the macro/template is invoked.
- **Definition site:** where the macro/template is defined.

Debuggers may prioritize the call site so users understand which action triggered the code. When errors lie within macro contents, the definition site is also critical.

## 15. Synthetic Nodes and Compiler-Generated Code

Not every instruction in target code has a direct source snippet. Compilers can emit temporary variable initializers, null or access checks, dispatchers, wrapper functions, log calls, lifecycle management code, default branches, or cleanup.

These are **synthetic nodes** or generated nodes. They should be marked as compiler-generated.

Metadata example:

```text
GeneratedInstruction {
    operation: "checkPermission"
    synthetic: true
    origin: SourceOrigin(
        primarySpan: "policy.dsl:8:5-8:18",
        generatedBy: "PermissionLowering"
    )
}
```

A synthetic node can link to the nearest source span, yet it must distinguish “written directly here” from “generated due to a rule here”. Otherwise, diagnostics can mislead users into thinking they wrote a statement that the compiler actually inserted.

Some runtime or bootstrap instructions may be generated from compiler configuration rather than DSL nodes. In that case, the origin can be compiler configuration, runtime prelude, or a built-in template. Debuggers can hide these nodes in user mode or display them in verbose mode.

## 16. Propagating Source Annotations Through Optimizations

Optimizations can alter, merge, or eliminate nodes. Source metadata must be updated alongside transformations.

For example, the DSL:

```text
x = 2 + 3
```

can be constant-folded into:

```text
x = 5
```

The new node no longer has two separate literals and an operator. It was produced from the whole expression 2 + 3, so its origin should point to the span of the full expression or keep related origins of the operands.

Common cases:

- **Constant folding:** result node carries the origin of the evaluated expression.
- **Inlining:** inlined code needs both the call site and function definition site.
- **Dead code elimination:** removed nodes no longer have execution mappings; metadata may still be needed for static diagnostics.
- **Common subexpression elimination:** one instruction may represent multiple source locations.
- **Loop transformation:** one node may be duplicated into multiple instructions; each copy needs an appropriate origin.

Every transformation should determine which input nodes produce which output nodes, which origin remains primary, which origins stay related, whether new nodes are synthetic, whether call/definition sites must be kept, and which metadata becomes obsolete after transformation.

Do not blindly copy the first node's source span to all output nodes. That creates inaccurate mappings when transformations combine multiple sources.

## 17. Source Mapping and Runtime Diagnostics

A runtime can report errors while executing target code. With source mappings, messages can be translated back to the DSL.

For example, generated code triggers an error:

```javascript
const result = order.total / order.itemCount;
```

If itemCount is 0, the runtime may report an error at the generated JavaScript line. A source map or debug metadata can map back to the DSL expression:

```text
shipping.dsl:14:18
order.total / order.itemCount
                  ^^^^^^^^^^^^^
```

The final message should prioritize information meaningful to DSL users. Target code locations can additionally be provided in details to assist compiler developers.

A runtime error may stem from configuration declared elsewhere, input data, or a condition at a call site. Source maps only relate instructions to source origins; they do not determine final business root causes on their own.

A good system can display the DSL location where the operation was defined, the DSL location where the rule was triggered, offending data or conditions if permitted, and the target code location in debug mode.

## 18. Breakpoints, Stepping, and Coverage

Source annotations can power interactive tools.

### Breakpoints

Users set breakpoints at DSL lines or nodes. The debugger looks up mappings to place corresponding breakpoints in target code. If one DSL line generates multiple code snippets, the debugger needs rules to pick suitable stop points.

### Stepping

When performing step over or step into, the debugger can advance by DSL node or action rather than per machine instruction or generated line. Source mappings group multiple target instructions into one logical step.

### Coverage

Coverage can be aggregated by DSL line, rule or action, conditional expression, logic branch, resource, or workflow.

One DSL line can emit multiple instructions; marking a single instruction executed does not necessarily mean the whole source expression was tested. Coverage must clearly define measurement units and mapping rules.

### Profiling

Profilers can group execution time by DSL rule or action. If multiple source nodes produce one instruction, the system needs attribution rules or retains multiple origins to avoid miscounting.

## 19. Source Annotations Across Multiple Target Languages

One DSL can generate multiple target languages, such as JavaScript, Java, SQL, or deployment configs. Each target supports metadata differently.

| Target | Common Mechanism | Notes |
|---|---|---|
| JavaScript | Source map | Tooling must load both map and sources |
| C/C++ | #line, debug information | Directives and debug formats depend on compiler |
| C# | #line, PDB/debug symbols | Can control diagnostic locations |
| Java | Annotations/comments, debug line table | No single universal source map mechanism for all DSLs |
| SQL | Comments, query engine metadata, or custom mappings | Engines usually do not understand DSL source origins by default |
| JSON/YAML | Sidecar metadata or tool mappings | Data formats typically lack standard source directives |

Do not force one single source mapping format onto every target. The compiler can maintain one internal origin model and emit mechanisms fitting each target.

## 20. Source Paths and Sensitive Information

Source metadata may contain developer machine paths, internal directory names, or source content. If distributed in artifacts, this information can expose internal system structures.

Several options:

- Use paths relative to source roots rather than absolute paths.
- Normalize path separators so artifacts work across operating systems.
- Omit embedding source content when unnecessary.
- Provide a mode to strip source content in release builds.
- Never place tokens, secrets, or sensitive config values into source maps.
- Validate paths when debuggers or tools open sources from mappings.
- Distinguish stable source IDs from local machine display paths.

If source maps are published publicly, explicitly decide whether users may view original DSL code or only locations and filenames.

## 21. Source Annotations and Build Reproducibility

Source metadata also affects *reproducible builds*. If source maps record absolute paths or timestamps varying per build, artifacts may differ even when DSL contents are unchanged.

To keep builds stable:

- Normalize source paths.
- Avoid putting unnecessary timestamps into annotations.
- Use deterministic ordering when emitting source maps.
- Keep encoding and serialization deterministic.
- Attach compiler version and DSL version under an explicit schema.
- Separate development-only metadata from release artifacts when unneeded.

Reproducible builds make it easier to compare artifacts, cache results, and investigate differences across environments.

## 22. Controlling Source Mappings

Mappings must be maintained alongside generated code. If the code generator reorders instructions while source maps retain old locations, debuggers can point to the wrong DSL lines.

### Generate Mappings in the Same Code Generation Pass

Do not generate target code and then try to infer source mappings by string searching afterward. The code generator already knows which node produced which code snippet; it should record mappings right as it emits output.

### Use One Abstraction for Source Origins

Different backends should consume the same internal origin model. The JavaScript backend can emit source maps, the C++ backend can emit line directives or debug info, and the SQL backend can emit sidecar metadata.

### Preserve Mappings Through Transformations

Every pass must specify how origins are propagated, combined, or marked. Synthetic nodes must be clearly identified.

### Test Mappings on Representative Cases

Sample sources and expected locations can verify mappings point accurately. Pay special attention to macros, templates, includes, Unicode, inlining, and synthetic nodes.

### Handle Missing Mappings

When exact mapping is impossible, tooling should report the nearest location or explicitly state the code was auto-generated. Do not display a falsely precise source location.

## 23. Common Mistakes

**Adding only “Generated from...” comments and assuming a source map exists.** Comments help human readers but are insufficient for debuggers or structured diagnostics.

**Attaching all target code to a single source line.** One node can generate many instructions, or one instruction can originate from many sources. Mappings must support many-to-many relationships.

**Losing metadata during lowering.** If a transformation creates new nodes without propagating origins, downstream stages cannot trace back to the DSL.

**Copying the input span to every output node.** New nodes may combine multiple sources or be synthesized automatically. Determine primary and related origins explicitly.

**Confusing source location with source origin.** Locations are points or spans; origins can contain multiple locations and transformation chains.

**Inconsistent column calculation with Unicode.** Byte-based mappings when editors use UTF-16 or display columns can skew carets.

**Leaking absolute paths into artifacts.** This can expose build machine layouts and break build reproducibility.

**Not distinguishing synthetic nodes.** Debuggers might drop users onto a statement nonexistent in the DSL without explaining it was compiler-generated.

**Using mismatched source map versions or artifacts.** Mappings must match the exact target code. If a JavaScript file updates while an old map remains, all positions go wrong.

**Assuming source maps explain semantics on their own.** Mappings only link positions; they do not replace semantic models or root-cause analysis.

## 24. Workflow for Implementing Source Annotations in a DSL

When building a compiler or generator, proceed in sequence:

1. Identify tooling to support: diagnostics, debugger, stack traces, coverage, or profiling.
2. Define SourceLocation, SourceSpan, and SourceOrigin models.
3. Attach source spans to tokens and AST nodes from the lexer/parser.
4. Specify how semantic analysis enriches symbols and origins.
5. Design metadata in the IR or side tables.
6. Define origin propagation rules across every transformation.
7. Mark synthetic nodes and store the origin that produced them.
8. Record mappings right when the code generator emits each code snippet.
9. Choose target-appropriate output: source maps, line directives, debug information, comments, or sidecar files.
10. Determine primary and related origins for nodes created from multiple sources.
11. Normalize paths, offset units, and line/column conventions.
12. Pair source maps/debug artifacts with the exact version of target code.
13. Wire runtimes, debuggers, and editors to display DSL positions.
14. Preserve required metadata across optimizations, inlining, and macro expansions.
15. Define security policies and whether source contents are embedded.

## 25. Self-Check Questions

1. What are source annotations and why does code generation need them?
2. Distinguish source location, source span, and source origin.
3. Why must source metadata be preserved from the lexer to the code generator?
4. Which positions do source maps map between?
5. How does one-to-one mapping differ from many-to-many mapping?
6. What fields does a JavaScript source map typically contain?
7. What are the purpose and limitations of the `#line` directive?
8. How does debug information differ from internal source annotations?
9. Why do “Generated from...” comments not replace source maps?
10. How can a single DSL node generate multiple target instructions?
11. When a target code snippet is produced from multiple DSL files, how should origins be stored?
12. How do macro call sites and definition sites carry different meanings?
13. How should a compiler handle source origins during constant folding or inlining?
14. What are synthetic nodes and how should debuggers present them?
15. How do source annotations support breakpoints, stepping, coverage, and profiling?
16. Why must paths and column units be normalized when supporting Unicode?
17. How do you ensure a source map accompanies the exact version of generated code?
18. Describe how a runtime error in JavaScript is mapped back to the DSL expression that produced it.

By mastering source annotations, learners can design code generation pipelines that preserve the link between DSLs and target artifacts, helping diagnostics and debuggers guide users to exact source locations while maintaining traceability through macros, templates, optimizations, and compiler transformations.
