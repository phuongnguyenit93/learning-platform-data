# Tracking Source Locations Across Transformation Steps

A DSL typically passes through many stages before execution: source text is tokenized into tokens, tokens form an AST, the AST is normalized and type-checked, and then lowered into an IR, query plan, or executable code. When an error occurs at the final stage, authors still need to know which line in the original DSL caused it.

If each stage retains data structures while discarding source locations, positional information gradually disappears. A type-checking error may report only internal node names; a database-returned SQL error may show only an offset in the generated SQL; and an error in an optimized expression may no longer correspond directly to a single original node.

Source location tracking preserves the relationship between structures at every stage and the text spans that produced them. Source maps extend this idea to map positions in generated code or representations back to original source locations. This is the foundation for diagnostics, editor integration, debugging, explain plans, and error tracing in a declarative pipeline.

## 1. Why Must Source Locations Be Preserved?

Suppose a user writes a policy:

~~~text
rule free-shipping:
  when order.paymentStatus is PAID
   and order.total >= "five hundred"
  then mark order as eligible
~~~

The DSL parser can parse the syntax cleanly. Yet the type checker discovers that `order.total` is `Money` while `"five hundred"` is not a valid monetary value. A helpful message must point directly to that literal and expression in the policy file.

If the engine translates the policy to SQL and the database reports an error at character position 84, the user should not have to inspect generated SQL to locate the bug. Tooling must map that SQL position back to the corresponding DSL expression.

Source location tracking serves many needs:

- Lexers/parsers report syntax errors at specific tokens.
- Name resolvers report non-existent fields or functions.
- Type checkers pinpoint incompatible types on both sides.
- Optimizers retain node provenance after merging or transforming.
- Code generators map generated SQL/Java/IR back to the DSL.
- Runtimes and adapters explain errors in the specification author's domain terms.
- Editors highlight source spans, display diagnostics, and support navigation.
- Tests confirm errors still point to the right positions after pipeline refactors.

Source location is not merely a line number printed in error messages. It is metadata traveling alongside structures throughout the entire transformation lifecycle.

## 2. Viewing the Entire Transformation Pipeline

A typical DSL pipeline:

~~~text
Source files
    |
    v
Lexer / tokenizer
    |
    v
Tokens + source spans
    |
    v
Parser
    |
    v
AST + source origins
    |
    v
Name resolution / type checking
    |
    v
Typed AST
    |
    v
Normalization / desugaring
    |
    v
Intermediate representation (IR)
    |
    v
Optimization / planning
    |
    v
Code generation / query generation
    |
    v
Runtime execution
~~~

At each step, structures can be newly created, split, merged, reordered, or eliminated. Therefore, keeping only line/column on the initial AST is insufficient. Every transformation must define how provenance is propagated or combined.

### Three Questions Every Step Must Answer

1. Which input nodes produced this output node?
2. If an output node has no single direct source, which rule or location caused it to be synthesized?
3. When an error occurs on an output node, which primary location and which related locations should be shown to the user?

If a transformation cannot answer these three questions, it risks breaking the diagnostic chain.

## 3. Source File, Source Span, and Source Position

First, establish a uniform model for positions within files.

- Source file: a source document with a stable identifier.
- Source position: a single point inside file contents.
- Source span: a contiguous range within a file, with a start and an end.

A source span typically uses a half-open interval: `start` is inclusive, and `end` lies immediately after the slice. For example, characters from offset 10 to offset 15 have length 5.

Illustrative model:

~~~java
record SourceId(String uri) {}

record SourceSpan(
    SourceId source,
    int startOffset,
    int endOffset
) {}

record SourcePosition(
    SourceId source,
    int line,
    int column
) {}
~~~

`SourceSpan` should store offsets rather than only line and column. Offsets simplify slicing text, comparing, checking intersections, and mapping across stages. Line/column can be computed on demand for display via a per-file index table.

### Why Use Half-Open Intervals?

With a span `[start, end)`:

- Length is `end - start`.
- Adjacent spans have the previous span's `end` equal to the next span's `start`.
- An empty span has `start == end`.
- They align directly with standard `substring` APIs.

Standardize this convention once across the entire compiler/toolchain. Avoid having the parser use end-inclusive spans while the formatter or editor uses end-exclusive spans.

### Source IDs Must Distinguish Files

When a DSL supports `import`/`include`, offsets alone are insufficient. Offset 100 in file A is unrelated to offset 100 in file B.

`SourceId` can be a normalized URI, resource ID, or `(project/version, path)` pair. Avoid using bare filenames because multiple directories can contain files with the same name.

For template-generated files or database-loaded rules, `SourceId` still needs stability so diagnostics can open the right document.

## 4. Choosing Offset Units and Line/Column Conventions

This is a frequent source of bugs when a DSL supports Unicode.

Positions can be counted in:

- UTF-8 byte offsets.
- UTF-16 code unit offsets.
- Unicode code point offsets.
- Display columns by grapheme cluster or terminal/screen character width.

These units do not always match. For example, a character outside the Basic Multilingual Plane can occupy multiple UTF-16 code units; a single visible character on screen may consist of multiple combining code points.

Java `String` indices count UTF-16 code units. A parser scanning UTF-8 bytes may emit byte offsets. Editor protocols may negotiate a specific position encoding. If components disagree, error carets shift—especially when accented Vietnamese characters or emoji precede an error.

### Rules to Follow

1. Pick one internal offset unit and document it in the API.
2. Preserve the original source text; never silently normalize content before computing spans.
3. If the parser uses byte offsets while the AST uses UTF-16, provide a tested converter.
4. Define how `LF` and `CRLF` are handled.
5. Compute display columns separately when rendering carets; tabs and graphemes can span multiple columns.
6. When communicating with external editors or protocols, convert to the negotiated position encoding at the boundary.

Beyond offset units, standardize line/column indexing. Many internal APIs use 0-based indices, whereas user-facing diagnostics typically use 1-based lines and columns. Some editor protocols also use 0-based positions. Convert at communication boundaries; never mix conventions inside `SourcePosition`.

### Line Maps

You can build an array of line-start offsets when loading a file:

~~~text
lineStarts = [0, 18, 43, 67, ...]
~~~

To map an offset to a line, find the largest entry not exceeding the offset via binary search. Column is computed from line start to offset under the chosen encoding convention.

Do not rescan the entire file from the beginning for every diagnostic; a large policy might emit thousands of errors at once.

### Preserve the Original Source Text

If the parser normalizes `CRLF` to `LF`, strips comments, or expands tabs to spaces before recording spans, offsets will no longer align with the file open in the user's editor. There are two options:

- Parse the original text directly and handle newlines in the line map.
- If normalization is unavoidable, build a mapping between normalized text and original text and translate positions through it.

Never mix offsets from two versions of the text without mapping.

## 5. Attaching Locations to Tokens and the AST

The lexer is the natural place to record token spans. Each token typically carries:

- Token type.
- Value or lexeme.
- Source span.
- Optionally associated trivia such as comments and whitespace.

Example:

~~~text
IDENTIFIER("order.total")  span [42, 53)
OPERATOR(">=")             span [54, 56)
STRING("five hundred")     span [57, 72)
~~~

The parser combines token spans to construct AST node spans. For a binary expression, the node's span usually covers the left operand, operator, and right operand.

~~~java
record BinaryExpression(
    Expression left,
    Operator operator,
    Expression right,
    SourceSpan span,
    SourceSpan operatorSpan
) implements Expression {}
~~~

Storing `operatorSpan` separately helps when the error lies on the operator itself. For instance, using greater-than on two unordered types can point directly to `>=` rather than highlighting the entire expression.

### Spans of Parent and Child Nodes

Given the expression:

~~~text
order.total >= 500000
~~~

The AST can retain:

- Span of the whole expression.
- Span of the path `order.total`.
- Span of the operator `>=`.
- Span of the literal `500000`.

Do not keep only parent node spans. More specific diagnostics help users fix the exact problem spot.

### Keeping Comments and Trivia When Round-Tripping

If the DSL needs formatters or editor refactorings that preserve comments, whitespace, and layout order, a purely semantic AST may be insufficient. Keep a parallel token/trivia stream or use a concrete syntax tree (CST).

- AST focuses on semantic structure.
- CST retains delimiters, comments, and syntactic details.

Not every compiler needs a CST. Yet if the product needs format-preserving edits, refactoring, or code actions, decide early.

## 6. Distinguishing Direct Locations from Node Provenance

An initial node can point directly to a source slice. After transformations, a new node may no longer match a single standalone syntactic slice.

Distinguish:

- Direct span: the text range that directly produced the node.
- Origin: one or more source ranges explaining where the node came from.
- Synthetic node: a node created by the compiler/engine with no direct syntax in the file.
- Related span: additional locations relevant to a diagnostic.

Simple model:

~~~java
record SourceOrigin(
    SourceSpan primary,
    List<SourceSpan> related,
    boolean synthetic,
    String reason
) {}

record LocatedNode<T>(
    T value,
    SourceOrigin origin
) {}
~~~

In a production system, `SourceOrigin` may hold multiple origins rather than only one `primary`. What matters is that the API can express nodes derived from multiple locations and compiler-synthesized nodes.

### Primary and Related Locations

A diagnostic typically has:

- Primary location: where the user should begin fixing.
- Related locations: places explaining conflicts or origins.

For example, a policy declares the same constraint field twice:

~~~text
rule order-policy:
  require customer.region is VN
  require customer.region is US
~~~

The diagnostic can highlight the second condition as primary and reference the first condition as a related location. Reporting just "conflict" without pointing to both positions is hard to fix.

## 7. Propagating Source Origins Across Transformation Types

Not every transformation has a one-to-one mapping between input and output nodes. Handle each pattern explicitly.

### One Input Node to One Output Node

For example, renaming or changing representation:

~~~text
AST: Equals(status, PAID)
IR:  CompareEqual(statusField, PaidConstant)
~~~

The IR node preserves the AST expression's origin directly. This is the simplest case.

### One Input Node to Many Output Nodes

For example, desugaring:

~~~text
DSL: amount is not 0
~~~

can lower to:

~~~text
NOT(EQUALS(amount, 0))
~~~

Both `NOT` and `EQUALS` derive from the same source expression. Each node can retain the original expression's origin; for finer-grained diagnostics, the operator and literal can retain their own specific origins.

### Many Input Nodes to One Output Node

Example:

~~~text
paid AND customerActive AND addressValid
~~~

The optimizer may fuse these into a single predicate or plan node. The new node has multiple origins. Picking the first span arbitrarily risks pointing to the wrong line if an error arises in `customerActive`.

Store an origin set or provenance list alongside a policy for choosing the primary location based on diagnostic kind.

### Eliminated Nodes

Constant folding may turn:

~~~text
2 + 3
~~~

into:

~~~text
5
~~~

The addition node no longer exists in the IR, yet the synthesized literal `5` should still carry an origin covering `2 + 3`. If a downstream error involves that constant, the engine can still point back to the original expression.

### Fully Synthesized Nodes

The compiler may insert a default condition or a null-check guard. That node has no syntax of its own. Never assign an arbitrary fake span.

Mark it synthetic and link it to:

- The rule or configuration that triggered generation.
- The nearest meaningful source expression.
- The default declaration location.
- A related location explaining why the node was synthesized.

Diagnostics on synthetic nodes should clearly state the node was auto-generated and identify what triggered it.

## 8. Representing Source Maps Between Stages

A source map links spans in an output representation to one or more source spans.

Conceptual entry:

~~~java
record MappingEntry(
    SourceSpan generatedSpan,
    List<SourceSpan> sourceOrigins,
    MappingKind kind
) {}

enum MappingKind {
    DIRECT,
    DERIVED,
    COMPOSITE,
    SYNTHETIC
}
~~~

`generatedSpan` belongs to the output document or IR of a stage. `sourceOrigins` are spans in the prior stage or original source. `kind` indicates how to interpret the relationship.

### Why Distinguish Mapping Kinds?

- `DIRECT`: output node or slice corresponds directly to one input slice.
- `DERIVED`: output was computed or transformed from source.
- `COMPOSITE`: output merges multiple sources.
- `SYNTHETIC`: output was created by the engine with no direct syntax.

Mapping kinds help diagnostics render appropriately. For instance, an error on a `COMPOSITE` node can display one primary span and multiple related spans.

### Node-Based Mapping vs. Text-Span Mapping

Two scenarios:

- AST/IR: maps output node IDs to origin nodes or source spans.
- Generated code: maps offset intervals in generated SQL/Java back to source spans.

AST mapping usually relies on node identities or metadata. Generated-code mapping relies on offset spans in output text.

Do not force a single overly simplistic structure for both if it loses fidelity. One IR node may emit several disjoint SQL fragments; one SQL fragment may arise from several DSL nodes.

## 9. Composing Source Maps Across Multiple Steps

Suppose a pipeline maintains mappings:

~~~text
DSL source -> AST
AST -> normalized AST
normalized AST -> IR
IR -> SQL
~~~

When the database reports an error at a SQL span, trace backward:

1. SQL span maps to IR node.
2. IR node maps to normalized AST node.
3. Normalized node maps to AST node.
4. AST node maps to DSL source span.

This is source map composition.

### Mapping Chain Example

~~~text
SQL span [80, 91)
      |
      v
IR node #42
      |
      v
Normalized node #17
      |
      v
AST expression #8
      |
      v
DSL source span [57, 72)
~~~

Each stage can maintain its own mapping. When diagnostics are needed, the resolver walks backward through mappings until reaching the original source file.

### Reverse Mapping Resolver

A conceptual resolver can follow this flow:

~~~text
resolveToSource(outputSpan, currentStage):
    entries = map[currentStage].findIntersecting(outputSpan)
    origins = []

    for entry in entries:
        if entry.kind == SYNTHETIC:
            origins.add(entry.sourceOrigins with synthetic reason)
            continue

        for inputSpan in entry.sourceOrigins:
            if inputSpan belongs to an original source:
                origins.add(inputSpan)
            else:
                origins.addAll(
                    resolveToSource(inputSpan, previousStage)
                )

    return deduplicateWithoutLosingRelatedLocations(origins)
~~~

This is pseudocode, not a complete optimized algorithm. Implementations must handle partial overlaps with mapping entries, multiple entries covering the same output span, invalid cycles, and recursion depth limits. Never merge two spans merely because they sit nearby; they may come from different files or distinct causes.

### Keep Per-Stage Maps or Compose Early?

Keeping per-stage maps:

- Easy to debug transformations.
- Allows inspecting provenance at each intermediate step.
- Uses more memory and requires managing multiple table lifecycles.

Composing maps back to original source after each stage:

- Faster final lookup.
- Reduces resolver traversal steps.
- Requires careful handling of many-to-many relations and related origins.

A practical design keeps lightweight metadata on nodes and builds a consolidated source map once code generation finishes. In complex compilers, retaining intermediate maps helps diagnose transformation bugs.

### Never Assume Mappings Are One-to-One Functions

During optimizations:

- One source span can produce multiple output spans.
- One output span can originate from multiple source spans.
- A node may vanish with no corresponding output.
- A synthetic output may have only a reason without direct syntax.

Thus, a many-to-many relational model is safer than a single start/end pair.

## 10. Example: From DSL to SQL and Mapping Errors Back to Source

Suppose the DSL is:

~~~text
rule free-shipping:
  when order.paymentStatus is PAID
   and order.total >= 500000 VND
  then mark order as eligible
~~~

The parser constructs the AST:

~~~text
Rule
  name: free-shipping
  condition: And
    Equals(
      Path(order.paymentStatus),
      Enum(PAID)
    )
    GreaterThanOrEqual(
      Path(order.total),
      Money(500000, VND)
    )
  action: MarkEligible(order)
~~~

The type checker confirms:

- `paymentStatus` has type `PaymentStatus`.
- `PAID` is a valid enum member.
- `order.total` has type `Money`.
- Literal `500000 VND` shares the same currency or has an explicit conversion rule.

The normalizer lowers the expression to IR:

~~~text
AND(
  EQ(payment_status, PARAM_1),
  GTE(total_amount, PARAM_2)
)
~~~

The SQL generator emits:

~~~sql
SELECT o.id
FROM orders o
WHERE o.payment_status = ?
  AND o.total_amount >= ?;
~~~

Each SQL section has a source map:

| SQL output | DSL source |
|---|---|
| `o.payment_status = ?` | `order.paymentStatus is PAID` |
| `o.total_amount >= ?` | `order.total >= 500000 VND` |
| `WHERE` and `AND` | Entire `when` condition |

If the database reports incompatible data types at the `total_amount` comparison, the adapter reads the SQL offset, looks up the mapping entry, and returns a diagnostic:

~~~text
Cannot compare order total with this value.
Source: rule free-shipping, line 3
Hint: use a money literal with a currency compatible with order.total.
~~~

The user never needs to read internal SQL to locate the mistake.

### Parameter Bindings Also Need Provenance

Parameter values usually do not appear literally in SQL text; SQL contains only `?`. If the database reports an error on the second parameter, the engine needs to know which DSL literal produced that parameter.

Store a mapping:

~~~text
PARAM_1 -> source span of PAID
PARAM_2 -> source span of 500000 VND
~~~

That way, binding or conversion errors still point back to the source literal.

## 11. Tracking Provenance Across Imports, Includes, and Macro Expansion

A DSL may let authors split rules into shared files:

~~~text
import "common/customer-rules.dsl"

rule free-shipping:
  when customerIsEligible(order.customer)
  then mark order as eligible
~~~

If a function or macro is defined in an imported file, an error can involve:

- The call site in the current file.
- The definition site in the imported file.
- The parameter or argument expression passed in.

### Expansion Stacks

When macros expand, maintain an origin chain:

~~~text
Generated node
  <- macro expansion at checkout.dsl:12
  <- macro definition at common-rules.dsl:4
  <- argument expression at checkout.dsl:13
~~~

Diagnostics can highlight the call site as primary while listing the macro definition and argument as related locations. Choosing primary depends on the error: an invalid argument points to the call site; a broken macro definition points to the definition site.

### Never Flatten All Files into One Global Offset Space

Each source file should have its own `SourceId`. On import, nodes preserve their original file provenance. If the system concatenates documents into a combined document, maintain a map from combined offsets back to original files and spans.

## 12. Diagnostics Need Locations, Not Just Messages

A structured diagnostic can include:

~~~java
record Diagnostic(
    String code,
    Severity severity,
    String message,
    SourceSpan primary,
    List<RelatedLocation> related,
    List<CodeAction> fixes
) {}
~~~

Key fields:

- Stable code for tools to classify and test.
- Severity: `error`, `warning`, `information`, or `hint`.
- Message tailored for the DSL author.
- Primary span for highlighting.
- Related locations explaining origins or conflicts.
- Fix/action if a safe fix can be suggested.

Never return just stack traces or internal class names. Users need domain terms and source locations.

### Diagnostics After Optimization

An optimizer may merge multiple conditions. When an error occurs on a merged node, diagnostics should select locations contextually:

- Error from a specific field: point to that field.
- Two conflicting policies: point to one as primary and the other as related.
- Error from overall structure: point to the parent expression span.
- Error from a synthetic node: point to the rule/configuration that generated it and explain its origin.

Do not always pick the first span in the origins list. List order can shift after optimizations.

## 13. Runtime Errors and Stack Traces in Generated Code

Some DSLs compile to Java, bytecode, SQL, or another execution language. Errors may appear only at runtime.

For example, the DSL emits a Java method:

~~~java
boolean evaluate(Order order) {
    return order.getCustomer().isActive()
        && order.getTotal().compareTo(minimum) >= 0;
}
~~~

If `customer` is `null`, runtime throws a `NullPointerException` at a generated line. The DSL user needs to be directed to the `customer` path or condition, not a temporary Java file.

Implementation techniques:

- Attach source file/line metadata to generated classes if the platform supports it.
- Emit a mapping table from generated lines/offsets back to DSL spans.
- Wrap exceptions at the runtime boundary and enrich with source origins.
- For expression evaluators, retain node origins on execution frames to report positions on failure.

### Runtime Mapping Does Not Replace Domain Error Handling

A technical exception like `NullPointerException` should often translate into a domain error such as "missing customer information." The source map provides the expression location; the error adapter decides how to present the error to the user.

Never expose internal file paths, class names, or sensitive data in public error messages.

### SQL Error Positions Depend on Driver and Database

Databases may return line, column, character position, or vendor-specific error codes. Adapters must know each driver's units and conventions before consulting the source map. Never assume every database reports identical byte offsets or UTF-16 offsets.

## 14. Storing Metadata Inside Nodes vs. Side Tables

There are two common approaches.

### Metadata Directly Inside Nodes

~~~java
record CompareNode(
    Expression left,
    Operator operator,
    Expression right,
    SourceOrigin origin
) {}
~~~

Advantages:

- Easy to access when processing a node.
- Hard to forget passing metadata when constructors require it.
- Fits immutable ASTs cleanly.

Disadvantages:

- Increases memory footprint of every node.
- Couples domain/IR models to source locations.
- A node reused in multiple contexts may need multiple origins.

### Side Tables

Nodes keep stable IDs while metadata resides externally:

~~~java
Map<NodeId, SourceOrigin> origins;
~~~

Advantages:

- Decouples semantic structure from metadata.
- Allows maintaining separate tables per stage.
- Easy to strip metadata when unnecessary.

Disadvantages:

- Requires managing node identity and lifecycle.
- Cloning a node without copying/assigning mappings loses provenance.
- Node IDs must remain stable across the pipeline.

### Choosing by Lifecycle and Need

Small, immutable ASTs that always require diagnostics can carry origins directly. Large IRs or multi-pass optimizers can use side tables or dedicated source maps to curb overhead. Either way, transformation APIs must require explicit mapping rather than leaving each pass to improvise.

## 15. Source Mapping in an Optimization Pipeline

An optimizer can perform:

- Constant folding.
- Dead code elimination.
- Common subexpression elimination.
- Predicate pushdown.
- Reordering conditions.
- Flattening or combining nodes.
- Converting expressions into joins, projections, or aggregates.

Every optimization needs provenance rules.

| Transformation | Typical origin relationship | How to preserve mapping |
|---|---|---|
| Constant folding | Many nodes into one literal | Origin of the entire expression, plus related spans |
| Desugaring | One node into many nodes | All new nodes point back to the source expression |
| Predicate pushdown | Node relocated | Keep predicate's original origin, not its new position |
| Common subexpression elimination | Many nodes into one shared node | Store multiple origins |
| Dead code elimination | Node removed | May drop from runtime map while keeping in debug/explain artifacts if needed |
| Synthetic guard insertion | New node without syntax | Mark synthetic and link to the triggering cause |

### Do Not Let Optimizations Destabilize Diagnostics

If an optimizer reorders predicates by cost, node order in the IR may differ from source. Diagnostics must never use post-optimization list indices to infer original locations.

Node IDs and origins must remain independent of execution order. If a predicate is cloned across multiple branches, each clone can share the origin while having its own node ID.

### Mapping and Explain Plans

A query planner can explain:

- Which predicates were pushed down to the database.
- Which index or scan was selected.
- Which projections were pruned.
- Which conditions are evaluated at runtime.

If every plan node retains its origin, tooling can highlight the exact DSL snippet responsible for that plan step. This helps users understand why the engine picked a plan or why a specific condition makes a query slow.

## 16. Testing Source Maps and Diagnostics

Source mapping is a correctness feature of the toolchain, not merely UI polish. Test it as rigorously as the parser and optimizer.

### Basic Span Tests

- Tokens start and end at exact offsets.
- Spans never exceed source length.
- Parent spans enclose child nodes accurately.
- End-exclusive semantics are applied consistently.
- Line/column calculations match for both `LF` and `CRLF`.
- Unicode preceding an error does not shift column positions.

### Cross-Transformation Tests

- One-to-one nodes preserve origins.
- One-to-many desugaring propagates origins to all generated nodes.
- Merging multiple nodes retains all origins.
- Constant folding points back to the original expression.
- Synthetic nodes carry a cause and never fake direct spans.
- Reordering does not alter source locations.

### Source Map Composition Tests

Build fixtures spanning DSL, AST, IR, and generated SQL. Inject deliberate errors at each stage and verify the resolved final location points to the right source file and span.

### Golden Tests for Diagnostics

Example:

~~~text
policy.dsl:3:20: error TYPE_MISMATCH
  order.total >= "five hundred"
                   ^^^^^^^^^^^^^
Expected Money, found String.
~~~

Golden tests compare error code, message, file, line, column, and related locations. When parser or formatter changes break alignment, tests immediately catch shifted diagnostics.

### Property-Based Tests

With randomly generated spans and transformations, verify invariants:

- Every source span falls within its file's bounds.
- Every mapping entry references an existing `SourceId`.
- Final resolution never returns offsets outside the file.
- Composition never drops existing origins.
- Synthetic nodes always carry an explicit synthetic state.

## 17. Performance, Memory, and Metadata Lifecycles

Keeping source origins on every node can substantially increase memory usage for huge IRs. Conversely, dropping metadata too early makes explaining errors nearly impossible.

Ways to balance:

- Store integer offsets and `SourceId` instead of copying filename strings into every node.
- Store the line-start table once per source file.
- Use node IDs and side tables where appropriate.
- Collapse consecutive stage maps after each step when intermediate stage debugging is unnecessary.
- Retain full ASTs only when editors/debuggers need them; runtime artifacts can hold compact source maps.
- Free raw source text once no longer needed, while keeping URIs, checksums, and mappings required for diagnostics.
- Cap source map sizes for untrusted DSL inputs.

### Source Versions and Checksums

Offsets are meaningful only for the exact text version that was parsed. If a file changes after compilation, stale source maps point to wrong positions.

Bind source maps to:

- Source ID.
- Version or content hash.
- Parser/DSL version.
- Generated artifact version.

When asynchronous diagnostics arrive late, the editor checks the hash/version. If the document has changed, translate offsets through edit history or inform the user that the locations belong to a prior version.

### Incremental Parsing

An editor may edit only a small slice. If the parser supports incremental updates, update source spans and node identities for unchanged portions while generating fresh mappings for the edited region. Never leave stale offsets intact after earlier insertions/deletions without shifting them.

## 18. Distinguishing Source Mapping from Data Lineage

Two concepts are frequently confused:

- Source mapping answers: which location in source produced this generated code or plan step?
- Data lineage/provenance answers: which input data did this output value or record depend on?

For instance, knowing which SQL expression came from line 4 of the DSL is source mapping. Knowing which rows in the `orders` table contributed to a total-revenue report is data lineage.

A system may need both. Source mapping helps fix policies or code; data lineage explains data provenance and schema-change impacts.

Never use source spans as a substitute for runtime data lineage.

## 19. Common Implementation Mistakes

### Storing Only Line and Column on the Initial AST

When nodes are cloned, merged, or synthesized, initial line/column values cannot explain provenance. Maintain source origins and inter-stage mappings.

### Assuming Every Transformation Is One-to-One

Desugaring, folding, and optimizations routinely create one-to-many or many-to-one relationships. The mapping model must express them.

### Faking Spans for Synthetic Nodes

Assigning auto-generated nodes to line 1 or offset 0 creates misleading diagnostics. Mark them synthetic and record their cause.

### Inconsistent Offset Encodings

Byte offsets, UTF-16 code units, and code points can diverge. Unicode characters before an error misalign carets unless converted properly.

### Composing Maps by Keeping Only the First Origin

Merged nodes can originate from multiple conditions. Dropping remaining origins loses conflict context and explainability.

### Treating Generated Line Numbers as DSL Positions

Generated SQL or Java has its own line numbers. Never display them as if they belonged to the DSL file.

### Failing to Bind Source Maps to Source Versions

Editing a file after compilation causes stale offsets to highlight the wrong text.

### Failing to Test Post-Optimizer Mappings

Parser tests may pass while the optimizer drops or mutates origins. Test mappings after every key transformation and on final artifacts.

## 20. Workflow for Implementing Source Tracking

A practical workflow:

1. Standardize `SourceId` and offset/span conventions.
2. Build a `SourceManager` holding text, encoding, and line-start indices.
3. Attach spans to tokens directly in the lexer.
4. Construct ASTs with node spans and key operator/literal spans.
5. Define `SourceOrigin` supporting direct, related, and synthetic nodes.
6. Require every transformation to return an output-to-input mapping.
7. Handle one-to-one, one-to-many, many-to-one, and eliminated nodes explicitly.
8. Compose mappings across IR and optimizer passes.
9. During code generation, record mappings from output offsets back to source origins.
10. Normalize parser, type checker, database, and runtime errors into a unified diagnostic model.
11. Convert offsets to the encoding expected by each editor or driver.
12. Bind source maps to source versions and generated artifacts.
13. Write unit, golden, integration, and property-based tests for mappings.
14. Monitor diagnostic quality across real-world failure scenarios.

### Review Checklist for Every Transformation

- Which input nodes produced this output node?
- Can it have multiple source origins?
- Can new nodes be synthetic?
- By which rule is the primary location chosen?
- Which related locations must be preserved?
- Do mappings survive subsequent passes?
- If a node is eliminated, must provenance be kept for explain/debug?
- Is there a test confirming the final resolved position in the original file?

## Conclusion

Tracking source locations across transformation steps is an integral part of compiler and DSL design, not an afterthought of slapping line/column numbers onto error messages at the end of the pipeline. Identify source files consistently, standardize source spans and offset encodings, record positions from the lexer onward, and propagate origins through the AST, typed AST, IR, optimizer, and code generation. Because transformations can be one-to-one, one-to-many, many-to-one, or synthesize nodes, source maps must support multiple origins and multi-stage composition. When generated SQL or runtime code fails, the engine can trace back to the original DSL, display primary and related locations, and explain failures in domain terms. Testing mappings alongside semantics and binding source maps to exact source versions keeps diagnostics accurate across optimizations, imports, and document edits.
