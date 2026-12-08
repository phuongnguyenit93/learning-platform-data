# Transformation Tracing

## 1. Transformation Tracing in Compilers and DSLs

During compilation or interpretation of a Domain-Specific Language (DSL), a program typically passes through multiple transformation steps. Source text is parsed into a syntax tree, semantically checked, lowered into intermediate code, optimized, and finally lowered to target code or an execution plan. Each step may produce a new representation or mutate the current one.

**Transformation tracing** is the recording and linking of changes a program undergoes through the pipeline. The goal is to answer:

- Which DSL source snippet did a construct in the current representation originate from?
- Which transformation step created, modified, merged, moved, or removed that construct?
- Which data and rules drove the transformation decision?
- How does program state differ before and after that step?
- If the final output is wrong, which step altered semantics?

DSL example:

~~~text
pipeline "paid-orders" {
    source "orders.csv"
    filter status == "PAID"
    filter amount > 100
    output "paid-orders.csv"
}
~~~

A compiler might execute these steps:

1. Parse text into an AST.
2. Resolve field names `status` and `amount` against the schema.
3. Lower both `filter` statements into operations in HIR.
4. Merge both filters into a single combined condition.
5. Push the condition down to the database if supported by the backend.
6. Generate SQL or an execution plan.

Transformation tracing records the relationships across these states. If query results omit valid orders, an engineer can inspect the initial AST, HIR before and after filter merging, generated SQL, and metadata explaining predicate pushdown.

Transformation tracing relates to debugging, source mapping, provenance, logging, and compiler auditing. It can be implemented at several levels: recording lightweight events, storing IR snapshots, generating diffs between passes, or building a provenance graph per node.

## 2. What Is a Transformation?

A transformation takes a program representation or part of it, applies a rule, and produces a new result. Conceptually:

~~~text
T : Representation_before -> Representation_after
~~~

In a compiler, inputs and outputs may be AST, HIR, MIR, LIR, CFG, SSA, or bytecode. A transformation may:

- Replace a construct with a simpler equivalent construct.
- Lower high-level syntax into basic operations.
- Normalize types or expressions.
- Add new nodes or instructions.
- Merge multiple nodes into one node.
- Move operations to another location.
- Eliminate unneeded parts.
- Alter control flow or data storage layout.

Constant folding example:

~~~text
Before:
    %a = add 10, 20
    %b = multiply %a, 2

After:
    %b = 60
~~~

The transformation replaced two operations with a single constant. Tracing should record the executing pass, input instructions, output instruction, and relevant source locations.

### 2.1. Transformation Passes

A pass is a processing unit with a well-defined purpose over a representation. Examples:

- Name resolution pass.
- Type checking pass.
- AST lowering pass.
- Constant folding pass.
- Dead code elimination pass.
- Control-flow simplification pass.
- Backend lowering pass.

A pass may traverse the whole program or only part of it. It may apply one transformation once or iterate multiple transformations until reaching a fixed point.

### 2.2. Pass Pipelines

Passes are typically organized as a pipeline:

~~~text
AST
 |
 v
Resolve names
 |
 v
Check types
 |
 v
Lower to HIR
 |
 v
Optimize HIR
 |
 v
Lower to LIR
 |
 v
Generate target code
~~~

Order matters. A pass may require outputs from an earlier pass or discard details that a later pass can no longer access. Tracing captures state at each boundary.

## 3. Distinguishing Transformation Tracing from Regular Logging

Regular logging records operational events in an application—such as when the compiler starts, finishes, or hits an error. Transformation tracing focuses on relationships across program representations.

| Aspect | Regular logging | Transformation tracing |
|---|---|---|
| Goal | Record operational events and status | Explain how a program evolves across steps |
| Subjects | Process, request, timing, errors | Nodes, instructions, blocks, symbols, IR |
| Content | Message, severity, timestamp | Pass, input/output, provenance, transformation reason |
| Correlation | Typically by request or execution ID | By node ID, source span, pass ID, and lineage |
| Key question | What happened in the system? | Which construct changed, by which step, and from what origin? |

Both mechanisms complement one another. Logs note that `OptimizeHIR` took 120 ms; the transformation trace shows that pass merged two filters and eliminated an intermediate node.

Avoid dumping every IR detail into general operational logs. Transformation data can be large and warrants dedicated viewing tools, while logs keep summaries and links to traces.

## 4. Information to Record

A transformation event can contain the following fields:

| Field | Meaning |
|---|---|
| Trace ID | Identifier for the entire compilation or analysis run |
| Pass ID | Identifier for the pass or transformation step |
| Event ID | Identifier for the transformation event |
| Parent event | Preceding or parent event in the transformation chain |
| Input representation | Representation being processed |
| Output representation | Representation after processing |
| Node IDs | Involved nodes or instructions |
| Source spans | Locations in the DSL source |
| Rule name | Name of the transformation rule |
| Reason | Justification or applicability condition |
| Timestamp/duration | Time and elapsed duration |
| Compiler version | Compiler and pass versions |
| Configuration | Optimization settings or options affecting output |
| Diagnostics | Emitted warnings or errors |

Not every trace needs every field. A lightweight trace might record only pass, duration, node counts before/after, and rule code. A trace for investigating compiler bugs may require detailed snapshots or diffs.

### 4.1. Stable Identifiers

To link a node across multiple steps, an identification scheme is needed. Options include:

- Internal node IDs within a single compilation.
- Symbol IDs for declarations and references.
- Instruction IDs in IR.
- Source spans combined with node kind and context.
- Lineage IDs representing post-transformation node provenance.

A source span is not a unique identifier. Two nodes can draw from the same source snippet, and a synthesized node can originate from multiple snippets. Thus, dedicated IDs paired with source metadata are normally needed.

### 4.2. Per-Compilation Identifiers

Node IDs that only need uniqueness within one compilation can be assigned sequentially or via an ID allocator. To compare across compilations, use deterministic structural or provenance-based IDs. Never assume temporary IDs from two separate compilations denote the same node simply because their numbers match.

## 5. Tracing Across Representation Layers

A DSL compiler can have multiple layers. Each layer holds different kinds of information, so tracing must follow transitions between them.

### 5.1. From Source Text to AST

The parser turns tokens into AST nodes. Tracing at this layer can record:

- Source file and node source span.
- Created node kind.
- Tokens or parser rule that produced the node.
- Child nodes attached to parent nodes.
- Diagnostics when part of the source fails to parse.

For example:

~~~text
Source:
    amount > 100

AST:
    GreaterThan
    ├── NameReference("amount")
    └── NumberLiteral(100)
~~~

The `GreaterThan` AST node can carry a source span covering the full expression, while `NameReference` and `NumberLiteral` carry their own spans.

### 5.2. From AST to Semantic Representation

Name resolution and type checking attach symbols, types, or domain metadata to the AST or a side table.

For example:

~~~text
NameReference("amount")
    symbolId = field:orders.amount
    type = Decimal
    source = orders.dsl:4:12-4:18
~~~

The trace can record which field `amount` resolved to and which schema version was used. This matters when a DSL uses multiple data sources or evolving schemas.

### 5.3. From AST to HIR

Lowering converts a DSL statement into a domain-level operation:

~~~text
AST:
    Filter(amount > 100)

HIR:
    FilterRows(
        input = %orders,
        predicate = GreaterThan(Field(%row, "amount"), Constant(100))
    )
~~~

Tracing must maintain links between AST nodes and HIR operations. If one AST node produces multiple HIR operations, the relation is one-to-many. If multiple AST nodes merge, the relation can be many-to-one.

### 5.4. From HIR to LIR or CFG

A domain operation can decompose into multiple instructions:

~~~text
HIR:
    FilterRows(%orders, amount > 100)

LIR:
    %row = iterator_next %orders
    %amount = load_field %row, "amount"
    %keep = greater_than %amount, 100
    branch_if %keep, keep_row, next_row
~~~

The trace should link newly emitted instructions back to the HIR operation that spawned them. If an operation lowers into a multi-block CFG, record node groups or lineage groups.

### 5.5. From IR to Target Code

Backends can generate SQL, Java, bytecode, or execution plans. Source maps link output back to IR and DSL. Tracing must preserve the provenance chain across lowering stages so users can trace from target code back to source expressions.

## 6. Source Mapping and Provenance

Source mapping answers which location in the source corresponds to a current node or code snippet. Provenance is broader: it describes which input pieces formed a representation element and through which transformations.

### 6.1. Source Spans

A source span typically includes:

- File or document ID.
- Start and end offsets.
- Line and column for display.
- Optionally source version or content hash.

For example:

~~~text
source = orders.dsl
startOffset = 142
endOffset = 157
line = 4
column = 12
~~~

Offsets index positions in the source text. Whether offsets count bytes, UTF-16 code units, or Unicode code points must be consistent across parser, IDE, and diagnostic reporters.

### 6.2. One Source Producing Multiple Nodes

A single DSL statement can produce multiple IR nodes:

~~~text
filter amount > 100
~~~

This may generate instructions to read a field, load a constant, compare, and branch. All can reference the `filter` statement's source span while retaining distinct node IDs.

### 6.3. Multiple Sources Producing One Node

When the compiler merges:

~~~text
filter status == "PAID"
filter amount > 100
~~~

into:

~~~text
filter status == "PAID" and amount > 100
~~~

the resulting node carries provenance from both source expressions. Do not attach only the first or last line's span if full origin explanation is needed.

### 6.4. Synthetic Origins

Compilers sometimes create nodes without a direct source snippet, such as:

- Phi nodes in SSA.
- Temporary variables created during lowering.
- Runtime guards.
- Auto-inserted cleanup instructions.
- Compiler-inserted null or overflow checks.

These nodes can be marked `synthetic` and linked to the source node that triggered their creation or the pass that emitted them.

### 6.5. Provenance Graphs

Provenance can be modeled as a graph:

~~~text
Source node A ----\
                   \
                    > Transformed node C
                   /
Source node B ----/
~~~

Edges can carry labels such as `derived-from`, `lowered-from`, `merged-from`, `split-from`, or `replaced-by`. Graphs enable tracing backward from a node to multiple source nodes and forward from a source node to generated outputs.

## 7. Snapshots, Diffs, and Event Traces

There are three common ways to store transformation state. They can be combined within the same system.

### 7.1. Snapshots

A snapshot stores the entire representation at a point in time:

~~~text
Snapshot 0: AST after parsing
Snapshot 1: AST after name resolution
Snapshot 2: HIR before optimization
Snapshot 3: HIR after optimization
Snapshot 4: LIR after lowering
~~~

Pros:

- Can reopen states independently.
- Easy to compare visually across steps.
- Valuable when reproducing bugs or sharing artifacts with compiler teams.

Cons:

- High memory and storage cost.
- Large programs produce huge snapshots.
- Requires serialization formats and versioning.

### 7.2. Diffs

Diffs record only what changed between two states:

~~~text
Before:
    Filter A
    Filter B

After:
    Filter Combined

Changes:
    removed: Filter A
    removed: Filter B
    added: Filter Combined
    rule: MergeAdjacentFilters
~~~

Diffs are often more compact than full snapshots and highlight modifications clearly. However, reconstructing an intermediate state requires a baseline snapshot plus an unbroken sequence of ordered diffs.

### 7.3. Event Traces

Event traces record individual actions:

~~~text
pass.started: MergeFilters
node.visited: filter-12
node.visited: filter-13
transform.applied: MergeAdjacentFilters
node.created: filter-27
node.removed: filter-12
node.removed: filter-13
pass.completed: MergeFilters
~~~

Event traces capture operational history and explain why the current output exists. However, events must contain enough info to correlate nodes and states; free-form log messages make reconstructing relationships difficult.

### 7.4. Choosing a Storage Strategy

| Strategy | Best suited when | Primary cost |
|---|---|---|
| Full snapshots | Debugging a specific program, needing standalone state replay | High storage volume |
| Inter-pass diffs | Inspecting changes while saving space | Requires baseline state and complete diff chain |
| Event trace | Needing action history and per-rule rationale | Designing event schemas and correlations |
| Hybrid | Large systems balancing detail and size | Managing multiple artifact formats |

A hybrid strategy can capture snapshots at major pass boundaries, diffs across optimization passes, and fine-grained events when debug mode is enabled.

## 8. Tracing Passes and the Pass Manager

The pass manager orchestrates transformation steps, execution order, applicability conditions, and auxiliary analyses. It is the natural integration point for tracing.

### 8.1. Pass Identity

Every pass should have a stable name and version or build identifier. For example:

~~~text
pass.name = "ConstantFolding"
pass.version = "3"
pass.instance = 18
~~~

Stable names let teams compare traces across runs. Versions or build IDs distinguish behavior across compiler releases.

### 8.2. Pass Inputs and Outputs

At a summary level, the manager can record:

- Input IR kind.
- Block, node, or instruction count before the pass.
- Output IR kind.
- Block, node, or instruction count after the pass.
- Execution duration.
- Number of applied edits.
- Success or error status.

These metrics highlight passes that unexpectedly inflate IR size or consume excessive time.

### 8.3. Pass Dependencies

A pass may rely on previously computed analyses, such as a dominator tree or alias analysis. If a pass mutates the CFG, stale analysis results may become invalid.

Traces can record:

- Which analyses were used.
- Which analyses were updated.
- Which analyses were invalidated.
- Which passes must re-run.

This helps when optimization decisions depend on cached analysis data.

### 8.4. Fixed-Point Iterative Passes

Some pass managers run a group of passes repeatedly until no changes occur or a limit is reached:

~~~text
repeat:
    changed = false
    changed |= constantFold()
    changed |= simplifyBranches()
    changed |= eliminateDeadCode()
until not changed or iterationLimit
~~~

The trace should log iteration count, which passes made edits, and the termination reason. Stopping at `iterationLimit` differs significantly from reaching a fixed point.

### 8.5. Failed Passes

If a pass detects invalid IR or throws an exception, the trace should capture:

- The running pass.
- Input IR or closest snapshot.
- Related diagnostics and locations.
- Previously completed passes.
- Whether the compiler aborts compilation or continues per policy.

Never record a failed pass as a successful transformation merely because it produced partial temporary output.

## 9. Tracing Specific Transformations

A detailed transformation event can be modeled as:

~~~text
TransformationEvent {
    eventId
    traceId
    passId
    rule
    inputNodeIds[]
    outputNodeIds[]
    sourceOrigins[]
    reason
    beforeHash
    afterHash
}
~~~

This is a conceptual structure; actual fields vary by system.

### 9.1. One-to-One

One node is replaced by another node:

~~~text
Before: Add(x, 0)
After:  x
Rule:   AddZero
~~~

The output node can inherit provenance from the `Add` node and child `x`, while the event records that the constant `0` was dropped.

### 9.2. One-to-Many

A high-level node is decomposed:

~~~text
Before: ForEach(items, body)

After:
    iterator = create_iterator(items)
    loop_header:
        item = iterator_next(iterator)
        ...
~~~

A single AST node can spawn multiple blocks and instructions. The trace must record the list of output node IDs and `derived-from` links.

### 9.3. Many-to-One

Multiple nodes are merged:

~~~text
Before:
    Filter(A)
    Filter(B)

After:
    Filter(And(A, B))
~~~

The new node derives provenance from both input filters and their subexpressions.

### 9.4. Many-to-Many

An optimization may restructure an entire CFG region, removing several blocks and creating new ones. A simple node-pair link cannot capture this. Use group IDs, region IDs, or transformation graphs to link input regions to output regions.

### 9.5. Node Removal

When a node is deleted, the trace should still record that it existed and why it was removed:

~~~text
removedNode = instruction-42
reason = "result is unused and instruction is pure"
pass = DeadCodeElimination
~~~

Without removal events, a vanishing node is easily mistaken for an AST construction or serialization bug.

## 10. Data-Flow and Control-Flow Tracing

Compiler transformations often affect both data flow and control flow.

### 10.1. Data-Flow Lineage

Data-flow lineage describes which values produced a given value:

~~~text
price ----\
           > multiply ----\
quantity -/                \
                            > subtract -> total
discount -----------------/
~~~

If a final value is wrong, lineage traces back to the offending operand or calculation.

In IR, these links can come from def-use chains, use-def chains, or dedicated metadata. When an optimizer replaces a value, update lineage so it does not point to an eliminated definition without a replacement link.

### 10.2. Control-Flow Lineage

Control-flow lineage explains why a block can execute or why a branch was eliminated:

- Which DSL expression produced the branch condition?
- Which optimization proved a condition always true or false?
- Which blocks became unreachable?
- Which edges were dropped and which blocks merged?

This helps when a branch the user expected to execute never runs.

### 10.3. Def-Use Chains After Transformation

In SSA, every value has a single definition. Tracing can connect:

- Definition instructions.
- Use instructions.
- Merging phi nodes.
- Transformations that substituted values.

When constant propagation replaces a value with a constant, the trace records which uses were updated and which old definitions became dead.

### 10.4. Memory and Side Effects

Not all data relationships are pure computations. Loads, stores, I/O, service calls, or state updates introduce side effects.

Traces should distinguish:

- Purely computed values.
- Reads of mutable state.
- Writes or side effects.
- Observable exceptions or errors.

This distinction explains why the optimizer was or was not permitted to move, merge, or eliminate an instruction.

## 11. Example: Tracing Constant Folding

Consider the DSL:

~~~text
let limit = 10 * 2
filter amount > limit
~~~

### 11.1. AST After Parsing

~~~text
VariableDeclaration("limit")
└── Multiply
    ├── Number(10)
    └── Number(2)

Filter
└── GreaterThan
    ├── NameReference("amount")
    └── NameReference("limit")
~~~

### 11.2. After Name Resolution

The reference `limit` resolves to the `limit` declaration. `amount` resolves to a field in the source schema. The type checker verifies that multiplication and comparison types are compatible.

### 11.3. HIR Before Optimization

~~~text
%a = constant 10
%b = constant 2
%limit = multiply %a, %b
%amount = load_field "amount"
%condition = greater_than %amount, %limit
filter_rows where %condition
~~~

### 11.4. Constant Folding Event

~~~text
pass = ConstantFolding
rule = FoldMultiplyConstants
inputs = [%a, %b, %limit]
output = [%limit]
reason = "both operands are compile-time constants"
replacement = constant 20
~~~

### 11.5. HIR After Optimization

~~~text
%limit = constant 20
%amount = load_field "amount"
%condition = greater_than %amount, %limit
filter_rows where %condition
~~~

The trace links the value `20` back to the source expression `10 * 2`. Inspecting the final IR still allows navigating back to the original expression and seeing that `ConstantFolding` performed the substitution.

## 12. Example: Tracing Filter Merging and Predicate Pushdown

DSL source:

~~~text
pipeline "paid-large-orders" {
    source "orders"
    filter status == "PAID"
    filter amount > 100
    output "result"
}
~~~

HIR before optimization:

~~~text
%orders = read_table("orders")
%paid = filter_rows %orders where status == "PAID"
%large = filter_rows %paid where amount > 100
write_table %large to "result"
~~~

### 12.1. Merging Two Filters

After transformation:

~~~text
%orders = read_table("orders")
%selected = filter_rows %orders
    where status == "PAID" AND amount > 100
write_table %selected to "result"
~~~

The trace should record both input filter nodes, the output filter node, source origins of both predicates, and the `MergeAdjacentFilters` rule.

### 12.2. Pushing Conditions Down to the Source

If the backend supports SQL, HIR can lower to:

~~~sql
SELECT *
FROM orders
WHERE status = 'PAID' AND amount > 100
~~~

The trace must record the backend and capability used, while linking the SQL snippet to both source predicates.

### 12.3. Safety Conditions

Merging or pushing down filters is not always safe. Check:

- Are the expressions pure and deterministic?
- Is there any observable evaluation order or exception?
- Are null and data types handled identically?
- Does the database share the DSL's comparison semantics?
- Are there custom functions or locale-specific collations?

The trace can record the applied rule and verified conditions. If skipped, a verbose explain mode can record the rejection reason so developers understand optimizer choices.

## 13. Tracing Optimization Decisions

Knowing a transformation occurred is sometimes not enough. Engineers also need to know why the optimizer chose or declined a transformation.

### 13.1. Applied Transformations

When applied, record:

- Rule name.
- Involved nodes or regions.
- Satisfied applicability conditions.
- Structural changes.
- Estimated before/after cost if available.

### 13.2. Rejected Transformations

When declined, record the reason:

~~~text
optimization = PredicatePushdown
status = rejected
reason = "backend comparison semantics are not equivalent for this expression"
source = orders.dsl:4:12-4:30
~~~

This explains why an expected optimization did not trigger. Avoid logging every failed attempt by default if volume is huge; enable detailed explain mode when investigating.

### 13.3. Cost Models

Some optimizers use cost models to compare plans:

- Estimated row counts.
- Data sizes.
- I/O cost.
- CPU cost.
- Data transfer counts.
- Expected latency.

Traces can capture input statistics and cost estimates across candidate plans. Because these are estimates rather than runtime measurements, label `estimated` vs. `actual` clearly to prevent confusion.

### 13.4. Explain Plans

An explain plan presents an optimization plan or decision in human-readable form. It may show:

- Operation tree.
- Step ordering.
- Filter predicates.
- Data sources.
- Cost estimates.
- Transforming passes or rules.

An explain plan can be rendered from a transformation trace, though the two are distinct. Traces store full history and provenance links; explain plans typically focus on the current plan or selection rationale.

## 14. Tracing in Multi-Backend Compiler Environments

A DSL may target multiple backends, such as SQL, Java, or VM bytecode. Each backend transforms HIR differently.

~~~text
                  HIR
                /  |  \
               v   v   v
             SQL  Java  VM
               \   |   /
                execution
~~~

Tracing must separate:

- Common transformations prior to backend selection.
- Backend-specific transformations.
- Backend capabilities and settings.
- Source mappings from each output back to the DSL.

If two backends yield different results, traces allow comparing their specific lowerings. Both start from the same HIR, yet the SQL backend uses database comparisons while the Java backend uses runtime comparisons; semantic discrepancies must be pinpointed.

### 14.1. Backend-Specific Passes

Each backend may run dedicated passes:

- SQL: predicate pushdown, join reordering, projection pruning.
- Java: method inlining, boxing elimination, runtime API selection.
- VM: instruction selection, constant pool layout, jump optimization.

Pass IDs should include namespaces or backend metadata to prevent confusion between similarly named passes.

### 14.2. Comparing Backends

To compare fairly, hold constant:

- DSL and schema versions.
- Input data or snapshot.
- Common compiler configuration.
- Domain function semantics.

Then compare results, diagnostics, and side effects. Structural traces help explain divergences, though they do not replace behavioral equivalence tests.

## 15. Transformation Tracing in IDEs and Developer Tooling

Transformation traces can power interactive tooling features:

### 15.1. Navigating from DSL to IR

Users select an expression in the editor and view IR nodes generated from it. This helps when a high-level DSL statement lowers into many operations.

### 15.2. Navigating from IR Back to Source

Compiler developers select an instruction in an IR viewer and jump to its source span. For synthetic instructions, the IDE can show the generating pass and related source nodes.

### 15.3. Before-and-After Comparison

A diff viewer can highlight:

- Added nodes.
- Deleted nodes.
- Replaced nodes.
- Moved nodes.
- Modified attributes or types.

For graph representations, diffing may need to match nodes by ID or lineage rather than sequential text lines.

### 15.4. Explain at Cursor

When a user selects an operation in a plan, the tool can answer:

- Which statement originated this operation?
- Which pass created it?
- Why was it kept?
- Were any optimizations rejected?

### 15.5. Incremental Compilation

In IDEs, editing a snippet invalidates only part of the AST or IR. Traces should record compilation version along with which pieces were reused vs. recomputed. This explains why a node came from cache versus fresh analysis.

## 16. Determinism and Reproducibility

A trace useful for investigation needs enough context to reproduce the transformation.

### 16.1. Compiler Version

Pass algorithms change across releases. Record the compiler version or build ID.

### 16.2. Configuration

Options such as optimization level, target architecture, feature flags, and backend capabilities alter pipelines. Traces must save options affecting output.

### 16.3. Input Identity

If DSL sources or schemas change, the same compile command yields different results. Content hashes or version IDs of inputs can be logged, while avoiding logging sensitive contents.

### 16.4. External Metadata

Database schemas, plugin versions, environment profiles, or service metadata can affect lowering. If loaded dynamically, record versions or snapshot references in the trace.

### 16.5. Non-Deterministic Passes

Systems using parallel compilation, randomization, or heuristics may emit different orderings or plans across runs. If reproducibility is required, record seeds, pass orderings, or relevant non-deterministic factors.

### 16.6. State Hashing

Hashing representations before and after a pass helps identify states and detect artifact mutations:

~~~text
beforeHash = sha256(serializedInput)
afterHash = sha256(serializedOutput)
~~~

Hashes are useful only when serialization is deterministic or canonicalized. If map iteration order or unstable metadata varies, identical logical IR produces different hashes.

## 17. Performance and Storage Overhead of Transformation Traces

Recording every node across every pass can slow the compiler and produce massive data. Systems need configurable trace levels.

### 17.1. Summary Level

Record only:

- Pass start/end.
- Elapsed time.
- Node or instruction counts before/after.
- Status and diagnostics.

This level suits routine compiler performance monitoring.

### 17.2. Diff Level

Record added, removed, and modified nodes alongside source lineage. Well suited for investigating specific programs.

### 17.3. Snapshot Level

Save full IR before/after selected passes. Suited for miscompilations or hard-to-reproduce bugs.

### 17.4. Sampling and Limits

Options include:

- Enabling detailed tracing only for a specific compilation ID.
- Sampling a percentage of compilations.
- Recording only passes exceeding time or edit thresholds.
- Capping artifact size.
- Truncating payloads while keeping metadata noting the trace was truncated.

Never silently drop events in a way that makes a trace look complete. If truncated, mark dropped events or truncated artifacts explicitly.

### 17.5. Avoiding Altering Compiler Behavior

Instrumentation must observe state without changing transformation order or outcomes. Serializing IR, calling loggers, or taking snapshots must not mutate nodes, re-trigger semantic actions, or alter pass caches.

## 18. Security and Privacy

IR and traces can expose sensitive information:

- Configuration literals.
- Internal file paths.
- Table or schema names.
- Endpoints and resource names.
- Constants embedded in programs.
- User information or sample data.

Principles:

1. Enable detailed tracing only for authorized users or groups.
2. Mask or strip secrets and credentials.
3. Enforce retention limits on stored snapshots.
4. Control download and sharing permissions for trace artifacts.
5. Avoid embedding full input data when schema or IDs suffice.
6. Flag redacted content so readers understand trace limitations.
7. Ensure trace IDs contain no sensitive identifying information.

Debugging traces must never become an uncontrolled shadow copy of all sensitive data processed by the compiler.

## 19. Implementing Transformation Tracing in Java

A clean design can define pass interfaces and a listener receiving before/after transformation events.

### 19.1. Event Model

~~~java
import java.time.Duration;
import java.util.List;

record TransformationEvent(
    String traceId,
    String passName,
    String ruleName,
    List<String> inputNodeIds,
    List<String> outputNodeIds,
    List<String> sourceOrigins,
    String reason,
    Duration duration
) {
}
~~~

This model is illustrative. Production systems may use strongly typed IDs, structured source spans, and timestamps.

### 19.2. Listener

~~~java
interface TransformationTraceListener {
    void onTransformation(TransformationEvent event);
}
~~~

Passes invoke the listener once results are determined. The listener can append events to buffers, files, or observability backends. Define whether listener errors abort compilation; in most systems, instrumentation failures should not silently alter compiler semantics.

### 19.3. Traced Pass

~~~java
final class ConstantFoldingPass {
    private final TransformationTraceListener listener;

    ConstantFoldingPass(TransformationTraceListener listener) {
        this.listener = listener;
    }

    IrModule run(IrModule input) {
        long started = System.nanoTime();

        IrModule output = foldConstants(input);

        long elapsed = System.nanoTime() - started;
        listener.onTransformation(new TransformationEvent(
            "compile-123",
            "ConstantFolding",
            "FoldConstantExpression",
            List.of("node-10", "node-11"),
            List.of("node-20"),
            List.of("orders.dsl:4:12-4:20"),
            "Both operands are constants",
            Duration.ofNanos(elapsed)
        ));

        return output;
    }

    private IrModule foldConstants(IrModule input) {
        // Transformation implementation omitted.
        return input;
    }
}
~~~

`IrModule` and node IDs are illustrative. The example highlights the listener hook point. A production pass should emit events driven by actual edits rather than hardcoded IDs or reasons.

### 19.4. Buffering and Asynchronous Writing

Writing every event synchronously to disk or network can severely slow compilation. Buffer per compilation and flush in batches, while ensuring:

- Bounded buffer capacity.
- Clear backpressure/drop policy when full.
- Ordering guarantees where required.
- Flushing on compilation completion or failure.
- Recording dropped-event counts if any occur.

### 19.5. Immutable Snapshots

When saving snapshots, use immutable representations or independent copies. Never retain a reference to mutable IR and serialize it later after subsequent passes mutate it; otherwise the snapshot reflects later state instead of the state at event time.

## 20. Investigating Compiler Bugs with Transformation Traces

A miscompilation happens when a compiled or optimized program deviates from source semantics. Traces narrow down where divergence occurred.

Investigation workflow:

1. Collect DSL source, compiler version, configuration, and reproduction inputs.
2. Reproduce compilation with appropriate tracing enabled.
3. Pinpoint the wrong output or behavior.
4. Locate the last pass that substantially changed state before wrong behavior appeared.
5. Diff IR before and after that pass.
6. Inspect rule applicability conditions and metadata used.
7. Trace source origins of modified nodes.
8. Construct a minimal reproducer.
9. Cross-check against a reference interpreter or alternative backend if available.
10. Verify the fix preserves expected behavior without breaking related cases.

### 20.1. Binary Search Across Pass Boundaries

Given snapshots at multiple boundaries, locate the first pass introducing bad state by checking the midpoint of the pipeline. This resembles binary search over pass order, provided you have a criterion to tell whether an intermediate IR is already wrong.

### 20.2. Pass Isolation

Run the compiler with a suspect pass disabled, or run the suspect pass in isolation on saved IR. If the bug disappears when disabling a pass, that is useful evidence, though inconclusive alone: earlier or later passes may rely on that pass's ordering or invariants.

### 20.3. Minimal Reproducer

Shrinking the DSL to the smallest program that still reproduces the bug simplifies analyzing rules and transformation conditions. Trace lineage helps identify relevant source segments, though reduction must preserve the bug-triggering condition.

### 20.4. Comparing Pre- and Post-Optimization Results

Run the same program unoptimized and optimized, comparing outputs, errors, and side effects. If behavior diverges only when a pass group is enabled, isolate the specific pass. Control inputs and environment so data changes are not mistaken for compiler bugs.

## 21. Tracing in Incremental Compilers

Incremental compilers reprocess only impacted portions after source edits. Transformation traces must distinguish freshly computed results from reused results.

Suppose a user changes:

~~~text
filter amount > 100
~~~

to:

~~~text
filter amount > 200
~~~

The compiler may:

- Re-parse the edited line.
- Re-resolve the affected expression.
- Invalidate dependent HIR nodes.
- Keep IR of independent pipelines unchanged.
- Re-run the optimizer on the affected region.

Traces can log cache hits, cache invalidations, reused nodes, and newly created nodes.

### 21.1. Dependency Graphs

To determine what needs recomputation, the compiler can track dependencies across:

- Source files.
- Declarations.
- Symbols.
- Types.
- IR nodes.
- Pass results.
- External schemas or metadata.

When an input changes, dependent nodes are marked stale for recomputation.

### 21.2. Cache Keys

Cache keys should include every factor affecting output:

- Source content or hash.
- Compiler/pass versions.
- Relevant configuration.
- Schema version.
- Backend and target.
- Dependency IDs.

Omitting any factor risks reusing stale cached results.

### 21.3. Tracing Reused Results

When a node comes from cache, log its original creation provenance or cache artifact ID so investigators know it was not generated during the current compilation.

## 22. Criteria for Evaluating a Tracing System

A useful tracing system balances explainability against overhead.

| Criterion | Question to answer |
|---|---|
| Coverage | Are key passes and edits recorded? |
| Provenance | Can nodes trace back to source? |
| Identity | Do nodes and events have clear IDs? |
| Ordering | Is transformation order unambiguous? |
| Reproducibility | Are affecting versions and configs captured? |
| Fidelity | Do snapshots or diffs reflect state accurately at capture time? |
| Performance | Is tracing overhead controllable? |
| Privacy | Do traces protect sensitive data? |
| Usability | Can engineers find and understand changes? |
| Failure handling | Are missing or truncated traces clearly indicated? |

Not every environment needs node-level tracing. A configuration DSL may need only diagnostics and explain plans, whereas a complex optimizing compiler may need event lineage and per-pass snapshots.

## 23. Common Mistakes

### 23.1. Saving Only the Final IR

Final IR shows what reached the backend, not why it got that shape. Investigating transformation bugs requires traces at key boundaries or pass replay capability.

### 23.2. Logging Only Pass Names and Durations

Timing helps profiling, yet cannot explain which nodes changed. Include node IDs, edit counts, rule names, and provenance when debugging.

### 23.3. Using Source Spans as Unique IDs

One source snippet can spawn multiple nodes, and one node can merge multiple snippets. Use dedicated node IDs and lineage modeling.

### 23.4. Failing to Record Deleted Nodes

Nodes disappearing without removal events look like lowering or serialization bugs. Log removal rationales at an appropriate trace level.

### 23.5. Capturing Mutable Snapshots

If a snapshot holds references to IR objects mutated later, saved data reflects future state instead of snapshot time. Copy immutably or serialize immediately.

### 23.6. Omitting Versions and Configuration

Traces missing compiler versions, schema versions, or optimization flags cannot reproduce runs. Save metadata sufficient to identify the transformation environment.

### 23.7. Letting Tracing Mutate Compiler Behavior

Instrumentation can introduce side effects, alter orderings, or create race conditions if carelessly designed. Tracing must observe passively with explicit concurrency rules.

### 23.8. Recording Too Much Data

Snapshotting every node in every pass bloats memory and slows builds. Use trace levels, sampling, limits, and on-demand artifact persistence.

### 23.9. Failing to Mark Incomplete Traces

If buffers overflow or a pass lacks tracing support, users must see that the trace is incomplete. Never present a trace with missing events as full history.

### 23.10. Confusing Tracing with Correctness Proofs

Traces explain what the compiler did, yet do not prove a transformation preserves semantics. Correctness relies on specifications, verifiers, tests, and appropriate proof methods.

## 24. Process for Designing Transformation Tracing

When adding tracing to a DSL compiler, follow these steps:

1. **Identify questions to answer:** debugging miscompilations, explaining optimizations, profiling, or provenance auditing?
2. **Select observation boundaries:** AST, HIR, LIR, passes, or backends.
3. **Define IDs:** trace IDs, pass IDs, node IDs, event IDs, and lineage IDs.
4. **Define source provenance:** how source spans and one-to-many/many-to-one links attach.
5. **Choose storage formats:** snapshots, diffs, events, or hybrid.
6. **Integrate with the pass manager:** log inputs/outputs, timings, statuses, and analysis invalidations.
7. **Emit rule-level events:** record input nodes, output nodes, and rationale where needed.
8. **Maintain consistency:** immutable snapshots, event ordering, and instrumentation error handling.
9. **Add inspection tooling:** diffs, lineage graphs, explain views, and source navigation.
10. **Set limits:** sampling, buffers, size caps, and retention.
11. **Protect data:** redaction, access control, and sharing restrictions.
12. **Include reproducibility metadata:** compiler version, config, schema, and input identity.
13. **Validate with real scenarios:** apply an observable optimization and confirm the trace explains the change.

Implementation depth should match needs. Starting with pass-level metadata and source mappings is usually far simpler than building a full lineage graph on day one.

## 25. Self-Check Questions

1. What is transformation tracing and how does it help in DSL compilers?
2. Distinguish transformation tracing from regular operational logging.
3. What fields should a transformation event store?
4. Why are source spans insufficient as unique node identifiers?
5. Compare snapshots, diffs, and event traces; state pros and cons of each.
6. When do one-to-one, one-to-many, and many-to-one provenance relationships arise?
7. What information can the pass manager contribute to transformation traces?
8. How do data-flow lineage and control-flow lineage differ?
9. Describe the trace for constant folding the expression `10 * 2`.
10. Why should an optimizer record both applied decisions and rejected transformation reasons?
11. How should source mapping be maintained when one HIR node lowers into multiple instructions?
12. What factors should multi-backend compilers compare using traces?
13. Which metadata helps reproduce a compilation run?
14. How can detailed tracing impact performance and storage? Describe ways to bound overhead.
15. Why must snapshots of mutable IR be copied or serialized immediately?
16. Propose how to use transformation traces to investigate a miscompilation caused by dead code elimination.
