# Outline Tree

In an editor for a Domain-Specific Language (DSL), users often work with long documents containing many declarations, types, rules, workflows, functions, and nested structures. Scanning text from top to bottom to find an element, understand parent–child relationships, or jump quickly to a declaration can be time-consuming. An **outline tree** (or *document outline*) is a user interface component that presents the logical structure of a document as a tree so users can inspect, navigate, and interact with those elements.

For example, a DSL document describing orders might contain:

~~~text
module Sales {
    entity Customer {
        id: CustomerId;
        email: EmailAddress;
    }

    entity Order {
        customer: Customer;
        total: Money;
    }

    policy OrderApproval {
        when order.total >= 1000 then ManagerApproval;
    }

    workflow FulfillOrder {
        validateOrder;
        reserveInventory;
        createShipment;
    }
}
~~~

The outline tree can show `Sales` at the top level, with `Customer`, `Order`, `OrderApproval`, and `FulfillOrder` underneath. Each item can expand to reveal properties, conditions, or child steps. When the user selects `OrderApproval`, the editor moves the cursor to the corresponding declaration; when the cursor is inside `createShipment`, the tree can automatically select `FulfillOrder` or that action node.

The outline tree helps users understand document structure without reading all the content. It is usually built from the AST, semantic model, or symbol information provided by the language service. A good outline must accurately reflect the structure exposed by the DSL, update as the document changes, keep navigation positions accurate, and handle incomplete documents while the user types.

## 1. What Is an Outline Tree?

An outline tree is a hierarchical representation of meaningful elements in a document. Each node typically represents a named declaration or construct such as a module, namespace, entity, type, function, policy, rule, workflow, task, or section.

An outline node typically has:

- A display name.
- An element kind or distinguishing icon.
- A source location for navigating to the declaration.
- Parent–child relationships with other nodes.
- Secondary info such as type, parameters, status, or visibility scope.
- Expand and collapse capability.
- Optionally a full range to support folding or cursor-based selection.

Example outline tree:

~~~text
Sales
├── Customer
│   ├── id: CustomerId
│   └── email: EmailAddress
├── Order
│   ├── customer: Customer
│   └── total: Money
├── OrderApproval
│   └── rule: when order.total >= 1000
└── FulfillOrder
    ├── validateOrder
    ├── reserveInventory
    └── createShipment
~~~

This is a structural view, not a verbatim copy of the document. Syntactic details such as brackets, semicolons, or comments usually do not appear in the outline because they do not form independent structural nodes.

### How Does an Outline Tree Differ from a Project Explorer?

A Project Explorer typically presents the file and folder hierarchy of the workspace. An outline tree presents the logical structure inside a single document or model.

| Component | Structure Displayed | Node Examples |
|---|---|---|
| Project Explorer | Workspace, folders, files | `models/`, `order.dsl` |
| Document Outline | Declarations and constructs in the current document | `Order`, `OrderApproval` |
| Symbol Browser | Symbols across multiple files/modules | `Sales.Order`, `Finance.Invoice` |
| Call Hierarchy | Function or action call relationships | `FulfillOrder` calls `reserveInventory` |
| Type Hierarchy | Inheritance or implementation relationships | `PreferredCustomer extends Customer` |

These views may share a symbol index, yet they answer different questions. Do not turn the document outline into a duplicate of the directory tree or the full symbol graph.

### How Does an Outline Tree Differ from an AST Viewer?

An AST Viewer typically displays low-level syntax tree nodes intended for compiler developers: `IfExpression`, `IdentifierToken`, `BlockNode`, source spans, and intermediate nodes. An outline targets DSL authors, so it selects constructs meaningful for navigation and displays readable names.

A `BinaryExpression` usually does not need its own outline node, whereas `Policy`, `Rule`, or `Workflow` may need one. A graphical or model-driven DSL can base its outline on a semantic model rather than a textual AST.

## 2. Purpose of the Outline Tree in an Editor

### Fast Navigation

Users can select a declaration in the outline to jump straight to its source location instead of scrolling manually or searching text.

### Understanding Overall Structure

The outline reveals which modules, entities, policies, or workflows a document contains and how they are nested. It offers a quick way to grasp the layout of an unfamiliar document.

### Recognizing Current Position

As the cursor moves, the editor can sync selection in the outline so users know which module, function, or rule they are inside.

### Collapsing and Expanding

Users can collapse groups they are not inspecting, stay focused on the section being edited, and reduce clutter in large documents.

### Symbol Exploration

The outline can show kind, visibility, parameters, return type, or status so users understand declarations at a glance without jumping into each one.

### Supporting Editing Operations

Some editors allow renaming, moving, creating child elements, or deleting nodes directly from the outline. Such operations must rely on semantic identity and apply edits to source according to DSL rules.

## 3. Which Elements Should Appear in the Outline?

Not every AST node belongs in the outline. A suitable element usually has a clear name or role, is navigable, and is meaningful to DSL authors.

Elements that commonly appear:

- Modules, packages, and namespaces.
- Entities, records, classes, types, or schemas.
- Fields, properties, and associations.
- Functions, procedures, and actions.
- Policies, rules, and constraints.
- Workflows, state machines, and tasks.
- Events, commands, and queries.
- Named sections or blocks.
- Test cases or scenarios if supported by the DSL.
- Resources, connectors, or identifiable declarations.

Elements that usually do not need separate entries:

- Brackets and separators.
- Punctuation tokens.
- Standalone literals inside expressions.
- Unnamed intermediate expression nodes.
- Ordinary comments, unless comments serve as documentation nodes.
- Temporary error nodes without stable structure.

### Semantic Outline Tailored to the DSL

A workflow DSL might prioritize workflows and steps; a data-modeling DSL might prioritize entities, fields, and relations; a rule DSL might prioritize policies and rules. Avoid forcing the same tree layout onto every DSL when domain structures differ.

Example outline for a query DSL:

~~~text
CustomerReport
├── Source: Customers
├── Join: Orders
├── Filter: status == ACTIVE
├── Group By: region
└── Select
    ├── customerCount
    └── totalRevenue
~~~

Example outline for a workflow DSL:

~~~text
OrderFulfillment
├── ValidateOrder
├── ReserveInventory
├── CapturePayment
├── On PaymentDeclined
│   ├── ReleaseInventory
│   └── RejectOrder
└── CreateShipment
~~~

## 4. Data Model of an Outline Node

The outline should use a stable data model that does not depend directly on UI widgets or internal AST classes.

A node may include:

~~~text
OutlineNode
  id
  name
  kind
  detail
  parentId
  children
  selectionRange
  fullRange
  sourceId
  version
  tags
~~~

Field meanings:

| Field | Role |
|---|---|
| `id` | Stable identity within a snapshot or symbol index. |
| `name` | Primary display name in the tree. |
| `kind` | Element type such as module, entity, action, or rule. |
| `detail` | Secondary info such as type, parameters, or signature. |
| `parentId` | Parent node in the outline. |
| `children` | Child nodes following DSL structure. |
| `selectionRange` | Narrow range used when selecting the node or navigating. |
| `fullRange` | Range enclosing the node and its child contents. |
| `sourceId` | Document or source containing the element. |
| `version` | Source version referenced by positions and nodes. |
| `tags` | Secondary flags such as deprecated, private, or generated. |

### Selection Range and Full Range

These two ranges serve different purposes. `selectionRange` typically covers the declaration name so selecting the node places the cursor right on the name. `fullRange` covers the entire construct to determine which node contains the cursor or to support folding.

For example:

~~~text
entity Order {
       ^^^^^
    customer: Customer;
    total: Money;
}
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
~~~

The span of `Order` can be the `selectionRange`; the span from `entity` to `}` is the `fullRange`. Range choices must be consistent across the provider, editor, and navigation actions.

### ID and Display Name

Do not use display name as the sole identity. Two functions can share a name in different namespaces; renaming changes the name while the node remains the same symbol. An ID can be a symbol identity, a per-document node ID, or a composite key with source identity.

### Potentially Unnamed Nodes

Some constructs have a role without an identifier, such as an `else` branch, `catch` block, or anonymous section. You can display a derived label like `Else branch` or `Catch PaymentError`, while keeping IDs and source ranges distinct.

## 5. Building the Tree from an AST or Semantic Model

The parser builds an AST reflecting syntax. Semantic analysis adds symbols, types, and references. The outline provider transforms that data into a compact tree for the UI.

High-level pipeline:

~~~mermaid
flowchart TD
    A[Document text] --> B[Lexer and parser]
    B --> C[AST / CST]
    C --> D[Semantic analysis]
    D --> E[Outline provider]
    E --> F[Outline node model]
    F --> G[Tree view]
    G --> H[Navigation / reveal / folding]
~~~

### Using the AST

If the outline only needs syntactic declarations, the AST may suffice. The provider walks nodes such as `ModuleDeclaration`, `EntityDeclaration`, and `FunctionDeclaration` and creates outline nodes.

### Using the Semantic Model

If the outline needs resolved symbols, types, visibility, or cross-file relationships, a semantic model is more suitable. For example, an action node can show its full signature after type resolution completes.

### Combining AST and Semantic Metadata

A common choice is using the AST to establish positions and structure, then enriching nodes with metadata from the semantic model. This preserves accurate source ranges while delivering rich semantic details.

### Do Not Let the UI Parse the DSL Directly

The outline widget should never run its own regexes to find `entity`, `workflow`, or `policy`. Regexes break easily on comments, strings, nested blocks, escaped identifiers, and incomplete constructs. Parsing belongs to the language service; the UI only renders the supplied model.

## 6. Parent–Child Hierarchy Rules

Parent–child relationships in the outline must reflect the logical structure defined by the DSL.

For example:

~~~text
module Sales {
    entity Order {
        id: OrderId;
        total: Money;
    }
}
~~~

The tree can be:

~~~text
Sales
└── Order
    ├── id
    └── total
~~~

Several design decisions must be defined:

- Are fields direct children of an entity or grouped under a `Properties` node?
- Are rules nested under policies or shown at the same level?
- Are workflow steps nested by blocks or shown only as top-level steps?
- Are local functions nested under their enclosing function or at the module level?
- Are imports and references outline nodes or metadata only?
- Are anonymous blocks displayed or flattened?

### Structural Trees vs. Reference Trees

An outline typically represents containment or lexical nesting. One symbol can reference another without becoming its child. For example, `Order.customer` references `Customer`, but `Customer` should not appear as a child of `Order` merely due to a reference relationship.

To inspect reference relationships, provide dedicated panels like References, Call Hierarchy, or Dependency Graph. Mixing all references into the outline can create cycles or confusing trees.

### Flattening

Some wrapper syntax nodes deepen the tree without aiding navigation. The provider can skip wrapper nodes and lift children to the parent, provided it does not lose semantics or make node names ambiguous.

## 7. Ordering Nodes in the Tree

Node ordering affects comprehensibility and navigation.

Common strategies:

- **Source order:** preserve declaration order from the document.
- **Alphabetical:** sort by name.
- **Kind grouping:** group entities, functions, rules, or workflows by kind.
- **Custom order:** follow domain rules or user-declared metadata.

### Source Order

This is usually the most intuitive default for a document outline because users see the tree matching the textual order. It also makes comparing the outline with the source document straightforward.

### Alphabetical Order

Sorting by name helps locate symbols in documents with many declarations, though tree positions no longer reflect execution or declaration order. It can be offered as an optional mode.

### Kind Grouping

Nodes can be grouped as:

~~~text
Sales
├── Entities
│   ├── Customer
│   └── Order
├── Policies
│   └── OrderApproval
└── Workflows
    └── FulfillOrder
~~~

Synthetic groups like `Entities` may be virtual UI nodes with no source range. Distinguish virtual nodes from real source nodes so navigation and selection do not misfire.

### Semantic Order

In workflow DSLs, step order is often significant. Never sort steps alphabetically if doing so misleads users about execution order. If sort modes are offered, clearly indicate that sorting is purely presentational and keep a way to return to source order.

## 8. Labels, Icons, and Secondary Info

Outline nodes need enough information to distinguish elements without making the tree overly wide.

### Label

The label usually consists of the declaration name. With overloads, you can include the signature:

~~~text
calculateTotal(items: List<Item>): Money
calculateTotal(order: Order): Money
~~~

### Detail

`detail` is secondary info shown after the name, such as `: Money`, `public`, `deprecated`, or a rule count. Avoid dumping entire source text into `detail`.

### Icon

Icons can distinguish node kinds:

| Kind | Icon Meaning |
|---|---|
| Module | Namespace or package group. |
| Entity | Data model. |
| Field | Property. |
| Function | Function returning a value. |
| Action | Callable action. |
| Policy | Set of rules. |
| Rule | Specific rule. |
| Workflow | Multi-step process. |
| Event | Event. |
| Type | Data type. |

Icons should have tooltips or accessibility labels so users do not rely on color or shape alone.

### Node Status

The outline can display badges or decorations for deprecated, private, abstract, generated, unresolved, or diagnostic-flagged nodes. Avoid excessive colors and icons that clutter the tree.

### Avoiding Exposing Sensitive Data

If labels or details are derived from runtime data values, do not display sensitive information in the outline. The outline should primarily reflect structure and declaration metadata.

## 9. Navigating from the Outline to the Editor

Selecting an outline node usually navigates the user to its declaration in the editor.

Flow:

1. User selects a node.
2. UI retrieves the node's `sourceId` and `selectionRange`.
3. Editor identifies the target document or tab.
4. Editor moves the cursor to the range.
5. Editor scrolls to reveal the range.
6. Optionally selects the declaration name or highlights it briefly.

### Navigating to Selection Range

Usually, selecting `Order` should place the cursor on the name `Order`, not necessarily at the top of the file or across the entire block. That is why `selectionRange` must be stored separately.

### Unopened Documents

If a node comes from another document, the editor must open the right URI or resource. If the document no longer exists, the UI should indicate that navigation failed rather than jumping to an offset in the current file.

### Multiple Editor Groups

In IDEs with multiple tabs or editor groups, define whether to open in the active editor, open a new tab, or switch to an existing editor. Selecting a node should not unexpectedly alter the layout.

### Navigation History

Outline navigation can integrate with back/forward history so users can return to their previous location. History must store document identity and range, not just a line number.

## 10. Syncing the Cursor and Active Node Selection

As the cursor moves through a document, the outline can automatically select the node containing that position. This is commonly called *follow cursor*, *reveal active symbol*, or *synchronize outline*.

### Finding the Containing Node

Suppose the cursor is at offset `p`. The provider can find nodes whose `fullRange` contains `p`, then select the most specific node according to priority rules.

For example:

~~~text
Workflow FulfillOrder {
    if order.isPaid {
        createShipment(order);
    }
}
~~~

If the cursor is inside the `createShipment` call, the active node can be `FulfillOrder` if the outline only displays workflows. If the outline displays individual steps, the active node can be `createShipment` with the workflow as its parent.

### Selecting the Deepest Node

When multiple nested ranges contain the position, typically select the node with the smallest range or deepest level in the tree. However, if that node is hidden from view, walk up to the nearest visible ancestor in the outline.

### Avoiding Jittery Selection Jumps

When typing near the boundary between two nodes, active selection may flip rapidly. Light debouncing or updating only when the caret settles can help, while keeping responsiveness snappy.

### Avoiding Unwanted Outline Scrolling

Syncing the active node should not necessarily expand every ancestor or scroll the outline on every caret move. The user may be browsing another part of the tree. Provide an option for follow-cursor and controlled reveal behavior.

## 11. Expanding, Collapsing, and Folding

The outline tree can expand or collapse nodes to control how much information is shown.

### Expand and Collapse

- Expand shows child nodes.
- Collapse hides child nodes while keeping the parent visible.
- Expand all opens every level.
- Collapse all collapses back to root or a configured depth.

### Preserving Expansion State

Expansion state can be preserved when the document updates. If keyed solely by line numbers, inserting lines at the top can attach states to wrong nodes. Use stable node IDs or symbol identities whenever possible.

### Folding in the Editor

Outline collapse and code folding are related but distinct. Outline collapse hides nodes in the tree view; code folding hides text spans in the editor. The same `fullRange` can power both, but their actions and states must remain independent.

### Folding Ranges

A declaration can generate a folding range from its opening line to its closing line. A DSL may fold modules, entities, functions, policies, workflows, multiline comments, or special regions.

### Nested Ranges

When folding ranges nest, the editor must enforce ordering and overlap rules. The parser should supply valid ranges; the UI should not guess brackets via string searches.

## 12. Searching and Filtering in the Outline Tree

For documents with many declarations, outline search helps narrow down the node list.

Common filters:

- By name or prefix.
- By node kind such as entity, function, policy, or workflow.
- By visibility or deprecated status.
- By namespace scope.
- Showing top-level nodes only vs. all nodes.

### Fuzzy Search

Fuzzy search allows typing partial names or initials to locate nodes. For instance, typing `fo` can match `FulfillOrder`. Results should show breadcrumbs or parent names to disambiguate identically named symbols.

### Filtering Without Mutating Source Data

Filtering affects only tree presentation. It must never drop nodes from the semantic model or reorder source. When the filter is cleared, the tree must restore an appropriate state.

### Search Results and Navigation

Selecting a search result navigates to its source range. When multiple matches share a name, show namespace, signature, or parent path.

## 13. Outline Trees for Multi-File Documents

Document outline typically shows only the current file. Some IDEs also offer a workspace symbol tree or multi-file module outline.

### Document Scope

Displays only elements declared in the currently open document. This is the simplest scope and fits a standard Outline panel.

### Workspace Symbol Tree

Displays symbols across multiple files and modules. Requires source identity, project boundaries, dependency awareness, and indexing/loading support.

### Imports

Imports can appear as nodes in a file's outline, though imported symbols are not necessarily children of that file. If shown, clearly distinguish imported symbols from local declarations.

### External Symbols

Symbols from external dependencies can appear in a separate browser. The document outline should not automatically expand the entire dependency graph, as it can be huge.

### Namespaces and Modules

In DSLs with nested modules, the outline must show clear paths to distinguish `Sales.Order` from `Warehouse.Order`.

## 14. Outline Trees for Graphical and Model-Driven DSLs

Not every DSL uses source text. In a graphical DSL, the outline can present nodes, edges, layers, groups, or state machines.

Example workflow graph:

~~~text
OrderProcess
├── Start: OrderReceived
├── ValidateOrder
├── Decision: PaymentAccepted?
│   ├── Yes
│   │   ├── ReserveInventory
│   │   └── CreateShipment
│   └── No
│       └── RequestPayment
└── End: Completed
~~~

### Nodes and Edges

The outline can display nodes by containment or graph traversal. Edges are usually not owned children of their source node; they can be grouped under `Connections` or shown as separate navigation entries under a node.

### Groups and Layers

A diagram may have groups or layers. The tree can mirror group structure while representing cross-links separately to avoid building fake trees from arbitrary graphs.

### Syncing Selection with the Canvas

Selecting a node in the outline can highlight it on the canvas; selecting a node on the canvas can reveal it in the outline. Both directions must share the same stable element ID.

### Hidden or Filtered Canvas Elements

If a layer is hidden, selecting its node in the outline can temporarily reveal it or inform the user that it is hidden. Do not silently deselect or mutate the model just because of a canvas filter.

## 15. Outline Trees and Symbol Hierarchy

The outline can leverage the symbol table to show declarations and lexical nesting. However, the symbol hierarchy and outline tree are not completely identical.

### Symbol Identity

Symbols have identity independent of name. Renaming preserves symbol ID; overloading creates distinct symbols sharing a name; namespaces establish name scopes.

### Overloads

For example:

~~~text
function calculateTotal(items: List<Item>): Money;
function calculateTotal(order: Order): Money;
~~~

The outline can show two nodes with the same name but different details. Use distinct IDs for accurate selection and navigation.

### Inheritance

One type can inherit from another. This is a reference relationship rather than containment. Provide a separate Type Hierarchy view instead of nesting base types as parents or children inside the document outline.

### References and Usages

The outline focuses on declarations. Find References focuses on usage sites. Both views can share a symbol index without conflating their goals.

## 16. Outlines for Incomplete Documents

In an editor, the parser is frequently invoked while the user types. Documents may lack closing braces, lack names, have half-written nodes, or contain temporary syntax errors. The outline should retain whatever structure can still be recognized.

Suppose the user is typing:

~~~text
entity Order {
    id: OrderId;
    total:
~~~

The parser can produce the `Order` node and an incomplete `total` field lacking a type. The outline should still show `Order` and may show `total` marked as incomplete.

### Error-Tolerant Parsing

An error-recovering parser can produce a partial AST. The outline provider should skip nodes lacking reliable identity or ranges, or display temporary nodes with an error indicator if helpful.

### Keeping Nodes Stable While Typing

If the user edits one character in `Order`, the UI should not tear down and recreate the entire tree, losing selection and expansion state. Incremental parsing or reconciliation by ID/range keeps nodes stable.

### Missing Names

If the user has only typed `function (` without a name, the provider can omit the node until the structure is recognizable. Avoid creating blank labels or duplicate nodes.

### Diagnostics in the Outline

Nodes can display error/warning indicators if a diagnostic intersects their range or child nodes. Define whether errors attach to the nearest node, parent nodes, or both to avoid badge clutter.

## 17. Updating the Outline on Document Changes

When text changes, the outline must update to reflect the new structure.

### Full Refresh

The provider re-parses the whole document and builds a fresh tree. This is simple and suitable for small documents or infrequently edited DSLs, though it can be slow and drop UI state if the tree is replaced wholesale.

### Incremental Updates

The provider receives token/AST deltas and updates only affected nodes. This suits large documents or editors demanding fast feedback.

### Reconciliation

Once a new tree is built, the UI can reconcile it against the old tree using stable IDs, symbol identities, or semi-stable keys. Unchanged nodes preserve expansion state; renamed nodes can keep identity if the parser/semantic model tracks them.

### Debouncing and Cancellation

Rapid consecutive edits can be coalesced before requesting a new outline. If an older task is still running when the document version increases, discard the stale result. Debouncing should not make the outline feel sluggish once typing pauses.

### Version Consistency

Every outline result must carry a document version. When applying ranges, the editor must verify the range belongs to the current version or has been mapped to it.

## 18. Synchronization with the Language Server Protocol

In IDEs using the Language Server Protocol (LSP), outlines are typically supplied via document symbols.

LSP defines two common formats:

- `DocumentSymbol`: hierarchical representation with `range`, `selectionRange`, and `children`.
- `SymbolInformation`: flat representation with `location` and container name.

`DocumentSymbol` is better suited when the editor needs a direct parent–child tree. `SymbolInformation` is useful for clients or providers that only emit flat symbol lists.

### Fields of `DocumentSymbol`

A document symbol may contain:

- `name`: display name.
- `kind`: symbol kind such as class, function, property, or namespace.
- `detail`: secondary information.
- `range`: full span of the node.
- `selectionRange`: selection span of the node.
- `children`: child symbols.
- `tags`: metadata such as deprecated.
- `deprecated`: legacy field in some protocol versions.

### Version Synchronization

LSP document change notifications carry the document version. The language server must tie outline results to the analyzed snapshot and never publish stale results after the document changes.

### Dynamic Registration and Client Capabilities

The server must inspect client capabilities and protocol version. Not all clients support every symbol kind or metadata field. Providers should emit supported symbol kinds and provide sensible fallbacks.

### Source URI

Document symbols normally belong to the requested document URI. For workspace symbols or cross-file outlines, each location must include its own URI. Never infer URIs from display filenames.

## 19. Integrating with Other Editor Features

The outline can share data with many features, while each feature retains its own contract.

### Go to Definition

Selecting a node in the outline navigates to its declaration. Go to Definition from a reference follows symbol bindings and may open another file.

### Breadcrumbs

Breadcrumbs display the structural path from root to the current position, such as `Sales > OrderApproval > Rule 1`. Breadcrumbs typically use the same symbol hierarchy presented in a single line.

### Code Folding

A node's `fullRange` can drive folding. However, outline expansion/collapse does not necessarily sync directly with editor folding state.

### Rename Symbol

Rename requires semantic identity and a reference index. Selecting an outline node can trigger rename, which must update source and references rather than editing only the label text.

### Find References

From an outline node, users can open a list of references grouped by file with usage locations.

### Diagnostics

The outline can mark nodes containing errors with icons or decorations. Selecting a diagnostic in the Problems panel can reveal the matching node in the outline.

### Documentation Hover

Hovering over a node can show documentation comments, signatures, types, or metadata. This content should come from the language service rather than being guessed from the name.

## 20. Editing Operations from the Outline

Some editors allow direct editing actions from the tree.

### Rename

Renames the declaration and resolved references by symbol identity. If the DSL has overloads or shadowing, identify the exact selected symbol.

### Create Child

Creates a field in an entity, rule in a policy, or step in a workflow. The editor must generate valid syntax at the right position, indentation, separators, and DSL version.

### Delete

Deleting a node requires determining the source range and reference impact. If deleting a declaration still in use, the IDE can warn or offer refactorings to handle references.

### Move or Reorder

Moving a node can alter lexical scope, execution order, or dependencies. Not every node kind can move freely. The editor must run semantic validation before applying changes.

### Drag and Drop

Drag-and-drop is intuitive but requires clear drop targets, allowed parent–child relations, and reorder semantics. In workflows, moving steps can change execution behavior, so show previews or clear undo support.

### Undo and Redo

All outline edits should go through the editor's edit transaction system so undo/redo cleanly restores source, selection, and related metadata.

## 21. Outline Tree and Documentation Comments

A DSL may support documentation comments attached to declarations.

~~~text
/// Creates a new order from a valid request.
action CreateOrder(request: OrderRequest): Order;
~~~

The outline can show documentation in a tooltip or detail pane when a node is selected.

### Documentation Is Not the Label

Node names should stay short and stable. Documentation can be long and include Markdown or links. Do not embed full comments inside tree rows, as tall nodes make scanning hard.

### Inherited Documentation

A method or action may inherit documentation from an interface or parent type. When displayed, distinguish directly declared docs from inherited docs.

### Outdated Documentation

If a symbol is deprecated or its docs contain broken references, display appropriate metadata. The outline should not take over full documentation validation; that belongs to a documentation validator.

## 22. Accessibility and Usability

The outline tree must work well with keyboards, screen readers, and varied display settings.

### Keyboard Navigation

Typical supported actions:

- Up/Down to move between nodes.
- Left to collapse or move to parent.
- Right to expand or move to child.
- Enter to navigate to source.
- Home/End to jump to first/last item.
- Typing characters to jump to nodes if type-ahead is supported.

### Screen Readers

Nodes need `treeitem` roles, levels, expanded/collapsed states, and accessible names. If a node has details or error states, expose them clearly to assistive technology.

### Not Relying on Color Alone

Deprecated, error, or unresolved states should not be shown solely via red or gray colors. Include icons, text labels, or accessibility descriptions.

### Focus Management

Selecting a node and navigating to the editor can transfer focus to the editor. When returning to the outline, restore focus sensibly so keyboard users do not lose their place.

### Large Trees

With thousands of nodes, support search, virtual scrolling, or lazy expansion. Screen readers must still receive sensible structure and level counts.

## 23. Performance and Scalability

An outline for large documents should avoid creating and rendering excessive unnecessary objects.

### Lazy Expansion

Child nodes can be built or loaded only when the user expands a parent node. This reduces startup cost in deeply nested documents.

### Virtualization

The UI renders only nodes visible within the viewport. Virtualization prevents huge trees from instantiating thousands of DOM/widget elements at once.

### Indexing by Range

For caret sync, the provider needs fast lookup of the node containing an offset. Use an interval tree, range index, or equivalent structure instead of scanning the entire tree on every caret move.

### Incremental Reconciliation

Keeping unchanged nodes by identity and replacing only modified subtrees reduces rendering overhead and preserves selection and expansion state.

### Caching the Outline Model

The outline can be cached by document version and semantic fingerprint. When dependencies change, invalidate only affected metadata. Never use a cached outline from an older version to navigate with stale source ranges.

### Metrics

Useful metrics:

- Time from document change to outline update.
- Time to look up the node containing the caret.
- Number of nodes created and rendered.
- Number of refreshes canceled due to newer versions.
- Memory footprint of the tree model and range index.
- Latency of expand/collapse and fuzzy search.

## 24. Error Handling and Incomplete States

The outline may encounter failures when the parser fails, the language server disconnects, or a document is deleted.

Possible states include:

- Loading: building the outline.
- Ready: current outline is synced with the document version.
- Partial: only part of the structure could be recognized.
- Empty: the document contains no outline elements.
- Stale: results belong to an older version and await update.
- Error: outline could not be obtained due to provider or server failure.

### Do Not Confuse Empty with Error

A document containing only expressions or comments can be valid while having no outline nodes. That is an empty state, not an error.

### Partial Outlines

An error-recovering parser can still deliver partial nodes. The UI can indicate incomplete data if needed while allowing navigation to valid recognized declarations.

### Server Disconnects

If the language server disconnects, the editor can keep the last known tree marked as stale. Upon reconnection, request a fresh outline and verify the document version.

### Nodes That No Longer Exist

If a selected node is deleted while the user interacts with it, the UI must clear selection or fall back to a valid ancestor. Do not keep an orphaned node pointing to invalid ranges.

## 25. Ensuring Consistency Between Outline and Source

The outline is a view derived from the document. Source or the canonical model is typically the source of truth; the outline must match the corresponding version.

### Versioned Snapshots

Each analysis produces a versioned snapshot. Outline nodes carry that version. When source changes, old ranges can be used only if valid edit mapping exists.

### Race Conditions

For example:

1. Editor is at version 10 and requests outline A.
2. User edits document; editor advances to version 11.
3. Editor requests outline B.
4. Outline B finishes first.
5. Outline A finishes later.

If the UI applies A after B, the tree reverts to stale structure. Always check versions before publishing and discard stale results.

### Source Mapping After Edits

To preserve outline selection across edits, map by symbol identity or tracked source ranges. Do not keep raw absolute offsets, as insertions or deletions above shift offsets.

### Undo/Redo

Undo/redo produces a new version even if text matches an earlier version. The outline must update for the current version without reusing stale ranges from another snapshot.

## 26. Complete DSL Outline Example

Suppose the document is:

~~~text
module Commerce {
    entity Customer {
        id: CustomerId;
        status: CustomerStatus;
    }

    entity Order {
        id: OrderId;
        customer: Customer;
        total: Money;
    }

    policy ApprovalPolicy {
        rule HighValueOrder {
            when order.total >= 1000;
            then requireRole(Manager);
        }
        rule TrustedCustomer {
            when order.customer.status == TRUSTED;
            then approve;
        }
    }

    workflow FulfillOrder(order: Order) {
        validateOrder(order);
        if order.isApproved {
            reserveInventory(order);
            createShipment(order);
        }
    }
}
~~~

The outline might look like:

~~~text
Commerce
├── Customer : Entity
│   ├── id : CustomerId
│   └── status : CustomerStatus
├── Order : Entity
│   ├── id : OrderId
│   ├── customer : Customer
│   └── total : Money
├── ApprovalPolicy : Policy
│   ├── HighValueOrder : Rule
│   └── TrustedCustomer : Rule
└── FulfillOrder(order: Order) : Workflow
    ├── validateOrder
    └── If order.isApproved
        ├── reserveInventory
        └── createShipment
~~~

Selecting `TrustedCustomer` moves the editor cursor to the rule name. When the caret is inside `createShipment`, the outline can expand `Commerce` and `FulfillOrder` and select the step node if the provider exposes child statements.

## 27. Workflow for Implementing an Outline Provider

A practical workflow includes:

1. **Define view goals:** document outline, workspace symbols, or graphical model outline.
2. **List elements:** decide which declarations/nodes have navigation value for DSL authors.
3. **Define hierarchy:** parent–child rules, flattening, and virtual grouping.
4. **Define node model:** ID, label, kind, detail, source identity, selection range, and full range.
5. **Choose data sources:** AST, semantic model, or both.
6. **Build the provider:** transform language structures into outline nodes in source order or configured sort policy.
7. **Integrate editor/LSP:** return document symbols, navigation, reveal, and active-node sync.
8. **Update by version:** full refresh or incremental reconciliation; discard stale results.
9. **Integrate actions:** folding, rename, find references, diagnostics, and documentation hover.
10. **Design UX:** expand/collapse, search, filter, icons, details, and accessibility.
11. **Optimize:** lazy expansion, virtualization, range indexing, and versioned caching.
12. **Test:** nesting, overloads, duplicate names, incomplete source, multi-file, Unicode, and race conditions.

## 28. Testing the Outline Tree

The outline must be tested for both structural data and navigation behavior.

| Test Group | Cases |
|---|---|
| Basic structure | Single module, entity, field, function, and workflow. |
| Nesting | Nested modules, nested functions, or rules in policies. |
| Duplicate symbol names | Same name in different namespaces or overloads. |
| Source ranges | Selection range covers the name; full range covers the construct. |
| Source order | Nodes appear in exact declaration order. |
| Sorting | Alphabetical or kind grouping does not alter semantics. |
| Caret sync | Deepest node or appropriate ancestor is selected. |
| Navigation | Selecting a node opens the right file and range. |
| Incomplete source | Missing braces, missing types, or mid-typed declarations. |
| Incremental updates | Rename, insert, delete, and move nodes. |
| Version races | Older parse results arriving after newer results. |
| Multi-file | Local symbols, imports, and external references. |
| Folding | Nested ranges and multiline comments. |
| Accessibility | Keyboard, screen readers, and focus restoration. |
| Large documents | Thousands of nodes, lazy expansion, and virtual rendering. |
| Error states | Empty, partial, stale, and server unavailable. |

### Testing the Provider Independently of the UI

Build AST fixtures and assert that the provider generates expected node trees, labels, kinds, and ranges. This separates structural transformation bugs from UI rendering bugs.

### Testing Navigation

For each node, verify that selecting it moves the editor to the right `selectionRange` in the matching document version. Include Unicode, CRLF, and multi-file cases if supported.

### Testing Incremental Updates

Generate an outline for an initial version, edit a declaration, and update. Verify deleted nodes vanish, new nodes appear, unchanged nodes preserve identity, and expansion state behaves according to policy.

## 29. Common Design Mistakes

**Using regex to build the outline.** Regex cannot handle nested syntax, comments, strings, escapes, or incomplete constructs. Derive structure from a parser or language service.

**Displaying every AST node.** Overly detailed trees make important declarations hard to spot. Filter nodes by semantics and navigation usefulness.

**Using names as IDs.** Renaming or overloading causes selection and expansion states to attach to wrong nodes.

**Confusing containment with references.** Making every referenced symbol a child node creates misleading trees or cycles.

**Using a single range for all actions.** Selection ranges and full ranges serve different roles in navigation and containment.

**Omitting document versions.** Stale results can move the cursor to wrong offsets after edits.

**Refreshing the entire tree on every keystroke.** Causes UI flicker, loses expansion state, and degrades performance on large documents.

**Caret sync causing unwanted scrolling.** Continuous auto-reveal pulls users away while they browse elsewhere in the tree.

**Sorting with wrong semantics.** Sorting workflow steps alphabetically can mislead users about execution order.

**Failing on partially invalid documents.** The outline vanishes completely whenever the user types an incomplete construct.

**Mixing document outline with workspace symbol browser.** Trees grow unmanageably large; keep scopes distinct.

**Relying on color alone for states.** Screen reader users and color-blind users may miss critical status cues.

**Not distinguishing identically named symbols.** Same-named nodes need details, namespaces, or breadcrumbs to tell apart.

## 30. Checklist for a New Outline Tree

When adding an outline for a DSL, confirm:

- Is the view a document outline, workspace symbols, or model outline?
- Which declaration kinds should appear?
- Which nodes form parent–child containment vs. references?
- Are virtual nodes used to group by kind?
- Is the default order source order or another order?
- Do nodes have stable IDs and source identities?
- How are `selectionRange` and `fullRange` determined?
- What should label, detail, icon, and secondary states display?
- Does selecting a node open the right document and position?
- Does caret sync pick the deepest node or nearest ancestor?
- Can users disable auto-reveal or preserve manual selection?
- Does the outline update via full refresh or incrementally?
- Are results tagged with document versions and stale responses dropped?
- How are incomplete documents presented?
- How do search, filtering, expand/collapse, and folding behave?
- Are keyboard navigation, screen readers, and large trees supported?
- How are multi-file, imported, and external symbols distinguished?
- Do rename, delete, move, and reorder perform semantic validation?
- Are ranges, version races, Unicode, and accessibility tested?

## 31. Deliverables After Designing an Outline Tree

A complete outline design typically delivers:

- **Supported node list:** modules, entities, fields, functions, actions, policies, rules, workflows, and other domain constructs.
- **Hierarchy contract:** parent–child rules, flattening, grouping, and containment vs. reference separation.
- **Outline node model:** ID, label, kind, detail, `sourceId`, `selectionRange`, `fullRange`, version, and metadata.
- **Provider:** converts AST/semantic models into deterministically ordered trees.
- **Navigation contract:** node selection, reveal, active-node sync, and history.
- **Update strategy:** full refresh or incremental reconciliation, cancellation, and version checks.
- **Editor integration:** folding, breadcrumbs, rename, find references, diagnostics, and documentation.
- **UX/accessibility:** expand/collapse, search/filter, keyboard, screen readers, and focus management.
- **Performance strategy:** lazy expansion, virtualization, range indexing, and caching.
- **Test suite:** structure, ranges, navigation, incomplete source, multi-file, incremental updates, accessibility, and large documents.

An outline tree helps DSL authors see the logical structure of a document and jump directly to what needs editing. To remain helpful and reliable, it must be built from an AST or semantic model, separate containment from references, use stable identities and source ranges, and stay synchronized with document versions. A good outline preserves useful nodes even while a document is half-written, supports search and keyboard navigation, and updates fast on large documents. Integrated cleanly with language services, the editor, folding, diagnostics, and symbol navigation, the outline tree becomes an essential tool for understanding and managing complex DSLs.
