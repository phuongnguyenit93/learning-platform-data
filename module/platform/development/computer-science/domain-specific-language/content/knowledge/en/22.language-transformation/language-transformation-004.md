# Model Transformation

## 1. What Is Model Transformation in DSLs?

In *Domain-Specific Language (DSL)* development, a model is typically constructed from source text after lexing, parsing, and semantic analysis. The model represents domain concepts, properties, and relationships at a higher level of abstraction than textual syntax.

**Model transformation** is the process of taking an input model and applying a set of rules or algorithms to produce another model, update an existing model, or convert a model into a new representation. The source model and target model may conform to the same metamodel or two different metamodels.

For example, a DSL describing a workflow:

~~~text
workflow "order-fulfillment" {
    start validateOrder
    then reserveStock
    then capturePayment
    then shipOrder
}
~~~

After the parser builds a workflow model, a transformation can convert it into an execution plan:

~~~text
ExecutionPlan {
    entry: "validateOrder"
    nodes: [
        Invoke("validateOrder"),
        Invoke("reserveStock"),
        Invoke("capturePayment"),
        Invoke("shipOrder")
    ]
}
~~~

The goal of the transformation is to preserve the essential meaning of the workflow in the target representation. The execution plan must accurately reflect step ordering, conditions, dependencies, and behaviors specified by the DSL.

Model transformation is a core part of model-driven engineering. It decouples domain models from execution platform details and supports code generation, version migration, synchronizing multiple representations, and reusing models across multiple toolchain stages.

## 2. Foundational Concepts

### 2.1. Model and Metamodel

A **model** is a concrete representation of a system or domain. For example, a workflow, class diagram, deployment configuration, or data model is a model.

A **metamodel** defines the valid structure a model may have: element types, properties, relationships, types, and constraints. A model can be understood as an instance conforming to a metamodel.

Example simplified metamodel for a workflow:

~~~text
Workflow
- name: String
- steps: Step [1..*]
- startStep: Step [1]

Step
- id: String
- action: Action
- next: Step [0..*]
~~~

A concrete workflow model is a set of instances of `Workflow` and `Step` conforming to the structure above.

### 2.2. Source Model and Target Model

- **Source model:** the input model to the transformation.
- **Target model:** the model created or updated.
- **Source metamodel:** defines the valid structure of the source model.
- **Target metamodel:** defines the valid structure of the target model.

If the two metamodels are identical, the transformation may normalize or refactor the model. If they differ, the transformation must map concepts between the two modeling languages.

### 2.3. Transformation Rule

A transformation rule describes how to recognize part of the source model and create or modify the corresponding part in the target model.

A rule typically consists of:
- **Source pattern:** pattern of nodes and relationships to match.
- **Guard:** condition under which the rule applies.
- **Target pattern:** nodes and relationships to create or update.
- **Binding:** how properties and links are assigned from source to target.
- **Trace:** link information connecting source elements and target elements.

### 2.4. Mapping

A mapping describes the correspondence between source elements and target elements. For example:
- `Workflow` corresponds to `ExecutionPlan`.
- `Workflow Step` corresponds to `ExecutionNode`.
- `Action` in source corresponds to `Operation` in target.
- `next` relationship in source corresponds to control edges in target.

Mappings can be one-to-one, one-to-many, many-to-one, or context-dependent. One should never assume each source node always creates exactly one target node.

## 3. Why Is Model Transformation Needed?

A domain model is often easy for domain experts to understand, yet lacks sufficient detail for direct execution. Model transformation bridges domain-oriented expression to representations suited for a technical goal.

Common purposes:

1. **Code generation:** converting design models into code, schemas, configurations, or artifacts.
2. **Changing abstraction levels:** converting platform-independent models into platform-specific models.
3. **Model language translation:** mapping from one DSL to another DSL.
4. **Normalization:** making a model consistent under a canonical structure.
5. **Optimization:** transforming models to improve performance or deployability.
6. **Migration:** upgrading models from an older metamodel or DSL version to a newer one.
7. **Synchronization:** keeping multiple related representations consistent with each other.
8. **Analysis:** building graphs, dependency models, or intermediate representations for verification.
9. **Reuse:** translating one domain model to multiple different platforms or runtimes.

For example, the same workflow model can be transformed into:
- An execution plan for an internal runtime.
- A Kubernetes workflow or orchestration configuration.
- A visual diagram for operators.
- A suite of test scenarios.
- Process documentation.

One source model can have multiple target models when each target serves a distinct purpose.

## 4. Classification of Model Transformations

### 4.1. Endogenous and Exogenous Transformations

**Endogenous transformation** transforms a model into another model conforming to the same metamodel. Examples include AST normalization or renaming and restructuring elements within the same DSL.

**Exogenous transformation** translates from one metamodel to a different metamodel. Examples include converting a workflow DSL into an execution model or a class model into a relational schema.

| Type | Source metamodel | Target metamodel | Example |
|---|---|---|---|
| Endogenous | Same as target | Same as source | Normalization, refactoring |
| Exogenous | Different from target | Different from source | DSL to code model, UML to database model |

This classification describes metamodel relationships, not whether the transformation mutates in place or builds a new model.

### 4.2. In-Place and Out-of-Place Transformations

- **In-place:** modifies the source model directly.
- **Out-of-place:** creates a separate target model while keeping the source intact.

In-place suits refactoring or updating an owned model. Out-of-place suits keeping the source as authoritative data, generating multiple targets, or comparing results before replacing.

### 4.3. Horizontal and Vertical Transformations

- **Horizontal transformation:** transforms between models at an equivalent level of abstraction, such as from one business DSL to another business DSL.
- **Vertical transformation:** transforms between different levels of abstraction, such as from an analysis model to a design model, then to code or a deployment model.

### 4.4. Unidirectional and Bidirectional Transformations

**Unidirectional transformation** has one primary direction from source to target. The target is generated or updated from the source.

**Bidirectional transformation** maintains relationships between two models in both directions. Changes on one side can be propagated to the other according to synchronization rules.

Bidirectional transformation is harder because one must define how to handle conflicting edits, lost information, and multiple states corresponding to the same output.

### 4.5. Model-to-Model, Model-to-Text, and Text-to-Model

| Form | Input | Output | Example |
|---|---|---|---|
| Model-to-model (M2M) | Model | Model | Workflow model to execution model |
| Model-to-text (M2T) | Model | Text/code | Class model to Java |
| Text-to-model (T2M) | Text | Model | DSL source to AST/model |
| Model-to-graph | Model | Graph | Model to dependency graph |

Model-to-text is commonly called code generation when the target is source code or textual configuration. A DSL parser is a form of text-to-model conversion, though it is typically considered front-end parsing rather than domain transformation.

## 5. General Workflow of Model Transformation

A model transformation pipeline can consist of the following steps:

~~~text
Source DSL
    |
    v
Parsing
    |
    v
Source model
    |
    v
Source validation
    |
    v
Source-to-target transformation
    |
    v
Target model
    |
    v
Target validation
    |
    v
Serialization / code generation / execution
~~~

### 5.1. Loading the Source Model

The source model can be created from a parser, loaded from a model file, or fetched from a repository. Before transforming, one must know:
- The source metamodel and version.
- The root model and transformation scope.
- Dependent modules or models.
- Whether references have been resolved.
- Whether the source satisfies mandatory constraints.

### 5.2. Validating the Source

Not every model can be safely transformed. Source validation can check:
- Structure and multiplicity.
- Reference integrity.
- Types and constraints.
- Properties required by the target.
- Transformation preconditions.

If the source violates a precondition, the engine should emit diagnostics and explicitly decide whether to stop, skip the element, or proceed with independent parts.

### 5.3. Applying Transformation Rules

The engine locates source patterns, evaluates guards, and creates or updates target elements. Rules can be applied once, in sequence, or repeatedly until no further changes occur.

### 5.4. Validating the Target

The target model must be validated against the target metamodel and its own invariants. A transformation that finishes algorithmically yet produces an invalid target model is still a failure.

### 5.5. Saving Results

The target can be:
- Saved as a model file.
- Converted into an AST or IR.
- Used to generate code or configuration.
- Sent to another compiler/runtime.
- Compared with a previous target to compute a delta.

Record metadata on source version, transformation version, and target metamodel version so results remain reproducible.

## 6. Designing Transformation Rules

### 6.1. Basic Rule Pattern

A rule can be expressed conceptually as follows:

~~~text
rule StepToExecutionNode {
    from source: WorkflowStep
    where source.enabled == true

    to target: ExecutionNode {
        id = source.id
        operation = mapAction(source.action)
    }
}
~~~

The rule matches enabled `WorkflowStep` elements, creates corresponding `ExecutionNode` elements, copies the ID, and maps the action.

The syntax above is illustrative pseudocode, not required syntax of a specific framework.

### 6.2. Source Pattern

The source pattern specifies the node kinds, properties, and relationships to match. More specific patterns make rules easier to understand, though excessive conditions can reduce rule reusability.

Examples:
- A `Workflow` containing a `Step`.
- A `Step` with an action of kind `ServiceCall`.
- A `Step` whose `retryCount` property is greater than `0`.
- A `Step` with a dependency on another `Step`.

### 6.3. Guard Conditions

A guard is a Boolean condition deciding whether a rule applies to a match.

Examples:
- Transform only steps where `enabled = true`.
- Create a database index only if the property is marked `indexed`.
- Generate a transaction wrapper only when an operation has side effects.

Guards should be pure whenever possible. If a guard mutates the source or calls external services, match outcomes can depend on execution order and become hard to reproduce.

### 6.4. Target Pattern and Binding

The target pattern defines the nodes to create. Bindings assign values from the source or context:

~~~text
target.id = source.id
target.timeout = source.timeout ?? defaultTimeout
target.kind = mapKind(source.kind)
~~~

Policies must specify how to handle:
- Missing or null properties.
- Default values.
- Type conversions.
- Collections and element ordering.
- References to other target elements.
- Values unrepresentable in the target metamodel.

### 6.5. Mapping Relationships

Transformations do not merely create nodes; they must also reconstruct relationships. If the source has two steps `A` and `B` with `A.next = B`, the target needs a corresponding edge once both target nodes exist.

This introduces dependencies between rules. A two-phase approach can be used:
1. Create target nodes and record trace mappings.
2. Create edges/references using the recorded mappings.

This avoids requiring target nodes to exist before source relations are processed.

## 7. Example: Transforming Workflow DSL into Execution Model

### 7.1. Source Metamodel

Suppose the source metamodel consists of:

~~~text
Workflow
- name: String
- steps: Step [1..*]
- start: Step [1]

Step
- id: String
- action: Action
- next: Step [0..*]
- enabled: Boolean

Action
- kind: ActionKind
- parameters: Map<String, Value>
~~~

### 7.2. Target Metamodel

Target execution model:

~~~text
ExecutionPlan
- name: String
- entryNode: ExecutionNode
- nodes: ExecutionNode [1..*]

ExecutionNode
- id: String
- operation: Operation
- successors: ExecutionNode [0..*]

Operation
- opcode: String
- arguments: Map<String, Value>
~~~

### 7.3. Mapping Table

| Source | Target | Rule |
|---|---|---|
| `Workflow` | `ExecutionPlan` | Create a plan with the same name |
| `Step` | `ExecutionNode` | Create a node for each enabled step |
| `Step.id` | `ExecutionNode.id` | Copy ID |
| `Step.action` | `ExecutionNode.operation` | Map action to operation |
| `Step.next` | `ExecutionNode.successors` | Map via trace map |
| `Workflow.start` | `ExecutionPlan.entryNode` | Resolve corresponding target node |

### 7.4. Transformation Rules

~~~text
rule WorkflowToPlan:
    from w: Workflow
    to p: ExecutionPlan {
        name = w.name
    }

rule EnabledStepToNode:
    from s: Step
    where s.enabled
    to n: ExecutionNode {
        id = s.id
        operation = mapAction(s.action)
    }

rule StepEdges:
    for each sourceStep in workflow.steps:
        for each nextStep in sourceStep.next:
            connect(
                trace[sourceStep],
                trace[nextStep]
            )

rule EntryPoint:
    p.entryNode = trace[workflow.start]
~~~

### 7.5. Validity Conditions and Errors

If `Workflow.start` points to a disabled `Step` and the target disallows a missing entry node, the transformation must report an error. If `Step A.next` points to a disabled `Step B`, an explicit policy is needed:
- Report an error because the target edge destination does not exist.
- Drop the edge if semantics allow skipping steps.
- Connect `A` to `B`'s successors if the DSL defines shortcut semantics.
- Generate a replacement no-op node.

Never pick one of these behaviors arbitrarily if the DSL specification does not define it. Each option can alter workflow meaning.

### 7.6. Sample Output

Source:

~~~text
workflow "checkout" {
    start validate
    step validate action ValidateOrder next reserve
    step reserve action ReserveStock next charge
    step charge action CapturePayment next ship
    step ship action ShipOrder
}
~~~

Target:

~~~text
ExecutionPlan("checkout") {
    entryNode = "validate"

    node "validate" {
        operation = ValidateOrder
        successors = ["reserve"]
    }

    node "reserve" {
        operation = ReserveStock
        successors = ["charge"]
    }

    node "charge" {
        operation = CapturePayment
        successors = ["ship"]
    }

    node "ship" {
        operation = ShipOrder
        successors = []
    }
}
~~~

The target model must preserve control ordering and mapped action parameters. This illustrative example omits serialization details and concrete parameter types.

## 8. Traceability Between Source and Target

### 8.1. Trace Links

Traceability is the ability to trace relationships between source elements and target elements. A trace link can store:
- Source element ID.
- Target element ID.
- Transformation rule that created the link.
- Mapping version.
- Source location.
- Relevant parameters or decisions.

For example:

~~~text
TraceLink {
    sourceId: "workflow.step.reserve"
    targetId: "execution.node.reserve"
    ruleId: "EnabledStepToNode"
}
~~~

### 8.2. Why Traceability Matters

Traceability supports:
- Explaining where a target node was generated from.
- Displaying source locations when debugging the execution model.
- Updating targets when the source changes.
- Identifying which target parts are impacted by a change.
- Auditing and migration.
- Reporting target validation errors at the corresponding source location.

### 8.3. Mapping Cardinality

A single source node can produce multiple target nodes. For example, a transaction block might create:
- A `BeginTransaction` node.
- Operation nodes.
- A `Commit` node.
- A `Rollback` handler.

Conversely, multiple source nodes can be merged into one target node—for instance, multiple configuration declarations grouped into one deployment resource.

The trace model must support one-to-many and many-to-one relationships, rather than storing only a single target ID per source ID.

### 8.4. Traceability Is Not Source Code Generation Mapping

Trace links between model elements can exist even before code generation. When continuing to model-to-text, an additional mapping is needed from target model nodes to generated code snippets or artifacts. These two mapping layers can be chained to trace from generated code back to the DSL source.

## 9. Transformation Execution Strategies

### 9.1. Declarative Transformation

Declarative approaches describe relationships between source patterns and target patterns, letting the engine find matches and apply rules.

Pros:
- Rules closely mirror the intended mappings.
- Can be decoupled from traversal algorithms.
- Well suited to many independent mappings.
- Rules can be analyzed or verified declaratively.

Cons:
- Hard to express certain complex algorithms.
- Rule application order and conflict resolution must be defined.
- Debugging can be difficult if the engine automatically matches many patterns.

### 9.2. Imperative Transformation

Imperative approaches use sequential code or explicit operations:

~~~java
ExecutionPlan transform(Workflow workflow) {
    ExecutionPlan plan = new ExecutionPlan(workflow.name());

    Map<Step, ExecutionNode> mapping = new HashMap<>();

    for (Step step : workflow.steps()) {
        if (!step.enabled()) {
            continue;
        }

        ExecutionNode node = new ExecutionNode(step.id());
        node.setOperation(mapAction(step.action()));
        plan.addNode(node);
        mapping.put(step, node);
    }

    for (Step step : workflow.steps()) {
        ExecutionNode source = mapping.get(step);
        if (source == null) {
            continue;
        }

        for (Step next : step.next()) {
            ExecutionNode target = mapping.get(next);
            if (target == null) {
                throw new TransformationException(
                    "Target step is missing: " + next.id()
                );
            }
            source.addSuccessor(target);
        }
    }

    plan.setEntryNode(mapping.get(workflow.start()));
    return plan;
}
~~~

This is illustrative Java code showing two passes: creating nodes, then wiring edges. A production implementation needs diagnostics with source locations, validation, transactions, and a policy for disabled steps.

Pros:
- Easy to write general-purpose algorithms and complex conditional logic.
- Easy integration with host libraries.
- Explicit execution flow.

Cons:
- Mapping logic can get entangled with control-flow code.
- Hard to analyze mappings automatically.
- Prone to ordering dependencies if phases are not designed carefully.

### 9.3. Hybrid Transformation

A system can declare basic mappings while using imperative code for specialized steps. For example:
- Declarative rules create nodes.
- Imperative helpers convert types or normalize data.
- A graph pass connects references.
- A validation pass verifies the target.

Hybrid approaches often suit DSL transformations that combine repetitive mappings with complex domain logic.

## 10. Classification and Application of Transformation Rules

### 10.1. One-to-One Mapping

One source element produces one target element.

For example, each `Step` produces one `ExecutionNode`. This is the simplest mapping, though it still needs trace links and duplicate-ID handling.

### 10.2. One-to-Many Mapping

One source element produces multiple target elements.

For example, a `transaction` in source produces `begin`, `body`, `commit`, and `rollback` nodes in target.

### 10.3. Many-to-One Mapping

Multiple source elements are merged into one target element.

For example, multiple source properties are grouped into one target configuration object.

### 10.4. Many-to-Many Mapping

A group of source nodes can produce a group of target nodes. For instance, a class model with inheritance, associations, and methods can be transformed into multiple tables, foreign keys, and constraints.

Complex mappings often require matching patterns across an entire group of nodes rather than writing independent single-node rules.

### 10.5. Rule Ordering

If multiple rules match the same element, policies must define:
- Do all matching rules apply?
- Are there priorities?
- Which rule creates nodes first?
- Do later rules observe results of earlier rules?
- Can a rule apply more than once?
- What happens if two rules write the same target property?

Without a clear ordering policy, output may depend on traversal order or implementation details.

## 11. Matching, Guards, and Conflict Resolution

### 11.1. Pattern Matching

The engine locates node sets matching the source pattern. A match can be a single node or a tuple of nodes with relationships.

Example patterns:
- A `Step`.
- A `Step` whose action has kind `ServiceCall`.
- A `Step` with a `next` edge to another `Step`.
- Two steps belonging to the same `Workflow`.

### 11.2. Guards

After finding a match, the engine evaluates the guard to decide whether to apply the rule. Guards should:
- Produce deterministic results.
- Avoid mutating the model whenever possible.
- Emit diagnostics when required data is missing.
- Be evaluated in a well-defined context.

### 11.3. Conflicts

Two rules may both try to create or update the same target element. Common strategies:
- Reject the conflict and raise an error.
- Use priorities.
- Merge changes if bindings are compatible.
- Pick one rule under an explicit policy.
- Ask the user to resolve.

Never resolve conflicts arbitrarily by taking whichever rule happened to run last unless explicitly specified.

## 12. Termination, Determinism, and Confluence

### 12.1. Termination

A transformation terminates if the engine completes in a finite number of steps. If rules are applied repeatedly until no matches remain, infinite loops can occur.

For example, a rule continuously adds a new node that itself satisfies the condition to add another node. Guarantee at least one of the following conditions:
- Each rule applies at most once per match.
- There is a strictly decreasing measure after each rule application.
- There is a pass count or node count limit.
- Repeated-state detection is in place.
- The transformation is proven to terminate by its semantics.

### 12.2. Determinism

A transformation is deterministic if the same source model, context, and rule version produce the same observable target model.

Sources of non-determinism:
- Traversing unordered collections.
- Multiple rules eligible to apply in different orders.
- Timestamps or random values.
- Querying mutable external data.
- Unstable conflict resolution.
- Generating IDs from timestamps or random numbers.

If reproducibility is needed, fix traversal order, pin external inputs, use deterministic IDs, and record transformation versions.

### 12.3. Confluence

A rule system exhibits *confluence* if different application orders still lead to the same canonical or defined equivalent result.

Confluence reduces dependence on engine scheduling. However, not every transformation needs confluence; deterministic, documented rule ordering can be used instead.

### 12.4. Idempotence

A transformation `T` is idempotent if applying it multiple times does not change the result after the first run:

~~~text
T(T(M)) = T(M)
~~~

This property is useful when pipelines may retry or re-run after failures. A transformation that creates fresh nodes every run without recognizing existing ones is non-idempotent and may duplicate target elements.

To achieve idempotence, use stable IDs, trace maps, key-based upserts, or target comparisons before creating new elements.

## 13. Semantic Preservation and Consistency

### 13.1. Semantic Preservation

A valid transformation must preserve behaviors required by the specification. For instance, translating a workflow DSL to an execution model must preserve:
- Entry point.
- Ordering relations.
- Transition conditions.
- Action parameters.
- Error and retry behavior.
- Observable side effects.

Not every source detail must appear verbatim in the target. Some information may be discarded if unneeded for the target goal, provided information loss is explicit.

### 13.2. Preconditions and Postconditions

A transformation can be specified as a contract:

~~~text
Precondition:
    source conforms to WorkflowMetamodel
    all referenced steps are resolvable

Transformation:
    transformWorkflow(source)

Postcondition:
    target conforms to ExecutionMetamodel
    each enabled source step has a trace mapping
    all target edges reference existing target nodes
~~~

Preconditions define what the source must satisfy. Postconditions define what the target and trace must satisfy afterward.

### 13.3. Consistency Across Multiple Models

A source model and target model may need to maintain consistency relations. For example, if a source step is enabled, its corresponding target execution node must exist; if a source action changes kind, the target operation must be updated.

Consistency rules can be evaluated:
- After every transformation.
- After every source edit.
- Before publishing the target.
- Periodically in a synchronization system.

### 13.4. Lossy Transformations

A transformation may lose information. For example, a target SQL schema may lack concepts corresponding to certain business constraints in the source DSL.

One should:
- Document which information is dropped.
- Emit warnings or errors when critical information is lost.
- Retain traces or annotations if backtracking is needed.
- Never claim two models are equivalent if only partial semantics are preserved.

## 14. Bidirectional Transformations and Model Synchronization

### 14.1. The Bidirectional Problem

Suppose a DSL has a business model and a deployment model. Users can edit either the source or the target. The system needs to update the other side to maintain consistency.

For example:
- Source defines timeout as 5 seconds.
- Target deployment model also stores timeout as 5 seconds.
- User changes timeout in the target to 10 seconds.
- The system must decide whether to update the source, reject the change, or raise a conflict.

### 14.2. Views and Sources

One way to model this is treating the target as a view derived from the source. Bidirectional transformations typically have two conceptual operations:
- **Get:** produce the view from the source.
- **Put:** update the source given the old source and the modified view.

To avoid unintended changes, `Put` needs the previous source, old view, and new view. With only the new view, there may not be enough information to infer the exact updates required.

### 14.3. Lens Laws

In bidirectional transformation theory, several laws describe `get`/`put` consistency. Two intuitive laws:

- **Get-Put:** producing a view and putting that exact view back should leave the source unchanged.
- **Put-Get:** updating the source with a new view and computing the view again should yield that new view within the supported scope.

Exact laws depend on the lens model and how information omitted from the view is handled.

### 14.4. Conflict Resolution

When both source and target change concurrently, options include:
- Preferring the source.
- Preferring the target.
- Rejecting automatically and requiring manual resolution.
- Merging if edits are independent.
- Applying policies per property or node type.

Provenance and versions must be tracked to determine which edit occurred first and which parts were user-modified.

## 15. Incremental Model Transformation

For large models, re-running the entire transformation after every edit can be expensive. Incremental transformation updates only the affected parts of the target.

### 15.1. Dependency Tracking

The engine needs to know:
- Which source elements created which target elements.
- Which rule created or updated each element.
- Which source properties a guard depends on.
- Which relationships affect mappings.
- Which parts are invalidated by metamodel or rule version changes.

Trace links are a key part of dependency tracking.

### 15.2. Incremental Update Workflow

1. Receive a source change event.
2. Identify modified source nodes and properties.
3. Find transformation rules depending on the change.
4. Locate related target elements via the trace map.
5. Compute target elements to delete, update, or create.
6. Verify affected references and invariants.
7. Commit the target delta if valid.
8. Update traces and dependency indices.

### 15.3. Invalidation

Renaming a `Step` might require updating:
- The target node ID.
- Edges pointing to that node.
- The entry point if the step is `start`.
- Trace mappings.
- Diagnostics and source mappings.

Do not update only the target node carrying the old name; invalidate all dependent artifacts that may be affected.

### 15.4. When to Use Incremental Transformation

It suits interactive editors, large model repositories, or continuous synchronization systems. For small models or infrequent runs, re-running the full transformation can be simpler and more reliable.

Incremental transformation increases cache and dependency complexity. Maintain a full transformation as a reference baseline to compare incremental outputs when needed.

## 16. Validation and Diagnostics in Transformation

### 16.1. Source Validation

Check:
- Source model conforms to metamodel.
- References are resolved.
- Necessary constraints are satisfied.
- Properties required by the target have values.
- Transformation preconditions hold.

### 16.2. Transformation Diagnostics

Errors can occur when:
- No mapping is found for a source node.
- Two rules produce the same target key.
- A guard lacks required data.
- A source value cannot convert to the target type.
- A target reference points to an uncreated element.
- A transformation hits a cycle or fails to terminate.
- A source relationship has no representation in the target.

Diagnostics should include:
- Transformation rule ID.
- Source element and source location.
- Target element if already created.
- Error code and severity.
- Root cause and suggested fix.
- Relevant trace link or match context.

### 16.3. Target Validation

After transformation, independently validate the target:
- Conforms to target metamodel.
- Target references exist.
- Cardinalities are valid.
- Constraints and invariants are satisfied.
- No dangling nodes or edges remain.
- Entry points and dependency graphs are valid.

### 16.4. Partial Results

An engine may support partial results to display successfully transformed parts even if some rules failed. However, a partial target must not be published or executed as a complete target if essential conditions are unmet.

Clearly mark partial status and error-affected regions.

## 17. Transformation Engine Architecture

A conceptual architecture:

~~~text
Transformation Request
        |
        v
Source Model Loader
        |
        v
Source Validator
        |
        v
Rule Registry / Transformation Plan
        |
        v
Matcher
        |
        v
Rule Executor
        |
        +------> Trace Store
        |
        v
Target Model Builder
        |
        v
Target Validator
        |
        v
Serializer / Next Tool
~~~

Components may include:

- **Model loader:** reads models and metamodels.
- **Validator:** validates source and target.
- **Rule registry:** manages rules and versions.
- **Matcher:** finds matches in the source graph.
- **Executor:** applies rules.
- **Trace store:** stores source-target relationships.
- **Target builder:** creates and updates the target.
- **Diagnostic collector:** gathers errors and warnings.
- **Serializer:** saves or passes the model to the next tool.

Each component does not need to be a separate service. A small library can run everything in one process while maintaining clear separation of responsibilities.

## 18. Transformation Technologies and Languages

### 18.1. ATL

ATL (*Atlas Transformation Language*) is a language for model-to-model transformations in the model-driven engineering ecosystem. The ATL approach typically specifies source and target metamodels, mapping rules, and bindings that instantiate target elements.

When learning or using ATL, identify the specific version, runtime, and metamodel environment. Examples and syntax must match the toolchain in use.

### 18.2. QVT

QVT (*Query/View/Transformation*) is an OMG family of specifications for querying, viewing, and transforming models. Approaches such as Relations, Core, and Operational serve different goals and styles.

QVT supports declarative or operational approaches depending on the sub-language. Choosing one requires considering tool support, metamodel compatibility, and specific transformation needs.

### 18.3. ETL and Transformation Frameworks

Several frameworks provide languages or APIs to:
- Declare source/target models.
- Write rules.
- Traverse graphs.
- Create target elements.
- Manage traces.
- Run validations.

One can use an existing framework or write transformations in Java, Kotlin, Python, or a host language. The choice depends on the metamodel ecosystem, performance, and maintainability.

### 18.4. Code Generation Templates

When the target is text or code, a template engine can generate output from a model. However, template generation is normally model-to-text. When structural model transformation is needed prior to code generation, keep a separate model-to-model step so transformation logic does not scatter across templates.

## 19. Performance and Scalability

Transformation cost depends on node counts, edge counts, rule counts, match counts, and lookup strategies.

Design considerations:
- Use indices by ID or name for fast resolution.
- Avoid scanning the whole model per source node when indexing is possible.
- Use adjacency lists for sparse graphs.
- Cache matches when dependencies have not changed.
- Separate node creation from reference wiring when target dependencies are complex.
- Use batch creation when supported by the model API.
- Cap match counts or recursion depth on untrusted inputs.
- Measure memory consumption of source, target, and trace store.

With `N` nodes and `E` edges, some graph traversals run in `O(N + E)`. However, complex pattern matching can see match counts grow rapidly; never assume an entire transformation is linear by default.

## 20. Atomicity and Error Management

If a transformation mutates a model in place, mid-way errors can leave an inconsistent partial state.

Strategies:
- Build a new target and replace only after validation succeeds.
- Use transactions if supported by the model repository.
- Write changes to a staging area, then commit.
- Use immutable models and produce new versions.
- Provide rollback or compensation for external side effects.

With out-of-place transformations, a temporary target can be built and published only on completion. With in-place transformations, define explicit transaction boundaries and failure behavior when a rule fails.

Transformations should separate side effects—such as file writes, API calls, or database updates—from model construction wherever possible. This simplifies dry runs, testing, and rollback.

## 21. Metamodel Versioning and Migration

When a DSL changes, the source or target metamodel may change as well.

Examples:
- Field `timeout` is renamed to `executionTimeout`.
- `Step` is split into `Action` and `Trigger`.
- A new state is added.
- Cardinality changes from `0..1` to `1`.
- An old type is removed.

Migration transformations must:
1. Detect the source metamodel version.
2. Select the corresponding transformation.
3. Map old fields to new structures.
4. Handle incompatible data.
5. Keep traces or a migration report.
6. Validate the model after migration.
7. Record the target version.

Never run migrations without identifying versions, as the same field name may carry different meanings across versions.

## 22. Testing Model Transformations

### 22.1. Unit Tests for Rules

Each rule should test:
- Valid source matches.
- True and false guards.
- Correct target element creation.
- Accurate bindings and type conversions.
- Trace link creation.
- Errors on missing properties or references.

### 22.2. Integration Tests

Test the full pipeline:
- Load source.
- Validate.
- Run transformation.
- Validate target.
- Serialize and reload if applicable.

### 22.3. Golden Model Tests

Save source models and expected target models. After running the transformation, compare model structures rather than raw serialized strings if ordering or formatting is non-semantic.

### 22.4. Property-Based Tests

Check general invariants:
- Every target reference points to an existing target element.
- Every enabled source step has a mapping if required by rules.
- Target IDs are unique.
- The source remains unmodified in out-of-place transformations.
- Re-running an idempotent transformation creates no duplicate nodes if specified by the contract.
- The target always conforms to the target metamodel whenever the transformation succeeds.

### 22.5. Round-Trip and Bidirectional Tests

For bidirectional transformations, verify consistency laws like `Get-Put` and `Put-Get` within the supported scope. Include tests for conflicting edits, unrepresented data, and merges.

### 22.6. Performance Tests

Use small, medium, and large models. Measure:
- Matching time.
- Target creation time.
- Tracing overhead.
- Validation time.
- Peak memory usage.
- Incremental update cost.

## 23. Common Mistakes

1. **Ignoring the metamodel:** rules are written without clearly defining source/target structures and versions.
2. **Mapping nodes only, forgetting edges:** the target has all elements, but relationships are missing or misdirected.
3. **Not storing traceability:** makes incremental updates and source backtracking difficult.
4. **Skipping target validation:** the transformation completes, yet the target violates the metamodel.
5. **Implicit rule ordering dependencies:** output varies based on traversal order.
6. **Ignoring conflicts:** multiple rules overwrite the same target property.
7. **Non-idempotent transformations:** re-running creates duplicate nodes or edges.
8. **Undocumented information loss:** source semantics are silently dropped.
9. **Mixing mappings with side effects:** hard to test and roll back.
10. **Unversioned transformations:** the same source model yields different results under newer rules with no audit trail.
11. **Stale incremental caches:** source changes fail to update dependent target parts.
12. **Treating every cycle as an error:** some state machines and workflows legitimately require cycles.

## 24. Process for Designing and Implementing Model Transformations

The following workflow can be used:

1. **Define the goal:** code generation, metamodel conversion, normalization, optimization, migration, or synchronization.
2. **Select source and target metamodels:** establish versions and model scopes.
3. **Define mappings:** list corresponding nodes, properties, relationships, and cardinalities.
4. **Write preconditions:** specify what makes a source valid.
5. **Design transformation rules:** source patterns, guards, target patterns, and bindings.
6. **Define rule ordering and conflict handling:** guarantee deterministic results.
7. **Design traceability:** record source-target mappings and transformation versions.
8. **Define semantic preservation:** which behaviors must hold and which information may be dropped.
9. **Choose an execution strategy:** declarative, imperative, or hybrid.
10. **Build and validate target:** check metamodel conformance, references, and invariants.
11. **Manage transactions and errors:** define rollback, partial results, and publish boundaries.
12. **Write tests:** unit, integration, golden, property-based, round-trip, and performance tests.
13. **Manage versioning:** version metamodels, transformation rules, and target artifacts.
14. **Measure performance and operate:** monitor timings, memory, traces, and diagnostics.

A well-designed transformation has explainable mappings, deterministic rules, complete traceability, valid targets, and reproducible behavior.

## 25. Conclusion

Model transformation converts one model into another or updates an existing model by applying mapping rules. In DSLs, it commonly bridges domain models to representations for analysis, code generation, execution, deployment, or migration.

Designing a transformation requires defining source/target metamodels, node and relation mappings, guards, rule ordering, traceability, preconditions, and postconditions. Properties such as termination, determinism, idempotence, semantic preservation, and consistency help ensure reliable results. Combined with validation, diagnostics, transactions, versioning, and thorough testing, model transformation becomes a controllable, maintainable part of the DSL toolchain.
