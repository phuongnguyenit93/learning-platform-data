# Visualizer

## 1. Visualizers in DSL Tooling

A Domain-Specific Language (DSL) often represents concepts such as workflows, data flows, resources, policies, dependency relationships, or system configurations. As a DSL program grows, reading source text alone may not be enough to understand its structure, control flow, and how components connect.

A **visualizer** is a tool that transforms DSL information or its internal representations into structured visual forms for users to observe, explore, and analyze. Depending on the goal, a visualizer may display syntax trees, dependency graphs, data-flow diagrams, execution plans, schemas, runtime state, or transformation histories.

For example, consider a workflow DSL:

~~~text
workflow "daily-report" {
    task load_orders {
        read "orders.csv"
    }

    task load_customers {
        read "customers.csv"
    }

    task build_report {
        depends_on load_orders
        depends_on load_customers
        join_data
        write "report.csv"
    }
}
~~~

The text states that `build_report` depends on two data-loading tasks. A visualizer can present that relationship as a graph:

~~~text
Load Orders --------\
                     > Build Report
Load Customers -----/
~~~

Users can immediately see that the first two tasks are independent and the final task runs only after both finish. If the diagram allows clicking a node to jump to its source location, users can also navigate from the visual directly to the exact DSL statement.

A visualizer is not merely about making the UI prettier. It is an alternative view of the same language model, helping users comprehend complex structures, spot errors, explain compiler decisions, and observe runtime behavior.

## 2. Goals and Users

Visualizers can serve multiple user groups:

- DSL authors wanting to understand programs and spot structural errors.
- Compiler engineers inspecting ASTs, IRs, CFGs, and optimization results.
- Operators observing tasks, statuses, and resources during execution.
- Workflow designers inspecting dependencies and critical paths.
- Administrators reviewing policies, access permissions, and resource relationships.
- Support engineers explaining a configuration or error to others.

Common goals include:

1. **Understanding structure:** presenting trees, blocks, modules, or nested components.
2. **Understanding relationships:** showing dependencies, references, data flow, or control flow.
3. **Finding issues:** highlighting error nodes, invalid paths, or unresolved resources.
4. **Explaining decisions:** showing which plan the compiler or optimizer selected and why.
5. **Tracking execution:** representing progress, timing, status, and runtime events.
6. **Navigation:** linking visuals to DSL snippets, diagnostics, and related documentation.
7. **Comparison:** showing differences between two source versions, IRs, or execution plans.

A visualizer should start from the question the user needs to answer. An AST view suits syntactic structure; a dependency graph suits task ordering; a timeline suits spotting slow tasks. Using the same diagram type for every question often makes information hard to read.

## 3. Types of Representations to Visualize

A DSL system can offer multiple perspectives, each focusing on a specific kind of information.

### 3.1. Concrete Syntax Tree and Abstract Syntax Tree

A Concrete Syntax Tree (CST) preserves finer syntactic details such as parentheses, separators, and tokens. An Abstract Syntax Tree (AST) focuses on the meaningful structure of the program.

For example:

~~~text
let total = price * quantity
~~~

Simplified AST:

~~~text
VariableDeclaration: total
└── Multiply
    ├── Name: price
    └── Name: quantity
~~~

An AST visualizer is useful for checking how the parser interpreted an expression, especially when the grammar involves precedence, associativity, or nested syntax.

### 3.2. Symbol and Reference Graph

A DSL may declare symbols and reference them across many places. A reference graph shows relationships between declarations and usages.

~~~text
Declaration: customer_id
       |
       +----> Filter expression
       |
       +----> Join condition
       |
       +----> Output mapping
~~~

This view helps find unused symbols, unresolved references, duplicate names, or changes with wide blast radius.

### 3.3. Schemas and Data Structures

A schema visualizer can display:

- Objects and fields.
- Data types.
- Required vs. optional attributes.
- Default values.
- Constraints and relationships.
- Schema provenance or version.

For example, a field node can show that `amount` has type `Decimal`, is non-nullable, and carries a constraint greater than or equal to 0.

### 3.4. Control-Flow Graph

A Control-Flow Graph (CFG) represents basic blocks and transition edges. It helps explain branches, loops, merge points, and exit paths.

~~~text
             [Entry]
                |
          [Check condition]
             /       \
          true       false
           /           \
       [Block A]     [Block B]
           \           /
             [Merge]
                |
              [Exit]
~~~

### 3.5. Data-Flow Graph

A data-flow graph shows where values originate and where they are consumed.

~~~text
price ----\
           > Multiply ----> total
quantity -/
~~~

It is helpful for explaining expressions, data dependencies, transformations, or the provenance of a result.

### 3.6. Dependency Graph

A dependency graph depicts dependencies among modules, tasks, resources, or stages. It is commonly used for workflows, build systems, pipelines, and deployment configurations.

### 3.7. Intermediate Representation

An IR visualizer can display modules, functions, blocks, instructions, operands, types, and metadata. Compiler engineers use this view to inspect lowering and optimization.

### 3.8. Execution Plan

An execution plan describes how the runtime or backend intends to execute the DSL program: reading sources, filtering, joining, aggregating, writing outputs, or calling services.

### 3.9. Runtime Timeline

A timeline shows when tasks start, wait, resume, complete, or fail. It helps analyze latency, contention, and concurrency.

### 3.10. Diagnostics and Transformation History

A visualizer can highlight error locations on the AST or graph and show which compiler passes modified a node. These views connect structure with processing history.

## 4. Choosing the Right Visual Form

Not all data should be drawn as a graph. The visual form must match the nature of the information.

| Data Type | Typically Suitable Form | Supported Question |
|---|---|---|
| Nested structure | Tree view | Which component lives inside which component? |
| Many-to-many relationships | Node-link graph | Which component links to which? |
| Control flow | CFG | Which branches can the program follow? |
| Task dependencies | DAG | Which tasks must finish first? |
| Chronological sequence | Timeline or sequence diagram | What happens before and after? |
| Values and computations | Data-flow graph | Which inputs produce a result? |
| Tabular/fielded configuration | Table or property panel | What are the attributes and current values? |
| Version differences | Diff view | What content changed? |
| Numeric distributions | Chart | How do counts or durations vary? |

### 4.1. Tree View

A tree view fits when elements have clear parent-child relationships. It can support expand/collapse, search, node selection, and metadata display.

### 4.2. Graph View

A graph view fits many-to-many relationships or structures with cycles. It requires a legible layout, directed arrows when relationships have direction, and clear edge labels.

### 4.3. Timeline

A timeline places events along a time axis. It can include swimlanes per task, thread, service, or worker, making wait intervals and overlapping work easy to spot.

### 4.4. Sequence Diagram

A sequence diagram depicts messages or calls between participants over time. It fits inspecting interactions among language servers, compilers, plugins, and runtime services.

### 4.5. Tables and Property Inspectors

Tables fit large lists with uniform attributes. Property inspectors show details of a selected node without cluttering the main diagram.

## 5. Architecture of a Visualizer

A visualizer should decouple language data from presentation. The compiler or language server builds a structured model; the visualization layer transforms it into a view model; the renderer draws nodes, edges, labels, and interactions.

~~~text
DSL Source / Runtime Events
          |
          v
Parser / Compiler / Runtime
          |
          v
AST / IR / Plan / Trace Model
          |
          v
Visualization Adapter
          |
          v
View Model
          |
          v
Layout Engine
          |
          v
Renderer and Interaction
          |
          v
Editor / Webview / Desktop UI
~~~

### 5.1. Data Provider

The data provider obtains data from the parser, compiler, language server, runtime, or saved artifacts. It should expose typed APIs rather than letting the UI re-parse the DSL.

### 5.2. Visualization Adapter

The adapter converts internal models into visual models. For example, AST nodes become tree items; CFG blocks become graph nodes; dependency references become edges.

### 5.3. View Model

The view model holds what the renderer needs:

- Node ID.
- Node kind.
- Display label.
- Summary properties.
- Edge list.
- Source location.
- Status or severity.
- Metadata to populate an inspector.

The view model should preserve stable IDs across data revisions to support selection and incremental updates.

### 5.4. Layout Engine

The layout engine computes node coordinates and edge routing. It may use tree layout, layered layout, force-directed layout, or timeline layout depending on the diagram type.

### 5.5. Renderer

The renderer turns the view model and layout into SVG, Canvas, HTML, or native UI. The choice depends on element counts, interactivity, accessibility, and platform.

### 5.6. Interaction Controller

The controller handles node selection, zooming, panning, expanding/collapsing, filtering, source navigation, and detail requests. Separating the controller from the renderer simplifies testing and UI changes.

## 6. Data Model for Visualization

A graph view typically requires identifiable nodes and edges.

Conceptual model example:

~~~json
{
  "nodes": [
    {
      "id": "load-orders",
      "kind": "task",
      "label": "Load Orders",
      "source": {
        "uri": "file:///workspace/report.dsl",
        "startLine": 2,
        "startCharacter": 4
      },
      "state": "ready"
    },
    {
      "id": "build-report",
      "kind": "task",
      "label": "Build Report",
      "state": "blocked"
    }
  ],
  "edges": [
    {
      "id": "edge-orders-report",
      "from": "load-orders",
      "to": "build-report",
      "kind": "dependency"
    }
  ]
}
~~~

This is an illustrative schema. Implementations must specify types and validation rules for each field.

### 6.1. Node Identity

IDs must be stable enough to preserve selection and mapping across updates. Never use screen coordinates as identity because layouts can change.

### 6.2. Edge Identity

A pair of nodes may share multiple distinct relationships—for example, A supplies data to B and also imposes an ordering dependency. Edges need separate IDs and kinds so the renderer does not merge them accidentally.

### 6.3. Source Location

Nodes can link to a URI, range, and document version. If the source changes, old positions may become inaccurate; update mappings or mark source references stale.

### 6.4. Metadata

Metadata can carry types, cost estimates, runtime states, diagnostic codes, or provenance. Do not cram all metadata into node labels; use inspectors or tooltips to show details on demand.

### 6.5. Schema Version

The view model should carry a version so the client knows how to interpret it. If the adapter changes data structures, versioning manages compatibility between server and UI.

## 7. Layouts for Trees and Graphs

Layout directly affects readability. A graph with accurate data but overlapping edges and cluttered nodes remains hard to use.

### 7.1. Tree Layout

Tree layout places parent nodes above or to the left and child nodes on subsequent levels. It suits ASTs and nested structures.

### 7.2. Layered Layout

Layered layout arranges nodes in tiers, usually flowing left-to-right or top-to-bottom. It suits DAGs and workflows.

### 7.3. Force-Directed Layout

Force-directed layout simulates attraction between connected nodes and repulsion among all nodes. It helps with general graphs, though positions may vary across runs unless seeds and parameters are fixed.

### 7.4. Orthogonal Routing

Orthogonal routing uses horizontal and vertical edge segments, fitting technical diagrams or large workflows. Avoid overly winding routes and edges passing straight through nodes.

### 7.5. Swimlanes

Swimlanes partition space by task, service, thread, or group. They suit timelines and sequence-like views, clarifying ownership.

### 7.6. Keeping Layout Stable

When only one node changes, re-laying out the entire graph can disorient users. Keep unaffected node positions fixed where possible, re-layout only the affected region, or anchor the selected node.

### 7.7. Deterministic Layout

Deterministic layouts stabilize screenshots, diffs, and tests. Sort nodes by ID or source order, fix random seeds, and use consistent tie-breaking rules.

## 8. Visualizing ASTs and CSTs

Syntax tree visualizers help explain how the parser interprets source code.

### 8.1. Displaying Nodes and Tokens

A CST can show tokens, parentheses, and separators. An AST can hide syntactic noise to focus on meaningful structure.

### 8.2. Expand and Collapse

A large program can contain thousands of nodes. Initially show only high-level nodes and let users expand branches of interest.

### 8.3. Error Nodes

Parser recovery may generate error nodes or missing tokens. The visualizer should mark them clearly so users distinguish valid constructs from guesses made to continue parsing.

### 8.4. Bidirectional Source Linking

Selecting a node in the tree can highlight its source span. Conversely, selecting a DSL snippet can highlight the corresponding node. If multiple nodes map to one span, the UI can display a list rather than picking arbitrarily.

### 8.5. Displaying Types and Symbols

An AST viewer can toggle metadata layers to display inferred types, resolved symbols, scopes, or constant values. This is valuable for DSL developers but can clutter basic views, so provide a toggle.

## 9. Visualizing Dependency Graphs and Workflows

Dependency graphs illustrate ordering and relationships among tasks.

### 9.1. Nodes and Edges

Nodes can represent tasks, modules, resources, or stages. Edges can represent:

- Data dependencies.
- Execution dependencies.
- Imports/references.
- Resource ownership.
- Triggers or event subscriptions.

Distinguish edge kinds with labels or line styles, not solely color.

### 9.2. Topological Order

For DAGs, the visualizer can arrange nodes into topological layers. Nodes in the same layer can run concurrently barring other resource constraints.

### 9.3. Critical Path

If duration estimates or runtime measurements exist, highlight the critical path. Clearly label whether numbers are estimated or actual.

### 9.4. Cycle Detection

If a graph contains dependency cycles disallowed by the DSL, the visualizer can highlight the cycle-forming edges and surface the matching diagnostic.

### 9.5. Groups and Subgraphs

Large workflows can group nodes by module, stage, environment, or task kind. Users expand groups to inspect details.

### 9.6. Task Status

In runtime views, nodes may have states such as queued, ready, running, waiting, succeeded, failed, cancelled, or skipped. Encode state with text labels or icons alongside colors so users never rely on color alone.

## 10. Visualizing Control Flow and Data Flow

Control flow and data flow answer two distinct questions: which paths execution can take, and how values move through computations.

### 10.1. CFG Viewer

A CFG viewer displays:

- Basic blocks.
- Instructions within each block.
- Branch conditions.
- Predecessors and successors.
- Loop back-edges.
- Entry and exit blocks.
- Exception edges if supported by the IR.

Users can select a block to view instructions, dominators, or reachability metadata.

### 10.2. Data-Flow Viewer

A data-flow viewer shows values, operations, and uses. In SSA form, each value has a single definition; phi nodes or block arguments show where values merge across paths.

### 10.3. Def-Use Navigation

Selecting a value can highlight its definition and all its uses. This helps track down where a value is overwritten, unused, or propagated incorrectly.

### 10.4. Memory Effects

Loads, stores, and side-effecting calls should be marked differently from pure computations. The visualizer can show which memory regions or resources an instruction reads or writes if the compiler supplies alias/effect metadata.

### 10.5. Limiting Graph Density

A data-flow graph can become extremely dense. Avoid rendering every edge simultaneously. Filter by selected value, operation type, or block scope.

## 11. Visualizing IR and Compiler Passes

An IR visualizer helps compiler engineers inspect lowering and optimization.

### 11.1. Viewing Multiple IR Levels

Tabs or panels can display:

- AST.
- High-level IR.
- Mid-level IR.
- Low-level IR.
- Bytecode.

Each tier serves a distinct purpose. Do not assume a one-to-one mapping between nodes across tiers.

### 11.2. Comparing Before and After a Pass

A diff view can highlight:

- Added nodes.
- Removed nodes.
- Replaced nodes.
- Modified edges or blocks.
- Updated types or metadata.

### 11.3. Transformation Lineage

Current nodes can link back to the source nodes that produced them. When multiple nodes fuse or one node lowers into several instructions, the UI must represent many-to-many lineage.

### 11.4. Pass Timeline

Display a pass list with durations, before/after node counts, and statuses. Selecting a pass opens its IR snapshot or diff.

### 11.5. Explaining Optimizations

The visualizer can show applied rules and the conditions that triggered a decision. If an optimizer rejects a transformation, the rejection reason can appear in an explanation panel.

## 12. Visualizing Execution Plans

An execution plan shows how the backend intends to run a DSL program.

Query plan example:

~~~text
Read Orders
     |
     v
Filter status = PAID
     |
     v
Project customer_id, amount
     |
     v
Group by customer_id
     |
     v
Write Summary
~~~

The visualizer can display:

- Operation type.
- Inputs and outputs.
- Estimated row counts or cost.
- Actual row counts or duration when runtime data exists.
- Partitioning or parallelism.
- Indexes, join strategies, or source capabilities.

### 12.1. Estimated vs. Actual

Pre-run estimates differ from post-run measurements. The UI must clearly separate them so users do not confuse estimated cost with actual duration.

### 12.2. Plan Comparison

Comparing two plans reveals whether the optimizer reordered joins, pushed filters to sources, or changed scan methods. Tie compared plans to the same input snapshot or clearly mark differing conditions.

### 12.3. Plans and Semantics

A clean or low-cost plan does not prove correctness. Visualizers explain structure; correctness still requires semantic checks and execution tests.

## 13. Visualizing Runtime and Concurrency

A runtime visualizer reveals what actually happened during execution.

### 13.1. Timeline

A timeline can assign one lane per task or worker:

~~~text
Time  ---------------------------------------------------->
Worker 1 |---- Load Orders ----|--- Transform ---|
Worker 2 |--- Load Customers ---|------ Wait -----|
Worker 3 |------ Idle ----------|--- Build Report |
~~~

It helps separate active execution time from wait time and exposes idle workers or blocked tasks.

### 13.2. Event Stream

Events such as `task.created`, `task.started`, `task.waiting`, `task.completed`, and `task.failed` can appear on a timeline or event list.

### 13.3. Causal Links

One task may launch because another finished or sent a message. Causal edges explain why an event occurred.

### 13.4. Lock and Resource Contention

If the runtime emits relevant telemetry, the visualizer can show time spent waiting on locks, semaphores, connection pools, or queues. Distinguish resource wait time from CPU time.

### 13.5. Distributed Traces

Tasks can run across multiple processes or services. Trace contexts and span IDs connect events across the system. Visualizers must account for clock skew when comparing timestamps from different machines.

### 13.6. Sensitive Runtime Data

Timelines should not display raw payloads or secrets merely to illustrate flow. Usually IDs, event types, timestamps, and authorized metadata suffice.

## 14. Interacting with a Visualizer

A visualizer becomes far more useful when users can explore data rather than staring at static images.

### 14.1. Select

Click a node or edge to inspect properties, source locations, and connected relationships.

### 14.2. Hover

Hovering can display concise tooltips showing node kind, data type, status, or duration. Tooltips should not hold massive text blocks.

### 14.3. Zoom and Pan

Zoom changes magnification; pan shifts the viewport. Always provide fit-to-view and reset-zoom controls so users never get lost off-canvas.

### 14.4. Expand and Collapse

Allow expanding modules, subtrees, or groups. When collapsed, show child counts and aggregated status.

### 14.5. Search and Filter

Let users search by task name, symbol, operation, diagnostic code, or status. Filtering hides irrelevant nodes.

### 14.6. Focus Mode

Focus mode keeps the selected node and its immediate neighbors visible while dimming or hiding the rest. This tames large graphs.

### 14.7. Navigate to Source

Selecting a source-mapped node can instruct the editor to open the file and jump to the corresponding range. If the document version has changed, the server must re-resolve positions or warn about stale mappings.

### 14.8. Navigate to Related Nodes

Commands like show dependencies, show uses, show callers, or show provenance help users traverse relationships directionally.

## 15. Linking a Visualizer with a Language Server

The Language Server Protocol standardizes features like diagnostics, hover, definition, references, and code actions. LSP does not define a universal protocol for every DSL diagram type. Therefore, visualizers often combine standard LSP capabilities with client extensions or custom UIs.

### 15.1. Source Mapping

Whether rendered in a webview or native UI, each node can hold a URI and range. When a user clicks a node, the extension calls the editor API to jump to source.

### 15.2. Definition and References

Visualizers can leverage symbol resolution to link nodes to declarations and references, reusing corresponding LSP requests for navigation.

### 15.3. Code Lenses and Commands

Code lenses or commands can open a view, such as View Dependency Graph or Show Execution Plan. This brings visualization into the editor workflow without embedding diagrams inside source text.

### 15.4. Custom Requests

If specialized data like AST graphs or runtime plans is required, client and server can define custom requests/notifications. Version the schema and check capabilities to avoid breaking unsupported clients.

### 15.5. Webviews or Panels

An extension can open a dedicated webview/panel to render diagrams. Validate messages between webview and extension, sanitize incoming data, and restrict web content privileges.

### 15.6. Avoid Blocking Language Requests

Building large graphs or computing layouts can be expensive. Run them on background workers, cache layouts when possible, and never block core requests like hover or completion.

## 16. Updating Visuals on Source Changes

Visualizers can reflect edits live as documents change.

### 16.1. Full Rebuild

For small documents, rebuilding the entire view model and layout after each analysis pass can be simple and reliable.

### 16.2. Incremental Updates

For large graphs, update only affected nodes and edges. This requires stable IDs and accurate dependency tracking.

### 16.3. Preserving Selection

If a selected node still exists after an update, keep it selected. If replaced, transfer selection to its successor via transformation lineage if applicable.

### 16.4. Stale Views

If a visualization comes from an older document version, show the version or a stale indicator. Never mislead users into thinking an outdated diagram reflects the latest code.

### 16.5. Debouncing and Cancellation

Graph requests can use debouncing and cancellation like diagnostics. Cancel obsolete layout jobs when newer data arrives.

### 16.6. Synchronizing Multiple Panels

If an editor shows source, AST, and runtime views together, selection can sync across panels. Prevent event loops where Panel A updates Panel B, which fires selection back to Panel A.

## 17. Visualizing Version Differences

Diff views help compare two states of a DSL or internal representation.

### 17.1. Source Diff

Compares source text by line or token. Suits direct syntactic edits.

### 17.2. Structural Diff

Compares ASTs or schemas structurally rather than textually. For example, reordering properties that have no ordering semantics might produce no structural diff.

### 17.3. Graph Diff

Compares nodes and edges:

- Added nodes.
- Removed nodes.
- Nodes with altered properties.
- Added or removed edges.
- Changed dependencies.

### 17.4. Semantic Diff

Semantic diff tries to express what a change means—such as timeout rising from 10s to 30s, or Task B now depending on Task A. It requires schemas and DSL semantics, not just text comparison.

### 17.5. Matching Nodes Across Versions

Node IDs may shift after parsing or lowering. Match nodes using stable symbol IDs, source lineage, node kinds, and neighborhood structure. Treat heuristic matching as potentially uncertain.

## 18. Readability and Visual Design

A good visualizer prioritizes clarity over decoration.

### 18.1. Hierarchy

Use size, placement, and grouping to show hierarchy. Avoid making every node stand out equally.

### 18.2. Color Semantics

Colors should carry consistent meaning, such as error, warning, success, or operation kind. Pair them with labels, icons, or line styles so users do not rely solely on color.

### 18.3. Labels

Keep node labels concise using recognizable names or operations. Place verbose details in tooltips or inspectors.

### 18.4. Edge Labels

When two nodes share multiple relationships, edge labels distinguish data dependencies from execution dependencies. Prevent edge labels from overlapping.

### 18.5. Legends

Diagrams with multiple node or edge kinds need a legend explaining symbols, colors, and line styles.

### 18.6. Layout Density

Overcrowded nodes or crossing edges hurt legibility. Group nodes, collapse subtrees, or show only relevant neighborhoods.

### 18.7. Do Not Use Shape as the Sole Semantic Cue

If diamonds mean decisions and rectangles mean tasks, include text labels or a legend. Shapes can be lost when exporting to certain formats.

## 19. Accessibility

Visualizers must be usable via keyboard and assistive technologies.

Key principles:

- Every important action is keyboard-accessible.
- Nodes and edges have accessible names.
- Focus indicators are clearly visible.
- Color contrast meets readability standards.
- Status is never conveyed by color alone.
- Offer tree/table or textual alternatives for complex graphs.
- Tooltips are never the sole location for essential info.
- Support zoom and reduced motion where appropriate.

For graphs, keyboard navigation can move across edges between nodes, open inspectors, and jump to source.

## 20. Performance with Large Datasets

ASTs or dependency graphs can hold tens of thousands of nodes. Rendering everything at once can freeze the UI or exhaust memory.

### 20.1. Virtualization

Render only nodes within the viewport or visible rows in trees/tables. This sharply reduces UI elements.

### 20.2. Level of Detail

When zoomed out, show groups or summary nodes. When zoomed in, reveal individual instructions and labels.

### 20.3. Clustering

Group nodes by module, function, task group, or schema namespace. Let users expand clusters on demand.

### 20.4. Lazy Loading

Load subtrees or metadata only when expanded. The server can supply children per request.

### 20.5. Layout Workers

Run layout calculations off the UI thread. Check graph versions before applying completed layouts.

### 20.6. Incremental Layout

If only one subgraph changed, re-layout that region while keeping the rest steady. Balance stability against overall layout quality when new edges affect neighbors.

### 20.7. Data Limits

Servers can cap node/edge counts per response, paginate, or ask users to narrow the scope. If truncated, clearly inform the UI so users do not mistake a partial graph for complete.

## 21. Security in Visualization

Visualizers may display source contents, file paths, resource names, endpoints, secret references, or runtime metadata.

Principles:

1. Load only data the user is authorized to access.
2. Never display secret values in node labels or tooltips.
3. Redact sensitive paths and endpoints when necessary.
4. Validate URIs and source ranges before navigating.
5. Treat messages from webviews or plugins as untrusted input.
6. Never execute DSL code merely because a user opens a visualizer.
7. Cap graph and payload sizes.
8. Keep sensitive data out of telemetry and exported images.
9. Enforce CSP and minimal privileges for webviews when supported.
10. Re-check permissions when reopening saved or shared artifacts.

Visualization is a presentation layer. Seeing a resource does not imply permission to execute or modify it.

## 22. Exporting and Sharing Diagrams

Users often want to embed diagrams in docs, issues, or reviews.

Common formats:

- SVG: vector format, ideal for docs and zooming.
- PNG: raster image, broadly compatible.
- PDF: printable or archival documents.
- JSON: structured data for downstream tooling.
- DOT/Graphviz: graph descriptions renderable by Graphviz tools.
- Mermaid: text-based diagrams suited for Mermaid-enabled documentation.

### 22.1. Preserving Semantics in Exports

Keep titles, legends, node labels, edge directions, and statuses. If the export format is non-interactive, include source references as text or links.

### 22.2. Selective Exports

Allow exporting either the full graph or only the selected region. Clearly mark when an export is a subset.

### 22.3. Snapshots and Provenance

Exports can record artifact name, DSL version, timestamp, and compiler version when appropriate. Omit sensitive details by default.

### 22.4. Reconstructability

To reopen a visualization later, save the view model or reference the exact artifact and version. Saving only an image forfeits interactivity and source navigation.

## 23. Implementing a View Model in Java

A Java backend can produce an intermediate model for the UI to render.

### 23.1. Nodes and Edges

~~~java
import java.util.List;

record SourceRange(
    String uri,
    int startLine,
    int startCharacter,
    int endLine,
    int endCharacter
) {
}

record VisualNode(
    String id,
    String kind,
    String label,
    String state,
    SourceRange source,
    List<String> tags
) {
}

record VisualEdge(
    String id,
    String from,
    String to,
    String kind,
    String label
) {
}
~~~

Records are available since Java 16. On earlier versions, use standard immutable classes.

### 23.2. Graph Model

~~~java
import java.util.List;

record VisualGraph(
    String graphId,
    String version,
    List<VisualNode> nodes,
    List<VisualEdge> edges
) {
}
~~~

Build the graph model from an existing AST, IR, or execution plan—never re-parse source inside the UI.

### 23.3. Adapter from a Dependency Graph

~~~java
VisualGraph toVisualGraph(Workflow workflow) {
    List<VisualNode> nodes = workflow.tasks().stream()
        .map(task -> new VisualNode(
            task.id(),
            "task",
            task.name(),
            task.state(),
            task.sourceRange(),
            List.of()
        ))
        .toList();

    List<VisualEdge> edges = workflow.dependencies().stream()
        .map(dependency -> new VisualEdge(
            dependency.id(),
            dependency.fromTaskId(),
            dependency.toTaskId(),
            "dependency",
            "depends on"
        ))
        .toList();

    return new VisualGraph(
        workflow.id(),
        workflow.version(),
        nodes,
        edges
    );
}
~~~

This is pseudocode based on illustrative `Workflow` types. The adapter keeps mapping logic server-side; the renderer can change without touching the domain model.

### 23.4. Validating the Graph Before Sending

Before emitting the view model, the server should verify:

- Node IDs are unique within the graph.
- All edge endpoints reference existing nodes.
- Source ranges fall within document bounds or are marked as sourceless.
- Kinds and states belong to supported sets.
- Payloads stay within allowed limits.

This validates visualization data structures; it does not replace DSL semantic validation.

## 24. Integrating Visualization with the Compiler and Runtime

Visualizers must pull data from authoritative sources.

### 24.1. AST Provider

The parser supplies an AST snapshot per document version. The visualizer builds tree views from it.

### 24.2. IR Provider

The compiler supplies IR snapshots before and after each pass, complete with node IDs, source provenance, and pass metadata to support diffs.

### 24.3. Plan Provider

The backend provides execution plans with estimates and capability metadata. The runtime can enrich them with actual metrics post-execution.

### 24.4. Runtime Event Provider

The runtime emits events carrying task IDs, timestamps, states, and trace contexts. The visualizer aggregates them into timelines or graph states.

### 24.5. Version Consistency

Attach a version or snapshot ID to every response. Never mix an AST from a newer version with diagnostics or source maps from an older version without explicit rules.

### 24.6. Avoid Coupling to Unstable Internals

If the UI directly accesses internal compiler classes, implementation changes will break the visualizer. Adapters and versioned view-model schemas establish a stable boundary.

## 25. Testing a Visualizer

Testing a visualizer covers data, interactions, and presentation.

### 25.1. Adapter Tests

Supply sample ASTs, IRs, or workflows and verify nodes/edges are generated properly, IDs remain stable as required, and source mappings are preserved.

### 25.2. Graph Invariant Tests

Check for duplicate IDs, dangling edges pointing to missing nodes, invalid source ranges, and unsupported states.

### 25.3. Layout Tests

On sample graphs, check that nodes do not overlap severely, edges point in the right direction, and layouts are deterministic when configured.

### 25.4. Interaction Tests

Cover select, hover, expand/collapse, search, filter, zoom, pan, and navigate-to-source.

### 25.5. Version Tests

Generate a graph for an older version, update the source, and deliver responses out of order. Verify the UI never overwrites a newer graph with an older one.

### 25.6. Large-Graph Tests

Benchmark view-model construction, layout, and rendering on large graphs. Verify virtualization, lazy loading, and payload limits.

### 25.7. Accessibility Tests

Check keyboard navigation, focus order, screen-reader labels, contrast, and alternative representations.

### 25.8. Export Tests

Verify SVG/PNG/PDF or JSON exports preserve labels, edges, legends, and required source metadata. Verify sensitive content is redacted per policy.

### 25.9. Security Tests

Test invalid webview payloads, out-of-workspace URIs, oversized graphs, and untrusted metadata. Ensure the UI never interprets data as executable HTML or script.

## 26. Common Pitfalls

### 26.1. Using One Diagram Type for All Data

ASTs, dependency DAGs, and runtime timelines answer different questions. Match the visual form to the relationship being explained.

### 26.2. Cramming Too Much Info into Nodes

Nodes packed with long labels, types, sources, costs, and metadata become unreadable. Display core identifiers on nodes; move details into inspectors or tooltips.

### 26.3. Missing Source Mappings

Users spot an erroneous node but cannot tell which line to edit. Retain URIs, ranges, and versions to jump back to DSL source.

### 26.4. Layout-Dependent IDs

When layout shifts, nodes appear new and selections break. Base IDs on data identity, never coordinates.

### 26.5. Re-Laying Out the Whole Graph on Every Edit

Users lose orientation and struggle to track edits. Prefer stable layouts or incremental updates where feasible.

### 26.6. Mixing Estimated and Actual Metrics

Cost estimates are not actual runtimes. Label clearly and cite metric sources.

### 26.7. Failing to Flag Stale Data

Outdated diagrams mislead decisions. Attach document versions or snapshot IDs and refresh when sources change.

### 26.8. Encoding State by Color Alone

Color-blind users or low-contrast displays may miss distinctions. Pair color with icons, labels, or line styles.

### 26.9. Rendering Entire Large Graphs

Drawing tens of thousands of nodes at once stalls the UI. Use virtualization, grouping, lazy loading, and focus mode.

### 26.10. Letting the UI Parse the DSL

A UI parser may diverge from the compiler parser, causing inconsistent interpretations. Build view models from authoritative server or compiler models.

### 26.11. Trusting Webview Messages

UI messages can be forged or malformed. Validate commands, IDs, URIs, and permissions before acting.

### 26.12. Treating Visualization as Proof of Correctness

Diagrams aid comprehension, not formal correctness. Rely on compiler validation, tests, and runtime guarantees.

## 27. Process for Building a DSL Visualizer

An implementation sequence might include:

1. **Identify users and questions.** Clarify whether it serves DSL authors, compiler engineers, or operators.
2. **Choose models to display.** AST, symbol graph, dependency graph, CFG, data flow, IR, plan, or timeline.
3. **Identify data sources.** Parser, compiler, language server, runtime, or saved artifacts.
4. **Design the view model.** Define nodes, edges, IDs, source mappings, metadata, and versioning.
5. **Select diagram forms.** Tree, graph, layered DAG, timeline, table, or sequence diagram.
6. **Choose layout and renderer.** Consider scale, platform, interactivity, and accessibility.
7. **Integrate navigation.** Link nodes to source, definitions, references, diagnostics, and runtime events.
8. **Design updates.** Snapshots, incremental updates, debouncing, cancellation, and stale states.
9. **Add interactions.** Search, filter, select, inspector, expand/collapse, zoom, and export.
10. **Handle scale.** Virtualization, clustering, lazy loading, and payload limits.
11. **Protect sensitive data.** Authorization, redaction, URI validation, and webview security.
12. **Test.** Adapters, graph invariants, layout, interactions, versions, performance, and accessibility.
13. **Measure usage.** Monitor latency, graph sizes, and user workflows to refine the tool.

A visualizer can start small—such as a dependency graph with source navigation—and later expand to ASTs, plans, runtime timelines, or transformation diffs while reusing the same view model and navigation infrastructure.

## 28. Self-Check Questions

1. What is a visualizer, and how does it support DSL users?
2. Distinguish between a CST and an AST; when should each be shown?
3. When should you use a tree view, graph view, timeline, sequence diagram, or table?
4. What relationships do dependency graphs, control-flow graphs, and data-flow graphs show?
5. What components typically make up a visualizer architecture?
6. Why should the view model be decoupled from internal compiler structures?
7. What requirements must node IDs and edge IDs meet to support updates?
8. Which data types suit tree layout, layered layout, and force-directed layout?
9. How does an AST visualizer aid parser debugging and source navigation?
10. How does an IR visualizer help track compiler passes and transformation lineage?
11. How should estimated costs and actual runtime metrics be presented?
12. How can timelines expose waiting tasks or resource contention?
13. Which LSP capabilities pair well with a visualizer, and why do diagrams still often require custom UI or extensions?
14. Why must graphs be tagged with document versions or snapshot IDs?
15. What problems do virtualization, clustering, and lazy loading solve?
16. State the accessibility principles for interactive graphs.
17. What security risks arise when visualizers display source code and runtime metadata?
18. Propose a visualizer for a workflow DSL covering tasks, dependencies, runtime statuses, and source mappings; describe its view model, layout, and user interactions.
