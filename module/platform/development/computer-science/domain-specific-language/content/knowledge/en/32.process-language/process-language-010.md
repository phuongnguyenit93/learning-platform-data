# Process Visualization

## 1. What is process visualization in a DSL?

In a process-specific language (process DSL), designers describe how work flows through steps, conditions, events, decision branches, and states. DSL source code can be very precise yet hard to picture when a process involves many branches, loops, parallel tasks, or interactions across multiple roles.

**Process visualization** is transforming a process model into a graphical representation so users understand its structure, paths, conditions, and relationships among components. Diagrams can be generated automatically from DSL source, edited via a visual interface, or synchronized bidirectionally with the source model.

Example source:

~~~text
process "OrderFulfillment" {
    start
    task "Validate order"
    decision "Payment valid?"
        yes -> task "Reserve stock"
        no  -> task "Reject order"
    task "Ship order"
    end
}
~~~

This can be rendered as a diagram:

~~~text
          +-------+
          | Start |
          +---+---+
              |
              v
      +---------------+
      | Validate order|
      +-------+-------+
              |
              v
       +--------------+
       |Payment valid?|
       +---+------+---+
          yes     no
           |       |
           v       v
    +-----------+ +-------------+
    |Reserve    | |Reject order |
    |stock      | +------+------+
    +-----+-----+        |
          |              |
          v              v
       +-------------------+
       |     Ship order    |
       +---------+---------+
                 |
                 v
              +-----+
              | End |
              +-----+
~~~

The diagram above illustrates structure only. If the `no` branch terminates the process immediately, it must not connect onward to `Ship order`; if two branches converge, the model must show an explicit merge point. Diagrams must accurately reflect DSL semantics rather than merely prettifying source code.

Visualization helps:
- Quickly grasp workflow and decision points.
- Spot branches, loops, parallelism, and termination points.
- Discuss processes with stakeholders who do not read DSL code.
- Detect isolated steps or unreachable paths.
- Navigate from diagram nodes back to source code.
- Monitor running or failing executions.
- Compare process versions.
- Support documentation, reviews, and onboarding.

## 2. Process models and diagrams are two distinct layers

A process has semantics independent of how it is drawn. The process model describes what happens and under what conditions; the diagram describes how those elements are laid out on a 2D plane.

For example, two diagrams can arrange nodes differently while representing the exact same graph. Conversely, two visually similar diagrams can have different semantics if one arrow represents sequence flow while another represents data dependency.

Distinguish these layers:

| Layer | Contents |
|---|---|
| Source DSL | Syntax written by the user |
| Process model | Tasks, events, gateways, transitions, and relationships |
| Semantic graph | Control flow, data flow, dependencies, and state transitions |
| Diagram model | Nodes, edges, labels, groups, lanes, and display metadata |
| Layout | Coordinates, dimensions, direction, and edge routing |
| Renderer | Draws the diagram to SVG, canvas, or an editor UI |

Diagrams should not become the sole source of semantics if DSL source is the authoritative artifact. Node coordinates can be stored as presentation metadata, but must never be confused with execution order.

## 3. Types of processes that can be visualized

### 3.1. Sequential workflows

A sequential workflow consists of tasks executed in order:

~~~text
Start -> Validate -> Approve -> Notify -> End
~~~

This suits simple flowcharts or activity diagrams.

### 3.2. Conditional processes

A decision node picks a path by condition:

~~~text
          +-----------+
          | Check age |
          +-----+-----+
                |
           +----+----+
           | >= 18 ? |
           +----+----+
              /  \
            yes  no
             |    |
             v    v
          Allow  Deny
~~~

Diagrams need labels on each outgoing edge so readers understand which condition selects each branch.

### 3.3. Processes with loops

A workflow can loop until a completion condition holds:

~~~text
      +---------+
      | Process |
      +----+----+
           |
           v
      +---------+
      | Done?   |
      +----+----+
        no | yes
           |
       +---+
       |
       +------> Process
~~~

Distinguish conditional loops, error retries, and loops over collection elements. They may look alike visually yet carry different semantics and bounds.

### 3.4. Parallel processes

A step can split into multiple concurrent branches:

~~~text
             +----------+
             | Start    |
             +----+-----+
                  |
             +----+----+
             | Fork    |
             +--+---+--+
                |   |
          +-----+   +------+
          v                v
     +---------+      +---------+
     | Check   |      | Reserve |
     | credit  |      | stock   |
     +----+----+      +----+----+
          |                |
          +-------+--------+
                  |
             +----+----+
             | Join    |
             +----+----+
                  |
                  v
                End
~~~

Diagrams must express fork/join semantics. Two arrows leaving a node do not automatically mean parallel execution; in a DSL, they may represent mutually exclusive alternatives.

### 3.5. State machines

State machines focus on states and state-changing events:

~~~text
[DRAFT] --submit--> [PENDING]
[PENDING] --approve--> [APPROVED]
[PENDING] --reject--> [REJECTED]
[APPROVED] --ship--> [SHIPPED]
~~~

State diagrams suit business objects with clear lifecycles such as orders, tickets, contracts, or approval requests.

### 3.6. Multi-role interactive processes

When multiple departments or systems participate, swimlane diagrams show who owns each task. Lanes can represent:
- End users.
- Operations staff.
- Backend services.
- Payment systems.
- Inventory systems.
- External systems.

## 4. Choosing the right notation

Not every process should use the same diagram type.

| Notation | Focus | When appropriate |
|---|---|---|
| Flowchart | Steps and control branches | Small processes, quick explanations |
| BPMN | Events, tasks, gateways, participants, and message flows | Business processes across multiple roles |
| UML Activity Diagram | Activities, control flow, fork/join, and partitions | Describing system or algorithmic workflows |
| State Machine Diagram | States, events, guards, and transitions | Lifecycle of a single entity |
| Sequence Diagram | Chronological messages across participants | Service or actor interactions |
| Data Flow Diagram | Data movement and transformation | Pipelines or data flows |
| Petri Net | Places, transitions, and tokens | Concurrency, synchronization, and resource constraints |

### 4.1. Flowcharts

Flowcharts are simple, readable, and suit high-level overviews. However, with multiple participants, message events, or compensations, flowcharts may lack expressive power.

### 4.2. BPMN

BPMN (*Business Process Model and Notation*) provides concepts such as:
- Events: start, intermediate, and end.
- Activities: tasks and subprocesses.
- Gateways: exclusive, inclusive, and parallel.
- Sequence flow.
- Message flow.
- Pools and lanes.
- Boundary events.
- Timers, errors, and compensation.

If a DSL uses BPMN-like semantics, corresponding constructs can map directly. If the DSL has distinct semantics, never slap BPMN names onto nodes merely because shapes look similar.

### 4.3. UML Activity Diagrams

Activity diagrams suit describing control flow, object flow, partitions, decision/merge nodes, and fork/join. They are often used for system-level or algorithmic processes.

### 4.4. State machine diagrams

State machines emphasize an object's states, triggers, guards, transition actions, and entry/exit actions. They do not replace workflow diagrams when the goal is showing task sequences across multiple actors.

### 4.5. Sequence diagrams

Sequence diagrams depict messages among participants along a timeline. They are useful when a DSL process invokes multiple services or APIs and readers need to see request/response ordering.

### 4.6. Data flow diagrams

Data flow diagrams highlight data sources, processes, stores, and sinks. A process can have valid control flow while its data flow lacks an input or produces an unused output; the two perspectives must remain distinct.

### 4.7. Petri nets

Petri nets represent states as places, actions as transitions, and tokens as current conditions. They can model concurrency, synchronization, deadlocks, and resource sharing. This notation is more specialized than flowcharts and requires explanation for unfamiliar readers.

## 5. Mapping DSLs to diagrams

### 5.1. Model-to-view pipeline

A typical pipeline consists of:

~~~text
DSL Source
    |
    v
Parser / Semantic Analyzer
    |
    v
Process Model
    |
    v
Normalized Semantic Graph
    |
    v
Diagram Projection
    |
    v
Layout Engine
    |
    v
Renderer
    |
    v
Interactive Diagram
~~~

- Parser recognizes source syntax.
- Semantic analyzer resolves names, conditions, and references.
- Process model represents business elements.
- Semantic graph normalizes relationships among them.
- Diagram projection chooses a notation and translates semantic elements into diagram elements.
- Layout engine computes coordinates and edge routes.
- Renderer displays the result.

Separating these stages allows changing the visual presentation without altering process semantics.

### 5.2. Node mapping

Each node in the process model can map to one or more diagram nodes.

Examples:

| DSL construct | Diagram element |
|---|---|
| start | Start event |
| end | End event |
| task | Task/activity |
| decision | Exclusive gateway |
| parallel | Parallel gateway or fork |
| wait | Timer/intermediate event |
| call process | Subprocess/call activity |
| state | State node |
| transition | Directed edge |
| participant | Pool or lane |

Mappings must match DSL semantics. A construct might lack a direct shape equivalent in the chosen notation; in that case, use a custom shape or annotation.

### 5.3. Edge mapping

Common relationships that must be distinguished:
- Sequence flow: execution control order.
- Conditional flow: guarded edge.
- Message flow: exchange between participants.
- Data dependency: one step consuming another step's output.
- State transition: moving from one state to another.
- Association: linking annotations or artifacts.

Do not draw all relationships with identical arrows, as readers can misinterpret their meaning.

### 5.4. Stable element identity

Nodes and edges need stable IDs to:
- Link diagrams to source code.
- Preserve layouts across source edits.
- Synchronize selections.
- Attach runtime execution states.
- Compare versions.
- Anchor comments or review annotations.

Never use line numbers as IDs because inserting a line shifts identities. Use explicit IDs in the DSL, generated stable IDs, or model-element identities with clear migration rules.

## 6. Control flow and data flow

### 6.1. Control flow

Control flow shows which step can execute next—for example, task B starts after task A finishes, or a decision picks one of two branches.

Control flow is usually drawn with directed edges.

### 6.2. Data flow

Data flow shows how data is created, read, transformed, and passed between steps:

~~~text
[Read Order] --order--> [Validate]
[Validate] --validOrder--> [Approve]
[Approve] --approvalResult--> [Notify]
~~~

Data flow can be a separate graph or overlaid onto a process diagram.

### 6.3. Distinguishing control edges from data edges

One step can pass data to another without dictating execution order; conversely, control flow can connect two steps that do not share direct outputs.

Diagrams must distinguish them via line styles, colors, labels, or layers. Do not rely on color alone since users may be colorblind or print in grayscale.

### 6.4. Data mapping

For tasks with input/output mappings, diagrams can show:
- Input parameters.
- Output variables.
- Data transformations.
- Data store reads/writes.
- Schema/type information.

At the overview level, display only key data names; put full mapping details inside a properties panel to avoid cluttering the diagram.

## 7. Decision gateways and branch conditions

Decision nodes show where a process selects a path.

Example:

~~~text
decision "Payment status"
    when payment.status == "PAID" -> ship
    when payment.status == "FAILED" -> reject
    otherwise -> retry
~~~

The diagram can render the gateway with labels on each outgoing edge.

### 7.1. Exclusive gateways

Exclusive gateways select exactly one valid branch. They need:
- Clear conditions.
- Precedence rules if conditions can overlap.
- A default branch or behavior when no branch matches.

### 7.2. Inclusive gateways

Inclusive gateways can select one or more branches. They differ from exclusive gateways because multiple branches can run together. The corresponding join must wait for the exact set of activated branches under process semantics.

### 7.3. Parallel gateways

Parallel gateways activate multiple branches simultaneously or synchronize branches at a join point. Render forks and joins clearly so readers do not mistake them for choices.

### 7.4. Default flows

A default edge is taken when no other condition holds. Diagrams should mark default edges so readers recognize the fallback path.

### 7.5. Guard expressions

Conditions can be long or contain multiple predicates. Diagrams should display shortened labels and allow opening the full expression in a panel or tooltip. Never truncate content without providing a way to inspect the full condition.

## 8. Events, timers, errors, and compensation

Real-world processes include events beyond ordinary tasks.

### 8.1. Start and end events

Start events mark where an instance begins. End events mark how it finishes. There can be multiple end types:
- Normal completion.
- Error termination.
- Cancellation.
- Branch or subprocess termination.

Where semantics differ, diagrams must use distinct icons/shapes and labels.

### 8.2. Intermediate events

Intermediate events occur mid-process:
- Message received.
- Timer elapsed.
- Signal received.
- Condition became true.
- Error caught.

They express waiting periods and external system interactions.

### 8.3. Boundary events

Boundary events attach to an activity, such as a timeout or error occurring while a task runs. Diagrams must show whether the event interrupts the task or is non-interrupting.

### 8.4. Compensation

Compensation describes compensating actions when a process already created a side effect before later failing—for example, releasing reserved stock when payment fails.

Compensation is not automatic database rollback. It is a distinct business action and should be represented with notations or edges distinct from regular sequence flows.

### 8.5. Retries

Retries can be drawn as loops, yet must show:
- Retry trigger.
- Maximum attempts.
- Delay/backoff.
- Retryable error categories.
- Action when retries are exhausted.

An unbounded loop and a bounded retry should not look identical without annotations.

## 9. Swimlanes, pools, and participants

Swimlane diagrams partition a process by responsibility.

Example:

~~~text
+----------------------+----------------------+----------------------+
| Customer             | Order Service        | Payment Service      |
+----------------------+----------------------+----------------------+
| Submit order         |                      |                      |
|--------------------->| Validate order       |                      |
|                      | Request payment      |--------------------->|
|                      |                      | Authorize payment    |
|                      |<---------------------| Payment result       |
| Receive confirmation | Complete order       |                      |
+----------------------+----------------------+----------------------+
~~~

### 9.1. Pools and lanes

A pool typically represents an independent participant such as an organization or process participant. Lanes divide responsibilities within a participant, such as teams or services.

### 9.2. Assignment

Each task can be assigned to:
- A role.
- A user group.
- A department.
- A service.
- An external participant.

Diagrams should distinguish owner, executor, and initiator if the DSL models those roles separately.

### 9.3. Message flows

Message flows depict exchanges between participants. They are not the same as sequence flows within a single process. In BPMN-like notations, follow rules connecting pools and lanes properly.

### 9.4. Lanes do not equate to threads

Lanes represent model-level responsibility or participants. They do not automatically mean tasks run on separate OS threads or processes. Concurrency must originate from DSL semantics.

## 10. Subprocesses and process hierarchy

Large processes can be factored into subprocesses or reusable processes.

An overview diagram can show a collapsed subprocess:

~~~text
+--------------------------+
| Process payment          |
|       +-------------+    |
|       | 3 steps ... |    |
|       +-------------+    |
+--------------------------+
~~~

When expanded, users see the internal steps.

### 10.1. Collapsed and expanded views

Collapsed views keep overview diagrams readable. Expanded views let users inspect details. Preserve the same process identity across both modes.

### 10.2. Call activities

A process can invoke another reusable process. Diagrams should distinguish:
- Inline subprocesses.
- Calls to shared processes.
- Event subprocesses.
- Embedded workflows.

### 10.3. Boundaries and scopes

Subprocesses can have their own variable scopes, error boundaries, and transaction boundaries. When showing details, display scopes so users understand where data and errors are handled.

## 11. Layout engines and diagram layout

Once a diagram graph exists, the layout engine computes node coordinates and edge paths.

### 11.1. Layout types

| Layout | Characteristics | Best suited for |
|---|---|---|
| Hierarchical / layered | Arranges nodes in tiers | Left-to-right or top-to-bottom flows |
| Tree | One root, branching descendants | Decision trees or hierarchies |
| Force-directed | Nodes positioned by simulated forces | Dependency graphs, relationship networks |
| Orthogonal | Horizontal/vertical edges, right angles | Business workflows |
| Circular | Nodes arranged on a circle | Cyclic relationships or state overviews |
| Manual | User places positions explicitly | Diagrams needing curated editorial layouts |

Flowcharts generally suit hierarchical layouts. Dependency graphs can fit force-directed layouts, which are poor choices for most workflows because execution order becomes hard to read.

### 11.2. Direction

Layouts can flow:
- Left-to-right.
- Top-to-bottom.
- Right-to-left.
- Bottom-to-top.

Direction should be a presentation setting. Changing direction must never alter control flow.

### 11.3. Node sizing

Node sizes can depend on:
- Node type.
- Label.
- Annotation content.
- Number of inputs/outputs.
- Expanded/collapsed state.

Enforce minimum and maximum sizes so a very long label does not unbalance the diagram.

### 11.4. Edge routing

Edges can use:
- Straight lines.
- Orthogonal routing.
- Curved routing.
- Self-loops.
- Buses or shared segments if notation allows.

Edge routing should minimize crossings and avoid passing through nodes. However, do not make paths so convoluted that readers struggle to follow arrow directions.

### 11.5. Crossing reduction

In large graphs, edges can cross. The layout engine can reorder nodes and lanes to minimize crossings. Not every crossing can be eliminated; prioritize preserving semantics and clear primary ordering.

### 11.6. Cycles

Workflows with loops should route backward edges clearly. Never force a graph into a DAG if cycles are part of its semantics. Dedicated routing can highlight back-edges or loop regions.

### 11.7. Deterministic layouts

The same process model and layout options should produce a stable layout whenever possible. Randomly shifting layouts produce noisy diffs and disorient users on every reload.

## 12. Diagram model and presentation metadata

A diagram model can contain:

~~~json
{
  "diagramId": "order-flow",
  "notation": "workflow",
  "direction": "LR",
  "nodes": [
    {
      "id": "validate",
      "semanticId": "task-validate",
      "kind": "task",
      "label": "Validate order",
      "bounds": {"x": 120, "y": 80, "width": 150, "height": 60}
    }
  ],
  "edges": [
    {
      "id": "edge-validate-approve",
      "source": "validate",
      "target": "approve",
      "kind": "sequence",
      "label": "valid"
    }
  ]
}
~~~

Fields divide into two groups:

**Semantic metadata**
- Semantic element ID.
- Element kind.
- Source/target references.
- Guard or event references.
- Participant/role.
- Data dependencies.

**Presentation metadata**
- Bounds and positions.
- Label placements.
- Colors/themes.
- Collapsed state.
- Routing points.
- Viewport and zoom.

Presentation metadata can be stored separately from process source so users can adjust layouts without altering process behavior.

## 13. Interactivity in DSL editors

Visualization is most valuable when users can interact with the diagram.

### 13.1. Selection synchronized with source

When selecting a node on the diagram, the editor can:
- Open the corresponding DSL file.
- Place the cursor at the source range.
- Highlight the declaration or block.
- Display the node's properties.

When placing the cursor in source code, the diagram can highlight the matching node.

### 13.2. Source mapping

Each semantic element should retain its source URI and range. For elements expanded from macros or generated processes, maintain source maps back to the originating construct.

One node may correspond to multiple source ranges if the DSL uses composite constructs—for example, a gateway built from both a declaration and its branch clauses.

### 13.3. Hover and properties panels

Hovering can display:
- Node name.
- Task/event/gateway type.
- Guard conditions.
- Input/output variables.
- Owner or participant.
- Retry/timeout policies.
- Diagnostics.

A properties panel can display full details and allow editing properties if the editor supports visual editing.

### 13.4. Navigation

Useful actions:
- Go to source.
- Go to called subprocess.
- Find incoming/outgoing flows.
- Highlight paths to the selected node.
- Show dependencies.
- Open referenced rules or schemas.

### 13.5. Zoom, pan, and minimap

For large diagrams, provide:
- Zoom in/out.
- Pan.
- Fit to screen.
- Zoom to selection.
- Minimap.
- Node search.
- Collapse/expand groups.
- Focus mode.

Avoid jumping the viewport aggressively while users are manually editing.

## 14. Visual editing and bidirectional synchronization

Some editors only render diagrams from DSL source. Others let users drag and drop nodes and edit properties directly on the diagram.

### 14.1. Text-first

DSL source is the primary truth. Diagrams are derived from source, and all semantic edits must occur in the DSL. This simplifies consistency, though it does not suit users preferring drag-and-drop design.

### 14.2. Diagram-first

The diagram model is primary and DSL code is generated from it. Generators must emit stable source that round-trips cleanly without losing constructs that diagrams do not depict.

### 14.3. Dual editing

Users can edit both source and diagram. Synchronization rules are required:
- Every semantic element has a stable identity.
- Diagram edits emit source edits or model updates.
- Source edits update the diagram.
- Handle conflicts when both sides edit concurrently.
- Preserve layouts when graph topology barely changes.
- Report clearly when a construct cannot be visually represented.

### 14.4. Round-trip fidelity

Round-trip is the ability to convert from source to diagram and back without losing semantics.

Distinguish:
- Semantic round-trip: the model retains identical meaning.
- Syntactic round-trip: source formatting may change yet parses to an equivalent model.
- Presentation round-trip: positions and layouts are preserved.
- Lossless round-trip: all source information and annotations are preserved.

Not every notation represents every DSL construct. For unsupported constructs, the editor should display an opaque/custom node or warning rather than dropping them.

### 14.5. Bidirectional editing conflicts

If source and diagram change simultaneously:
1. Track document/model versions.
2. Identify modified semantic elements.
3. Compute independent deltas.
4. Merge non-conflicting changes.
5. Flag conflicts when the same field or relation changed differently.
6. Let the user choose or perform a controlled merge.

Never silently overwrite one side's changes.

## 15. Validation and diagnostics on diagrams

Diagrams can surface diagnostics from parsers and semantic analyzers.

Issues that can be visually highlighted:
- Nodes with no incoming flow.
- Nodes unreachable from start.
- Unreachable end events.
- Gateways missing a default branch.
- Overlapping branch conditions.
- Joins mismatched with forks.
- Deadlocks or states with no outgoing transitions.
- Non-existent subprocess references.
- Unproduced data inputs.
- Unused task outputs.

### 15.1. Syntax diagnostics

Syntax errors attach to source ranges. Diagrams can mark the node or region containing a broken construct if parser error recovery produces a partial model.

### 15.2. Semantic diagnostics

For example, a task referencing a missing service, a transition pointing to an undeclared state, or a gateway lacking a default branch. Diagnostics should bind to both elements and source ranges.

### 15.3. Graph validation

Some checks require the whole graph:
- Reachability from start.
- Dead-ends.
- Unreachable tasks.
- Cycles without exits.
- Gateway degree constraints.
- Join/fork balance.
- Missing start/end.
- Unused nodes.
- Data dependency cycles.

Not every cycle is an error; loops are valid if they have exit conditions. Validation must understand node kinds and semantics.

### 15.4. Diagnostic presentation

Visual cues can include:
- Error/warning icons on nodes.
- Edge highlights.
- Minimap markers.
- Problems panel.
- Tooltips with messages and quick navigation.

Colors should always pair with icons or labels so users do not depend solely on color.

## 16. Runtime execution visualization

Beyond static diagrams, editors can display an execution overlay showing where a running process currently stands.

Examples:
- Completed nodes.
- Running nodes.
- Waiting nodes.
- Skipped nodes.
- Failed nodes.
- Traversed edges.
- Chosen branches.
- Execution durations.
- Retry counts.

### 16.1. Runtime event mapping

Runtime events must carry process ID, process version, instance ID, and semantic node ID. Diagram renderers use those IDs to highlight the exact node.

Matching only by node label would mis-highlight two tasks sharing the same name.

### 16.2. Execution states

A state model can include:

| State | Display |
|---|---|
| Pending | Not yet activated |
| Ready | Eligible to run |
| Running | Currently executing |
| Completed | Finished |
| Failed | Failed |
| Skipped | Bypassed |
| Cancelled | Canceled |
| Waiting | Waiting for an event or timer |
| Compensating | Running compensating action |

Exact states depend on the runtime. Do not map every state down to only two colors (success/failure), as doing so discards critical information.

### 16.3. Path highlighting

Actual paths through the diagram can be highlighted:
- Traversed edges.
- Selected gateway branches.
- Waiting nodes.
- Unselected branches.

For parallel flows, multiple paths are active simultaneously. Renderers must convey concurrency rather than forcing a single sequential path.

### 16.4. Timelines and durations

Combining diagrams with timelines reveals:
- Node start/end timestamps.
- Wait durations.
- Long-running tasks.
- Retries.
- Overlap across parallel branches.

Durations should separate execution time from waiting time if the runtime provides both.

### 16.5. Historical executions

When inspecting past executions, diagrams must use the exact process version that ran. If current source changed, never overlay an old trace onto a new graph without version mapping.

## 17. Collaboration, review, and version comparison

Diagrams support communication and process reviews.

### 17.1. Review annotations

Reviewers can attach comments to:
- Nodes.
- Edges.
- Gateway conditions.
- Lanes.
- Subprocesses.
- Diagram regions.

Annotations must anchor to stable semantic IDs rather than raw screen coordinates.

### 17.2. Version diffs

Comparing two versions can highlight:
- Added or removed nodes.
- Added or removed edges.
- Changed guard conditions.
- Tasks moved across lanes.
- Changed timeout/retry policies.
- Changed subprocess references.
- Layout-only changes.

Distinguish semantic diffs from layout-only diffs. Moving a node on the canvas does not alter process logic.

### 17.3. Concurrent editing

If multiple users edit the same diagram, versioning or collaboration protocols are needed—such as optimistic locking, operational transformation, or CRDTs depending on the data model.

Operations must preserve semantics like adding nodes, connecting edges, updating guards, and moving nodes. Not all geometric operations merge trivially.

### 17.4. Reviewability

A good diagram diff explains how a change affects execution paths or states. For instance, adding a new branch to a gateway should show its guard and target rather than merely showing a standalone new box.

## 18. Accessibility and readability

Diagrams must not convey information exclusively through color or position.

Principles:
- Provide text labels for important nodes and edges.
- Pair icons with text for events/states.
- Maintain sufficient contrast between text and backgrounds.
- Support keyboard navigation.
- Provide accessible names for nodes and controls.
- Offer alternative textual representations.
- Never use color alone to denote status.
- Allow zooming and text scaling.
- Ensure logical focus ordering.
- Support high-contrast mode if the editor provides it.

A process can expose a tree outline or step list so screen-reader users can inspect content without reading a visual canvas.

## 19. Security and display restrictions

Diagrams can expose service names, endpoints, participants, business rules, or operational details.

Measures required:
- Enforce access control per process and subprocess.
- Never render raw secrets in labels or tooltips.
- Redact sensitive runtime data.
- Control diagram export and sharing.
- Check permissions when drilling into referenced subprocesses.
- Prevent source mappings from leaking files outside the workspace.
- Escape user-supplied labels.
- Bound graph sizes and nesting depth when rendering untrusted inputs.

If a user lacks permission to view a subprocess, the diagram can render a placeholder node per policy instead of revealing internal names and steps.

## 20. Performance and large diagrams

Diagrams with thousands of nodes need dedicated rendering strategies.

Techniques:
- Virtualization: render only nodes inside and near the viewport.
- Collapsed subprocesses: hide unnecessary detail.
- Lazy loading: fetch subgraphs only when expanded.
- Incremental layout: re-layout only changed portions of the graph.
- Caching: cache layouts by model version and options.
- Search/indexing: locate nodes by ID, label, or type.
- Edge bundling: group edges where suitable without losing semantics.
- Level of detail: reduce detail when zoomed out.
- Cancellation: cancel stale layout/render jobs when the model changes.

### 20.1. Layout latency

Measure timings across:
- Parsing and semantic analysis.
- Graph projection.
- Layout computation.
- SVG/canvas rendering.
- Runtime overlay updates.

Separating stages isolates bottlenecks. Even a fast layout algorithm can leave an editor sluggish if the renderer creates excessive DOM nodes.

### 20.2. Incremental updates

When a task's label changes, only node bounds and local layout may need updating. When a gateway or edge changes topology, larger regions may require re-layout.

Define cache invalidation policies so stale diagrams never linger.

### 20.3. Graph complexity

Graphs with many crossings, nested loops, or long edges challenge automatic layout. Allow users to switch to overviews, focus on subgraphs, or apply manual layout.

## 21. Export and documentation

Diagrams can be exported for reviews, sharing, or archival.

Common formats:
- SVG: vector format suitable for web display and zooming.
- PNG: raster image easy to embed in documents.
- PDF: printable or archival documents.
- BPMN XML: interchange with BPMN tools.
- Graph/JSON model: integration with other tools.
- Mermaid or PlantUML text: technical documentation where semantics match.

### 21.1. Export fidelity

Specify:
- Export full diagram or viewport only?
- Include lanes, legends, and annotations?
- Embed or substitute fonts?
- Preserve links and metadata?
- Apply redaction based on the exporter's permissions?

### 21.2. Interchange formats

Not every DSL converts losslessly to BPMN or UML. On export, report which constructs mapped directly, which became extensions/custom elements, and which are unsupported.

### 21.3. Print layout

Large diagrams may require:
- Page tiling.
- Scale-to-fit.
- Page orientation.
- Headers/footers.
- Legends.
- Process version and timestamp.
- Status legend.

## 22. Architecture of process visualization components

A conceptual architecture:

~~~text
DSL Editor
    |
    v
Document / Semantic Model
    |
    v
Process Graph Service
    |
    +----> Validation and Diagnostics
    |
    +----> Source Mapping
    |
    +----> Runtime Event Adapter
    |
    v
Diagram Projection
    |
    v
Layout Engine
    |
    v
Renderer / Interaction Layer
    |
    +----> Selection and Navigation
    +----> Properties Panel
    +----> Execution Overlay
    +----> Export
~~~

### 22.1. Process graph service

Transforms the domain model into a normalized graph of nodes, edges, participants, data dependencies, and metadata. The graph service must have no dependency on SVG or canvas.

### 22.2. Diagram projection

Selects which elements to show, which notation to use, and how to group nodes. One semantic model can support multiple projections:
- Overview flowchart.
- BPMN view.
- State view.
- Data flow view.
- Runtime execution view.

### 22.3. Layout engine

Takes a graph and layout options, returning node bounds and edge routes. The layout engine must never alter graph semantics.

### 22.4. Renderer

Draws the diagram and handles hit testing, selection, zoom, pan, and accessibility. Can use SVG, canvas, or WebGL depending on scale and interactivity requirements.

### 22.5. Runtime adapter

Translates runtime events into node/edge states using semantic IDs and process versions.

## 23. Testing process visualization

### 23.1. Semantic mapping tests

For each DSL construct, verify accurate mapping:
- Tasks to activities.
- Decisions to gateways.
- Branches to guarded edges.
- Parallel constructs to matching forks/joins.
- State transitions to directed transitions.
- Subprocesses to properly referenced nodes.

### 23.2. Graph integrity tests

Check:
- Edge sources and targets exist.
- No duplicate IDs.
- No dangling references.
- Start/end semantics are valid.
- Gateway constraints hold.
- Source mappings point to the right nodes.
- Data dependencies are not confused with control flows.

### 23.3. Layout tests

Check:
- Node bounds are neither NaN nor negative.
- Nodes do not overlap outside policy.
- Edges connect cleanly to endpoints.
- Layouts are deterministic for identical inputs/options.
- Cycles remain represented.
- Text is not truncated without a way to view it completely.

Snapshot tests can validate rendering, though avoid brittle pixel-exact assertions that break on valid layout engine improvements.

### 23.4. Interaction tests

Check:
- Selecting a node opens the right source location.
- Moving the cursor in source highlights the right node.
- Hover displays accurate properties.
- Zoom/pan preserves selection.
- Collapse/expand preserves semantic identity.
- Search jumps to the right node.
- Keyboard navigation works.

### 23.5. Runtime overlay tests

Test event mapping across:
- Process versions.
- Instance IDs.
- Node IDs.
- Retry attempts.
- Parallel branches.
- Failed/cancelled/waiting states.

Old executions must never map onto newer process versions mistakenly.

### 23.6. Round-trip tests

If visual editing is supported, test:
1. Parse DSL into model.
2. Render diagram.
3. Edit nodes/edges.
4. Generate or update source.
5. Re-parse source.
6. Compare semantics and stable IDs.

### 23.7. Accessibility and security tests

Verify accessible labels, keyboard navigation, contrast policies, redaction, and subprocess access control. Exports must obey the same access policies.

## 24. Common mistakes

1. **Drawing straight from text with regex:** misses semantics and generates wrong edges.
2. **Equating the diagram with the process model:** layout edits inadvertently change logic.
3. **Using one edge style for all relationships:** confuses control flow with data/message flow.
4. **Lacking stable IDs:** source mappings and runtime highlights break after file edits.
5. **Omitting branch conditions:** diagrams show branches without explaining when they trigger.
6. **Drawing parallel flows like choices:** readers misread forks/joins.
7. **Not showing loop exits:** hard to see whether the process can terminate.
8. **Using under-expressive notation:** constructs get dropped or misrepresented.
9. **Unstable layouts:** diagrams jump around on every reload.
10. **Missing source navigation:** diagrams become disconnected from DSL source.
11. **Attaching runtime traces by label:** identically named tasks get highlighted incorrectly.
12. **Treating lanes as threads:** confuses ownership with concurrency.
13. **Not separating semantic diffs from layout diffs:** creates noisy code/diagram reviews.
14. **Ignoring access control on export:** exported diagrams leak internal details.
15. **Ignoring keyboard/screen-reader support:** locks out users relying on assistive tech.
16. **Rendering huge graphs eagerly:** degrades editor responsiveness and navigation.

## 25. Process for implementing process visualization

Implementation can proceed through these steps:

1. **Identify use cases:** overview, process design, review, debugging, or runtime monitoring.
2. **Define the process metamodel:** tasks, events, gateways, transitions, participants, data, and subprocesses.
3. **Define edge semantics:** sequence, conditional, message, data dependency, and state transition.
4. **Build parser/semantic model:** construct graphs from DSL source and resolve references.
5. **Design notation mappings:** pick flowchart, BPMN, activity, state, or sequence views.
6. **Establish stable identities and source mapping:** bind nodes/edges to source ranges and runtime IDs.
7. **Build diagram projections:** choose visible elements and groups/lanes.
8. **Integrate layout engine:** direction, routing, crossing reduction, and deterministic output.
9. **Build renderer:** nodes, edges, labels, zoom, pan, minimap, and selection.
10. **Integrate editor features:** source navigation, properties, hover, and visual editing if needed.
11. **Surface diagnostics:** graph validation, unreachable nodes, invalid gateways, and data dependencies.
12. **Integrate runtime overlays:** execution states, paths, timings, and retries.
13. **Design version diffs and collaboration:** semantic changes, layout changes, and annotations.
14. **Apply accessibility/security:** keyboard support, labels, redaction, and access control.
15. **Support export:** SVG, PNG, PDF, and interchange formats matching semantic capabilities.
16. **Test:** mapping, graph integrity, layout, interactions, runtime overlays, and round-trips.
17. **Benchmark performance:** large graphs, incremental layouts, rendering, and memory.

Start with a simple notation that faithfully captures the DSL's core constructs, and expand as concrete needs arise. A simpler diagram with accurate semantics is far more valuable than a polished diagram that misleads users about how the process runs.

## 26. Conclusion

Process visualization turns a DSL's process model into diagrams that help users understand tasks, events, gateways, branches, loops, participants, and data relationships. Diagram quality depends on preserving accurate semantics, separating control flow from data/message flow, and choosing a notation aligned with the goal.

A solid implementation decouples the process model from diagram layout, uses stable IDs and source mapping, and supports bidirectional navigation, validation, runtime highlighting, version diffs, accessibility, and access control. Layouts must be deterministic and scale to large graphs; visual editing requires clear synchronization and round-trip rules. When diagrams faithfully reflect both source and runtime, they serve as design, communication, and operational tools rather than mere illustrations.
