# What Is a Metamodel

In Domain-Specific Language (DSL) development, an abstract model describes the important concepts and relationships of a domain. To specify what elements that model is allowed to contain, what attributes each element has, and how they link to one another, we need a model that describes the structure of models. A model at this level is called a **metamodel**.

A metamodel defines the language used to create models within a domain or a language family. It specifies the kinds of elements that can appear, along with their attributes, relationships, multiplicities, inheritance, and validity constraints. Thanks to a metamodel, tools can read, validate, store, edit, and transform models according to the same unified structure.

For example, if a DSL is used to describe order-processing workflows, a concrete model might declare the steps `ReceiveOrder`, `CheckInventory`, and `ShipOrder`. The DSL's metamodel defines the concepts `Workflow`, `Task`, `Transition`, dependency relationships between tasks, and rules such as every workflow having to have a name. The metamodel is not a specific workflow; it is the definition of what a valid workflow may contain.

## 1. Distinguishing Model, Metamodel, and Meta-Metamodel

To understand metamodels, it is necessary to distinguish three commonly encountered levels in modeling.

- **Model:** describes a specific system, process, or object using already defined concepts. For example: the workflow `daily-order-processing` with three tasks.
- **Metamodel:** describes the kinds of elements and rules that a model is permitted to use. For example: the definitions of `Workflow`, `Task`, `Transition`, and their attributes and relationships.
- **Meta-metamodel:** defines the concepts and rules used to construct metamodels. For example: general concepts such as `Class`, `Attribute`, `Reference`, and `DataType` in a metamodeling platform.

This relationship can be visualized as follows:

```mermaid
flowchart TD
    A[Meta-metamodel] -->|defines| B[Metamodel]
    B -->|defines| C[Model]
    C -->|describes| D[System or domain instance]
```

An example in a workflow DSL:

| Level | Example | Role |
|---|---|---|
| Meta-metamodel | `Class`, `Attribute`, `Reference` | Provides concepts to define language structure |
| Metamodel | `Workflow`, `Task`, `Transition` | Defines valid elements of the workflow DSL |
| Model | Workflow `release` consisting of `compile`, `test`, `publish` | Describes a specific workflow |
| Described system | Software release process of a project | The subject that the model represents |

In many references, these levels are called M0, M1, M2, and M3:

- M0: real-world objects or systems.
- M1: the model describing those objects.
- M2: the metamodel defining the language to create models.
- M3: the meta-metamodel defining the language to create metamodels.

Naming and numbering conventions may vary across references, but the core idea is that each level describes the structure of the level below it.

## 2. What Problems Does a Metamodel Solve?

Without a metamodel, a DSL might be implemented using arbitrary data structures. One module might use a `steps` field while another uses `actions`; one tool might treat `next` as a single relationship while another allows multiple relationships. In that situation, models are hard to share, hard to validate, and hard to transform.

A metamodel creates a shared structural contract. It helps:

- **Standardize domain concepts:** teams share a unified definition of `Task`, `Workflow`, `Event`, or `State`.
- **Restrict valid models:** only declared elements, attributes, and relationships are permitted.
- **Support automated validation:** tools can validate types, multiplicities, references, and constraints.
- **Build generic tooling:** editors, validators, serializers, or generators can operate based on the metamodel rather than being written separately for each model.
- **Support data exchange:** different tools can understand a shared model structure.
- **Separate the model from its presentation:** the same model can be displayed as a diagram, form, text, or configuration.
- **Manage evolution:** changes to DSL structure can be recorded and controlled through metamodel versions.

A metamodel is especially useful when a DSL has many element types, multiple tools operating on it, or models that must be stored and transformed over the long term. For a very small configuration, a simple data structure may be sufficient; building a full metamodel should be proportional to the benefits gained.

## 3. Core Components of a Metamodel

A metamodel typically consists of concept classes, attributes, relationships, and constraints. Specific names depend on the modeling methodology, but the following components appear in many systems.

### 3.1. Class or Metaclass

A class defines a kind of element in a model. In a metamodel, a class is often called a metaclass to emphasize that it describes model elements.

For example, the metamodel of a workflow DSL might define:

- `Workflow`: a process.
- `Task`: a task within the workflow.
- `Transition`: a transition relationship from one task to another.
- `Parameter`: an input parameter of a task.

Each concrete element in a model is an instance of the corresponding class. For instance, `compile` is an instance of `Task`.

### 3.2. Attribute

An attribute stores a value describing an element. For example, `Task` might have `name`, `description`, `timeout`, and `enabled`.

Attributes must have clear data types, such as:

- `String` for names or descriptions.
- `Integer` for retry counts.
- `Boolean` for enabled/disabled states.
- `Duration` for wait times.
- `Enumeration` for a finite set of values such as `Manual`, `Automatic`, or `Scheduled`.

The metamodel also specifies which attributes are required, which have default values, and whether a value may be absent.

### 3.3. Reference or Association

A reference represents a relationship between elements. For example, `Transition` may reference a `sourceTask` and a `targetTask`; `Workflow` may contain multiple `Task` elements.

A relationship must define its direction, target element type, and multiplicity. For example, a `Transition` has exactly one source task and one target task; a `Workflow` can have zero or more tasks.

### 3.4. Containment

Containment expresses structural ownership between elements. If `Workflow` contains `Task`, the task is structurally part of the workflow. When a workflow is deleted, the tasks belonging to it are typically removed from that containing model as well.

Containment differs from an ordinary reference. A `Task` may reference a shared `Service` without owning that service. Containment relationships usually form a tree structure, whereas ordinary references can form a graph.

### 3.5. Multiplicity and Cardinality

Multiplicity specifies the number of elements allowed at one end of a relationship or the number of times an attribute may appear. For example:

- `1`: required, exactly one.
- `0..1`: optional, at most one.
- `0..*`: zero or more.
- `1..*`: at least one.
- `2..5`: from two to five.

Multiplicity helps tools detect missing or excessive structures. If a `Transition` requires both `source` and `target`, a model missing either reference is invalid.

### 3.6. Inheritance and Specialization

A metamodel can use inheritance to share common attributes and relationships. For example, `Task` and `EventHandler` can both inherit from `WorkflowNode`, where `name` and `description` are declared.

Inheritance reduces duplication, but overly deep or overly generic hierarchies should be avoided. If two kinds of elements have different meanings and rules, they should not be merged just because they share a few similar attributes.

## 4. Example Metamodel for a Workflow DSL

Suppose we want to build a DSL describing a software deployment workflow. A concrete model might look like:

```text
workflow "release" {
    task "compile" {
        type = "build"
    }

    task "test" {
        type = "verification"
        depends_on = ["compile"]
    }

    task "publish" {
        type = "deployment"
        depends_on = ["test"]
    }
}
```

The metamodel needs to define at least the following concepts:

```mermaid
classDiagram
    class Workflow {
        +String name
        +String description
        +List~Task~ tasks
    }
    class Task {
        +String id
        +String name
        +TaskKind kind
        +Integer retries
        +List~Task~ dependencies
    }
    class TaskKind {
        <<enumeration>>
        BUILD
        VERIFICATION
        DEPLOYMENT
    }
    Workflow "1" *-- "0..*" Task : contains
    Task "0..*" --> "0..*" Task : dependsOn
```

In this model:

- `Workflow` has a name and description, and contains a list of tasks.
- `Task` has an identifier, name, task kind, and retry count.
- `TaskKind` restricts the task type to defined values.
- `Workflow` contains zero or more `Task` instances.
- `Task` can depend on multiple other tasks.

This is a conceptual metamodel. An actual implementation may represent it using UML, Ecore, JSON Schema, Java classes, or another modeling format. The representation format does not change the role of the metamodel: it defines the structure that models must follow.

## 5. Constraints in a Metamodel

Basic attributes and relationships are not enough to describe all validity rules. A metamodel is usually accompanied by constraints to restrict combinations of values and relationships.

Examples for a workflow DSL:

- The workflow name must be unique within the project scope.
- Each task must have a unique identifier.
- A task must not depend on itself.
- Every dependency must point to a task belonging to the same workflow.
- The dependency graph must not contain cycles if the runtime requires a DAG.
- The retry count must be non-negative.
- An active workflow must have at least one task.

Constraints can be grouped into categories:

| Category | Content | Example |
|---|---|---|
| Structural constraint | Structure, types, and multiplicities | `Transition` must have one `source` and one `target` |
| Value constraint | Allowed domain of attribute values | `retries >= 0` |
| Referential constraint | Validity of references | A dependency must point to an existing task |
| Global constraint | Rules spanning multiple elements | Task names are unique within a workflow |
| Behavioral constraint | Conditions related to behavior | A task runs only after its dependencies finish |

Constraints can be checked at different times. Structural and type constraints are usually checked when a model is created or loaded. Constraints that depend on external data, permissions, or runtime state need to be checked at execution time.

### 5.1. Expressing Constraints with OCL

Object Constraint Language (OCL) is a language used to express constraints on UML models and similar models. OCL makes it possible to describe invariants, preconditions, and postconditions without writing executable code directly.

Illustrative example:

```ocl
context Task
inv NonNegativeRetries:
    self.retries >= 0

context Workflow
inv UniqueTaskNames:
    self.tasks->isUnique(t | t.name)
```

The first constraint requires the retry count to be non-negative. The second requires task names within a workflow to be unique.

OCL syntax and executability depend on the version and tooling used. The key idea is that constraints can be described separately from class structure so tools can validate models against a unified rule set.

## 6. Metamodel and the Abstract Model of a DSL

An abstract model (or abstract syntax) represents the meaningful content and structure of a program, largely independent of textual notation or graphical presentation.

For example, users may declare tasks using a textual DSL, edit them via a diagram, or create them through an API. All three approaches can produce the same model consisting of `Workflow` and `Task` instances conforming to the metamodel.

It is necessary to distinguish:

- **Concrete syntax:** how users see and write the model, such as text, diagrams, or forms.
- **Abstract syntax:** the conceptual structure of the model, such as classes, attributes, and relationships defined by the metamodel.
- **Semantics:** the meaning and behavior of the model when interpreted or executed.

A metamodel primarily defines abstract syntax. It may include constraints to restrict valid models, but it does not automatically prescribe all runtime behavior. Execution semantics are typically defined by an interpreter, compiler, transformation, or supplementary rules.

## 7. Metamodel, UML, and MOF

UML (Unified Modeling Language) is a general-purpose modeling language in which class diagrams are commonly used to describe classes, attributes, relationships, and multiplicities. A class diagram can serve as a visual way to present part of a metamodel.

MOF (Meta-Object Facility) is an OMG standard providing a foundation for defining metamodels. The MOF architecture is commonly described through layers M0 to M3. Ecore in the Eclipse Modeling Framework (EMF) ecosystem is a popular meta-metamodel for defining models and generating tools.

Common concepts in Ecore include:

- `EClass`: defines an element kind.
- `EAttribute`: a data attribute of a class.
- `EReference`: a reference between classes.
- `EDataType`: a data type such as string, number, or custom type.
- `EEnum`: an enumeration type.
- `EPackage`: groups and identifies metamodel components.

For example, an `EClass` named `Task` might contain an `EAttribute` `name` of type `EString`, `retries` of type `EInt`, and an `EReference` `dependencies` pointing to other `Task` instances with multiplicity `0..*`.

Using UML, MOF, or EMF is not mandatory to build a DSL. They are useful standards and tools when a structured metamodel, code generation capabilities, or integration with a modeling ecosystem is needed.

## 8. Creating Models from a Metamodel

Once a metamodel is defined, models can be created in several ways:

1. A user writes a DSL file in concrete syntax.
2. A parser reads the text and builds an abstract structure.
3. A converter maps syntax structures into instances conforming to the metamodel.
4. A validator checks types, multiplicities, references, and constraints.
5. Valid models are stored, displayed, transformed, or executed.

This flow can be represented as follows:

```mermaid
flowchart TD
    A[DSL text or diagram] --> B[Parser or editor]
    B --> C[Abstract model]
    M[Metamodel] --> C
    M --> D[Validator]
    C --> D
    D -->|valid| E[Model repository]
    D -->|invalid| F[Diagnostics]
    E --> G[Transformation or execution]
```

The metamodel is used in both model creation and model validation. If an element is not of a defined type, an attribute has the wrong type, or a relationship violates multiplicity, the validator can report errors before the model is executed.

## 9. Metamodels and DSL Tooling

A metamodel can serve as the foundation for many DSL development tools.

### 9.1. Editors and Autocomplete

If an editor knows the metamodel, it can suggest the element types permitted at the current position, the attributes of a class, enum values, and elements that can be referenced. For example, in the `depends_on` attribute, the editor should only suggest tasks that can be referenced within the current workflow.

### 9.2. Validation

A validator can check structural, type, multiplicity, and custom constraints. Error messages can be attached to the exact element or attribute in the model.

### 9.3. Serialization and Persistence

The metamodel specifies how elements and relationships are represented when saved to a file or database. A serializer must preserve identifiers, references, and containment structure so that the reloaded model retains the same meaning.

### 9.4. Model Transformation and Code Generation

A valid model can be transformed into a model of another metamodel or have code generated for a target platform. For example, a workflow model can be transformed into a configuration for a task orchestrator. The metamodel informs the transformation which element types and relationships need to be handled.

### 9.5. Multiple Concrete Syntaxes

The same metamodel can have form-based, diagram-based, and text-based editors. Users choose the interaction style that suits them; tools still operate on the same abstract model. This reduces the risk of each interface producing a different data format.

## 10. Metamodels in DSL Design: Construction Process

A practical process can start from the domain and gradually shape the metamodel:

1. **Survey the domain:** identify users, tasks, concepts, and common rules.
2. **Identify core concepts:** select element kinds with distinct meaning, such as workflow, task, event, or resource.
3. **Define attributes:** list necessary data and appropriate types.
4. **Define relationships:** describe references, containment, direction, and multiplicity.
5. **Organize inheritance:** use a parent class when element kinds genuinely share concepts and behavior.
6. **Define constraints:** describe invariants, uniqueness, value domains, and linking rules.
7. **Define abstract syntax:** ensure the structure is relatively independent of how it is written or displayed.
8. **Choose concrete syntax:** design text, diagrams, or APIs for users to create models.
9. **Build validators and tools:** provide checks, error messages, and editing support.
10. **Test with real models:** use representative examples and edge cases to evaluate the metamodel.

Do not start by creating a large number of classes. Start with the concepts that domain users actually need to manipulate, and add structure only when there is a clear requirement.

## 11. Trade-offs in Metamodel Design

A metamodel that is too simple may fail to represent real-world cases. A metamodel that is too complex forces users to learn many concepts, makes validators hard to build, and makes tooling heavyweight.

Decisions to weigh include:

- **Class vs. attribute:** if a concept has its own identity, lifecycle, or relationships, it may need a class; if it is just a simple value, an attribute is usually enough.
- **Containment vs. reference:** use containment when an element belongs to the structure and lifecycle of a parent element; use reference when only a link to another element is needed.
- **Inheritance vs. composition:** inheritance shares common characteristics, while composition builds structure from components. Do not use inheritance solely to reuse a few data fields.
- **Static constraints vs. runtime rules:** put into the metamodel what can be verified from the model itself; check external data and permissions at execution time.
- **Degree of extensibility:** decide whether the metamodel allows plugins to add element types or must keep a fixed set of classes.
- **Compatibility:** changing the metamodel may render old models invalid or lose information during conversion.

A good metamodel is just expressive enough for the domain without imposing unnecessary implementation details. It should be evaluated using real models, not merely attractive class diagrams.

## 12. Versioning and Metamodel Evolution

When a DSL is used over a long period, the metamodel will change: adding attributes, renaming classes, splitting an element type, or adjusting multiplicities. These changes can affect saved models, parsers, editors, validators, serializers, and code generators.

Some types of changes:

- **Adding an optional attribute:** usually easy to keep compatible if it has a reasonable default value.
- **Adding a required attribute:** old models may lack the data and require migration.
- **Renaming an attribute or class:** serializers and tools must know how to map old names to new names.
- **Changing multiplicity:** may cause old models to become invalid.
- **Changing types:** requires data conversion and checking for information loss.
- **Changing constraints:** previously valid models may be rejected under the new policy.

It is good practice to assign identifiers and versions to the metamodel, record change history, and provide migrations when needed. When loading an old model, the system can detect the source version, convert it to the new structure, and then run the validator. Do not silently drop fields or change attribute meanings without conversion rules.

## 13. Common Metamodel Design Mistakes

- **Modeling too many technical details:** putting table names, internal JSON structures, or runtime class names into the metamodel even though domain users do not need to know them.
- **Using strings for everything:** making statuses, resource kinds, and action types all `String`, making it hard for validators to catch invalid values.
- **Failing to specify multiplicity:** leaving unclear whether a relationship is required, optional, or multi-valued.
- **Confusing containment with reference:** making element lifecycles and storage ambiguous.
- **Missing constraints:** models may be structurally valid while violating basic domain rules.
- **Overly deep inheritance:** making true element types hard to understand and causing a change in one class to ripple across many layers.
- **Mixing abstract syntax with concrete syntax:** making the model dependent on presentation, which makes adding new editors or formats difficult.
- **No versioning strategy:** old models become unloadable when the metamodel changes.

These mistakes often arise when designing a metamodel based solely on existing data structures without analyzing how users think about the domain. Collaborating with domain experts and testing with real models helps catch them early.

## 14. Comprehensive Example: Metamodel for a Rule DSL

Suppose we need to create a DSL to describe order-approval rules. A concrete model:

```text
rule "large-order-approval" {
    when order.total >= 5000000 VND
    then requireApproval("manager")
}
```

The metamodel might consist of:

- `Rule`: has `name`, `condition`, and `action`.
- `Condition`: represents the condition to be evaluated.
- `Comparison`: consists of a left operand, an operator, and a right operand.
- `FieldReference`: references an attribute of a domain object.
- `Literal`: a typed constant value.
- `Action`: the action required when the condition is true.

Relationships can be described as:

```mermaid
classDiagram
    class Rule {
        +String name
        +Condition condition
        +Action action
    }
    class Condition {
        <<abstract>>
    }
    class Comparison {
        +ComparisonOperator operator
        +Expression left
        +Expression right
    }
    class Expression {
        <<abstract>>
    }
    class FieldReference {
        +String path
    }
    class Literal {
        +DataType type
        +Object value
    }
    class Action {
        <<abstract>>
    }
    Rule "1" *-- "1" Condition
    Rule "1" *-- "1" Action
    Condition <|-- Comparison
    Expression <|-- FieldReference
    Expression <|-- Literal
    Comparison --> "2" Expression
```

This metamodel defines the abstract structure of a rule. A parser can convert the syntax `order.total >= 5000000 VND` into a `Comparison`, with a `FieldReference` on the left-hand side and a currency-typed `Literal` on the right-hand side. A validator checks whether both sides are comparable, whether the currency type is compatible, and whether the `requireApproval` action is permitted in a rule context.

If we later want to add `and`, `or`, or `not` expressions, the metamodel can add corresponding `LogicalExpression` types. Editors and code generators built on the metamodel can then be extended to support the new expression types.

## 15. When Is a Metamodel Needed?

A metamodel is suitable when a DSL needs clear structure, multiple element types, multiple relationships, or multiple tools working on the same model. It is particularly useful when models are stored, exchanged, validated, transformed, or used for code generation across multiple stages.

| Need | Should you invest in a metamodel? |
|---|---|
| A small config file with a few fixed fields | A simple schema may suffice |
| A DSL with many element types and relationships | A metamodel helps standardize structure |
| Multiple editors or interfaces creating models | A shared metamodel is very useful |
| Need for generic validators and code generators | A metamodel provides a strong foundation |
| Models requiring long-term storage and versioning | A metamodel helps manage evolution |
| A small one-off script | A full metamodel may be unnecessary |

Not every DSL needs a large metamodeling system. You can start with structured classes or schemas and evolve toward a full metamodel as the needs for validation, exchange, and tool generation grow.

A metamodel is a model that describes the structure and rules of models in a language. It defines the concepts, attributes, relationships, multiplicities, and constraints that valid models must obey. When designed around the real domain and separated from presentation, a metamodel becomes the shared foundation for parsers, editors, validators, serializers, transformations, and code generation, keeping the DSL consistent and maintainable over the long term.
