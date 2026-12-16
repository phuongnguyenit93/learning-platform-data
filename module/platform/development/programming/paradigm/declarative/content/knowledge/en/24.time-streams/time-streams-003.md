# Dependency Graphs in Spreadsheets and Recalculation Mechanisms

In a spreadsheet, users enter data and write formulas to describe relationships between cells. A cell may take values from multiple other cells; its result is in turn used in subsequent formulas. When an input value changes, the application must determine which cells are affected and recalculate them in the appropriate order.

A dependency graph is the structure that helps a spreadsheet track those relationships. Each cell or formula expression is treated as a node; directed edges indicate that one cell needs a value from another cell. From the graph, the engine can find direct and indirect dependents, determine calculation order, detect circular references, and avoid recalculating unaffected parts.

This is a clear example of declarative programming. The user describes formulas such as `B2 = A2 * 1.1` or `C2 = SUM(B2:B10)`; the engine manages dependencies and decides when and in what order to evaluate the formulas.

## 1. Cell Formulas and Dependency Relationships

A cell may contain:

- A constant or user-entered data.
- A formula computed from other cells.
- Values retrieved from defined names, tables, or other worksheets.
- An array formula or a formula that generates a result range.

If the formula in `B2` references `A2`, then `B2` depends on `A2`. If `C2` references `B2`, `C2` indirectly depends on `A2`.

Example:

| Cell | Content | Meaning |
|---|---|---|
| A2 | 100 | Quantity |
| A3 | 200 | Quantity |
| B2 | =A2*5 | Line 2 amount |
| B3 | =A3*5 | Line 3 amount |
| C2 | =SUM(B2:B3) | Total amount |

Dependency relationships:

~~~text
A2 -----> B2 ----+
                 |
                 v
                C2
                 ^
                 |
A3 -----> B3 ----+
~~~

`C2` needs both `B2` and `B3`. `B2` needs `A2`; `B3` needs `A3`. If `A2` changes, `B2` and `C2` are affected. `B3` does not depend on `A2`, so it does not need to be recalculated merely because `A2` changed.

### 1.1. Precedent and dependent

In spreadsheet terminology:

- **Precedent** is a cell referenced by a formula.
- **Dependent** is a cell containing a formula that uses another cell's value.

If `B2` has the formula `=A2*5`:

- `A2` is a precedent of `B2`.
- `B2` is a dependent of `A2`.

This relationship is directed. When finding formulas to recalculate from a changed cell, the engine traverses in the direction from precedent to dependent.

### 1.2. Direct and indirect dependencies

Suppose:

~~~text
B2 = A2 * 5
C2 = B2 + 10
D2 = C2 * 1.08
~~~

`B2` directly depends on `A2`; `C2` directly depends on `B2`; `D2` directly depends on `C2`. `D2` indirectly depends on `A2` through `B2` and `C2`.

The graph helps identify the entire chain of impact. If `A2` changes, the set of cells that may need recalculation is `B2`, `C2`, and `D2`.

## 2. Directed Dependency Graphs

A dependency graph is typically modeled as a directed graph:

\[
G = (V, E)
\]

Where:

- `V` is the set of vertices, usually representing cells, formulas, or expressions.
- `E` is the set of directed edges.
- An edge `A → B` means `B` needs the value of `A`.

For formula graphs without circular references, this structure is a DAG (Directed Acyclic Graph).

### 2.1. Why is the graph usually a DAG?

Without circular references, a formula only depends on data that can be computed before it. The engine can find an ordering such that every precedent is computed before its dependents.

Example:

~~~text
A1 ---> B1 ---> C1
  \             ^
   \----------> |
~~~

A valid ordering is `A1, B1, C1`. If `A1` and another input cell are both precedents of `C1`, both need values before `C1` is evaluated.

### 2.2. Row/column order is not calculation order

A spreadsheet displays cells by rows and columns, but display position does not determine evaluation order. A formula in row 100 can be a precedent of a formula in row 2. The engine must follow the dependency graph rather than simply scanning left-to-right or top-to-bottom.

### 2.3. Dependency graphs differ from data charts

A dependency graph describes the relationships required to compute formulas. It does not necessarily represent data flow over time or edit history. A cell can have many precedents; a precedent can have thousands of dependents.

The graph can also be stored as adjacency lists, reverse indices, interval structures, or compressed representations. It is not mandatory to create a separate object for every individual edge if the workbook is very large.

## 3. Building the Graph from Formulas

To build the graph, the engine needs to understand formulas and identify references.

A typical process:

1. Read the formula content of the cell.
2. Parse the formula into an expression tree.
3. Find cell, range, named, and cross-sheet references.
4. Normalize references relative to the formula's location.
5. Register `precedent → dependent` edges.
6. Record metadata needed to update the graph when formulas change.

For example, the formula in `D5`:

~~~text
=SUM(A1:A10) + B5 * C5
~~~

has the references:

- Range `A1:A10`.
- Cell `B5`.
- Cell `C5`.

If the engine represents each cell individually, `D5` depends on `A1, A2, ..., A10, B5`, and `C5`. For large ranges, storing every individual edge can consume significant memory; the engine can use range structures to represent them more compactly.

### 3.1. Relative, absolute, and mixed references

In a spreadsheet, references can change when copying formulas:

| Syntax | Meaning when copied |
|---|---|
| `A1` | Column and row can shift |
| `$A$1` | Both column A and row 1 are fixed |
| `$A1` | Column A is fixed, row can shift |
| `A$1` | Column can shift, row 1 is fixed |

For example, if the formula in `B2` is `=A2*$F$1` and is copied down to `B3`, the relative reference `A2` becomes `A3`, while `$F$1` remains unchanged.

The engine needs to resolve references based on the formula's position and relative/absolute rules. Storing only raw formula strings without normalizing references makes updating dependencies during copying or row/column insertion error-prone.

### 3.2. Cross-sheet references

A formula can reference cells on another sheet:

~~~text
=Sales!B2 * Rates!$C$1
~~~

The cell containing the formula depends on `Sales!B2` and `Rates!C1`. When either cell changes, the dependent must be marked for recalculation.

If a workbook links to an external file, the engine must also manage external data state: loaded values, source version, update timestamp, and errors when the source is unavailable.

### 3.3. Named ranges and structured references

Defined names can point to a cell or range. Structured references in tables can expand as new rows are added. The engine needs to resolve names to actual data ranges and update dependencies when ranges are expanded, contracted, or redefined.

A name can have workbook scope or worksheet scope. Identical names in different scopes must be resolved according to the spreadsheet's precedence rules.

## 4. Evaluation in Topological Order

With a DAG, the engine can use topological sort to find an order in which every precedent is evaluated before its dependents.

Example:

~~~text
A1 ----> C1
B1 ----> C1
C1 ----> D1
~~~

Both `A1, B1, C1, D1` and `B1, A1, C1, D1` are valid orders if `A1` and `B1` are independent.

A common algorithm is Kahn's algorithm:

1. Compute the number of unprocessed precedents for each node.
2. Enqueue nodes with zero unprocessed precedents.
3. Pop a node and evaluate its value.
4. Decrement the unprocessed precedent count of its dependents.
5. When a dependent has no remaining unprocessed precedents, enqueue it.
6. Repeat until no ready nodes remain.

If all nodes are processed, the examined subgraph has no cycles. If unprocessed nodes remain, a dependency cycle may exist.

When recalculating only a set of dirty cells, the engine can consider the subgraph consisting of dirty formulas. Precedents outside this set use cached values; the unprocessed precedent count only counts dirty dependencies that still must be evaluated in the current pass. Without distinguishing these two groups, the engine might wait for a non-dirty cell even though its value is already ready.

### 4.1. Topological order is not necessarily unique

If two cells do not depend on each other, the engine can evaluate them in any order. Multiple topological orders can yield the same result.

This creates an opportunity for parallelism: when multiple nodes simultaneously have no unevaluated precedents, the engine can evaluate them concurrently if formula functions and resources allow.

### 4.2. Calculation chain

Some applications maintain a calculation chain or recent evaluation order to avoid rebuilding the order from scratch on every calculation. When formula structure changes, the chain can be updated or regenerated.

A calculation chain is an execution plan/order; a dependency graph is a model of relationships. They are related but not identical. A previously used order may become invalid after a user edits a formula.

## 5. Full Recalculation vs. Incremental Recalculation

There are two basic strategies.

**Full recalculation:** recalculates all formulas in the workbook or selected scope. This approach is simple in terms of ensuring consistency but can be time-consuming for large workbooks.

**Incremental recalculation:** recalculates only formulas that may be affected by changes. This approach is more efficient if the engine tracks dependencies accurately.

### 5.1. Example of incremental recalculation

Suppose:

~~~text
B2 = A2 * 5
B3 = A3 * 5
C2 = SUM(B2:B3)
D2 = C2 * 1.08
~~~

When `A2` changes:

- `B2` is directly affected.
- `C2` is affected because it uses `B2`.
- `D2` is affected because it uses `C2`.
- `B3` is unaffected.

The engine only needs to mark and recalculate `B2`, `C2`, and `D2`. `B3` can keep its previously computed value.

### 5.2. Dirty marking

A cell is considered dirty when its formula value may no longer match its current precedents. When a user changes a cell:

1. Record that the input cell changed.
2. Find direct dependents.
3. Mark dependents as dirty.
4. Continue propagating to indirect dependents.
5. Recalculate dirty cells in a valid order.
6. Store new results and clear dirty status after successful calculation.

A queue and visited set can be used to avoid repeatedly processing the same cell when multiple dependency paths lead to it.

### 5.3. Dirty propagation does not mean every dependent must be computed immediately

The engine can mark affected cells first, then defer evaluation until the user requests the result, the workbook switches to automatic calculation, or a dependent needs the value.

This is the difference between identifying the affected region and actually executing formulas. Lazy recalculation can save work if many dirty cells are not read before the next edit.

## 6. Updating the Graph When Formulas Change

Changing input values usually preserves the dependency structure. Changing a formula can alter the graph itself.

Example:

~~~text
Before: C2 = A2 + B2
After:  C2 = A2 + D2
~~~

The engine needs to:

1. Remove edge `B2 → C2`.
2. Add edge `D2 → C2`.
3. Re-parse expression `C2`.
4. Check for any new cycles that might appear.
5. Mark `C2` and `C2`'s dependents for recalculation.

If only `B2`'s value changes afterward, `C2` no longer depends on `B2` once the formula has been updated.

### 6.1. Inserting and deleting rows/columns

When inserting or deleting rows/columns, formula references may be adjusted according to application rules. The engine needs to update:

- Cell addresses.
- Relative and absolute references.
- Named ranges.
- Formula ranges.
- Dependency edges.
- Formula text or parsed representations.

You should not simply replace address strings using text search because the same characters might appear in sheet names, string literals, or defined names.

### 6.2. Copying formulas

When copying a formula, relative references may shift. The new formula needs to be parsed or have its reference representation transformed, then register its own dependencies for the target cell.

If a formula is copied from `B2` to `B3`, `B2 = A2*5` may become `B3 = A3*5`. `B2` and `B3` have similar structure but different dependencies.

## 7. Range Dependencies and Memory Optimization

A formula `SUM(A1:A100000)` can depend on a very large range. Storing one edge per cell can make the dependency graph consume substantial memory.

Several representations:

- **Per-cell edges:** simple, suitable for small ranges or moderately sized workbooks.
- **Range nodes:** represent a range as a node, then track changes intersecting that range.
- **Interval trees or range indices:** quickly find formulas whose referenced ranges contain a newly changed cell.
- **Compressed representations:** store contiguous spans or repeated reference patterns.

No single structure is optimal for all workbook types. The engine must balance construction, update, and dependency query costs.

### 7.1. Full-column or whole-range formulas

Referencing an entire column can widen dependencies:

~~~text
=SUM(A:A)
~~~

A change in any row of column A can affect this formula. With many full-column formulas, tracking dependencies and recalculating can become expensive.

If the business logic only needs a finite range, using an explicit range or Table/structured reference helps the engine better bound dependency scope.

### 7.2. Tables and auto-expanding ranges

Structured references such as summing an `Amount` column in a table can automatically expand when rows are added. Dependencies must track both data changes and table size changes.

If a new row is added, the sum formula may be affected even though the new cell did not previously exist in the range. This is a structural change requiring graph updates.

## 8. Dynamic References and Non-Static Dependencies

Some formulas determine target addresses from data at runtime. Example:

~~~text
=INDIRECT(A1)
~~~

If `A1` contains the string `B5`, the formula references `B5`. When `A1` changes to `C7`, the formula's actual precedent also changes.

### 8.1. Challenges with static dependencies

The parser can see the `INDIRECT` function but cannot know the final address ahead of time if the argument is dynamically computed. The engine must evaluate the expression to determine the actual reference or mark the formula as having dynamic dependencies.

Range-generating functions like `OFFSET` can also change the precedent range based on input values.

### 8.2. Tracking dynamic dependencies

A possible strategy:

1. Mark formulas with dynamic references.
2. During evaluation, resolve the actual address or range.
3. Update dependencies accordingly.
4. If the address changes, mark related dependents.
5. Check for cycles after updating the graph.

Some engines may use a conservative strategy and recalculate more broadly when dependencies cannot be predetermined.

### 8.3. Cost and transparency

Dynamic references are flexible but make dependencies hard to analyze statically. This can reduce incremental recalculation capability, pre-run cycle checking, and explainability of why a cell is affected.

When possible, direct references or structured references are easier to track. Use dynamic references only when that flexibility is truly needed.

## 9. Volatile Functions and Recalculation Scope

Some functions are considered volatile: their values can change on every recalculation cycle even when input cells have not changed.

Common spreadsheet examples:

- `NOW` or `TODAY` depending on current time.
- `RAND` generating random values.
- In Microsoft Excel, `OFFSET` and `INDIRECT` are also considered volatile.

The list of volatile functions and refresh timing may vary by application and version.

### 9.1. Why do volatile functions affect performance?

If a volatile cell is recalculated, cells depending on it may also need recalculation. If many formulas depend on a volatile function, the recalculation region can spread widely even when a user edits an unrelated cell.

### 9.2. Controlling volatility

- Limit the number of volatile formulas.
- Separate time or random values into a single shared input cell if business logic permits.
- Avoid repeating the same volatile calculation across many cells.
- Measure recalculation scope after workbook edits.
- Consider static references instead of `INDIRECT`/`OFFSET` when possible.

Volatile functions should not always be eliminated. For instance, spreadsheets displaying current time or running random simulations may need them. Understand their impact scope and refresh behavior.

## 10. Circular References and Cycles

A circular reference occurs when a cell directly or indirectly depends on itself.

Example:

~~~text
A1 = B1 + 1
B1 = A1 + 1
~~~

Graph:

~~~text
A1 ----> B1
 ^        |
 |        v
 +--------+
~~~

There is no topological order to evaluate `A1` and `B1` in the normal way because each cell needs the other's value.

### 10.1. Cycle detection

The engine can detect cycles using:

- DFS with unvisited/visiting/visited states.
- Topological sort and checking the count of processed nodes.
- Strongly connected components algorithms.

A strongly connected component with multiple nodes or a self-loop is a cyclic region. The engine can use it to clearly report the group of circularly referencing cells.

### 10.2. Default handling

If iterative calculation is not enabled in the workbook, circular references typically produce an error or circular reference status. The engine should point out the involved cells so the user can fix the formulas.

It should not silently assign 0 or retain a stale value without warning, as the result could be mistaken for valid.

### 10.3. Iterative calculation

Some applications allow enabling iterative calculation to handle certain cyclic models. The engine repeats calculations until:

- The difference between two iterations is smaller than a convergence threshold (tolerance).
- The maximum number of iterations is reached.
- Or an error/other stopping condition is met.

For example, a balance model might have mutual dependencies via interest formulas. Iteration is only meaningful if the formulas converge and the user understands the stopping conditions.

### 10.4. Convergence is not guaranteed

Not all cycles converge. Formulas can oscillate, diverge toward infinity, or depend on initial values. Iterative calculation results therefore depend on:

- Initial values.
- Update order or strategy.
- Maximum iteration count.
- Tolerance.
- Mathematical properties of the functions.

When using iterative calculation, test boundary cases and clearly display non-converged states.

## 11. Array Formulas and Spill Ranges

An array formula can produce multiple results from a single formula. In applications supporting dynamic arrays, a formula cell can spill results into adjacent or underlying cells.

Example:

~~~text
=FILTER(A2:C100, C2:C100="ACTIVE")
~~~

The result can occupy a range of changing size. The dependency graph needs to track:

- Input ranges read by `FILTER`.
- The anchor formula cell.
- The current spill range.
- Formulas referencing the spilled results.
- Range size changes when input data changes.

If the spill range is blocked by other data, the engine may return an error rather than overwriting populated cells.

### 11.1. Result size can change

When the number of matching rows increases or decreases, the spill range changes. Dependent cells referencing the result range must be updated to the new size.

This is a form of structural dependency change, not just a value change in a fixed cell.

## 12. Automatic, Manual, and On-Demand Recalculation

Spreadsheets may provide calculation modes:

- **Automatic:** input changes trigger dependency-based recalculation.
- **Manual:** the user explicitly requests recalculation or uses a refresh command.
- **On demand/lazy:** the engine only computes dirty formulas when results are requested, depending on the application.

Exact names and behaviors vary across products. Regardless of mode, the engine still needs to track changes and dependencies to know which results may be stale.

### 12.1. Full calculation vs. dependency rebuild

There may be separate operations:

- Recalculate formulas using the existing graph.
- Recalculate the entire workbook.
- Rebuild the dependency graph when the graph or calculation chain is suspected to be inconsistent.

Full recalculation does not necessarily mean rebuilding the graph. A rebuild operation may need to re-parse formulas and re-resolve references.

### 12.2. When is full recalculation needed?

Full recalculation may be needed when:

- Opening a workbook with stale or missing cached values.
- Broad formula or structural changes occur.
- Functions, add-ins, or data sources change.
- Dynamic dependencies make the affected region hard to determine.
- Results are inconsistent due to external errors or changes.

Do not run full recalculation after every edit if the graph can accurately determine the affected region.

## 13. Performance Optimization of Recalculation Mechanisms

Dependency graphs can be very large. The engine needs to optimize graph storage, dirty-state propagation, and formula execution.

### 13.1. Compute only the affected parts

Incremental recalculation avoids evaluating formulas that do not depend on changed cells. This is often the most important optimization in workbooks with many independent formulas.

### 13.2. Batch changes before calculating

If a user pastes data into a large range, the engine can batch multiple changes and recalculate once. Calculating after each individual cell write can cause the same dependent to be evaluated repeatedly.

### 13.3. Cache formula results

Engines typically retain computed values for display and as inputs to dependents. When precedents have not changed and the formula is not volatile, cached results can be reused.

Caches must be invalidated when:

- The formula changes.
- A precedent changes.
- A dynamic reference resolves to a different range.
- A volatile function needs a new value.
- External sources or relevant context change.

### 13.4. Parallel calculation

Cells ready simultaneously in the DAG can be evaluated in parallel if:

- Formulas do not have uncontrolled side effects.
- Functions used in formulas are concurrency-safe.
- There are no write conflicts into the same spill range or state.
- The engine properly manages publishing results to dependents.

A custom function that calls an API or modifies the workbook may not be safe for parallel execution. The engine needs to classify or restrict such functions.

### 13.5. Reduce overly broad dependencies

Full-column references, volatile formulas, and many formulas repeating the same calculation can expand the dirty propagation region. You can:

- Use bounded data ranges or Tables.
- Extract shared computations into an intermediate cell.
- Avoid `INDIRECT`/`OFFSET` when static references suffice.
- Reduce formulas depending on the entire workbook if only one region is needed.
- Remove unused formulas.

Optimizing workbook structure requires balancing readability, maintainability, and performance.

## 14. Custom Functions, External Data, and Side Effects

A formula may call custom functions or read external data. In that case, dependencies do not lie solely within cell addresses.

For example, a function fetching exchange rates from an external service depends on:

- Currency parameters.
- External data source.
- Update timestamp.
- Cache state or data version.

If the exchange rate source changes, cells using the rate need to be marked dirty even if no internal cells changed.

### 14.1. Declaring external dependencies

An engine may require custom functions to declare dependent sources or emit invalidation events when external data changes.

If a custom function silently reads external state without declaring it, the engine cannot know when cached results are stale.

### 14.2. Formulas should be pure

Pure formula functions return the same result for the same inputs and do not mutate external state. Purity helps:

- Make result caching safer.
- Make parallel evaluation easier.
- Make dependency-based recalculation predictable.
- Keep testing simpler.

Actions like sending emails, writing files, or updating databases should be performed through separate macros, scripts, or workflows with clear permissions and ordering. Do not hide side effects inside a function that the engine may re-invoke at any time.

## 15. Explaining Why a Cell Was Recalculated

Users often need to know why a cell changed after editing data.

The engine or supporting tools can provide:

- The cell's list of direct precedents.
- The cell's list of direct dependents.
- The dependency chain from input cell to result cell.
- Dirty state and invalidation reason.
- Formulas or ranges causing circular references.
- External sources or volatile functions triggering recalculation.

Example:

~~~text
A2 changed
  -> B2 is dirty because B2 references A2
  -> C2 is dirty because C2 references B2
  -> D2 is dirty because D2 references C2
~~~

Dependency explainability helps users find formulas causing unexpected updates and helps developers diagnose slow workbooks.

## 16. Testing the Graph and Recalculation Mechanisms

Testing should cover graph correctness, result correctness, and update performance.

### 16.1. Graph construction tests

- Formulas referencing a single cell create the correct edge.
- Formulas referencing multiple cells create all required edges.
- Referenced ranges are tracked properly.
- Absolute/relative references resolve properly when copied.
- Cross-sheet references and named ranges are handled properly.
- Dynamic formulas update dependencies when addresses change.

### 16.2. Dirty propagation tests

- Changing a precedent marks direct dependents.
- Indirect dependents are also marked.
- Unrelated cells are not marked.
- Multiple dependency paths do not cause unnecessary repeated processing of a cell.
- Changing a formula removes old edges and adds new edges.

### 16.3. Ordering and cycle tests

- Precedents are evaluated before dependents.
- Multiple topological orders produce the same result for pure formulas.
- Cycles are detected and involved cells are clearly identified.
- Iterative calculation stops at tolerance or iteration limits.
- Non-converging cycles are clearly reported.

### 16.4. Equivalence tests

For the same workbook and same inputs, compare:

- Results after full recalculation.
- Results after incremental recalculation.

Both approaches must yield the same values and error states per the engine's contract. This is a critical test to catch bugs in dirty propagation or the dependency graph.

### 16.5. Performance tests

- Measure the number of cells marked dirty after a small edit.
- Measure the number of formulas actually recalculated.
- Measure graph construction and graph update time.
- Measure dependency index memory usage.
- Measure the impact of volatile formulas and full-column references.
- Test large workbooks with many dependents and overlapping ranges.

## 17. Processing Flow for an Edit

A user's cell edit can be processed in the following sequence:

1. Record the new value or formula.
2. If the formula changed, re-parse and update the dependency graph.
3. Identify affected input cells or formulas.
4. Propagate dirty state to direct and indirect dependents.
5. Determine the recalculation region and any involved cycles.
6. Generate a topological order for nodes evaluable as a DAG.
7. Evaluate dirty cells in order; run independent branches in parallel if safe.
8. Update the cache and dirty states.
9. Display results and diagnostics.

If circular references are permitted for iterative calculation, the cyclic region must be processed according to the configured iterative calculation mechanism rather than placed into normal topological order.

## 18. Common Mistakes

**Recalculating in row/column order.** Display position does not reflect actual dependency relationships.

**Marking only direct dependents.** Indirect dependents may still hold stale values.

**Failing to update the graph when formulas change.** Stale edges remain or new edges are missing.

**Confusing value changes with structural changes.** Inserting rows, editing named ranges, or resizing Tables can alter dependencies.

**Assuming all formulas have static dependencies.** `INDIRECT`, `OFFSET`, and custom functions can create dynamic references or external dependencies.

**Ignoring volatile functions.** Results may need recalculation even when ordinary input cells have not changed.

**Automatically allowing all cycles.** Circular references may fail to converge.

**Using caching without accurate invalidation.** Stale results are retained after precedents change.

**Running functions with side effects in parallel.** Can cause race conditions or alter observable results.

**Always doing full recalculation.** Large workbooks can become slow even when only a small region changes.

## 19. From the Declarative Programming Perspective

Each formula describes the relationship between a value and its precedents. Users do not need to write sequences of commands updating every dependent. The engine builds the graph, tracks changes, marks affected regions, and recalculates in a valid order.

The dependency graph clarifies data relationships; topological order ensures precedents are ready before dependents; incremental recalculation avoids re-evaluating unaffected parts. Dynamic references, volatile functions, external data, and cycles create special cases that must be modeled explicitly.

Good design must ensure full recalculation and incremental recalculation produce the same results, manage caching and invalidation accurately, and separate pure formulas from operations with side effects. Then the spreadsheet remains interactive while scaling to large workbooks.

## 20. Conclusion

The dependency graph is the foundation enabling a spreadsheet to understand which cells need values from which other cells. When a cell changes, the engine propagates dirty state to dependents, finds a valid evaluation order, and recalculates only the affected parts. Acyclic graphs enable topological sorting and can leverage parallelism across independent branches.

For this mechanism to be accurate, the engine must properly handle relative/absolute references, ranges, named ranges, cross-sheet references, and structural changes. Dynamic references, volatile functions, external data, and circular references require dedicated policies. Testing by comparing full recalculation against incremental recalculation is a key way to verify that optimizations do not compromise result correctness.
