# Customizable Workbenches

A Domain-Specific Language (DSL) typically needs more supporting tooling than a plain text input box. Users may need a model tree, a syntax-highlighted editor, a properties panel, relationship diagrams, error checkers, an execution preview window, change history, and domain-specific commands. A **workbench** is an integrated working environment that brings these tools together so users can create, inspect, validate, and operate DSL resources.

A **customizable workbench** allows adapting the interface, layout, tools, commands, and workflows to specific roles or project needs. Users can pick needed views, arrange workspace areas, configure how models are displayed, or assemble a toolset suited to a task. At the platform level, DSL developers can extend the workbench via plugins, editors, views, commands, wizards, validators, and framework-provided extension points.

A good workbench balances consistency with customizability. Beginners need an approachable default layout, while experts may want extra views, keyboard shortcuts, and specialized tools. Development teams must be able to extend tooling without breaking other components or forcing users to relearn the entire environment.

This lesson covers workbench concepts, customization layers, extensible architectures, extension point design, perspective and view configuration, integrating editors with DSL models, plugin management, state persistence, security, accessibility, performance, and testing.

## 1. What Is a Workbench?

A workbench is a working environment aggregating tools that interact with a set of resources or a business domain. For a DSL, resources may be source files, models, schemas, workflows, queries, rules, diagrams, or execution results.

A workbench typically provides:

- **Editor:** authoring DSL text, expressions, configurations, or models.
- **Explorer:** browsing projects, modules, entities, workflows, and related resources.
- **Properties view:** inspecting and editing properties of the selected element.
- **Outline:** displaying document or model structure.
- **Diagnostics:** aggregating errors, warnings, and informational messages.
- **Console:** viewing output, logs, or test-run results.
- **Diagram view:** visualizing relationships, flows, or structures.
- **Command system:** executing context-sensitive commands.
- **Wizards:** guiding creation of resources or configurations.
- **Search:** locating symbols, resources, and content across the workspace.

These components do not all have to be visible simultaneously. The workbench can arrange them into layouts tailored to specific tasks.

### 1.1. Workbench vs. Editor

An editor focuses on opening and modifying a single document. A workbench manages a broader environment in which the editor is one component.

For example, when editing an entity in a data-modeling DSL, a user may simultaneously need:

- The entity and relationship tree on the left.
- The DSL content in the center.
- Properties of the selected entity on the right.
- Diagnostics and schema preview at the bottom.

A standalone editor does not inherently manage all these regions, whereas a workbench coordinates them around a shared selection and workspace context.

### 1.2. Workbench vs. General-Purpose IDE

A general-purpose IDE provides tools across many languages and project types. A DSL workbench can focus on the concepts of a specific domain.

For example, a workbench for a workflow DSL can present:

- A workflow list.
- A diagram of steps and conditional branches.
- A table of step inputs/outputs.
- Retry and timeout settings.
- Execution history.
- A step-by-step debugger.

A workbench for a schema DSL might instead prioritize an entity explorer, relationships, constraints, migrations, and schema previews.

### 1.3. A Workbench Is a Context-Aware System

Views should coordinate around the current selection and context. When a user selects `Customer` in the explorer, the Properties view displays `Customer`'s properties, the Diagram view highlights related links, and the editor navigates to the corresponding declaration.

This requires the workbench to maintain a unified selection, event, and resource-identity model.

## 2. Layers of Customization

Customization can occur at multiple levels. Distinguishing them clarifies permissions, configuration storage, and extension architecture.

### 2.1. Personal UI Customization

Users adjust their own working environment:

- Showing or hiding views.
- Dragging, dropping, and resizing panels.
- Choosing themes and font sizes.
- Configuring keyboard shortcuts.
- Selecting editor tabs or preview modes.
- Saving favorite perspectives.
- Choosing what details appear in the explorer.

These are low-risk customizations and can be stored in the user profile.

### 2.2. Project or Workspace Customization

A project can share conventions across the entire team:

- Default perspective.
- Recommended set of views.
- Validator configuration.
- Diagram display rules.
- Target runtime.
- Allowed tools or plugins.
- Resource creation templates.
- Build and debug configurations.

Project configuration should be managed in the repository if the team needs a consistent experience across members. Personal settings such as window positions can be stored separately.

### 2.3. Role-Based Customization

Different roles have different needs:

| Role | Commonly Prioritized Tools |
| --- | --- |
| Business analyst | Model explorer, diagrams, properties, documentation |
| DSL author | Source editor, outline, completion, diagnostics |
| Runtime developer | Debugger, console, execution trace, runtime configuration |
| Schema administrator | Schema view, migrations, compatibility reports |
| Tester | Test explorer, fixtures, coverage, and execution results |

The workbench can offer dedicated perspectives for each role. Roles do not automatically dictate security permissions; access control must still be enforced at the service or resource layer.

### 2.4. Customization via Extensions

Platform developers or plugin authors can add functionality:

- New editors.
- New views.
- Commands and menu items.
- Context menu contributions.
- Wizards.
- Validators.
- Diagram renderers.
- Model importers/exporters.
- Debug adapters.
- Property pages.
- Resource navigators.

This level of customization requires stable APIs, lifecycles, versioning, and plugin governance.

## 3. Perspectives, Views, Editors, and Panels

Workbenches typically organize UI using perspectives, views, editors, and panels. Exact names depend on the framework, but responsibilities should remain distinct.

### 3.1. Perspectives

A perspective is an overall layout comprising views, an editor area, toolbars, and their default placements.

For example, a Model Design perspective might look like:

~~~text
+----------------------+----------------------------+
| Model Explorer       | DSL Editor                 |
|                      |                            |
|                      |                            |
+----------------------+----------------------------+
| Properties           | Diagnostics / Preview      |
+----------------------+----------------------------+
~~~

A Debug perspective might keep the same editor while replacing Properties with Variables, Call Stack, and Debug Console.

### 3.2. Views

A view is a region displaying specific information or supporting a focused task. Views can typically be opened, closed, moved, or docked elsewhere.

Examples:

- Model Explorer.
- Outline.
- Problems.
- Properties.
- Workflow Runs.
- Schema Preview.

A view should have a focused responsibility and should not manage the entire workbench's global state.

### 3.3. Editors

An editor opens a resource for the user to modify. Multiple editor types may exist:

- Text editor for DSL source.
- Diagram editor for graphical models.
- Form editor for structured configurations.
- Read-only preview for generated schemas.
- Composite editor combining text and diagrams.

Editors must tie into resource identity and the workspace's shared save mechanism.

### 3.4. Panels and Dock Areas

Panels are areas hosting views or tools. Users can resize, reposition, and collapse them. The layout engine must handle small windows, large monitors, and resolution changes.

### 3.5. Toolbars, Menus, and Context Menus

Toolbars expose frequently used commands. Menus group commands by function. Context menus display actions relevant to the selected element.

Do not place every command on the toolbar. Infrequent commands belong in menus or a command palette to avoid cluttering the UI.

## 4. Extensible Workbench Architecture

A customizable workbench typically requires a stable core and extensions governed by explicit contracts.

~~~text
Workbench Core
  |
  +-- Workspace / Resource Model
  +-- Selection and Context Service
  +-- Command and Action Registry
  +-- View and Editor Registry
  +-- Layout / Perspective Manager
  +-- Event Bus
  +-- Preference Service
  +-- Plugin / Extension Manager
  |
  +-----------------------------+
  |                             |
  v                             v
DSL Core Services          Extensions
  |                             |
  +-- Parser                    +-- Custom View
  +-- Type System               +-- Diagram Renderer
  +-- Symbol Index              +-- Wizard
  +-- Validator                 +-- Importer
  +-- Generator                 +-- Domain Commands
  +-- Runtime                   +-- Debug Adapter
~~~

### 4.1. Workbench Core

Core manages window lifecycles, workspaces, layouts, selection, command dispatch, events, and the extension registry. Core should not contain all DSL-specific logic.

### 4.2. DSL Services

Language services provide the parser, resolver, validator, generator, and runtime. Editors and views consume these services through stable APIs.

### 4.3. Extension Layer

Extensions add UI or logic according to published contracts. Extensions should use public services rather than accessing core internals directly.

### 4.4. Presentation vs. Domain Logic

A view may render entities or workflows, but it should not implement its own parser. It should call domain services or consume the already parsed model.

Separating presentation from domain logic ensures multiple views share identical semantics and prevents discrepancies between editors, diagrams, and validators.

## 5. Extension Points and Extension Contracts

An extension point is a designated place where core lets plugins contribute functionality. An extension contract specifies what a plugin must provide and when core invokes it.

Example view extension:

~~~text
ViewContribution
  id
  title
  icon
  defaultPosition
  factory
  supportedContexts
~~~

Example command extension:

~~~text
CommandContribution
  id
  title
  handler
  enablement
  visibility
  keybinding
~~~

### 5.1. Stable Identifiers

Every extension, view, and command needs a unique ID. IDs are referenced in layout configs, keybindings, telemetry, and cross-plugin references.

Never use the display title as an ID, because titles may be translated or renamed.

### 5.2. Metadata vs. Implementation

The registry can read metadata before loading the implementation. This allows displaying names, icons, or availability rules without initializing the plugin yet.

Metadata should have a schema and be validated at install or startup time.

### 5.3. Enablement and Visibility

A command can remain always visible while enabled only when the selection matches. A view may appear only when its plugin is installed.

Distinguish clearly:
- Visibility: can the user see the command or view?
- Enablement: can it currently execute?
- Authorization: does the user have permission to execute it?

Authorization must be enforced at an authoritative layer, never solely via UI button states.

### 5.4. Versioning Extension Contracts

When core updates APIs, older plugins may break. Extension contracts need versioning or capability negotiation so core knows what features a plugin supports.

When deprecating APIs, provide a deprecation period and migration documentation.

## 6. Plugins and Lifecycle Management

A plugin is a packaging unit for a group of extensions. Plugins can provide views, commands, editors, services, or integrations.

### 6.1. Plugin Manifest

A manifest can declare:

~~~yaml
id: com.example.dsl.workflow-tools
version: 1.2.0
requires:
  workbench-api: ">=3.0 <4.0"
contributes:
  views:
    - id: workflow.timeline
      title: Workflow Timeline
  commands:
    - id: workflow.open-run
      title: Open Workflow Run
~~~

This is an illustrative structure. Real manifests need schemas, dependency rules, and explicit version resolution.

### 6.2. Inter-Plugin Dependencies

Plugins may depend on other plugins or core capabilities. The dependency manager must detect:

- Missing plugin dependencies.
- Incompatible versions.
- Dependency cycles.
- Missing extension points.
- ID collisions.

Never load a plugin with unsatisfied dependencies.

### 6.3. Lifecycle

A lifecycle can include:

1. Discover: locate manifests.
2. Validate: check metadata and dependencies.
3. Resolve: compute initialization order.
4. Load: load modules or bundles.
5. Activate: register contributions and services.
6. Deactivate: stop listeners and background tasks.
7. Unload: release resources if supported by the platform.

Plugins must implement cleanup. Listeners, timers, file handles, and background tasks must not keep running after a plugin is disabled.

### 6.4. Lazy Activation

Not every plugin needs to initialize when the workbench opens. Plugins can activate only when the user opens their view or runs one of their commands. Lazy activation reduces startup time and memory footprint.

### 6.5. Installation and Removal

The workbench may support installing, updating, disabling, and uninstalling plugins. These operations must verify dependencies, permissions, and active usage.

If uninstalling a plugin that provides an open view, the workbench must close the view safely and persist necessary state.

## 7. Customizing Perspectives and Saving Layouts

Users need to adjust layouts without losing their configuration when closing the workbench.

### 7.1. Layout Model

Layouts can be represented as a tree:

~~~text
WorkbenchLayout
  editorArea
  split
    left:
      ModelExplorer
    right:
      tabGroup
        DslEditor
        Diagram
  bottom:
    tabGroup
      Problems
      Console
~~~

A layout model enables saving, restoring, and validating arrangements. Avoid storing raw pixel coordinates alone, since monitors and window sizes vary.

### 7.2. Saving by User, Project, and Role

Multiple configuration scopes may exist:

| Scope | Examples | Suitable Storage |
| --- | --- | --- |
| User | Panel positions, theme, font | User profile |
| Workspace | Frequently used views, active perspective | Workspace metadata |
| Project | Validators, target profiles, templates | Project config |
| Organization | Allowed plugins, policies | Centralized governance |
| Role | Default perspective | Role configuration |

Define precedence rules when configuration layers conflict.

### 7.3. Default Layouts and Reset

The workbench should provide restorable default layouts. If a personal configuration breaks or a view gets lost, users can reset the perspective without wiping all project preferences.

### 7.4. Layout Migration

When upgrading the workbench, view IDs or layout schemas may change. Migrations should rewrite old IDs, drop removed contributions, and place new views sensibly.

If a single view fails to restore, skip it and notify the user clearly rather than preventing the workbench from starting.

### 7.5. Syncing Across Devices

If layouts sync via user accounts, decide which data should sync. A layout may reference a plugin installed on only one machine. When opened on another machine, the workbench must handle unavailable contributions gracefully.

## 8. Selection, Context, and Cross-View Synchronization

An integrated workbench must know which resource or element the user currently has selected.

### 8.1. Selection Model

A selection can carry:

~~~text
Selection
  resourceUri
  elementId
  elementKind
  sourceRange
  projectId
~~~

Using stable element identifiers keeps views from relying solely on current line numbers. When a document is formatted or edited, element IDs or semantic identities can restore selection if still valid.

### 8.2. Selection Events

When a user selects `Customer` in Model Explorer:

1. Explorer emits a selection event.
2. Workbench updates the active context.
3. Properties view loads `Customer` properties.
4. Diagram view highlights related links.
5. Editor navigates to the declaration if configured.

Events should carry clear resource identities and selections, avoiding passing huge objects across the event bus.

### 8.3. Active Editor and Active View

The active editor is the document or tool currently receiving edits. The active view is the region holding focus or command context.

A Rename command needs the symbol at the editor's cursor position. A Delete Model Element command may use the selection from Explorer or Diagram.

### 8.4. Avoiding Event Loops

If the Properties view updates selection and emits an event causing Explorer to re-select, an infinite loop can occur. Establish event source conventions, correlation IDs, or mechanisms distinguishing user actions from programmatic updates.

### 8.5. Stale or Invalid Contexts

Selections may point to deleted nodes or closed documents. Views must handle empty or stale states gracefully rather than displaying outdated data as current.

## 9. Command Systems and Contextual Actions

A command system decouples command definitions from UI placements. A single command can appear in menus, toolbars, context menus, or the command palette.

### 9.1. Command Definitions

A command may define:

~~~text
Command
  id
  title
  description
  handler
  enablementExpression
  visibilityExpression
  keybinding
~~~

The handler executes the logic. Enablement determines whether the command can run in the current context.

### 9.2. Context Menus

An entity's context menu might include:

- Open.
- Rename.
- Create Relationship.
- Generate Schema.
- Validate.
- Show References.

A workflow's context menu might include:

- Run.
- Debug.
- View History.
- Export Diagram.

Showing only relevant commands keeps the interface clean and discoverable.

### 9.3. Command Palette

A command palette lets users search commands by name. It is especially helpful when the workbench has many plugins and commands.

Search results should support:
- Keywords.
- Aliases.
- Feature categories.
- Keyboard shortcuts.
- Current context.
- Enabled state or reason for being disabled.

### 9.4. Keybindings

Keyboard shortcuts need priority rules and conflict detection. Plugins should not silently override core keybindings.

Users should be able to customize keybindings and reset to defaults. Shortcuts should also be documented and accessible.

### 9.5. Command History

The workbench can record recent commands for quick re-execution. For commands with side effects such as delete or deploy, history should not blindly re-run them on accidental selection; require confirmation and re-validate the current context.

## 10. Customizing Editors for DSLs

The editor is a central workbench component. It must understand DSL syntax and provide domain-appropriate tools.

### 10.1. Text Editors

Common features:

- Syntax highlighting.
- Code completion.
- Hover documentation.
- Go to definition.
- Find references.
- Rename.
- Diagnostics.
- Formatting.
- Code actions.
- Folding and outline.

These features should share the same parser and semantic model so they never interpret the DSL differently.

### 10.2. Form-Based Editors

For users who prefer not to write textual syntax directly, the workbench can provide forms to edit model elements.

Example Entity form:

~~~text
Entity
  Name: Customer
  Description: Customer information

Properties
  id       UUID       Required
  name     String     Required
  email    Email      Required, Unique
~~~

Forms must enforce DSL rules and update the model with the same semantics as the text editor.

### 10.3. Text and Form Editors Sharing One Source

If both a text editor and form editor modify the same model, bidirectional synchronization is needed. Changes on one side must update the other or detect conflicts.

One strategy maintains an in-memory canonical model:
- Text edits parse and update the model.
- Form edits produce model edits or source edits.
- Other editors receive document changes and refresh.
- During parse errors, the form can retain its prior state or flag unresolved regions.

Never maintain two independent copies of the data without a reconciliation mechanism.

### 10.4. Diagram Editors

Diagram editors can let users drag nodes, create relationships, and edit properties. Graphical edits must translate into model edits serializable back to the DSL.

Distinguish node canvas positions from model semantics. Dragging a node changes layout; connecting two nodes changes business relationships.

### 10.5. Previews and Generated Views

The workbench can display schemas, code, or diagrams generated from the model. Previews should show their source and freshness state. If the source model has errors, previews must warn that they are stale instead of presenting old results as up to date.

## 11. Customizing Explorers, Outlines, and Properties

These views help users navigate and understand models.

### 11.1. Explorer

An explorer can display a tree:

~~~text
Project
  modules
    sales
      Customer
      Order
      OrderStatus
    billing
      Invoice
  workflows
    processOrder
~~~

Users can filter by resource type, namespace, status, or tags.

### 11.2. Outline

The outline shows the structure of the currently open document:

~~~text
Order
  Properties
    id
    total
    status
  Constraints
    nonNegativeTotal
  Operations
    calculateTax
~~~

The outline should stay synchronized with content edits and mirror selection with the editor.

### 11.3. Properties View

The Properties view displays metadata for the selected element. Fields can be grouped:

- General.
- Type and constraints.
- Documentation.
- References.
- Generated mapping.
- Validation status.

Do not expose internal model fields blindly. Show only attributes that users understand and are permitted to modify.

### 11.4. Type-Aware Property Editors

A property's editor should match its data type:
- Booleans use checkboxes.
- Enums use dropdowns.
- Dates use date pickers.
- References use resource selectors.
- Expressions use a DSL expression editor.
- Collections use table or list editors.

Validation should run promptly as values are entered, showing clear messages.

### 11.5. Custom Property Pages

Plugins can add specialized property pages, such as Persistence, API Exposure, or Security. Pages must declare supported element types and how data is read and written.

## 12. Wizards and Resource Creation Templates

Wizards guide users through creating new constructs via validated steps.

Example Create Entity wizard:

1. Enter entity name.
2. Select namespace.
3. Choose base type if applicable.
4. Add properties.
5. Configure keys and constraints.
6. Preview generated DSL.
7. Create the resource.

### 12.1. Wizard Schema

A wizard can define:
- Input fields.
- Validation rules.
- Default values.
- Conditional steps.
- Preview generator.
- Finish action.

Wizards should not write files before all inputs are valid and the user confirms.

### 12.2. Templates

Templates accelerate creating common structures:

~~~text
entity \${EntityName} {
  id: UUID required
  createdAt: Instant required
}
~~~

Templates can be scoped by project, namespace, or model kind. Placeholders must be validated and escaped cleanly for DSL syntax.

### 12.3. Template Versioning

Templates can evolve with DSL versions. The workbench should record template or generator versions so generated resources remain reproducible.

### 12.4. Previews and Conflicts

Before creating files, wizards must check:
- Does the resource name already exist?
- Does the path collide?
- Is the namespace valid?
- Is the project writable?
- Is the template compatible with the DSL version?

## 13. Customizing Diagrams and Visualizations

Diagrams offer another representation for model structures or execution flows.

### 13.1. Diagram Types

A workbench can support:
- Entity-relationship diagrams.
- Class diagrams.
- Workflow diagrams.
- State machines.
- Dependency graphs.
- Data flow diagrams.
- Query plans.
- Runtime execution graphs.

Each diagram type must define nodes, edges, layout, interactions, and semantics.

### 13.2. Renderers and Layout Engines

Renderers control how nodes and edges are drawn. Layout engines compute positions and arrangement.

Separating the two allows plugins to swap themes or layouts without changing the model.

### 13.3. Custom Nodes and Edges

Extensions can supply node renderers for new model element kinds or edge renderers for specialized relationships.

Nodes need stable identities so selection, undo, and model synchronization work reliably.

### 13.4. Diagram Metadata

Positions, colors, groupings, and collapse states are usually presentation metadata. Decide whether they live in the model file, a sidecar file, or the user workspace.

Presentation metadata should not alter DSL semantics unless the language explicitly specifies so.

### 13.5. Syncing Diagrams with Source

When a user drags a node or adds a relationship, the workbench updates the model and source per defined rules. When source changes externally, the diagram must refresh or mark itself stale.

If both sides are edited concurrently, a conflict resolution mechanism is required.

## 14. Preferences and Workbench Configuration

Preferences are settings governing behavior or presentation.

### 14.1. Preference Categories

- Appearance: theme, fonts, density.
- Editor: tab size, formatting, completion.
- Explorer: grouping, sorting, filters.
- Validation: warning levels and active validators.
- Runtime: targets, timeouts, debug options.
- Diagram: layout, labels, grids.
- Accessibility: contrast, motion, focus indicators.
- Privacy: telemetry and data masking.

### 14.2. Preference Scopes

Preferences can belong to user, workspace, project, or organization scopes. Each scope needs distinct storage and edit permissions.

### 14.3. Defaults and Overrides

A system can layer overrides as follows:

~~~text
Organization defaults
       |
       v
Project overrides
       |
       v
Workspace preferences
       |
       v
User preferences
~~~

This is an illustrative order. Define explicitly which layers take precedence and which settings are locked by policy against overrides.

### 14.4. Validating Preferences

Preferences have types and value domains. For instance, timeouts must be positive, font sizes within sensible bounds, and target versions supported by the runtime.

Never accept invalid values and let a view or service fail later at usage time.

### 14.5. Importing and Exporting Settings

Users may export settings to share or migrate machines. Exports should separate personal preferences from shareable project settings, avoiding accidentally committing secrets or local filesystem paths into repositories.

## 15. Event Bus and Inter-Extension Communication

Many workbench components must react to one another's changes. An event bus reduces direct coupling between views.

### 15.1. Common Events

- `WorkspaceOpened`.
- `ResourceCreated`.
- `ResourceChanged`.
- `SelectionChanged`.
- `ModelValidated`.
- `BuildCompleted`.
- `WorkflowRunStarted`.
- `WorkflowRunFailed`.
- `EditorSaved`.
- `PerspectiveChanged`.

### 15.2. Event Contracts

Events should carry:
- Event ID or type.
- Resource identity.
- Schema-defined payload.
- Timestamp if needed.
- Correlation ID for tracing event chains.
- Event contract version.

Payloads should carry enough context without becoming huge. Views can query services for detailed data.

### 15.3. Synchronous vs. Asynchronous Events

UI events like selection can run quickly on the UI thread. Heavy work like workspace parsing or diagram generation should run asynchronously and post results upon completion.

Manage cancellation when the user switches selection before an older task finishes.

### 15.4. Avoiding Circular Dependencies

If View A calls View B directly, View B calls View C, and C calls A, the architecture becomes fragile. Events and shared services coordinate components without tight mutual coupling.

### 15.5. Event Ordering

Some operations require ordering: `ResourceChanged` must be processed before `ModelValidated` for the same document version. Use document versions or sequence numbers to discard stale late-arriving results.

## 16. Customizing and Integrating DSL Services

The workbench is the UI layer; DSL services supply semantics and data.

### 16.1. Parser Service

Editors, outlines, and diagrams can share a parser service. When a document changes, the parser produces a new AST or updates an incremental model.

### 16.2. Symbol and Type Service

Completion, hover, rename, properties, and diagrams can all consume the symbol index and type information.

### 16.3. Validation Service

The Problems view and editor markers obtain diagnostics from validators. Severity settings can be customizable, though they should not silently alter compiler semantics unless intentionally configured.

### 16.4. Generator Service

Schema previews or code previews invoke the generator with a target profile. The workbench should display the active config version and whether results are stale.

### 16.5. Runtime and Debugger Service

Run views, workflow monitors, and debuggers use runtime APIs. The UI must operate strictly within granted permissions and capabilities.

### 16.6. Resource Service

This service manages URIs, projects, files, dirty state, saving, renaming, and moving. Extensions should use the resource API rather than manipulating the filesystem ad hoc.

## 17. Security in an Extensible Workbench

Plugins can access resources, execute code, or send data externally. The workbench must treat extensions as components with explicit permissions.

### 17.1. Plugin Permissions

Capabilities can be declared:
- Read project files.
- Write project files.
- Register commands.
- Access runtime.
- Launch processes.
- Connect to network.
- Read secrets.
- Access user profile.

Plugins receive only necessary capabilities. The workbench can require user or administrator approval for sensitive capabilities.

### 17.2. Trust Boundaries

Do not treat plugins from arbitrary sources as trusted. Verify distribution sources, signatures, or checksums where supported, and enforce installation policies.

### 17.3. Sandboxing

If plugins run in separate processes or sandboxes, filesystem, network, CPU, and memory access can be constrained. Isolation guarantees depend on the platform; do not claim a plugin is safely sandboxed if it actually runs with full host privileges.

### 17.4. Command Authorization

Hiding a command from menus is not security. Handlers and backend services must verify permissions whenever a command is invoked.

### 17.5. Project Data

Plugins may read sources, schemas, and business data. Define which data can be shared, whether telemetry is permitted, and how users revoke permissions.

## 18. Accessibility and Localization

A workbench must be usable with keyboards, screen readers, and varied display settings.

### 18.1. Keyboard Navigation

Views, editors, dialogs, and toolbars need logical focus order. Users should be able to open the command palette, switch views, and operate tools without a mouse.

### 18.2. Focus Management

When opening a wizard or dialog, move focus to an appropriate control. When closing, return focus to the previous element. Background view refreshes must never steal focus from an active editor.

### 18.3. Screen Readers

Controls need accessible labels, states, and change announcements. Diagrams should offer alternative text descriptions or an equivalent outline structure so users do not rely solely on visuals.

### 18.4. Contrast and Color

Never use color as the sole indicator for errors, warnings, or node states. Combine icons, text labels, and patterns.

### 18.5. Localization

Titles, commands, tooltips, and messages should use message catalogs. Internal view and command IDs must remain stable and never be translated by locale.

### 18.6. Responsive Layouts

The workbench must remain usable on small screens, high zoom levels, and large fonts. Users need ways to collapse panels into tabs or hide secondary views when space is tight.

## 19. Performance and Stability

A workbench may host many plugins and views. Initializing everything at startup slows project opening and increases memory consumption.

### 19.1. Lazy Loading

Instantiate views only when opened or required by the active perspective. Infrequently used plugins can activate when their first command is invoked.

### 19.2. Incremental Updates

When a property changes, avoid re-parsing the entire workspace or re-rendering every diagram. Use dependencies and events to update only affected regions.

### 19.3. Debounce and Cancellation

While a user types, validators can wait briefly before running. If new input arrives, cancel obsolete tasks or discard stale results.

### 19.4. Virtualization

Explorers may contain tens of thousands of elements. Render only visible nodes and load children lazily when expanded.

### 19.5. Resource Cleanup

When closing a project or view, release listeners, subscriptions, file watchers, background tasks, and unnecessary caches.

### 19.6. Faulty Plugins

A plugin crash should not bring down the entire workbench if the architecture supports isolation. Core should log the error, disable the faulty contribution, and let the user continue working.

## 20. Testing a Customizable Workbench

Testing should cover core, extension APIs, layout, interactions, and resilience.

### 20.1. Extension Registry Tests

- Valid and invalid manifests.
- Duplicate IDs.
- Missing dependencies.
- Incompatible versions.
- Missing extension points.
- Plugin activation and deactivation.
- Listener and resource cleanup.

### 20.2. Layout Tests

- Opening default perspectives.
- Closing and reopening the workbench.
- Saving and restoring layouts.
- Removed views or missing plugins.
- Small viewports and high zoom levels.
- Resetting perspectives.
- Layout migration across versions.

### 20.3. Selection and Event Tests

- Selecting elements updates properties.
- Selecting resources updates editors.
- Stale events do not overwrite newer selections.
- No selection loops occur.
- Views handle deleted resources gracefully.

### 20.4. Command Tests

- Context-based enablement.
- Backend authorization.
- Keybinding conflicts.
- Command palette search.
- Failing command handlers.
- Undo or confirmation for commands with side effects.

### 20.5. DSL Integration Tests

- Parsers and validators share semantics.
- Diagram and text editors stay synchronized.
- Form edits emit valid source.
- Generator previews mark stale promptly.
- Debuggers open exact resources and source locations.

### 20.6. Accessibility Tests

- Keyboard-only navigation.
- Focus order.
- Screen reader labels.
- Contrast ratios.
- No color-only signaling.
- Localization and long strings.

### 20.7. Performance and Endurance Tests

Measure workspace open time, perspective initialization, large explorer loading, opening many editors, and activating many plugins. Verify repeatedly opening and closing projects does not leak listeners or memory.

## 21. Example: Designing a Workbench for a Workflow DSL

Suppose a DSL describes an order-processing workflow:

~~~text
workflow processOrder(order: Order) {
  step validate {
    validateOrder(order)
  }

  step reserve {
    reserveInventory(order)
  }

  step charge {
    chargePayment(order)
  }

  step notify {
    publishConfirmation(order)
  }
}
~~~

A Workflow Design workbench might look like:

~~~text
+----------------------+-----------------------------+
| Workflow Explorer    | Workflow Editor             |
|                      |                             |
| processOrder         | [validate] -> [reserve]     |
| refundOrder          |      -> [charge] -> [notify]|
| cancelOrder          |                             |
+----------------------+-----------------------------+
| Properties           | Diagnostics / Run History  |
+----------------------+-----------------------------+
~~~

### 21.1. Workflow Explorer

Displays workflows, steps, and related resources. Users can create workflows, open editors, and search by name.

### 21.2. Workflow Editor

Can provide a text editor, diagram, or combined mode. When a user selects the `charge` step on the diagram, the editor highlights its declaration and the Properties view displays timeout, retry, and input/output configurations.

### 21.3. Properties View

When selecting the `reserve` step, the view can display:
- Invoked action.
- Input mapping.
- Output mapping.
- Retry policy.
- Timeout.
- Error handler.

The form allows editing only fields permitted by the type system and workflow semantics.

### 21.4. Run History

Run History shows past executions, statuses, and durations. Selecting a run opens the workflow monitor or debugger at the relevant step.

### 21.5. Extension for New Actions

A plugin can register a payment provider action with metadata:
- Action name.
- Input/output signatures.
- Required capabilities.
- Documentation.
- Configuration form.
- Runtime adapter.

The workbench surfaces the action in completion and palettes. The validator checks signatures; the runtime invokes the authorized implementation.

### 21.6. Role-Based Perspectives

Business analysts can use diagrams and properties. Developers use the source editor, diagnostics, and debugger. Operators use Run History, logs, and the execution monitor.

The underlying model and resource service are shared, while layouts and prioritized tools adapt to each role.

## 22. Workflow for Designing a Customizable Workbench

When building a workbench for a DSL, follow these steps:

### Step 1: Identify Users and Tasks

List roles, resource types, and primary tasks. Do not start from a widget wishlist before understanding what users need to accomplish.

### Step 2: Define the Resource and Selection Model

Specify resource identities, model element IDs, workspace context, and selection contracts so all views coordinate seamlessly.

### Step 3: Design Core Services

Define the command registry, view/editor registry, layout manager, event bus, preference service, and resource service.

### Step 4: Choose Extension Points

Expose only needed extension points: views, commands, editors, wizards, renderers, validators, or runtime services. Each extension point requires a clear schema and lifecycle.

### Step 5: Build Default Perspectives

Provide starter layouts for common tasks. Support customization and resetting to defaults.

### Step 6: Integrate DSL Services

Share the parser, symbol index, validator, generator, and runtime. Avoid duplicate parsing logic inside individual views.

### Step 7: Design Configuration Persistence

Separate user, workspace, project, and organization preferences. Define override precedence, import/export, and migration.

### Step 8: Establish Permissions and Sandboxing

Define plugin capabilities for read/write, network, runtime, and secrets. The backend must verify permissions for every sensitive operation.

### Step 9: Test Interactions and Lifecycles

Test selection, events, commands, layouts, plugin activation, cleanup, and error handling.

### Step 10: Measure Performance and Accessibility

Test large workspaces, many plugins, keyboard navigation, screen readers, localization, and small viewports.

## 23. Common Design Mistakes

**Equating a workbench with one giant editor.** Users need explorer, properties, diagrams, diagnostics, and runtime tools working together. Design the environment around tasks.

**Allowing customization without good defaults.** New users may face blank or overwhelming screens. Provide default perspectives and reset options.

**Views implementing their own parsers.** Views may interpret models inconsistently. Share DSL services and a unified model.

**Using titles as IDs.** Renaming or translating titles breaks saved configurations and references. Use stable IDs.

**Conflating visibility, enablement, and authorization.** Hiding buttons does not protect resources. Enforce permissions in the backend.

**Storing all configuration in one place.** Personal preferences leak into project repos, or organizational policies get overridden. Separate scopes cleanly.

**Plugins lacking lifecycle cleanup.** Listeners and background tasks linger after plugins disable. Require activate/deactivate resource management.

**Layouts relying on fixed coordinates.** Different screen sizes cause panels to vanish. Use flexible layout models and migrations.

**Unversioned or unordered event buses.** Views display stale data. Use resource versions and explicit event contracts.

**Integrating text and diagrams without a canonical source.** Two editors overwrite each other. Use a canonical model and conflict handling.

**Granting overly broad plugin permissions.** Minor extensions can read or modify any project. Apply least-privilege capabilities and suitable sandboxing.

**Skipping accessibility and performance testing.** Workbenches become mouse-only or sluggish on large projects. Test realistic usage scenarios.

## 24. Conclusion

A customizable workbench is a DSL development environment adaptable by task, role, project, and user. It unifies editors, explorers, properties, diagrams, diagnostics, commands, wizards, runtime tools, and extensions. Customization layers can span personal UI layout, project configuration, role-specific perspectives, and functional plugins.

A sustainable architecture relies on a workbench core, resource model, selection context, command registry, view/editor registry, layout manager, event bus, preference service, and stable extension contracts. Views should share the parser, symbol index, validator, generator, and runtime to keep semantics consistent. Plugins require clear manifests, dependencies, lifecycles, permissions, and cleanup. Configuration should be partitioned across user, workspace, project, and organization scopes.

Start from user tasks and roles, then design default perspectives alongside only the extension points truly required. When a workbench combines a clean extension structure, recoverable layouts, governed permissions, and tools sharing a unified DSL model, users can tailor their workspace while preserving platform consistency.
