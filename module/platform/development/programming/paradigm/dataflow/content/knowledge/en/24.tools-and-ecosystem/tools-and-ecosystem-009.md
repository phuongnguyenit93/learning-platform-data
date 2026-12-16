# Spreadsheets as an Example of Dependencies and Recalculation

Spreadsheets are an intuitive, familiar example of dataflow programming. Users enter data into cells, write formulas referencing other cells, and receive results that recalculate whenever source data changes. Each cell containing a formula can be viewed as a computation; references inside formulas establish dependency relationships between computations.

For example, cell D2 contains a formula multiplying the quantity in B2 by the unit price in C2. Cell E2 computes tax based on D2, while F2 adds the merchandise amount and tax. When B2 changes, the results in D2, E2, and F2 must be updated. Users do not manually locate and rerun each formula in the right order; the spreadsheet application tracks dependencies and coordinates recalculation.

This model illustrates core dataflow concepts: values flow through computations, the dependency graph governs execution order, upstream changes invalidate downstream values, and only affected parts need recomputation in many cases.

This lesson belongs to the **Tools and Ecosystem** chapter of the DATAFLOW_PROGRAMMING module. The focus is on understanding spreadsheets as dataflow graphs, how formulas create dependencies, how applications determine the recalculation region, and what limitations to keep in mind when using spreadsheets as a mental model for larger dataflow systems.

## 1. From Data Cells to Computations

A spreadsheet typically has three kinds of cells:

- **Input cells:** hold user-entered values or imported source data, such as quantity, unit price, or transaction date.
- **Formula cells:** contain expressions computed from values in other cells.
- **Result cells:** display values produced by formulas, which can in turn feed further formulas.

Example order spreadsheet:

| Cell | Content | Role |
|---|---|---|
| A2 | SKU-01 | Product code |
| B2 | 3 | Quantity |
| C2 | 120000 | Unit price |
| D2 | =B2*C2 | Line amount |
| E2 | =D2*10% | Tax |
| F2 | =D2+E2 | Total payable |

B2 and C2 are data sources. D2 is a multiplication. E2 depends on D2. F2 depends on both D2 and E2. A formula does not merely describe a number; it describes how a result is derived from its dependencies.

When B2 changes from 3 to 4, D2 must be recalculated. Because E2 and F2 use D2, they must also be updated. A2 is not on the dependency path of these formulas, so changing A2 does not require recalculating D2, E2, or F2.

## 2. Formulas Create Dependency Edges

A formula referencing another cell creates a dependency relationship. If D2 contains a formula multiplying B2 by C2, we have two edges from B2 and C2 into D2.

Convention in this lesson:
- A node is a cell or computation.
- An edge is directed from a dependency toward the node that uses that dependency.
- A downstream node can be evaluated only when its required upstream values are ready.

~~~mermaid
flowchart LR
    B["B2: quantity"] --> D["D2: amount"]
    C["C2: unit price"] --> D
    D --> E["E2: tax"]
    D --> F["F2: total"]
    E --> F
~~~

The graph shows that D2 has two dependencies, E2 has one dependency, and F2 has two dependencies. A change to B2 propagates along the edges to D2, E2, and F2.

Edge direction matters. The formula in F2 references D2 and E2, so F2 depends on them. When building the graph, do not reverse edge direction merely because the formula is written in the downstream cell.

## 3. The Dependency Graph Differs from Row-and-Column Layout

A cell's position on screen does not dictate calculation order. A formula in row 100 can depend on a cell in row 2; a cell on another sheet can be a dependency of the current cell. Formulas can reference horizontally, vertically, or across multiple sheets.

Examples:
- Total revenue on a Summary sheet depends on a data range in a Sales sheet.
- An exchange rate on a Config sheet is used by many currency conversion formulas.
- A product lookup table supplies unit prices for many order lines.
- An aggregate cell can depend on an entire range, such as `SUM(B2:B100)`.

Therefore, viewing a spreadsheet solely as a two-dimensional grid is insufficient. When analyzing dataflow, shift attention from cell coordinates to formula references. The dependency graph reflects actual computational relationships, whereas the row/column grid is merely the presentation and addressing layout.

## 4. Complete Example: An Order Pricing Spreadsheet

Suppose each order line has quantity, unit price, discount rate, gross amount, discount, net amount, tax, and total payable:

| Column | Name | Formula or Data in Row 2 |
|---|---|---|
| A | SKU | SKU-01 |
| B | Quantity | 3 |
| C | Unit price | 120000 |
| D | Discount rate | 5% |
| E | Gross amount | =B2*C2 |
| F | Discount | =E2*D2 |
| G | Net amount | =E2-F2 |
| H | Tax | =G2*10% |
| I | Payable | =G2+H2 |

Dependency graph:

~~~mermaid
flowchart TD
    B["B2 Quantity"] --> E["E2 Gross"]
    C["C2 Unit price"] --> E
    E --> F["F2 Discount"]
    D["D2 Discount rate"] --> F
    E --> G["G2 Net"]
    F --> G
    G --> H["H2 Tax"]
    G --> I["I2 Payable"]
    H --> I
~~~

If quantity B2 changes, downstream nodes in the graph may all be affected. If only the SKU name in A2 changes and no formula references A2, monetary calculations do not need to rerun. This is the difference between updating displayed data and updating an actual dependency.

The example also shows that one node can have multiple inputs and one input can feed multiple nodes. E2 is a shared dependency of F2 and G2. G2 in turn feeds H2 and I2. This is the familiar fan-out/fan-in structure of dataflow.

## 5. Evaluation Order and Topological Order

If the dependency graph is a DAG (directed acyclic graph), the application can evaluate nodes in topological order. A node is evaluated only after all its required dependencies hold new values.

For the order spreadsheet:
1. Read B2, C2, and D2.
2. Compute E2.
3. Compute F2 from E2 and D2.
4. Compute G2 from E2 and F2.
5. Compute H2 from G2.
6. Compute I2 from G2 and H2.

Independent nodes at the same level can be evaluated in any order if no dependency exists between them. For example, if two different formulas both read only B2 and C2, they can be evaluated independently. In a larger application, this creates opportunities for parallel execution.

Topological order specifies only before-after constraints; it does not force the runtime to execute every node sequentially. A scheduler can execute ready nodes in parallel as long as dependencies and side-effect rules are respected.

## 6. What Happens When a User Edits a Cell?

Suppose B2 changes. The application must determine which formulas depend directly or indirectly on B2.

High-level process:
1. Write the new value into B2.
2. Mark potentially affected downstream nodes as dirty.
3. Traverse dependencies to determine the set of nodes needing recalculation.
4. Evaluate nodes in dependency order.
5. Update displayed values and dirty flags.
6. Notify the UI or dependent components that results have changed.

~~~mermaid
flowchart TD
    A["Edit B2"] --> D["Mark downstream dirty"]
    D --> S["Select affected formulas"]
    S --> O["Order by dependencies"]
    O --> R["Recalculate"]
    R --> V["Publish updated values"]
~~~

This is incremental recalculation at a conceptual level. Rather than recomputing every formula in the workbook after every edit, the application can recalculate only the affected dependency subgraph. Exact optimizations depend on implementation, formula types, and dependency graph state.

## 7. Dirty Propagation and the Recalculation Set

When an input changes, downstream formulas can become stale. The application marks them dirty or invalidated to indicate their current values no longer reflect the new input.

In the example above, editing B2 makes E2 dirty. Because F2 and G2 depend on E2, they also become dirty; H2 and I2 depend on G2, so they become dirty as well. Cells with no dependency path from B2 do not need to enter this set.

This can be expressed via graph reachability:

~~~text
worklist = direct dependents of changed cell
affected = empty set

while worklist is not empty:
    node = remove one item
    if node is already in affected:
        continue
    add node to affected
    add all downstream dependents of node to worklist
~~~

Traversal complexity over an adjacency list is `O(V + E)` when traversing the entire graph. When only a small region is affected, actual work scales with the subgraph reachable from the changed node. Applications can maintain a reverse dependency index to locate downstream dependents quickly.

Dirty propagation only identifies candidate nodes. It does not yet compute new values, decide execution order, or handle errors—those belong to scheduling and evaluation.

## 8. Recalculating in Dependency Order

Once the dirty set is identified, the application must evaluate nodes in an order guaranteeing dependencies are ready.

For a DAG, you can:
- Obtain a topological order of the graph or affected subgraph.
- Use indegrees to find nodes with no remaining uncomputed dependencies.
- Enqueue ready nodes.
- Evaluate a node, update dependent nodes, and decrement their indegrees.
- Continue until no nodes remain to evaluate.

Some nodes in the affected set might not need evaluation if a conditional branch is untaken or a result is proven unchanged. Those are advanced optimizations; the core logic remains recalculating downstream in dependency order.

Spreadsheet engines often maintain a calculation chain across edits to avoid rebuilding the evaluation order from scratch. When formulas or dependencies change, the chain may need updating. A calculation chain is an execution optimization; the dependency graph remains the logical authority for correctness.

## 9. Incremental Recalculation and Performance Benefits

Suppose a workbook contains 100,000 formulas, yet an edit affects only 40 downstream cells. Recalculating the entire workbook wastes CPU and degrades responsiveness. Incremental recalculation restricts computation to the potentially affected subgraph.

Benefits:
- Fewer formula evaluations.
- Shorter wait times after data entry.
- Reduced load from heavy formulas or large data ranges.
- Better UI interactivity.
- Reuse of unchanged upstream results.

However, the number of dirty nodes does not always equal the number of nodes that truly must compute. A formula may re-evaluate to the exact same value. Conversely, a single change may fan out across a huge region, forcing most of the workbook to recalculate.

Do not assume incremental recalculation is always faster. When dependencies shift frequently, graphs are highly dynamic, or a shared input feeds thousands of downstream cells, invalidation and scheduling overhead can be significant.

## 10. Recalculate Only When Values Actually Change

Another optimization is comparing the newly computed result against the previous value. If a node's value did not change and semantics allow, downstream nodes may skip re-evaluation.

For instance, a name-normalization formula depends on cell A2. The user edits A2 from `" Hanoi "` to `"Hanoi"`; after `TRIM`, the output remains `"Hanoi"`. If downstream nodes depend only on the normalized result, further propagation can stop.

Distinguish clearly:
- Input changed.
- Node marked dirty.
- Node re-evaluated.
- Node output actually changed.

For complex values, comparison may require type-specific equality, precision, or schema checks. For formulas with side effects or volatile behavior, output equality alone is insufficient to skip execution.

## 11. Changing Formulas Also Changes the Graph

When a user edits the value in B2, graph topology stays intact. However, if the user changes the formula in F2 from `=D2+E2` to `=D2+E2+G2`, the dependency graph itself changes: F2 gains a new dependency on G2.

The application must:
1. Parse the new formula.
2. Identify new references and obsolete dependencies.
3. Update forward and reverse dependency indexes.
4. Check for cycles if circular references are possible.
5. Mark affected nodes and downstream dependents dirty.
6. Recalculate according to the new graph.

Distinguish **data updates** from **graph updates**. A data update alters an input node's value. A graph update alters formulas, named ranges, referenced regions, or dependency edges. Graph updates are more complex because they change the downstream reachable set and evaluation order.

## 12. Dependencies on Data Ranges

Formulas can reference a single cell, a range, a table, or another sheet. Examples:

~~~text
=SUM(B2:B100)
=VLOOKUP(A2,Products!A:D,4,FALSE)
=SUMIFS(Sales[Amount],Sales[Region],H2)
~~~

Logically, `SUM` depends on values across `B2:B100`. `VLOOKUP` depends on the lookup value and the `Products` range. `SUMIFS` depends on the data columns and matching criteria.

An engine may represent dependencies per cell or per range to save memory. Storing explicit edges from every cell in a huge range to every formula can bloat the graph. Storing range dependencies requires checking whether a modified cell intersects referenced ranges during invalidation.

This is a trade-off between graph granularity, dependency update cost, and invalidation speed.

## 13. Relative, Absolute References, and Formula Copying

Cell addresses can shift based on position when copying formulas. For example, dragging `=B2*C2` down to row 3 turns it into `=B3*C3`. Absolute references such as `=$B$1` keep fixed coordinates when copied; mixed references like `=B$1` or `=$B1` lock one axis.

These addressing rules determine each copied formula's dependency graph. Two cells holding the same relative formula text can depend on completely different source cells due to their positions.

Therefore, do not use unnormalized formula text as a computation identity. The engine must parse each formula within its cell address context, resolve references, and establish actual dependencies.

## 14. Named Ranges, Tables, and Cross-Sheet Dependencies

Named ranges and structured references improve readability without eliminating dependencies. A formula referencing `Sales[Amount]` still depends on the `Amount` column of the `Sales` table. Appending rows to the table expands the data range and changes the dependency set.

Cross-sheet references also create edges between nodes on different sheets. Cell `Summary!B2` can depend on `Sales!F2` or an entire range in the `Sales` sheet.

In large workbooks, manage:
- Named ranges whose bounds change.
- Tables adding or deleting rows/columns.
- Sheets being renamed or moved.
- Formulas referencing external workbooks.
- Indirectly constructed dependencies via defined names.

These structural edits are graph updates requiring dependency index updates and re-evaluation of affected formulas.

## 15. Volatile Functions and Recalculation Outside Changed Regions

Some functions can return different results even when their directly referenced inputs have not changed. In Excel, common examples include `NOW`, `TODAY`, `RAND`, `RANDBETWEEN`, `OFFSET`, and `INDIRECT`. Volatile functions are re-evaluated whenever the application performs recalculation according to its rules.

Examples:
- `NOW` returns the current timestamp.
- `RAND` generates a random number.
- `TODAY` depends on the current date.
- `OFFSET` computes a reference dynamically from position and size arguments.
- `INDIRECT` interprets a string as a cell reference.

Such functions complicate optimizations based purely on dirty propagation. A node may need recalculation even when no input cell changed. Engines need volatility metadata or dedicated invalidation rules.

When using spreadsheets as a dataflow model, distinguish:
- Dependencies on cell values.
- Dependencies on time or environmental state.
- Dependencies resolved dynamically at runtime.
- Functions yielding non-deterministic results across evaluations.

If reproducibility is required, pass timestamps, seeds, or versions as explicit inputs rather than implicitly querying clocks or random generators.

## 16. Dynamic References and Static Analysis Limits

A formula can construct a target address from strings or expressions. For instance, `INDIRECT` might receive a text string `"B2"` and read the value at B2. The true target address is known only when the expression evaluates.

This creates a challenge: dependencies cannot always be fully determined by statically parsing formula syntax. Engines may have to:
- Mark broader conservative dependencies to preserve correctness.
- Re-evaluate dynamic formulas whenever components building the address string change.
- Use runtime dependency tracking.
- Restrict optimizations when exact dependencies cannot be proven.

The more static and explicit a dependency graph is, the easier it is to schedule, incrementally recalculate, and check for cycles. Dynamic-reference formulas add flexibility at the expense of optimization potential and explainability of why a cell recalculated.

## 17. Circular References and Cyclic Dependencies

A DAG contains no cycles. Yet spreadsheets can allow circular references, such as A1 depending on B1 while B1 depends on A1. In that case, no standard topological order exists for those two nodes.

~~~mermaid
flowchart LR
    A["A1"] --> B["B1"]
    B --> A
~~~

There are two approaches:
- Reject circular references as errors.
- Enable iterative calculation with bounded iterations and convergence criteria.

Iterative calculation repeatedly evaluates a cyclic region until changes fall below a threshold or a maximum iteration count is reached. Results depend on initial values, evaluation order, precision, max iterations, and convergence thresholds.

Not every loop converges. For instance, `x = x + 1` never converges to a fixed value. Oscillating cycles may also fail to meet stopping criteria. Enabling iterative calculation must be a deliberate semantic choice, not a blanket fix for accidental circular references.

In general dataflow engines, cycles typically require dedicated models such as fixed-point iteration, feedback operators, or strongly connected components. Standard DAG topological sorting cannot be applied directly to cyclic graphs.

## 18. Formula Errors Are Also Part of Dataflow

A cell's result can be either a value or an error. For example, dividing by zero can produce `#DIV/0!`, invalid references produce `#REF!`, mismatched types produce `#VALUE!`, and unrecognized function names produce `#NAME?`.

If F2 depends on E2 and E2 holds an error, F2 can propagate that error or handle it with a specific formula. Errors thus flow along the dependency graph just like data, though with dedicated error semantics.

~~~mermaid
flowchart LR
    A["A2 = 100"] --> C["C2 = A2 / B2"]
    B["B2 = 0"] --> C
    C --> D["D2 = C2 + 10"]
    C --> E["E2 = IFERROR(C2, 0)"]
~~~

`IFERROR` can convert errors into fallbacks, but fallbacks must make business sense. Turning a product-price error into `0` can corrupt revenue reports silently. In financial or operational models, distinguish missing data, source errors, formula errors, and default values.

When testing a workbook, do not check only successful cells. Test error propagation paths, error-handling formulas, and missing dependencies.

## 19. Calculation Modes: Automatic and Manual

Many spreadsheet applications offer automatic and manual recalculation modes. In automatic mode, input edits typically trigger recalculation of dependent formulas per application semantics. In manual mode, the workbook may hold stale results until the user explicitly requests recalculation.

Manual mode helps when a workbook is huge and every edit would trigger costly recalculation. However, it introduces a risk: displayed values may not match current formulas. Users need indicators showing the workbook is dirty or uncalculated.

In a dataflow runtime, the parallel is distinguishing:
- New input received.
- Downstream computations invalidated.
- Recalculation started.
- New results committed and published.

Never treat cached values as fresh if dirty nodes remain unevaluated in the graph. For critical reports, establish a check confirming recalculation completed before exporting or sharing results.

## 20. External Links, Imports, and External Data Sources

Workbooks can depend on external data: other files, database queries, web imports, add-ins, or custom functions. The dependency graph then extends beyond a single workbook.

Questions to clarify:
- When does the external source refresh?
- Which snapshot do displayed values reflect?
- When the source is unreachable, is stale cache used or an error raised?
- Is refresh asynchronous?
- Can users cancel a refresh?
- Are results updated transactionally or piecemeal?
- Does the workbook record source timestamps and versions?

If external data changes but the workbook does not refresh, internal formulas calculate accurately on top of a stale snapshot. Recalculation is not the same as refreshing external sources. These are two separate operations: one fetches new data, while the other recomputes formulas over existing data.

In a dataflow pipeline, a source refresh is an operation/node with its own lifecycle, errors, and retries. Downstream nodes should receive new data only once the source update is accepted under your consistency policy.

## 21. Organizing Workbooks for Readable Dependencies

A maintainable workbook makes data flow observable and inspectable. Sheets can be organized by role:
- Input: manually entered or imported data.
- Reference: catalogs, exchange rates, tax rates, and settings.
- Calculation: intermediate computations.
- Output: reports, charts, and final summaries.

Not every role needs its own dedicated sheet. The goal is clarity over data sources, transformation formulas, and output consumers. Use meaningful named ranges, avoid overly long formulas, and avoid duplicating identical calculations in multiple places.

For example, instead of repeating quantity × unit price inside multiple formulas, create a `Gross amount` column and let Discount, Tax, and Payable reference that column. A shared intermediate node improves graph readability and prevents duplicated formulas from diverging during edits.

Helpful practices:
- Separate inputs from outputs to reduce accidental overwrites.
- Apply data validation to critical input fields.
- Lock or protect formula regions when multiple people collaborate.
- Document units, currencies, timezones, and rounding rules.
- Avoid full-column references if only a small range is needed and performance suffers.
- Use structured tables with clear headers for record-style data.
- Record source identity, refresh timestamps, and versions for imported data.

## 22. Testing a Workbook Like Testing a Dataflow Graph

Do not eyeball just a few output cells. Test dependencies and how recalculation responds to changes.

Test categories:
1. Formula correctness: formulas yield expected outputs on known inputs.
2. Dependency correctness: formulas reference intended cells, ranges, and sheets.
3. Change propagation: modifying an input updates all expected downstream cells.
4. Unrelated branches: modifying an input does not alter independent branches.
5. Cycle handling: circular references are rejected or converge per selected iterative policy.
6. Error propagation: source and formula errors propagate to outputs properly.
7. Volatile behavior: volatile formulas re-evaluate as expected.
8. External refresh: new data is published only after refresh succeeds.
9. Boundary values: negatives, zeros, huge numbers, blanks, and missing data.
10. Rounding and precision: monetary values follow rounding rules.

A practical test technique is keeping a baseline workbook, applying controlled input changes, and comparing expected outputs. Verify both values and error states. For critical workbooks, keep a golden input/output suite to catch regressions when formulas or table layouts change.

## 23. Observing and Diagnosing Recalculation

When a workbook runs slowly, locate where time goes: formula parsing, dependency updates, dirty marking, formula evaluation, external refreshes, or UI rendering.

Indicators to watch:
- Number of formulas in the workbook.
- Number of nodes marked dirty after an edit.
- Number of formulas actually re-evaluated.
- Recalculation time per sheet or range.
- Number of volatile formulas.
- Number of dependencies on large ranges or external workbooks.
- Circular references and iteration counts if iterative calculation is enabled.
- External source refresh duration.
- Formula error counts by type.

If one shared input dirties tens of thousands of formulas, inspect dependency scope and workbook layout. If a few heavy formulas dominate execution time, break up expressions, shrink referenced ranges, or precompute intermediate values where appropriate.

## 24. Spreadsheets vs. General Dataflow Engines

| Aspect | Spreadsheet | General Dataflow Engine |
|---|---|---|
| Computation unit | Cell, formula, data range | Node, operator, task, or record |
| Dependency | Cell/range/sheet reference | Edges and dependency metadata |
| Trigger | User edit, refresh, or recalculate | Events, input arrival, schedules, or triggers |
| Recalculation | Usually affected formulas | Incremental, streaming, or batch per runtime |
| Scheduling | Managed by spreadsheet application | Configurable executors, workers, and partitions |
| State | Cell values, formulas, workbook state | Operator state, keyed state, checkpoints |
| Backpressure | Not a core cell-grid protocol | Often a core capability of streaming runtimes |
| Failure/recovery | Error values, file saves, version history | Retries, checkpoints, replay, and recovery policies |
| Distribution | Primarily workbook model and collaboration services | Can run across multiple workers/machines |

Spreadsheets are a great way to learn dependencies and recalculation because formula graphs are directly visible through cell addresses. However, a workbook does not automatically provide distributed runtime semantics: backpressure, durable event logs, partitioned retries, consistent checkpoints, or cluster scheduling require a dedicated system once workloads outgrow a workbook.

## 25. Practice: Tracing a Change Through a Workbook

Create an `Order` sheet with columns A through I as in Section 4. Enter data:

| Cell | Value |
|---|---:|
| B2 Quantity | 3 |
| C2 Unit price | 120000 |
| D2 Discount rate | 5% |

Enter formulas:
- E2: `=B2*C2`
- F2: `=E2*D2`
- G2: `=E2-F2`
- H2: `=G2*10%`
- I2: `=G2+H2`

Initial results:

| Cell | Calculation | Result |
|---|---|---:|
| E2 | 3 × 120000 | 360000 |
| F2 | 360000 × 5% | 18000 |
| G2 | 360000 − 18000 | 342000 |
| H2 | 342000 × 10% | 34200 |
| I2 | 342000 + 34200 | 376200 |

**Experiment A: change B2 from 3 to 4.**

E2, F2, G2, H2, and I2 must all recalculate. The new values are 480000, 24000, 456000, 45600, and 501600 respectively. C2 and D2 stay unchanged; A2 does not participate in these formulas.

**Experiment B: change D2 from 5% to 10%.**

E2 does not depend on D2, so 480000 remains unchanged. F2, G2, H2, and I2 must recalculate. The new values are 48000, 432000, 43200, and 475200 respectively.

**Experiment C: change A2 from SKU-01 to SKU-02.**

If no formula references A2, this edit does not dirty E2:I2. If unit price is looked up by SKU via a `Products` table, C2's formula may depend on A2 and `Products`; changing SKU then triggers recalculation of C2 and all downstream dependents of C2.

These three experiments demonstrate that the affected set depends on the actual dependency graph, not on whether cells sit near one another on the grid.

## 26. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Inferring dependencies from row/column proximity | Missing cross-sheet or range references | Read formulas and build the dependency graph |
| Duplicating formulas across cells | Logic diverges during edits | Create a shared intermediate calculation |
| Overusing dynamic references | Hard to analyze static dependencies | Prefer explicit references and limit `INDIRECT`/`OFFSET` |
| Ignoring volatile functions | Broad recalculations and poor reproducibility | Mark volatility and pass time/seeds as explicit inputs where appropriate |
| Enabling iterative calculation without convergence criteria | Unstable results or excessive iterations | Set max iterations and convergence thresholds |
| Masking all errors with `IFERROR(...,0)` | Corrupted data turns into plausible zeros | Distinguish errors, missing values, and fallbacks |
| Using manual calculation and forgetting to recalculate | Outputs show stale values | Surface dirty state and check before exporting |
| Failing to refresh external sources | Formulas compute accurately over stale snapshots | Manage refresh/versioning separately from recalculation |
| Using overly broad reference ranges | Inflated graph size and evaluation time | Narrow ranges or use structured tables |
| Omitting units and precision | Totals or ratios get misinterpreted | Standardize units, currency, and rounding policies |

## 27. Applied Exercise

A campaign cost-tracking workbook contains these cells:
- B2: impression count.
- C2: click-through rate.
- D2: conversion rate.
- E2: cost per click.
- F2: click count, formula `=B2*C2`.
- G2: conversion count, formula `=F2*D2`.
- H2: total cost, formula `=F2*E2`.
- I2: cost per conversion, formula `=H2/G2`.

**Questions:**

1. Which cells are inputs and which are formula nodes?
2. Draw the dependency graph for F2, G2, H2, and I2.
3. If B2 changes, which cells must be marked dirty?
4. If E2 changes, must F2 or G2 recalculate?
5. If G2 equals 0, what error can I2 produce and what policy should handle it?
6. If C2 comes from an external query, how do refreshing the query and recalculating the workbook differ?
7. If I2 is referenced across multiple report sheets, what happens when an upstream input changes?
8. If a formula uses `RAND` to simulate conversion rates, how does that impact reproducibility?

**Suggested Answers:**

1. B2, C2, D2, and E2 are inputs; F2, G2, H2, and I2 are formula nodes.
2. B2 and C2 feed F2; F2 and D2 feed G2; F2 and E2 feed H2; H2 and G2 feed I2.
3. F2, G2, H2, and I2 are all downstream dependents of B2 and must recalculate.
4. H2 and I2 must recalculate. F2 and G2 do not depend on E2 and can remain unchanged.
5. Division by zero produces `#DIV/0!`. Represent an undefined state or display a clear notice; do not silently convert it to `0` unless business rules dictate.
6. Refreshing fetches new data from the query/source; recalculating recomputes formulas over existing values. Each step has its own lifecycle and failure modes.
7. Formula nodes on other sheets are also downstream dependencies and must be invalidated/recalculated according to the graph.
8. `RAND` is volatile and yields a different value on each evaluation; results are hard to reproduce without controlling seeds or snapshots.

### Key Takeaways

**A spreadsheet is a dataflow graph observable through formulas and cell references.** Input cells supply data, formulas create computation nodes, references form dependency edges, and recalculation updates downstream nodes after changes. Incremental recalculation relies on dirty propagation and dependency ordering to avoid recomputing unrelated parts. With dynamic references, volatile functions, circular references, or external sources, the graph requires additional semantics. Spreadsheets help teach dependencies and recalculation, while distributed scheduling, backpressure, checkpoints, and recovery require a dedicated runtime once workloads exceed a workbook's scope.
