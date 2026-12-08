# Intermediate Model for Transformation

## Role of the Intermediate Model in Language Transformation

In DSL development, a system often needs to translate programs or models from one language to another representation. The source may be a business DSL, domain model, AST, diagram, or configuration; the target may be another DSL, platform model, source code, query, workflow, or executable artifact.

If translating directly from each source kind to each target kind, conversion logic easily becomes tightly coupled to the syntax and structure of each language. As the number of source and target languages grows, the number of mappings required grows rapidly. An **intermediate model** solves this problem by providing a common representation in the middle: sources are converted into the intermediate model, which is then translated onward to one or more targets.

A general structure:

~~~text
Source language / source model
             |
             v
     Source-to-intermediate
             |
             v
      Intermediate model
             |
             v
     Intermediate-to-target
             |
             v
       Target model / code
~~~

An intermediate model is not merely a copy of the source model with renamed elements. It is designed to preserve the concepts and relationships needed for transformation goals while removing or normalizing irrelevant syntactic differences.

For example, a DSL describing business rules might use custom syntax for conditions, properties, and actions. The system can convert rules into an intermediate model composed of logical conditions, comparisons, property references, and update operations. From this model, backends can generate SQL, Java, a rule-engine representation, or a decision table.

An intermediate model is useful when:

- Multiple source languages must convert into the same semantic form.
- A single model must generate outputs for multiple target platforms.
- Transformations must be split into independently testable steps.
- Normalization, analysis, or optimization is needed before output generation.
- Links from target elements back to source are needed for debugging and explanation.
- Source and target structures differ significantly.
- Multiple development teams need to agree on a shared model exchange contract.

Not every conversion needs a separate intermediate model. For a simple field rename between two small schemas, a direct mapping may be easier to understand. An intermediate model is worth the investment when it reduces coupling, increases reuse, or establishes a stable semantic boundary.

## What Is an Intermediate Model?

An intermediate model is a model created during transformation and used as input for subsequent transformations. It has a metamodel or schema defining valid element kinds, properties, relationships, and constraints.

An intermediate model typically has the following characteristics:

- Represents concepts needed for one or more transformation goals.
- Has a structure relatively independent of specific source syntax.
- Normalizes unnecessary differences across sources.
- Retains critical semantic information such as types, relationships, ordering, and conditions.
- Can be checked against invariants or validation rules.
- Can be transformed further without re-reading the source text.
- Can retain trace links to source elements and metadata for tooling.

An intermediate model may take the form of a tree, graph, set of related objects, data table, instruction representation, or structured schema. Its shape depends on the domain and transformation kind.

### Simple Example

Suppose a source DSL describes a rule:

~~~text
RULE "Free shipping"
WHEN order.total >= 500000
THEN shipment.fee = 0
~~~

The source AST may retain syntactic details like keywords `RULE`, `WHEN`, `THEN`, literals, and dots in property names.

The intermediate model can normalize it into:

~~~text
RuleModel
  name: "Free shipping"
  condition:
    GreaterThanOrEqual
      left: PropertyRef(Order.total)
      right: Constant(500000, VND)
  actions:
    SetProperty
      target: PropertyRef(Shipment.fee)
      value: Constant(0, VND)
~~~

This model expresses the meaning of the rule without depending directly on keyword phrasing or delimiters in the DSL. A SQL backend can convert `condition` into `WHERE` and `action` into `UPDATE`; a Java backend can emit conditional expressions and assignment statements.

Crucially, the intermediate model must retain sufficient information. Dropping currency units, property types, or action ordering could cause a backend to produce wrong results even when the model remains structurally valid.

## Distinguishing Intermediate Model, AST, and IR

The terms AST, IR, and intermediate model overlap, though they emphasize different purposes.

| Representation | Primary focus | Example |
|---|---|---|
| CST | Preserves syntactic structure close to text | Nodes holding parentheses, commas, comments |
| AST | Abstract structure of the source program | `Rule`, `Expression`, `FunctionCall` |
| Intermediate model | Shared model for transforming between languages or platforms | `BusinessRule`, `Condition`, `Action` |
| Compiler IR | Representation convenient for analysis, optimization, and code generation | `BasicBlock`, `Instruction`, SSA value |
| Target model | Model conforming to target metamodel or schema | SQL query model, workflow model |

An AST can serve as an intermediate model if it is sufficiently independent of source syntax and satisfies downstream contracts. Conversely, an intermediate model can closely resemble compiler IR when the goal is bytecode generation or execution.

The distinction lies in purpose and contract, not merely naming. An AST typically reflects the source language; IR is optimized for compiler backends; an intermediate model in model transformation is typically designed as a common representation language across models or platforms.

### When Can an AST Serve as an Intermediate Model?

An AST can serve as an intermediate model when:

- There is one primary source language.
- The AST structure already expresses sufficient semantics for the target.
- Backends can share the AST without understanding syntactic details.
- Grammar changes do not alter the AST contract too frequently.
- Type and reference information are attached stably.

If the AST retains too many syntactic details or node names tied to concrete grammar productions, backends become coupled to the parser. In that case, a lowering step into a more independent semantic model is beneficial.

### When Is a Separate IR Needed?

A dedicated IR fits when you need to:

- Normalize multiple disparate sources.
- Lower high-level constructs into common operations.
- Perform optimizations or data-flow analysis.
- Represent control flow explicitly.
- Support multiple targets with differing semantics.
- Decouple grammar lifecycle from backend lifecycle.
- Persist or exchange models between independent tools.

Do not add extra representation layers merely to add boxes to a diagram. Each layer must address a concrete gap or requirement and carry a well-defined contract.

## Metamodel of an Intermediate Model

A metamodel defines the language an intermediate model is permitted to use. It specifies metaclasses, attributes, relationships, data types, multiplicities, and constraints.

For example, a metamodel for an intermediate rule:

~~~text
RuleModel
  name: String
  condition: Expression [1]
  actions: Action [1..*]

Expression (abstract)
  BinaryExpression
  PropertyReference
  Constant

BinaryExpression
  operator: ComparisonOperator | LogicalOperator
  left: Expression [1]
  right: Expression [1]

PropertyReference
  ownerType: TypeReference
  property: PropertyReference

Constant
  value: Value
  valueType: TypeReference
  unit: UnitReference [0..1]

Action (abstract)
  SetProperty
  InvokeOperation
~~~

The metamodel enables different components to agree on the same structure. The source-to-intermediate transformer must produce instances conforming to the metamodel. The intermediate-to-target transformer can rely on the verified invariants.

### Core Components of a Metamodel

A metamodel typically defines:

- **Metaclass:** element kinds, such as `RuleModel`, `Expression`, `Action`.
- **Attribute:** simple data such as `name`, `operator`, or literal value.
- **Reference:** links to other elements in the model.
- **Containment:** structural ownership between container and child elements.
- **Multiplicity:** allowed counts of elements participating in a relationship.
- **Inheritance:** inheritance hierarchies among metaclasses.
- **Enumeration:** finite value sets such as `ComparisonOperator`.
- **Constraint:** conditions every valid instance must satisfy.

A metamodel is not just a storage schema. It is the semantic contract of the intermediate model. If the metamodel cannot express a valid case from the source, the transformer will be forced to drop information or introduce out-of-band exceptions.

### Model and Metamodel

Two levels must be distinguished:

- The metamodel describes what kinds of structures can exist.
- A model is a concrete instance conforming to the metamodel.

For example, `RuleModel` is a metaclass; the rule `"Free shipping"` is a model element of that metaclass. A valid intermediate model must conform to its metamodel—meaning every element, attribute, and relationship adheres to the definition.

In frameworks such as Eclipse Modeling Framework (EMF), Ecore describes metamodels, while model instances can be persisted as XMI. Tools can generate classes, editors, validators, and navigation APIs from the metamodel. For custom-built models, schemas can be expressed using classes, records, interfaces, or validated data formats.

## Abstraction Levels of an Intermediate Model

An intermediate model can retain domain-level concepts or lower toward platform-level operations. Choosing the abstraction level affects reusability.

### High-Level Intermediate Model

A high-level model preserves domain concepts:

~~~text
DiscountRule
  customerSegment: VIP
  minimumOrder: Money(500000, VND)
  discount:
    Percentage(10)
~~~

Pros: close to business meaning, easy to read, easy to validate, and translatable to many targets. Cons: backends must understand high-level concepts and lower them individually for each target.

### Low-Level Intermediate Model

A low-level model represents operations close to execution:

~~~text
v1 = load customer.segment
v2 = const VIP
v3 = equal v1, v2
v4 = load order.total
v5 = const 500000
v6 = greater_equal v4, v5
v7 = and v3, v6
branch_if_false v7, L1
call apply_discount, 10
L1:
~~~

This model maps readily to bytecode or instruction sets, but retains little business meaning. Another backend may have to reconstruct lost context or struggle to perform domain-specific optimizations.

### Multi-Layered Models

An architecture may use a high-level model and then lower it to a low-level model:

~~~text
Source DSL
    |
    v
Domain Intermediate Model
    |
    v
Platform-independent Model
    |
    v
Platform-specific Model
    |
    v
Target code / artifact
~~~

Each layer serves a distinct goal. The domain model preserves business semantics; the platform-independent model describes technology-agnostic solutions; the platform-specific model adds platform details; the backend emits artifacts.

This approach suits systems with multiple platforms or long model lifecycles. For a small DSL, a single intermediate model may suffice.

## Why Is an Intermediate Model Needed for Transformation?

### Reducing Coupling Between Source and Target

Given `N` source languages and `M` target platforms, direct translation may require dedicated mappings for every source-target pair. With a shared model, each source needs only one translation into the intermediate model, and each target needs only one translation out of it.

~~~text
Without intermediate model:

Source A ---> Target X
Source A ---> Target Y
Source B ---> Target X
Source B ---> Target Y

With intermediate model:

Source A --\
            \
Source B ----> Intermediate Model ---> Target X
            /                       \-> Target Y
Source C --/
~~~

If all sources and targets share the same intermediate model, the number of primary transformers can drop from `N × M` to `N + M`. This is a structural benefit, not a promise that every transformer carries equal cost.

### Normalizing Syntactic Differences

Two DSLs can express the same meaning in different ways:

~~~text
IF order.total >= 500000 THEN freeShipping()
~~~

~~~text
WHEN order.total >= 500000
THEN shipment.fee = 0
~~~

If the semantics of both sources are domain-equivalent, they can be normalized into the same `RuleModel`. The backend does not need to know whether the source used `IF` or `WHEN`.

### Decoupling Semantics from Syntax

The intermediate model can store types, units, symbol references, evaluation order, and constraints that surface syntax does not fully capture. Consequently, later transformations do not need to guess meaning from name strings or tokens.

### Reusing Analysis and Validation

A shared intermediate model can be validated once and reused across multiple targets. Checks such as data types, mandatory relations, reachability, or domain consistency can run before code generation.

### Supporting Multi-Step Transformations

Complex transformations can be broken into small steps:

- Parse source into AST.
- Resolve names and types.
- Normalize into a domain model.
- Lower the domain model to a platform-independent model.
- Attach target details.
- Emit artifacts.

Each step can be tested and swapped independently.

## Designing a Good Intermediate Model

No single metamodel fits all domains. An intermediate model must be designed around the semantics to preserve and the targets to support.

### Start from Semantics, Not Syntax

List the meaningful concepts in the domain: entities, operations, conditions, constraints, events, resources, workflow steps, or queries. Then determine the required relationships and properties.

For instance, if a DSL describes workflows, the intermediate model should explicitly capture:

- Processing steps.
- Transition connections between steps.
- Branching conditions.
- Inputs and outputs.
- Retries and timeouts.
- Start and end points.
- Allowed dependencies or cycles.

Do not create a metaclass for every syntactic keyword unless that keyword represents a distinct semantic concept.

### Retain Necessary Information

Every transformation risks dropping information if the intermediate model lacks corresponding fields. For example:

- Dropping quantity units can invalidate calculations.
- Dropping action order can alter side effects.
- Dropping literal types can cause different inference at the target.
- Dropping nullability info can change runtime behavior.
- Dropping timezones can shift timestamps.
- Dropping policies or permissions can permit invalid operations.

An information matrix can document what is preserved, normalized, inferred, or discarded at each step.

### Avoid Tight Coupling to One Target

If the intermediate model has too many classes or fields tailored to one backend, other targets must deal with irrelevant structures. Keep the core model platform-independent and place target specifics in an extension model or a separate lowering step.

However, do not force a universal abstraction across platforms whose semantics genuinely differ. An overly broad shared model can become ambiguous and hard to validate.

### Represent Types and Units Explicitly

Numeric values should carry types and units when the domain requires them. For example:

~~~text
Constant
  value: 500000
  type: Decimal
  unit: VND
~~~

Never store only `500000` and let the backend guess whether it is currency, count, or distance. The same numeric literal can carry completely different meanings.

### Specify Identity and Relationships

The model must clarify which elements have stable IDs, which are containment, and which are references. Multiple sources may reference the same declaration or resource; do not duplicate target objects when shared identity must be preserved.

### Preserve Useful Metadata

Metadata can include:

- Source location.
- Comments or documentation.
- Annotations.
- Origin of generated elements.
- Metamodel version.
- Original and normalized names.
- Validation status.
- Trace identifiers.
- Information for debugging or auditing.

Metadata should be structured intentionally. Do not dump everything into an untyped map, which erodes contracts and complicates validation.

## Source-to-Intermediate Transformation

Source-to-intermediate transformation converts a source model into a normalized representation. The source may be a DSL AST, UML model, schema, JSON, or a model produced by another tool.

A transformer typically performs:

1. Read source elements.
2. Identify corresponding semantic concepts.
3. Instantiate intermediate elements.
4. Transfer properties and values.
5. Transfer containment/reference relationships.
6. Normalize names, types, or units per rules.
7. Create trace links between source and target.
8. Report errors if the source contains unrepresentable constructs.

### Mapping Between Source Metamodel and Intermediate Metamodel

Suppose the source metamodel has:

~~~text
SourceRule
  title
  whenExpression
  thenStatement
~~~

The intermediate metamodel has:

~~~text
RuleModel
  name
  condition
  actions
~~~

Mappings can be documented as:

| Source element | Intermediate element | Rule |
|---|---|---|
| `SourceRule.title` | `RuleModel.name` | Copy or normalize name |
| `SourceRule.whenExpression` | `RuleModel.condition` | Recursively convert to `Expression` |
| `SourceRule.thenStatement` | `RuleModel.actions` | Convert to one or more `Action`s |
| `SourceExpression` | `Expression` subtype | Choose subtype by operator semantics |
| `SourceProperty` | `PropertyReference` | Resolve against domain schema |

Mapping is not just copying fields. For instance, a single source statement might split into multiple intermediate actions; multiple source nodes might merge into one intermediate node; a source name might resolve into a typed reference.

### Handling Incompatible Elements

If the source model uses a construct unsupported by the intermediate model, the transformer needs an explicit policy:

- Report an error and stop transformation.
- Keep the construct as an extension node if allowed by the model.
- Wrap it in an opaque payload for later stages.
- Lower the construct into equivalent primitive elements.
- Require configuration or an extension plugin.

Never silently discard an unsupported element. Doing so can produce a structurally valid intermediate model that is semantically wrong.

## Intermediate-to-Target Transformation

Intermediate-to-target transformation maps shared concepts onto constructs understood by the target platform.

For example, a `RuleModel` with conditions and actions can become:

- A SQL query with `WHERE` and `UPDATE`.
- A Java class with an `evaluate` method.
- A decision table.
- A node graph for a workflow engine.
- A JSON configuration for a rule runtime.

### Mapping to Multiple Targets

The same intermediate model can feed multiple backends:

~~~text
                 +--> SQL model --> SQL text
Intermediate ----+--> Java model --> Java source
Rule model       +--> Decision table
                 +--> Rule bytecode
~~~

Each backend must understand the portion of semantics the target supports. If a target cannot express a feature, the backend must report an error or invoke a defined runtime helper mechanism.

### Checking Target Expressiveness

Not every intermediate model can convert to every target. For example:

- Target does not support loops.
- Target lacks an exact `Decimal` type.
- Target does not support transactions.
- Target forbids certain function calls.
- Target has expression depth or node count limits.
- Target uses null semantics different from the DSL.

A capability model can be defined for backends:

~~~text
TargetCapabilities
  supportsRecursion: false
  supportsDecimal: true
  supportsTransactions: true
  maxExpressionDepth: 64
  supportedOperators: [...]
~~~

Before or during conversion, the backend checks capabilities and emits diagnostics with source locations. That is far better than emitting an incomplete artifact and letting errors surface at runtime.

## Traceability and Transformation Traces

Traceability is the ability to trace relationships across source elements, intermediate elements, and target elements. It is especially vital when a transformation creates multiple nodes, merges nodes, or substantially reshapes structure.

For example:

~~~text
Source Rule "Free shipping"
          |
          | trace
          v
Intermediate RuleModel #R17
          |
          +------> Target SQL predicate #P4
          |
          +------> Target update statement #U2
~~~

A trace record can store:

~~~text
TraceLink
  sourceElementId
  intermediateElementId
  targetElementIds[]
  transformationRule
  sourceLocation
~~~

Traceability supports:

- Navigating from artifacts back to DSL source.
- Explaining why a target node was generated.
- Debugging transformation errors.
- Synchronizing edits.
- Impact analysis.
- Refactoring or round-trip engineering.
- Auditing and proving output provenance.

### One-to-Many and Many-to-One Relationships

A single source node does not always map to a single target node.

One source expression might lower to multiple instructions. Conversely, a backend might combine multiple expressions into a single predicate. The trace model must support one-to-many, many-to-one, or many-to-many relationships if domain logic requires them.

Do not assume traces are a simple map from source ID to target ID. When transformations reshape structure substantially, store relationship types, roles, and transformation stages.

### Traceability vs. Source Spans

Source spans identify textual locations. Traceability captures relationships between elements across multiple models. An intermediate node can carry a source span yet still need a trace link to a non-textual source model element. Both mechanisms complement each other.

## Semantic Preservation Across Transformations

The primary goal of transformation is preserving semantics under the contract. A target model may look completely different structurally while still exhibiting equivalent behavior to the source model.

For example, the expression:

~~~text
a AND b
~~~

can be translated to `AND` in the target. Yet if the target evaluates both branches while the source DSL uses short-circuit evaluation, behavior can diverge when one branch has side effects or throws an error.

Aspects to preserve:

- Expression values.
- Evaluation order.
- Side effects.
- Exceptions and errors.
- Data types.
- Null and missing values.
- Arithmetic precision.
- Measurement units and conversion rules.
- Time, timezones, and locales.
- Collection order when meaningful.
- Transactions and atomicity.
- Runtime permissions and capabilities.

### Semantic Rules Must Be Specified

A transformation cannot preserve semantics that have not been defined. Before building mappings, document details such as:

- Do `AND`/`OR` short-circuit?
- Does comparing with `null` return `false`, `unknown`, or throw an exception?
- How does integer division round?
- Can functions have side effects?
- In what order are actions executed?
- Is query result ordering guaranteed?
- Does an error inside an action abort the rule or continue?

If source and target semantics differ, the transformer may need to emit helpers or runtime adapters to emulate source behavior.

### Equivalence Testing

Depending on the system, use:

- Comparing execution results on identical datasets.
- Differential testing between a source interpreter and target runtime.
- Property checking on generated expressions.
- Invariant checks on models before and after transformation.
- Formal equivalence proofs for critical transformations.
- Golden tests for artifacts combined with behavioral tests.

Not every transformation needs a formal proof, but high-impact rules need clear verification mechanisms.

## Transformation Types and the Role of the Intermediate Model

### Model-to-Model Transformation (M2M)

M2M converts a model conforming to a source metamodel into a model conforming to a target metamodel. An intermediate model can be the target of the first step and the source of the next.

For example:

~~~text
Business Process Model
          |
          v
Platform-independent Workflow Model
          |
          v
Cloud Orchestration Model
~~~

M2M is widely used in model-driven engineering to translate business models into technical models or migrate between metamodel versions.

### Model-to-Text Transformation (M2T)

M2T generates text from a model, such as Java source, SQL, YAML, or documentation. An intermediate model keeps backends from having to directly understand the AST of every DSL.

For example:

~~~text
DSL AST
   |
   v
Typed Rule Model
   |
   v
Java source generator
   |
   v
Generated Java files
~~~

M2T must pay attention to escaping, encoding, formatting, and source mapping of generated code. A valid intermediate model can still yield broken output if templates or generators handle names and literals unsafely.

### Text-to-Model Transformation (T2M)

T2M parses text and creates a model. A DSL parser is typically a form of T2M: source text becomes an AST. A subsequent step can transform the AST into a normalized intermediate model.

### Model-to-Model-to-Text

A pipeline often combines multiple kinds:

~~~text
Text DSL
   |
   | T2M
   v
Source AST
   |
   | M2M
   v
Intermediate Model
   |
   | M2M
   v
Target Model
   |
   | M2T
   v
Generated Artifact
~~~

Layering lets the system validate target models before emitting text and reuse generators across multiple sources.

## Ways to Implement Transformations

### Declarative Mapping Rules

One approach describes mappings using declarative rules. Each rule specifies source element kind, applicability condition, and target elements to create.

Hypothetical example:

~~~text
rule MapRule {
  from: SourceRule s
  to: RuleModel r
  when: s.isEnabled
  map:
    r.name = normalize(s.title)
    r.condition = mapExpression(s.whenExpression)
    r.actions = mapActions(s.thenStatement)
}
~~~

Declarative rules make source-target relationships explicit and can be executed by a framework. They suit structural mappings with many similar rules.

### Imperative Transformation Code

Transformers can be written in a general-purpose programming language:

~~~java
RuleModel transform(SourceRule source) {
    RuleModel target = new RuleModel();
    target.setName(normalize(source.getTitle()));
    target.setCondition(transformExpression(source.getWhen()));
    target.getActions().addAll(transformActions(source.getThen()));
    return target;
}
~~~

This approach is flexible, integrates easily with libraries, and handles complex logic well. However, mappings can scatter across many functions; keep structure clear and test individual rules.

### Template-Based Transformation

Templates can generate models or text from intermediate data. For example, a Java template reads `RuleModel` and emits an `evaluate` class. Templates are readable for textual output, though not ideal for every structural transformation.

### Graph Transformation

If models are graphs, transformations can be expressed as patterns of nodes and edges to match, followed by rules that rewrite the graph. This helps when inter-element relationships matter more than tree hierarchy.

For instance, a graph rule might locate a `Validate -> Transform -> Persist` node chain and replace it with a composite node when equivalence conditions hold.

## Transformation Frameworks and Languages

Several frameworks provide specialized metamodels and languages to express transformations.

### ATL

ATL (*Atlas Transformation Language*) is a rule-based model transformation language commonly used in the EMF ecosystem. ATL lets developers define rules mapping source metamodels to target metamodels alongside helpers and conditions.

Illustrative rule concept:

~~~text
rule SourceEntity2TargetEntity {
  from
    s : SOURCE!Entity
  to
    t : TARGET!Entity (
      name <- s.name
    )
}
~~~

The syntax above illustrates mapping style only. Actual rule organization, trace resolution, and dependency handling depend on the specific ATL runtime and metamodels.

### QVT

QVT (*Query/View/Transformation*) is an OMG family of standards for querying, viewing, and transforming models. QVT includes approaches such as Relations, Operational, and Core, serving different needs from declarative mapping to imperative transformations.

QVT Relations expresses model relationships declaratively; QVT Operational leans toward sequenced transformation steps. When choosing a framework, evaluate toolchain support, tracing, incremental updates, and debugging.

### ETL

Epsilon Transformation Language (ETL) is a language in the Epsilon family used for model-to-model transformations. It supports transformation rules, model access, and related mechanisms within the Epsilon ecosystem.

### Xtend and Direct Transformer Code

In the Eclipse ecosystem, Xtend or Java can write transformation logic directly. This suits teams needing full algorithmic control or integration with existing libraries.

No framework automatically solves all design challenges. Metamodels, semantics, traceability, validation, and testing must still be engineered for the specific problem.

## End-to-End Example: Translating a Rule DSL to Multiple Platforms

Suppose a DSL describes discount rules:

~~~text
RULE "VIP discount"
WHEN customer.segment IS "VIP"
  AND order.total >= 1000000 VND
THEN order.discountRate = 10
ELSE order.discountRate = 0
~~~

The goal is supporting two targets: a Java runtime and a rule engine storing JSON configurations.

### Source Model

The parser builds an AST consisting of:

- `RuleDeclaration`.
- `AndExpression`.
- Two `ComparisonExpression`s.
- `PropertyAccess` for `customer.segment` and `order.total`.
- Literals for `"VIP"` and `1000000 VND`.
- Two `Assignment` actions.

The AST retains source positions and syntactic structure.

### Intermediate Model

The transformer converts the AST into the `Rule IR` metamodel:

~~~text
Rule
  id: rule-17
  name: VIP discount
  condition:
    AllOf
      - Equal
          left: Property(Customer.segment)
          right: EnumValue(CustomerSegment.VIP)
      - GreaterThanOrEqual
          left: Property(Order.total, Money<VND>)
          right: Quantity(1000000, VND)
  actions:
    - SetProperty(Order.discountRate, Percentage(10))
    - Else
      SetProperty(Order.discountRate, Percentage(0))
~~~

The intermediate model normalizes names, types, units, and relationships. It can retain trace links to corresponding AST nodes.

### Java Backend

The Java backend may generate a class or expressions:

~~~java
boolean matches(Order order, Customer customer) {
    return customer.getSegment() == CustomerSegment.VIP
        && order.getTotal().compareTo(Money.vnd(1_000_000)) >= 0;
}

void apply(Order order, boolean matches) {
    order.setDiscountRate(matches ? 10 : 0);
}
~~~

This is illustrative code. A real generator must handle nulls, `Money` types, precision, domain APIs, and action ordering per DSL semantics.

### JSON Rule Engine Backend

Another backend may generate:

~~~json
{
  "id": "rule-17",
  "name": "VIP discount",
  "condition": {
    "all": [
      {
        "equals": [
          { "property": "customer.segment" },
          { "enum": "CustomerSegment.VIP" }
        ]
      },
      {
        "greaterThanOrEqual": [
          { "property": "order.total", "unit": "VND" },
          { "value": 1000000, "unit": "VND" }
        ]
      }
    ]
  },
  "actions": [
    { "set": "order.discountRate", "value": 10 },
    { "elseSet": "order.discountRate", "value": 0 }
  ]
}
~~~

This JSON structure is a hypothetical schema. A real engine may require a different representation.

### Benefits of the Shared Model

Both backends consume the same `Rule IR`. If the source DSL changes syntax from `AND` to `ALL`, the source-to-intermediate transformer can be updated while backends remain untouched as long as semantics are unchanged. If a third backend is added, the team only needs to implement the mapping from `Rule IR` to the new target.

However, if a target does not support part of `Rule IR`'s semantics, the backend must report it clearly or use a specified adapter. A shared model does not make all platforms inherently equivalent.

## Validation and Invariants of an Intermediate Model

An intermediate model must be validated before passing downstream. Metamodel conformance guarantees only structural compliance; semantic invariants often require dedicated checks.

Example invariants:

- Every `Rule` has exactly one condition.
- Every `Rule` has at least one action if semantics require it.
- Every `PropertyReference` is resolved.
- Assigned value types are compatible with target properties.
- Every quantity has an explicit unit or dimension type.
- Operators apply only to valid operand types.
- References do not point to deleted elements.
- Every control-flow node has valid incoming/outgoing edges.
- No cycles exist where forbidden by the metamodel.
- Every extension node is supported by the backend or has a handler.

Validation can be divided into:

| Check kind | Example |
|---|---|
| Structural | Multiplicity, element type, containment |
| Referential | Resolved references, correct target types |
| Type | Operand and target property compatibility |
| Domain | Rule stays within business bounds |
| Target capability | Backend supports operator or construct |
| Consistency | Unique IDs, valid trace links |

An invalid intermediate model should produce diagnostics traceable back to the source. Do not let errors surface only inside the code generator when they can be caught right after building the model.

## Handling Unrepresentable Information and Extensions

A shared intermediate model may not cover every feature of every DSL. An extension strategy is needed.

Options include:

- Metamodel extensions for specialized concepts.
- Annotations or tagged values for auxiliary metadata.
- Opaque nodes storing payloads of unrecognized constructs.
- Plugins providing custom mappings.
- Capability declarations so backends advertise support.
- Versioned extension namespaces preventing naming collisions.

Opaque nodes help preserve unhandled constructs, yet they cannot be safely optimized or translated to a target if the backend does not understand their semantics. Retaining a payload is not equivalent to supporting its transformation.

Do not use an arbitrary untyped field to store everything. If an extension affects semantics, give it a schema, namespace, version, and validation.

## Versioning and Compatibility of Intermediate Models

The metamodel can change as the DSL evolves. A change may add attributes, alter multiplicities, split metaclasses, or alter a relationship's semantics.

Define:

- Metamodel version.
- Migration rules from older versions.
- Backward and forward compatibility.
- How obsolete fields are handled.
- Transformer and backend versions.
- How to identify which model version generated an artifact.

For example, version 1 represents an action as a single `action` field; version 2 allows an `actions` list. Migration must convert the legacy single action into a one-element list or enforce clear compatibility rules.

Serialized models should record their schema version. Do not infer version merely from the presence or absence of a field when schemas can evolve along multiple branches.

### Migration Differs from Transformation

Migration modifies a model to match a new metamodel version. Transformation converts models across different domains or representations. Both may use similar technologies, yet they have different goals and contracts.

A good migration preserves semantics and can be verified with tests on legacy models. If semantics change, document it as a language or domain rule change rather than just a data-structure tweak.

## Incremental Transformation and Change Synchronization

In IDEs or large modeling tools, users may edit part of a source and expect the intermediate model to update quickly. Incremental transformation recomputes only affected portions when dependencies can be tracked accurately.

One approach:

~~~text
Source model changed
        |
        v
Identify changed elements
        |
        v
Find dependent trace links
        |
        v
Invalidate affected intermediate elements
        |
        v
Re-transform affected region
        |
        v
Validate updated model
~~~

Reliable trace links and dependency graphs are required to determine impacted parts. If a shared type declaration changes, many expressions or modules may require re-transformation. If only a rule's display label changes, execution IR might not need rebuilding.

### Idempotence

A transformation is idempotent if re-running it on the same input introduces no further changes beyond the deterministic result. This property benefits repeated builds and incremental updates.

If a transformer always appends new nodes without recognizing existing ones, running twice can produce duplicates. Solve this by rebuilding outputs cleanly, using stable IDs, or maintaining explicit trace and update strategies.

### Two-Way Synchronization

If users can edit both source and target models, the system needs a synchronization policy. One-way source-to-target conversion cannot resolve conflicts when both sides change concurrently.

Bidirectional transformation or a synchronization engine may be needed. These mechanisms must define the source of truth, merge behavior, conflict resolution, and which information can be recovered from the target.

## Bidirectional Transformations and Round-Trips

A one-way transformation has the form:

~~~text
Source Model -> Intermediate Model -> Target Model
~~~

Bidirectional transformation allows changes on one side to propagate back to the other side under deterministic rules.

For instance, a tool might let users edit a workflow graph generated from a DSL and then sync edits back to the DSL or source model.

Related concepts:

- **Lens:** models the relationship between a source and a view, with operations to extract the view and update the source from the view.
- **Round-trip engineering:** converting back and forth between models and code or across representations.
- **Synchronization:** keeping multiple related models consistent upon edits.
- **Consistency relation:** conditions that models on both sides must jointly satisfy.

Not every transformation is invertible. If a conversion strips comments, original syntax, aliases, or info absent from the target, exact source recovery from the target alone is impossible.

### Update and Conflict Rules

A bidirectional system must answer:

- If source and target edit the same property, which side wins?
- If the target creates an element with no reverse mapping, how is it handled?
- If an element is deleted on one side, is it deleted on the other?
- If an element is renamed on one side, are stable IDs preserved?
- If a field is lost during conversion, is auxiliary metadata saved to restore it?

Distinguish structural round-trips, semantic round-trips, and verbatim textual round-trips. These three levels impose different requirements.

## Testing Intermediate Models and Transformations

Testing must cover metamodels, transformers, and relationships across representations.

### Metamodel Tests

Verify model instances conform to the metamodel:

- Correct element types.
- Valid multiplicities.
- Required properties populated.
- Valid containment relationships.
- References pointing to valid target types.
- No invariant violations.

### Source-to-Intermediate Tests

For each supported source construct, maintain fixtures and expected intermediate models. Tests should check field mappings, types, units, relationships, and traces.

### Intermediate-to-Target Tests

Verify:

- Target models conform to target metamodels.
- All supported constructs are mapped.
- Unsupported constructs produce diagnostics.
- Ordering and semantics are preserved.
- Target artifacts or models remain deterministic per contract.

### Traceability Tests

Confirm every generated element carries appropriate trace links and traces back to source. For many-to-many mappings, verify full roles and relationships.

### End-to-End Tests

Run sources through the entire transformation chain and verify targets or execution results. With multiple backends, execute the same intermediate model across targets to compare behavior against shared semantics.

### Property and Differential Tests

Automated checks can verify:

- Transformations never yield models violating metamodels.
- Re-running with identical input produces equivalent output.
- Collection order is preserved when meaningful.
- Every required target element has an origin or trace.
- An interpreter on the intermediate model and code-generating backends yield equivalent results.
- Migrations preserve published invariants and semantics.

When two transformer implementations exist, differential testing can compare outputs across generated models or fixtures.

## Performance and Memory Management

An intermediate model can be larger than a source AST because it carries types, references, metadata, and traces. Design must balance traceability against memory cost.

Common issues:

- Creating redundant copies of shared elements.
- Storing duplicate trace links.
- Retaining AST, HIR, IR, and target models after they are no longer needed.
- Traversing graphs repeatedly without indices.
- Re-resolving references redundantly.
- Failing to invalidate model caches.
- Holding large source texts solely for diagnostics.

Use stable IDs, object interning, reverse indices, lazy loading, or release older representations once required stages finish. When keeping models for debugging or IDEs, store metadata in lighter representations.

Do not optimize memory by stripping source mappings or traceability if they are core product requirements. Measure overhead and decide which metadata must stay live at each stage.

## Common Design Mistakes

### Intermediate Model Simply Copies the AST

If the intermediate model retains every syntactic detail and depends on grammar production names, backends remain coupled to the parser. Explicitly define the shared semantics the intermediate model must express.

### Overly Generic Model

A metamodel trying to represent every language and every target ends up full of optional fields, untyped extensions, and ambiguous rules. Scope support clearly and split models by domain or capability when needed.

### Losing Information During Normalization

Dropping units, types, ordering, or nullability can alter behavior. Document which information is kept, inferred, or intentionally discarded.

### Letting Backends Interpret Source Syntax

If a backend must recognize keywords, tokens, or DSL-specific nodes, the intermediate model boundary is weak. Backends should operate on normalized semantics.

### Missing Traceability

When output is wrong, users cannot tell which source node produced it. Create and preserve trace links across key transformations.

### Skipping Validation Before Generating Targets

An intermediate model may conform to its metamodel yet have type errors or dangling references. Validate structure, references, types, domain rules, and target capabilities.

### Treating Transformation as Simple Field Assignment

Many mappings require name resolution, merging or splitting nodes, normalizing types, handling collections, and creating traces. Document mapping rules rather than just copying fields.

### Assuming All Transformations Are Invertible

When the target drops source info, exact round-trip recovery is impossible. Define the round-trip level and required metadata upfront.

### Unversioned Metamodels

Stored models may no longer conform to newer schemas. Enforce versioning and controlled migrations.

### Skipping Semantic Checks

Two structurally different models may be equivalent, and two structurally identical models may behave differently. Test semantics, not just node counts.

## Process for Designing an Intermediate Model for Transformation

A practical workflow can follow these steps:

1. **Identify transformation goals:** specify sources, targets, use cases, and expected outputs.
2. **List semantics to preserve:** types, relationships, ordering, side effects, errors, units, and metadata.
3. **Define shared model scope:** select concepts meaningful across supported sources and targets.
4. **Design the metamodel:** define metaclasses, attributes, containment, references, multiplicities, and constraints.
5. **Choose abstraction level:** decide among business-level, platform-independent, or runtime-near models.
6. **Build source mappings:** specify how each source construct converts, including unsupported cases.
7. **Build target mappings:** define capabilities and how each construct lowers to target models or artifacts.
8. **Design traceability:** define stable IDs, source origins, and one-to-many/many-to-one links.
9. **Define validation:** check structural, referential, type, domain, and target capability rules.
10. **Define versioning:** manage metamodel changes and migrations.
11. **Evaluate incremental and bidirectional needs:** add only when use cases require sync or partial updates.
12. **Test thoroughly:** use fixtures, invariants, differential tests, round-trip tests, and end-to-end tests.
13. **Measure performance:** evaluate model size, trace overhead, transformation time, and memory on realistic data.

Mapping tables should document source metaclass, source feature, target metaclass, target feature, applicability conditions, normalization rules, trace behavior, and diagnostics for unconvertible cases. This documentation helps developers and maintainers understand the contract without reverse-engineering code.

## Conclusion

An intermediate model provides a shared representation for translating across DSLs, domain models, and target platforms. It decouples sources from targets, normalizes syntactic differences, enables multi-step transformations, and lays the foundation for validation, optimization, traceability, and backend reuse.

A good intermediate model has a clear metamodel, an appropriate abstraction level, and retains essential semantics: types, units, relationships, ordering, nullability, side effects, and provenance. Transformers must define mappings, handle unsupported constructs, check capabilities, and maintain trace links. When incremental updates or two-way synchronization are needed, the system must define dependencies, conflict resolution, and round-trip boundaries.

Not every DSL needs a massive IR or multi-layered model stack. Start from actual sources and targets, identify the information that must be preserved, and design a model that is just enough. When the intermediate model's contract is well defined, transformations become easier to test, easier to extend, and less coupled to implementation details of individual languages.
