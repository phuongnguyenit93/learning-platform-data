# JetBrains MPS

**JetBrains MPS** is a language workbench used to design, develop, and use Domain-Specific Languages (DSLs). Rather than merely providing a parser for textual syntax, MPS lets developers define the language model directly: what concepts exist, what their structure looks like, what interface users use to edit them, how semantic rules are checked, and what code or artifacts the model generates.

MPS's defining characteristic is **projectional editing**. In a traditional parser-based editor, users enter text and the parser turns that text into a syntax tree. In MPS, the structured model is the underlying source of truth; the editor *projects* that model into a presentation for the user to manipulate. The presentation can look like text, tables, diagrams, or other visual structures. When users edit content in the projectional editor, MPS updates model nodes directly without re-parsing all text like a conventional parser.

For example, a business DSL might describe an order fulfillment process:

~~~text
workflow FulfillOrder(order: Order) {
    validate order;
    if order.paymentStatus == ACCEPTED {
        reserve inventory;
        create shipment;
    }
}
~~~

With MPS, language designers can define `Workflow`, `Action`, `Condition`, and `Order` as concepts; describe parent-child containment and references between them; design editors for each concept; check types and business rules; and build generators that transform models into Java, executable code, or another representation. DSL users edit nodes through the defined editor while MPS maintains the underlying model structure.

MPS fits when an organization needs specialized, structured languages that can evolve alongside business workflows. It is especially useful when plain text syntax cannot adequately express the model, when multiple notations are needed for the same data, or when combining multiple languages within one model. In exchange, projectional editing interacts differently from conventional text editors; teams must invest in designing concepts, editors, generators, and language governance workflows.

## 1. What Is JetBrains MPS?

MPS is a language workbench and a modeling platform. It provides tools to define languages, build models using those languages, validate models, generate code, and compose languages together.

A language in MPS is more than a list of keywords and a grammar. It can consist of multiple *language aspects*:

- **Structure:** defines concepts, properties, child roles, and reference roles.
- **Editor:** defines how each concept is presented and edited.
- **Constraints:** defines conditions for node creation, reference target selection, and additional structural rules.
- **Behavior:** defines behaviors or helper operations for concepts.
- **Typesystem:** defines types, type inference, and semantic checking rules.
- **Intentions and quick fixes:** provides model transformation or repair actions inside the editor.
- **Actions:** integrates menu actions, context actions, or supporting tools.
- **Generator:** transforms models of a source language into models of a target language.
- **Text generation:** generates text or artifacts from models when appropriate.

Not every language needs every aspect. A small configuration DSL might only need structure, editor, and generator. A complex business DSL may need typesystem, constraints, behavior, intentions, and multi-stage generators.

### How Does MPS Differ from a Parser Generator?

A parser generator focuses on describing a grammar and generating a parser to convert source text into a parse tree. MPS focuses on defining a structured model and a projectional editor so users manipulate that model directly. MPS can still work with text and integrate with text-based tools, but its core authoring workflow does not rely on re-parsing every character into an AST after every keystroke.

### How Does MPS Differ from a UML Modeling Tool?

A UML tool typically provides a predefined metamodel and notation for modeling. MPS is a workbench for developers to create custom languages, including metamodels, editors, checks, and generators. MPS users can build languages with graphical, tabular, or text-like notations without being restricted to a built-in modeling language.

### How Does MPS Differ from a Regular IDE?

A regular IDE primarily assists with writing code in existing languages. MPS provides an environment to create new languages and then use them inside the same workbench. Language developers and model authors can work within MPS using different perspectives and modules.

## 2. Projectional Editing – Core Principles

In traditional text editors, source text is the source of truth. Users type characters, and the parser reads text to build an AST or CST. When syntax is incomplete, the parser relies on error recovery to produce a partial tree.

In projectional editing, the structured model is the source of truth. The editor renders the model using cells or projections. Users interact with elements that have explicit types and relationships; the editor translates user actions into model mutations.

~~~mermaid
flowchart TD
    A[Traditional text editor] --> B[Source text]
    B --> C[Parser]
    C --> D[AST / semantic model]
    D --> E[Analysis and generation]

    F[MPS projectional editor] --> G[Structured model]
    G --> H[Editor projection]
    H --> I[User edits model nodes]
    I --> G
    G --> J[Checking and generation]
~~~

### Not Free-Form Text Everywhere

Because model nodes have explicit concepts and roles, the editor knows what node type is expected at the current position. Users can be offered valid node choices rather than typing arbitrary text and waiting for a parser error.

For example, in a slot requiring an `Expression`, the editor can offer literals, references, operations, or valid function calls. In a slot requiring an `Action`, the editor does not need to accept an arbitrary `Entity`.

### The Editor Is a Projection of the Model

A concept can be presented as a text-like line, a multi-column table, or a multi-line block. The presentation does not have to match how the model is stored internally.

### Copy, Paste, and Input

A projectional editor can support structured input and copy/paste operations. Pasting plain text may require a parser or importer to turn text into valid nodes. This is a key consideration when users are accustomed to text-based editors.

### Advantages

- Avoids many invalid syntax states because nodes are created by concept.
- Can provide multiple notations for the same model.
- Supports language composition without merging text grammars that might conflict.
- References can point to node identities rather than plain textual names.
- The editor can offer completion based on current node type and role.
- Structured models are well suited for transformation and code generation.

### Trade-Offs

- Users must learn cell/node-based navigation and editing.
- Plain-text operations such as selecting arbitrary text spans, fixing punctuation, or using familiar text shortcuts may differ from standard editors.
- Interoperating with text-based tools may require import/export or text generation.
- Designing editors requires effort so projections remain clear and frictionless to type.

## 3. Foundational Concepts: Node, Concept, Model, and Module

MPS uses a model based on concepts and nodes.

### Concept

A concept defines a kind of element in a language, similar to a type or class in a metamodel. For example, `Entity`, `Property`, `Workflow`, `ActionCall`, or `Condition` can be concepts.

A concept defines the properties, child roles, and reference roles its instances may hold. It can also inherit from other concepts to share structure or behavior.

### Node

A node is an instance of a concept within a model. An `Order` node can be an instance of concept `Entity`; a `total` node can be an instance of concept `Property` and act as a child of `Order` under a defined role.

### Model

A model is a collection of root nodes and related nodes organized according to language structure. A model can contain declarations, expressions, references, and required metadata.

### Module

A module is a larger organizational unit that can hold or provide models, languages, generators, solutions, or devkits. Dependencies between modules govern which languages and models are accessible.

### Conceptual Hierarchy

~~~text
Project
  Module
    Model
      Root node
        Child node
          Child node
        Reference -> node in another model
~~~

Nodes can have children via containment and references to other nodes. These two relationships differ: children belong to the parent node's ownership structure, whereas references link to nodes with independent identities.

## 4. Projects and Modules in MPS

An MPS project typically contains modules with distinct roles. Dividing into modules organizes language definitions, models using languages, generators, and dependencies.

Common module types include:

| Module Type | Role |
|---|---|
| Solution | Contains models or applications using existing languages. |
| Language | Defines a language and its aspects. |
| Generator | Contains rules transforming source models into target models. In MPS, generators are typically attached to language modules. |
| DevKit | Groups languages and solution dependencies for convenient reuse. |
| Language runtime or runtime solution | Provides runtime code required by generated models, depending on project organization. |

UI names and details may vary across MPS versions, but organizing modules by role remains foundational.

### Solution

Solutions typically contain application models or examples using a language. For instance, the `OrderDSL` language is defined in a language module, while the `SalesProcess` model is stored in a solution using that language.

### Language Module

A language module holds the structure and aspects of a language. It defines concepts, editors, typesystems, constraints, generators, and related extensions.

### DevKit

A DevKit can bundle languages that another module needs. This reduces repetitive individual dependency declarations and establishes a shared language set.

### Dependencies

Modules must declare dependencies to use languages, models, or runtimes from other modules. The dependency graph governs reference resolution, builds, and generation. Missing dependencies can prevent the editor from recognizing concepts or prevent the generator from finding the target language.

## 5. Structure Aspect – Defining Language Structure

The structure aspect describes the concepts that make up a language. It is the foundation of the model because every node must belong to a concept.

For example, an entity-description DSL might define:

```text
Concept Entity
  property name: Identifier
  child properties: Property [0..*]

Concept Property
  property name: Identifier
  property type: TypeReference
```

In MPS, structure is defined through concept declarations and explicit roles in the language's structure model.

### Properties

Properties store simple values attached to a node, such as names, labels, counts, or boolean flags. Properties are typically data values rather than child nodes.

Examples:

- `Entity.name` stores the entity name.
- `Property.isRequired` stores whether it is required.
- `Workflow.timeout` stores the timeout duration.

### Child Roles

Child roles define child nodes contained by a parent node. A role can have cardinality such as a required child, an optional child, or a list of children.

Examples:

- `Entity.properties` contains multiple `Property` nodes.
- `Function.body` contains one `StatementList`.
- `IfStatement.condition` contains one `Expression`.
- `IfStatement.thenBranch` and `elseBranch` contain statement blocks.

### Reference Roles

Reference roles link one node to another without making the target a child. For instance, `Property.type` can reference a `Type` declared in another model; `ActionCall.action` can point to an `ActionDeclaration`.

### Cardinality

Structure must specify valid child counts. A `Function` may require exactly one return type or one body; an `Entity` may have zero to many properties. Cardinality is part of the metamodel and affects how the editor lets users create nodes.

### Concept Inheritance

Concepts can inherit from base concepts to share properties, roles, or behavior. For example, `PublicEntity` and `InternalEntity` can inherit from `Entity` if the language needs visibility distinctions while sharing common structure.

### Abstract Concepts

Abstract concepts serve as common types for child nodes that users do not instantiate directly. For example, `Expression` can be an abstract concept with subtypes `Literal`, `ReferenceExpression`, and `BinaryExpression`.

## 6. Designing a Good Metamodel

The metamodel determines which structures a language can represent. A confusing metamodel leads to complex editors, tangled constraints, and hard-to-maintain generators.

Helpful principles:

- Each concept should represent a meaningful concept in the domain or language structure.
- Distinguish properties, children, and references by ownership and identity.
- Name roles by domain meaning; avoid generic names like `child1` or `data`.
- Define cardinalities matching valid model states.
- Use abstract concepts when multiple nodes share semantics.
- Avoid creating excessive concepts merely to change presentation if they do not differ structurally or semantically.
- Consider evolvability: how adding properties, roles, or subtypes affects older models.

### Workflow Metamodel Example

~~~text
Workflow
  name: Identifier
  parameters: Parameter [0..*]
  steps: Step [1..*]

Step (abstract)
  id: StableId

ActionStep extends Step
  action: ActionReference

IfStep extends Step
  condition: Expression
  thenSteps: Step [0..*]
  elseSteps: Step [0..*]

WaitStep extends Step
  event: EventReference
  timeout: Duration?
~~~

This model represents a workflow composed of steps, where each step can be an action, a conditional, or an event wait. The generator can handle each subtype of `Step` according to its semantics.

## 7. Editor Aspect – Designing the Projectional Editor

The editor aspect defines how a concept is displayed and edited. In a projectional editor, an editor is not merely a text-printing template; it is an interactive interface of cells bound to a node's properties, children, or references.

For example, an editor for `Property` might display:

~~~text
<name> : <type> [required]
~~~

Regions in the projection correspond to the node's properties or references. Users can place the caret in the name cell, type cell, or required flag cell to edit the corresponding data.

### Cells

Editors are organized into cells. A cell can display a property, child node, reference, constant text, or a collection. Cells can nest child cells to build complex projections.

### Constant Text

Constant cells display fixed keywords or punctuation, such as `entity`, `if`, `then`, `:`, or braces. Users do not edit constant text as an ordinary property; it expresses the structure of the concept.

### Property Cells

Property cells allow editing property values such as identifiers or numbers. The editor can attach validators, completion, or presentation suited to the data type.

### Reference Cells

Reference cells display the target of a reference role. Users can type or choose targets according to scope and constraints. MPS stores a link to the target node, so renaming the target does not break references the way a plain name string would.

### Child Cells

Child cells project child nodes in place. They can display an expression, a statement, or a list of nodes. Users create or modify children through editor-supported actions.

### Collection Editors

Multi-element roles can be presented as lists, tables, or cell groups. Define how elements are added, deleted, moved, and selected.

## 8. Designing Usable Editors

Projectional editors need consistent input rules. Users should not have to guess which key creates a node, navigates between cells, or exits a nested structure.

### Placeholders and Empty Cells

When a required child has not been created yet, the editor can display a placeholder so the user knows where input is expected. Placeholders should be visually distinct from real data and must not be mistaken for populated values.

### Keyboard Navigation

Keys such as Tab, Enter, Escape, Backspace, Delete, and arrow keys can be used to navigate or modify structure. Avoid conflicting with text-typing habits and document consistent behavior.

### Completion

When entering a reference or a node with multiple subtypes, the editor can offer completion filtered by concept, scope, type, and constraints. Suggestions should reflect valid targets in the current context.

### Error Indication

The editor can highlight cells or nodes with errors from the typesystem or validation. Diagnostics should attach to the appropriate node/range so users see the location and cause.

### Formatting and Readability

A good projection uses clear hierarchy, consistent whitespace and alignment, and avoids showing excessive metadata. For large DSLs, compact and expanded editors can be provided for the same concept.

### Avoiding Overly Clever Editors

Automatically creating too many nodes, transforming structures unexpectedly, or reordering elements can make users feel out of control. Intentions or actions should have predictable effects and support undo.

## 9. Constraints Aspect – Controlling Nodes and References

Constraints define additional conditions for creating nodes, accessing children, or selecting reference targets. They ensure models are not only structurally valid but also contextually appropriate.

For instance, an `ActionCall` may only reference actions whose signatures are compatible with the current arguments. A `Property` inside an entity may only use valid types. A workflow may only invoke actions with matching capabilities.

### Can Be Child

Some constraints restrict which node concepts may appear in a specific child role. For example, `Workflow.steps` accepts only subtypes of `Step`, never `Entity`.

### Can Be Referent

Constraints can filter the set of nodes eligible as reference targets. For instance, `ActionCall.action` can only reference actions within permitted dependency scopes or modules.

### Default Behavior

When creating a new node, the language can initialize default values or create mandatory children. Avoid creating invalid or confusing structures when a user cancels an operation.

### Context-Sensitive Constraints

Valid choices may depend on the parent node, expression type, module, or capabilities. Constraints should rely on the current model context and avoid accessing unstable external state unnecessarily.

### Constraints Do Not Replace the Typesystem

Constraints primarily restrict structure, node choices, and valid conditions in the model. Type checking and complex inference rules should be modeled in the typesystem aspect so check results can be aggregated and explained consistently.

## 10. Behavior Aspect – Concept Behavior

The behavior aspect allows defining methods or operations attached to concepts. It can provide query logic, calculations, or helper methods for other aspects to use.

For example, a `Workflow` can have a behavior method computing directly invoked actions; an `Entity` can provide an ordered list of properties; an expression can expose its type or an auxiliary representation.

### Behavior and Semantics

Behavior should express logic belonging to the concept itself. Do not turn it into a dumping ground for all editor, generator, or runtime logic. Separating responsibilities keeps the language testable and maintainable.

### Recursive Traversal

A method can traverse child nodes to find all actions in a workflow. Beware of reference cycles: traversal along containment usually forms a tree, whereas traversal along references can introduce loops.

### Model Access and Side Effects

Operations that mutate the model must execute inside appropriate MPS commands/transactions. Read-only helper methods should be separated from mutating actions to prevent unexpected side effects when invoked by editors or generators.

## 11. Typesystem Aspect – Semantic and Type Checking

The typesystem aspect defines typing rules for the language. It helps verify expressions, references, function calls, and relationships between values prior to generation or execution.

DSL example:

~~~text
let total: Money = order.total;
let count: Integer = order.items.size;
~~~

The typesystem can verify that `order.total` has type `Money`, `order.items.size` has type `Integer`, and the assignment is valid.

### Type Inference

Not every expression needs explicit type annotations. The typesystem can infer types from literals, references, function signatures, and operators.

### Type Equations and Rules

One approach is defining rules relating expressions and expected types. For instance, addition requires two compatible operand types and produces a result type dictated by language rules.

### Subtyping

If the DSL supports subtypes, the typesystem must specify assignment compatibility, variance, method lookup, and ambiguity handling.

### Overloading

If multiple functions share a name, the engine evaluates candidates based on argument types and counts. If multiple candidates match equally well, emit an ambiguity diagnostic rather than picking arbitrarily.

### Error Reporting

The typesystem should emit diagnostics attached to the source node, specifying expected type, actual type, and optionally the relevant declaration. Avoid reporting a generic "type mismatch" when concrete context can be provided.

### Incremental Checking

Changing a declaration's type can affect dependent expressions. The typesystem should integrate with MPS dependency/invalidation tracking so affected nodes are recomputed.

## 12. Scoping and Reference Resolution

A language typically requires scoping rules: which names are visible where, how imports behave, and how references resolve.

Example:

~~~text
module Sales {
    entity Customer;
    workflow FulfillOrder {
        use Customer;
    }
}
~~~

The `Customer` reference inside the workflow must resolve to the matching declaration in scope.

Key decisions:

- Lexical scope vs. module/package scope.
- Whether forward references are permitted.
- Whether imports support aliases or wildcards.
- Case sensitivity of names.
- Whether shadowing is supported.
- How `public`, `internal`, and `private` visibility apply.
- How references to external models or modules are managed.

MPS stores references as node links, but the language designer must still define resolution rules and how editors let users select targets.

## 13. Language Composition – Combining Multiple Languages

A major strength of MPS is composing multiple languages within a single model. A concept can contain nodes from another language if structure and dependencies permit.

For example, a workflow DSL can use an expression language for conditions, a data-type language for schema declarations, and a query language for reading data.

~~~text
workflow ApproveOrder(order: Order) {
    if order.total > 1000 && customer.isTrusted(order.customer) {
        requireManagerApproval(order);
    }
}
~~~

In the model, the condition can use expression concepts from another language, while actions belong to the workflow language.

### Reusing Existing Languages

MPS includes foundational languages and an ecosystem of reusable languages. BaseLanguage is an example of a Java-like language used inside MPS for writing logic or integrating with the Java ecosystem.

### No Textual Grammar Merging Required

Because model nodes have concept identities, composition does not depend on merging two text grammars that might share tokens or precedence rules. Still, language composition must address scoping, typesystems, editors, dependencies, and generators.

### Editor Composition

An editor can contain cells rendering nodes from another language. Ensure projections of nested languages remain legible and navigation actions do not conflict.

### Type-System Composition

Expressions from one language may require types defined in another language. Design clear typing rules and dependencies to avoid circular dependencies or inconsistent results.

### Generator Composition

Generators from multiple languages may participate in a pipeline. Generator ordering and targets must be defined so the final model can be lowered or generated into the desired artifacts.

## 14. Generator – Transforming Models into Target Models or Code

A generator transforms a model of a source language into a model of a target language. This is a key step in turning a high-level DSL into a buildable or runnable program.

Example:

~~~text
OrderWorkflow DSL
        |
        v
Workflow intermediate model
        |
        v
BaseLanguage / Java model
        |
        v
Java source / executable artifact
~~~

### Mapping Rules

Generators commonly use mapping rules to specify which target nodes correspond to source nodes. An `ActionCall` may become a method invocation; an `IfStep` becomes an `if` statement; a `Workflow` becomes a class or method.

### Reduction and Templates

Generators can use templates or reduction rules to lower high-level concepts into simpler ones. After several steps, the model reaches a target language understood by a compiler or text generator.

### Template Models

Templates can contain target nodes as blueprints, with macros or placeholders pulling data from source nodes. This keeps code generation structured and checkable rather than relying on ad-hoc string concatenation.

### Mapping Labels

When a generator creates new nodes, mapping labels help track relationships between source and target nodes. This aids debugging, traceability, and subsequent generation passes.

### Generator Priorities and Dependencies

If multiple generators or mapping rules process parts of a model, ordering and dependencies must be defined. Generators must not depend on accidental module ordering.

### A Generator Is Not a Formatter

A generator produces a target model or artifact with corresponding semantics. A formatter only changes visual layout. A generator can substantially transform structure, such as turning a workflow into a state machine or Java control flow.

## 15. Text Generation

Once a model has been transformed into a target language or suitable model, text generation can emit source files, configurations, or documentation.

For example, a Java model can be rendered to `.java` source; a configuration model to JSON, YAML, or XML; a reporting DSL to SQL.

### TextGen Aspect

MPS provides a text generation mechanism to define how nodes render as text. It is typically used once the model is already in a form matching the output format.

### Line Mapping

During code generation, source mappings can link output segments back to source nodes. This allows compiler errors in target code to be mapped back to the DSL.

### Generated Output

Output should be managed as generated artifacts reproducible from the model. Do not manually edit generated files if future generation runs will overwrite them.

### Deterministic Generation

When the same model and toolchain must yield identical output, generators should avoid depending on timestamps, nondeterministic collection orders, or hidden environment data. Determinism improves diff reviews, caching, and build reproducibility.

## 16. Intentions, Quick Fixes, and Refactoring

Intentions provide contextual transformations that users can invoke explicitly in the editor. Quick fixes are typically attached to diagnostics to propose repairs.

Examples:

- Create a missing property.
- Extract a literal into a constant.
- Add an import for an unresolved reference.
- Convert an action into an appropriate subtype.
- Generate a missing `else` branch.
- Canonicalize an expression according to language rules.

### Intentions

Intentions are typically offered when the caret sits on an applicable node. They check applicability conditions and apply a model transformation when selected.

### Quick Fixes

Quick fixes are associated with errors or warnings. For example, an unresolved reference can offer to create a declaration or import the corresponding module.

### Refactoring

Refactorings such as rename, move, or extract must rely on node identities, the reference graph, and model transactions. Do not merely edit display name strings, since references in MPS are model relationships.

### Undo/Redo

Intention and refactoring actions should run within appropriate commands so users can undo/redo consistently. Multi-node operations should be handled as a single logical unit of change.

## 17. Model Checking and Validation

MPS provides model checking via the typesystem, constraints, and additional language checks. The goal is to catch invalid models before generators or runtimes consume them.

Check categories may include:

- Structural: required children exist, cardinalities are valid.
- Reference: targets exist, have the right type, and are in scope.
- Type: expressions are compatible with expected types.
- Domain semantics: states and relationships satisfy business rules.
- Generator readiness: nodes contain sufficient data for transformation.
- Dependencies: required languages/models are declared.

### Errors, Warnings, and Informational Messages

Not every issue blocks generation. A warning may flag a deprecated concept; an error prevents the model from being considered valid; an informational message can suggest optimizations or conventions.

### Phased Validation

Some rules can run immediately as users edit nodes; others require inspecting the whole model or multiple modules. Avoid running workspace-wide checks too frequently if doing so slows down the editor.

### Pre-Generation Checks

Generators should run on models satisfying required invariants. If erroneous nodes are still allowed into the generator, establish a clear fallback or diagnostic generation policy.

## 18. Models, Roots, and Persistence

Models in MPS store root nodes and associated node hierarchies. Models can hold references to other models along with metadata about languages and imports.

### Root Nodes

A root node is the entry point of a structure in a model. For instance, a model might contain `Entity`, `Workflow`, or `Policy` roots.

### Model References

Cross-model references must identify both the target model and target node. MPS manages model identities and node identities so references do not rely solely on text positions or names.

### Persistence

MPS uses its own persistence format for models. Users typically interact through the workbench rather than editing internal storage files directly. For external integrations, use supported APIs or export/import mechanisms instead of depending on internal serialization details that may change across versions.

### Model Imports and Language Dependencies

A model using concepts from another language must declare the appropriate language dependency. References to external model data also require properly managed imports or dependencies.

### Version Control

Models and language definitions can be stored under version control. Teams should establish conventions for committing, merging, and resolving model conflicts; avoid editing persistence files as arbitrary plain text without understanding their structure and invariants.

## 19. Generator and Runtime Dependencies

Models generated to Java or other target languages often depend on a runtime library. For example, a workflow DSL might emit code calling `WorkflowRuntime`, `ActionRegistry`, or `TransactionManager`.

### Runtime Contract

The generator and runtime must agree on APIs. If the runtime changes signatures, the generator or generated code must be updated accordingly.

### Runtime Modules

Runtime code can be organized into a separate solution/module so the language generator adds it as a dependency for the output. This keeps DSL models decoupled from host service implementation details.

### Generated Code Ownership

Generated code is usually a derived artifact. Users should edit the source model or runtime library rather than modifying output manually, unless the workflow designates explicit extension regions.

### Build Integration

Builds must run generation before compiling output. The dependency graph must ensure models, languages, and generators build in the proper order. CI should use the same pinned toolchain and configuration so outputs remain reproducible.

## 20. BaseLanguage and Java Integration

BaseLanguage is a language in the MPS ecosystem whose syntax and concepts closely mirror Java. It enables writing logic within MPS and serves as a common generator target.

### Using BaseLanguage as a Target

A business DSL can generate a BaseLanguage model, after which text generation emits Java source. This lets you reuse Java's type system, program structure, and ecosystem.

### Using Java Code in Language Implementations

Parts of a language implementation or runtime can integrate Java. Distinguish between code used to implement the language and DSL models authored by end users.

### Interoperability

Generated Java can invoke standard Java libraries. Conversely, MPS models can reference classes or APIs imported into the project. Manage classpaths and dependencies so the editor, generator, and build see the same APIs.

### Avoid Over-Coupling the DSL to Java

If the goal is a cross-platform language, keep the semantic model independent of Java and confine Java-specific logic to generator/runtime adapters. Otherwise, the language risks becoming a thin Java wrapper instead of a DSL with clear domain semantics.

## 21. Language Development Workflow in MPS

A typical development process progresses from metamodel to editor, validation, and generation.

~~~mermaid
flowchart TD
    A[Define domain concepts] --> B[Create language module]
    B --> C[Define Structure]
    C --> D[Design Editor]
    D --> E[Add Constraints and Behavior]
    E --> F[Define Typesystem]
    F --> G[Create Generator]
    G --> H[Create sample Solution models]
    H --> I[Validate and generate]
    I --> J[Build runtime output]
    J --> K[Iterate on language design]
~~~

### Step 1: Identify Domain and Use Cases

Identify users, business concepts, document types, behaviors to express, and desired outputs. Do not start by creating many concepts before understanding the main use cases.

### Step 2: Create the Language Module

Create a language module to house the language definition. Declare dependencies on foundational languages, runtimes, or other languages.

### Step 3: Define the Structure

Create concepts, properties, child roles, reference roles, cardinalities, and inheritance. Validate the metamodel with small examples.

### Step 4: Design the Editor

Build readable, ergonomic projections. Define constant text, property cells, reference cells, child cells, placeholders, and keyboard navigation.

### Step 5: Add Constraints and Behavior

Restrict valid nodes and reference choices, and provide helper methods on concepts.

### Step 6: Define the Typesystem

Add type inference, compatibility checks, and diagnostics for expressions or relationships requiring verification.

### Step 7: Build the Generator

Select the target language, write mapping rules and template models, and establish generator ordering and runtime dependencies.

### Step 8: Create Sample Solutions

Author realistic models using the language. Sample models verify whether concepts and editors adequately express use cases.

### Step 9: Validate and Generate

Run validation, fix errors, and inspect generated models/sources. Test output behavior rather than merely confirming generation succeeds without errors.

### Step 10: Evolve the Language

As new use cases emerge, assess impacts on the metamodel, editors, type rules, generators, and existing models. Migration or compatibility strategies may be needed.

## 22. Example: Designing an Order DSL with MPS

Suppose we need a DSL describing order approval and fulfillment workflows.

### Domain Concepts

- `Order`: an order with an ID, customer, and total amount.
- `ApprovalPolicy`: a set of rules determining whether approval is needed.
- `Workflow`: a sequence of processing steps.
- `Action`: operations such as reserving stock or creating a shipment.
- `Condition`: branching conditions.

### Structure

~~~text
Order
  id: Identifier
  customer: CustomerReference
  total: Money

ApprovalPolicy
  rules: ApprovalRule [1..*]

ApprovalRule
  condition: Expression
  decision: ApprovalDecision

Workflow
  steps: WorkflowStep [1..*]

WorkflowStep (abstract)
  ActionStep
  IfStep
  WaitStep
~~~

### Editor Projection

An `ApprovalRule` can be projected as:

~~~text
when <condition> then <decision>
~~~

An `ActionStep` can be projected as:

~~~text
perform <action reference> with <arguments>
~~~

An `IfStep` can display the condition on the first line followed by `then` and `else` regions.

### Constraints

- `ApprovalPolicy.rules` must contain at least one rule.
- `ActionStep.action` may only reference actions with matching capabilities.
- `Order.total` must have type `Money`.
- `IfStep.condition` must be boolean.
- `WaitStep.timeout`, if present, must be a positive duration.

### Typesystem

The typesystem validates comparisons between `Money` and `Money`, disallows adding `Money` to `Customer`, and requires conditions to be boolean.

### Generator

The generator can lower:

- `Workflow` into a Java class or method.
- `IfStep` into a Java `if` statement.
- `ActionStep` into a call to the runtime action registry.
- `ApprovalRule` into a rule representation or decision table.

### Runtime

Generated code can invoke `OrderRepository`, `InventoryService`, `PaymentService`, and `WorkflowRuntime`. These services sit outside the language model and are supplied by the host application.

This example illustrates how MPS supports a language end-to-end from metamodel, editor, and validation through generation and runtime integration.

## 23. Testing Languages and Generators

A language cannot be evaluated solely by how attractive its editor looks. Structure, semantics, and output must all be tested.

### Structure Tests

Verify concepts, inheritance, role cardinalities, references, and model constraints.

### Editor Tests

Verify projections display properties/children/references accurately, along with typing, completion, navigation, and structural edits.

### Typesystem Tests

Verify valid expressions, type errors, overloads, reference resolution, and diagnostics.

### Generator Tests

Create model fixtures, run the generator, and compare generated models or outputs against expected results. When source mapping exists, check mappings from output back to source nodes.

### End-to-End Tests

Build generated models, run the resulting program, or inspect final artifacts. This confirms compatibility between the generator and runtime contract.

### Regression Tests

When modifying structure or generators, re-run older sample models to catch breaking changes. Keep in mind that models may be serialized in a format/version older than the current language version.

### Migration Tests

If language evolution modifies concepts or roles, verify that older models migrate accurately and references continue pointing to the right nodes.

## 24. Debugging and Observing Generation

When output is incorrect, determine whether the bug lies in the source model, type rules, generator mappings, or runtime.

### Inspecting the Source Model

Confirm nodes have the right concepts and properties, references point to the right targets, and the model has no validation errors.

### Inspecting Generator Traces

Trace which mapping rules applied, which source nodes produced which target nodes, and subsequent reduction steps.

### Inspecting Generated Models

If the generator produces an intermediate model, open and inspect it before text generation. This helps separate mapping bugs from text-rendering bugs.

### Source Mapping

Mappings from source nodes to generated code trace compiler or runtime errors back to the exact DSL location. Without mappings, users may only see errors in Java output without knowing which node to fix.

### Build Logs

Build logs should distinguish failures in language modules, generators, dependencies, text generation, and target compilation. A dependency error can prevent a concept from resolving even if the editor can still open an older model.

## 25. Managing Language Versions and Model Evolution

A language used across many models may evolve over a long period. Metamodel changes can impact stored models, editors, constraints, and generators.

### Adding Concepts or Properties

Adding a new concept or property can remain compatible if defaults or clear migrations exist. Check whether older models can still be read and edited.

### Renaming or Deleting Roles

Renaming child/reference roles or changing cardinalities can break older persistence and generators. Migrations and regression tests are required.

### Changing Semantics

Keeping a property's name while changing its meaning is a semantic breaking change. Incrementing the language version or providing an explicit migration may be necessary.

### Generator Versions

A newer generator may emit different output from the same model. Record toolchain versions in the build to reproduce outputs.

### Model Migration

Migrations can transform node concepts, properties, roles, and references. Preserve node identities when appropriate or update all references pointing to replaced nodes.

## 26. Team Collaboration and Version Control

Language definitions and models are often developed by multiple contributors. Teams need ownership conventions and workflows to avoid conflicts.

### Separating Languages and Solutions

A language platform team can own language modules, while business teams own solutions containing models. This keeps releases and dependencies clear.

### Committing in Logical Units

Commits should contain understandable changes: a new concept alongside its corresponding editor, type rules, and generator; or models updated to a new language version.

### Merging Models

Merging model files can be tricky if two people modify the same nodes or references. Use supported merge workflows and validate models after merging; do not treat persistence files as arbitrary plain text.

### Shared Language Releases

Languages used across multiple projects should have versions and release notes. Breaking changes should be announced with a migration plan.

### CI

CI can build language modules, verify generators, build sample solutions, and run regression tests. Pin MPS versions and dependencies so results stay consistent between developer machines and CI.

## 27. Integrating with External Tools and Ecosystems

MPS can participate in a broader development workflow where sources, generated code, and data are exchanged with external tools.

### Importing from Text DSLs

If an organization already has source text, an importer or parser can convert text into MPS models. Define the grammar, mappings, and handling for structures not directly representable in the metamodel.

### Exporting to Text

Text generation can emit canonical DSL syntax, JSON, XML, SQL, or target code. Decide whether the output is a canonical representation or solely a derived presentation artifact.

### APIs and Automation

Tasks such as creating models, running generators, or checking models can be integrated into builds/automation via MPS-supported APIs and tools. Avoid relying on unstable internal implementations.

### IDEs and Plugins

MPS can be extended via plugins or integrated with tools in the JetBrains ecosystem. When developing plugins, verify API compatibility against the target MPS/IDE version.

### Interchange Formats

If multiple systems must exchange models, define an intermediate schema with explicit versioning rather than relying on internal persistence files. Imports/exports must preserve required IDs, references, and semantics.

## 28. When Should You Choose MPS?

MPS fits when the benefits of structured modeling and language composition outweigh the learning curve of projectional editing and language workbench development.

Suitable scenarios:

- DSLs with rich structure and many node kinds.
- Need to compose multiple languages in the same model.
- Need non-textual notations such as tables, forms, or diagrams.
- Want references with identity and accurate navigation.
- Need domain-specific typesystems and validation.
- Want to generate code or artifacts from structured models.
- Long-lived languages maintained across teams requiring evolution governance.
- End users benefit from an editor constrained by concepts and context.

### When to Choose Text-Based Tools Instead?

If the DSL is very small, has JSON/YAML-like syntax, users mainly edit in text editors, and complex language composition is unnecessary, a traditional parser paired with a schema validator can be simpler.

If the main goal is short configs that are easy to diff and edit in any editor, a projectional workbench may be overkill. If users need free-form text manipulation or Git workflows heavily reliant on line-oriented diffs, evaluate the projectional editor experience before committing.

### Selection Criteria

| Criterion | MPS has an advantage when... | Reconsider when... |
|---|---|---|
| Language structure | Metamodel has many concepts and relationships. | Syntax is simple with a static schema. |
| Editor | Multiple projection forms are needed. | Users strictly want a text editor. |
| Composition | Multiple languages must be nested together. | A single simple grammar suffices. |
| Validation | Domain constraints and typing rules exist. | JSON Schema or simple linting suffices. |
| Generation | Multi-stage model transformations are needed. | Only small text templates are required. |
| Adoption | Users can be trained and the workbench standardized. | Users are distributed and cannot change editor habits. |
| Governance | The language is a long-term platform asset. | Needs are temporary or small experiments. |

## 29. Limitations and Risks of Using MPS

### Learning Curve

Developers must learn concepts, models, editor cells, typesystems, generators, and MPS project management. End users must also adapt to projectional editing.

### Editor Design Effort

A clumsy editor can slow users down compared to a text editor. Test with real users, especially typing flows, copy/paste, and navigation.

### Interoperability

Text-based tools cannot always edit MPS models directly. Importers/exporters or a canonical interchange format are required if the ecosystem demands them.

### Generator Complexity

Multi-stage generators can be hard to debug if mappings and dependencies are poorly organized. Split generators into focused transformations and test each stage.

### Language Evolution

Metamodel changes can impact many existing models. Establish versioning and migration strategies early rather than waiting until a breaking change occurs.

### Dependencies and Version Compatibility

Languages, plugins, generators, and the MPS platform must remain compatible. Platform upgrades should be tested against critical projects and models.

### Performance

Large models, heavy cross-references, and complex typesystem rules can slow down editors or validation. Design dependencies and incremental checks carefully, avoiding unnecessary workspace-wide queries on every edit.

## 30. Common Language Design Mistakes

**Starting with the editor before the metamodel.** If concepts and relationships are unclear, the editor accumulates workarounds and becomes hard to evolve.

**Creating overly granular or too many concepts.** The model grows complex without adding semantic value. Create distinct concepts only when structure, behavior, or semantics truly differ.

**Using properties for data needing identity/references.** Storing type names as strings makes resolution, renaming, and navigation brittle. If it represents a model node, consider a reference role.

**Confusing children with references.** Containment and cross-references have different lifecycles. Choosing the wrong one causes bugs during deletion, copying, or migration.

**Editor projections too far from domain thinking.** Users end up having to understand how MPS structures nodes instead of domain terminology. Projections should prioritize the user's language.

**Overloading constraints with heavy semantic logic.** Type rules and semantics belong in their proper aspects for testability and reuse.

**Doing too much in a single generator step.** Monolithic transformations are hard to debug and test. Split into stages with clear intermediate models.

**Not testing generated output.** Successful generation does not prove the target program is correct. Build or execute the output in tests.

**Lacking migrations for old models.** A structural change can prevent older projects from opening or generating.

**Depending on internal persistence files.** External integrations relying on unpublished storage details can break on MPS upgrades.

**Skipping user experience testing.** Projectional editors must be tested with actual model authors, not just language developers.

## 31. Workflow for Delivering a DSL Project with MPS

A project workflow can be organized as follows:

1. **Domain discovery:** Interview users; gather terminology, workflows, data, and examples.
2. **Scope the DSL:** Select key use cases and boundaries with the host system.
3. **Design the metamodel:** Concepts, properties, children, references, cardinalities, and inheritance.
4. **Design projections:** Create editors for common tasks and test them with users.
5. **Define semantics:** Constraints, scoping, behavior, and typesystem.
6. **Build language composition:** Select foundational languages and reusable dependencies.
7. **Design generators:** Define target models, transformation stages, runtime contracts, and mappings.
8. **Build sample models:** Use realistic examples to verify the language expresses the domain adequately.
9. **Test:** Structure, editor, typesystem, generator, runtime, and migration tests.
10. **Package and release:** Manage modules, dependencies, versioning, and user documentation.
11. **Integrate with CI:** Build languages, generate models, and test outputs on a pinned toolchain.
12. **Gather feedback:** Refine editors, semantics, and migrations based on real usage.

## 32. Pre-Release Checklist for an MPS Language

Before releasing a language to users, verify:

- Does the metamodel accurately reflect domain concepts and relationships?
- Are concepts, properties, child roles, and reference roles clearly distinguished?
- Are cardinalities and inheritance reasonable?
- Is the editor easy to type in, navigate, and understand?
- Do projections support suitable completion and placeholders?
- Do constraints filter nodes/references properly by context?
- Does the typesystem check critical expressions and types?
- Do diagnostics pinpoint locations and causes clearly enough?
- Are language composition and dependencies completely declared?
- Do generators emit deterministic output with traceable mappings?
- Are runtime dependencies explicitly versioned with clear contracts?
- Can older models be loaded or migrated when the language changes?
- Does CI build the language and test generated artifacts?
- Do import/export paths preserve necessary identities and references?
- Have end users tested projectional editing on real use cases?
- Is documentation available covering versions, limitations, and support processes?

## 33. Expected Deliverables from Designing a DSL with MPS

A complete language workbench project typically produces:

- **Language metamodel:** concepts, properties, child roles, reference roles, cardinalities, and inheritance.
- **Projectional editor:** editor cells, placeholders, navigation, completion, and presentations per concept.
- **Constraints:** node creation rules, reference filtering, and context-sensitive structural conditions.
- **Behavior:** helper methods and behaviors attached to concepts.
- **Typesystem:** type inference, compatibility, and semantic diagnostics.
- **Language composition:** dependencies and integration with other languages.
- **Generator:** mapping rules, template models, transformation pipelines, and source mappings.
- **Text generation/runtime:** output formats, runtime contracts, and generated artifacts.
- **Sample solutions:** realistic models proving the language expresses target use cases.
- **Test suite:** structure, editor, type, generator, runtime, and migration tests.
- **Release strategy:** module ownership, versioning, compatibility, and migrations.
- **User documentation:** how to create, edit, validate, generate, and integrate models.

JetBrains MPS is a language workbench for building DSLs centered on structured models and projectional editors. Developers define concepts and relationships in the structure aspect, design presentations in the editor aspect, add constraints, behavior, and typesystems, and use generators to convert models into target languages or artifacts. This approach enables language composition, identity-based references, and multiple notations over a single model. To succeed, invest in an intuitive metamodel, user-friendly editors, traceable generators, output testing, and a model evolution strategy. MPS is especially valuable when a DSL is a long-term organizational asset needing a unified workbench from language definition through authoring and code generation.
