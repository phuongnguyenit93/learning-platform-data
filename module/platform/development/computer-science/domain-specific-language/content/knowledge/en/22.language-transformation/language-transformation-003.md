# Model Normalization in DSL Language Transformation

## Learning Objectives

After this lesson, learners will be able to:

- Explain model normalization and its role in language transformation.
- Distinguish model normalization from database normalization, source code formatting, and validation.
- Explain why multiple DSL syntactic forms can be brought to the same canonical representation.
- Recognize transformation forms such as desugaring and normalizing expressions, names, types, references, collections, and default values.
- Design ordered, repeatable, and semantics-preserving normalization steps.
- Manage provenance, source locations, and traceability between models before and after normalization.
- Distinguish syntactic normalization from transformations that change meaning or inject undeclared business policies.
- Build pipelines, checks, and tests for normalized models.

## 1. What Is Model Normalization?

In a DSL, users can express the same idea in multiple syntactic forms. An expression may have redundant parentheses, a property may be omitted because it has a default value, a shorthand keyword may stand for a longer construct, or a reference may be written with a short name instead of a fully qualified identifier.

**Model normalization** is the process of transforming a parsed model into a uniform representation with consistent structure and conventions. This canonical form enables downstream steps—such as semantic analysis, type checking, optimization, code generation, model comparison, or execution—to handle fewer special cases.

For example, a DSL allows writing:

~~~text
rule "bulk_discount" {
    when order.quantity >= 10
    then order.discount = 5%
}
~~~

and also allows a shorthand form:

~~~text
rule "bulk_discount" when order.quantity >= 10 => order.discount = 5%
~~~

The parser might produce two different ASTs because the syntactic structures differ. A normalization step can convert both into the same internal model:

~~~text
Rule(
  name = "bulk_discount",
  conditions = [GreaterOrEqual(Property(order, quantity), 10)],
  actions = [Assign(Property(order, discount), Percentage(5))]
)
~~~

After normalization, the compiler no longer needs to handle two separate notations. It works with a single canonical structure.

Normalization is not merely about making source code look nicer. It establishes a representation contract between the parser and subsequent processing stages. A canonical model reduces branching logic, makes transformations easier to verify, and increases reusability across multiple syntaxes or backends.

## 2. Model Normalization in the Language Transformation Pipeline

A DSL processing pipeline typically has the following stages:

~~~text
DSL source
   |
   v
Lexer and Parser
   |
   v
Source-syntax AST
   |
   v
Name resolution and reference binding
   |
   v
Model normalization
   |
   v
Canonical Model / Canonical IR
   |
   +------> Semantic and type checking
   |
   +------> Dependency analysis
   |
   +------> Optimization
   |
   +------> Code generation / Translation to another DSL
   |
   v
Execution or output emission
~~~

The exact placement of normalization depends on architecture. Some normalizations require names and types to be resolved first; others can run immediately after parsing. Consequently, a system may have multiple normalization layers rather than a single step.

### 2.1. Source-Syntax AST

The initial AST typically reflects the structure recognized by the parser. It may retain syntactic differences such as:

- Shorthand syntax vs. full syntax.
- Different literal forms.
- Expression grouping with parentheses.
- Alternative keywords or aliases.
- Explicitly written vs. omitted default values.

This AST is useful for syntax diagnostics and preserving source correspondence, though it is not necessarily the most convenient form for analysis and code generation.

### 2.2. Canonical Model

The canonical model represents the same meaning using a prescribed structure. For example:

- All conditions are stored in a `conditions` list.
- All assignments use the same `Assign` node.
- Aliases are replaced with canonical identifiers.
- Default values are represented under a uniform convention.
- Name references are bound to symbols or object IDs.

### 2.3. Stages After Normalization

Once the model is in canonical form, the type checker, optimizer, and code generator can rely on clear invariants. For instance, the optimizer does not need to check whether a rule used shorthand or full syntax; both already share the same lists of conditions and actions.

### 2.4. Normalization Can Occur Multiple Times

A pipeline may include:

1. Syntactic normalization: removing superficial differences and expanding shorthand syntax.
2. Name normalization: resolving aliases and references.
3. Type normalization: inserting explicit conversions or attaching canonical types.
4. Structural normalization: organizing nodes and collections according to convention.
5. Semantic normalization: unifying equivalent forms into one structure once sufficient information is available.

Each layer needs its own inputs, outputs, and invariants so it remains easy to control.

## 3. Distinguishing from Other Concepts

The term normalization appears in many fields. It is important to understand its exact scope in language transformation.

| Concept | Primary goal | Example |
|---|---|---|
| Model normalization | Bring a model to a uniform representation | Expanding shorthand syntax into canonical nodes |
| Database normalization | Reduce redundancy and update anomalies in data | Splitting tables by functional dependencies |
| Source code formatting | Present text consistently | Indentation, whitespace, line breaks |
| Validation | Determine whether a model satisfies constraints | Checking that a rule has at least one action |
| Optimization | Improve performance or resource usage | Constant folding, dead code elimination |
| Refactoring | Change structure for maintainability while preserving behavior | Extracting a complex expression into a function |

These activities can complement each other, but they are not identical. A model can be normalized yet still invalid. A valid model might not yet be in canonical form. Source formatting can alter textual layout without changing the AST; model normalization can alter AST structure without changing the source text.

## 4. Why Is a Canonical Representation Needed?

### 4.1. Reducing Special Cases

If the same meaning has five syntactic forms, every stage after the parser might have to support all five. As features grow, the number of handling combinations grows rapidly.

Normalization unifies those forms into a common structure. Downstream stages only need to support one canonical form.

### 4.2. Separating Syntax from Semantics

Users may prefer concise, readable syntax; the compiler needs an explicit, analyzable structure. Normalization creates a boundary between notation and meaning.

### 4.3. Sharing Across Multiple Frontends

A system might support a text DSL, a visual editor, and JSON configuration files. Each frontend builds its own AST, then converts it to the same canonical model. The backend only needs to process the canonical model.

### 4.4. Simplifying Comparison and Analysis

Two models with the same meaning but different notations can be normalized into identical structures. This is useful for:

- Version comparison.
- Detecting substantive changes.
- Generating cache keys.
- Dependency analysis.
- Consistent code generation.
- Equivalence testing.

### 4.5. Supporting Optimization and Code Generation

An optimizer works best when expression structures and control flow are consistent. A code generator works best when it does not have to understand every syntactic variation written by users.

## 5. Principles of Model Normalization

A sound normalization design should follow these principles:

1. **Semantic preservation:** the normalized model must exhibit the same behavior under the DSL contract.
2. **Determinism:** the same model and context must produce the same normalized output.
3. **Idempotence:** normalizing an already normalized model makes no further changes.
4. **Consistency:** the same concept is represented by the same convention everywhere.
5. **No loss of needed information:** retain provenance, annotations, or metadata if downstream stages need them.
6. **Separation of concerns:** structural normalization does not arbitrarily invent undeclared business policies.
7. **Verifiability:** each transformation has explicit applicability conditions and invariants.
8. **Traceability:** one can trace which source portion a canonical node came from.

### 5.1. Semantic Preservation

If two models share the same meaning according to the DSL, normalization must not yield two different behaviors. Conversely, if two constructs have different meanings, they must not be merged merely because they look similar.

### 5.2. Determinism

Normalization results should not depend on non-deterministic traversal orders, system clocks, or external state if those factors are not part of the declared inputs.

### 5.3. Idempotence

Let `N` be the normalization transformation. An idempotent normalization satisfies:

~~~text
N(N(M)) = N(M)
~~~

where `M` is the input model. After the first pass, the model has reached canonical form and running it again produces no new changes.

### 5.4. Do Not Confuse Normalization with Error Repair

If a model is missing a required field, normalization should not invent a dummy value just to make it look valid, unless the specification defines a specific default value. Missing data may be an error to report, not an invitation to guess intent.

## 6. Syntactic Normalization and Desugaring

Desugaring transforms convenient syntax (syntactic sugar) into more fundamental constructs already defined by the language.

For example, a DSL allows:

~~~text
allow user to read and write
~~~

A canonical model may represent this as:

~~~text
PermissionGrant(
  subject = User,
  actions = [Read, Write]
)
~~~

### 6.1. Expanding Shorthand Syntax

A short syntax:

~~~text
retry 3 times
~~~

can be normalized into:

~~~text
RetryPolicy(
  maxAttempts = 3,
  delay = DefaultDelay
)
~~~

If the DSL explicitly defines a default delay, filling in this value is part of desugaring. If there is no default rule, the compiler should not guess.

### 6.2. Aliases and Alternative Keywords

Suppose a DSL allows two keywords:

~~~text
when order.total > 100
if order.total > 100
~~~

If the specification states that `if` is an alias for `when` in this context, the parser or normalizer can unify both into the same `Condition` node.

### 6.3. Shorthand List Constructs

A DSL might allow:

~~~text
roles: admin, editor
~~~

and:

~~~text
roles: [admin, editor]
~~~

If both share the same meaning, the canonical model should use a uniform collection node.

### 6.4. Desugaring Does Not Always Discard Information

The canonical AST may need to retain metadata about the original syntax so formatters, debuggers, or IDEs know which form the user wrote. Thus, expanding syntax does not require erasing all source traces.

## 7. Expression Normalization

Expressions often have multiple structurally equivalent forms. Expression normalization reduces the number of cases downstream analyses must handle.

### 7.1. Removing Unnecessary Parentheses

~~~text
(a + b)
~~~

If parentheses are used solely to group a single expression and the AST already captures the exact tree structure, the `Parenthesized` node can be removed once the parser has resolved precedence.

Parentheses must not be dropped if doing so changes the expression tree:

~~~text
a * (b + c)
~~~

is not structurally equivalent to:

~~~text
a * b + c
~~~

### 7.2. Unifying Operators into Canonical Nodes

Forms such as:

~~~text
a >= b
a not less than b
~~~

can be unified into the same `GreaterOrEqual` node if the DSL defines them as equivalent.

### 7.3. Representing Negation

Some DSLs have multiple forms:

~~~text
not (a == b)
a != b
~~~

These can be normalized into a `NotEqual` node if comparison and negation share the same semantics. Watch out for null values, three-valued logic, or special equality rules that might make the two forms inequivalent.

### 7.4. Literal Normalization

Numeric literals can have multiple notations:

~~~text
1000
1_000
1e3
~~~

If the DSL defines these forms as equivalent, the canonical model can store the parsed numeric value along with its type and unit. Keep the raw source lexeme if exact re-display is needed.

### 7.5. Normalizing Constant Expressions

A normalization step might reduce constant expressions to literals:

~~~text
2 + 3 * 4
~~~

into:

~~~text
14
~~~

This is also constant folding, typically classified under optimization. The boundary between normalization and optimization depends on architecture. A compiler may restrict normalization to structural canonicalization while evaluating constant expressions in a separate optimization pass.

### 7.6. Normalizing Operand Order

For commutative operations, a compiler may sort operands according to a canonical rule for comparison or cache keys. However, evaluation order must not be altered if operands have side effects or if the operation is non-commutative for the specific types.

For example, `a + b` and `b + a` may not be equivalent for string concatenation with special type handling or floating-point arithmetic under strict precision rules. Reorder operands only when commutativity is proven in that context.

## 8. Name and Reference Normalization

A model may refer to the same entity by multiple names:

~~~text
customer
Customer
crm.Customer
CustomerRecord
~~~

If the DSL supports aliases or imports, these spellings may point to the same symbol. Name normalization is usually performed after name resolution.

### 8.1. Resolving Aliases

For example:

~~~text
use crm.Customer as Client
let buyer: Client
~~~

After resolution, the type `Client` is bound to the canonical symbol `crm.Customer`. The model can store a symbol ID or canonical qualified name instead of keeping only the string `Client`.

### 8.2. Qualified Names

A short name can be ambiguous:

~~~text
Customer
~~~

If multiple modules define `Customer`, it must be resolved via imports and scope. Never normalize names before knowing which symbol is referenced.

### 8.3. Stable Identifiers

In long-lived models, stable IDs can be more suitable than display names. A name can change while references remain intact if the object ID stays constant.

### 8.4. Normalizing Reference Paths

Paths such as:

~~~text
order.customer.address.city
~~~

can be converted into a chain of resolved references:

~~~text
PropertyAccess(
  receiver = PropertyAccess(
    receiver = PropertyAccess(orderSymbol, customerSymbol),
    addressSymbol
  ),
  citySymbol
)
~~~

This saves the type checker and code generator from re-resolving names on every access.

### 8.5. Do Not Guess Unresolved Names

If a name cannot be resolved, the normalizer must not replace it with a similar-looking name. Suggestions can be included in diagnostics, but altering a reference requires solid evidence.

## 9. Data Type Normalization

A DSL may have primitive types, domain types, collection types, optional types, and type aliases.

### 9.1. Type Aliases

~~~text
type CustomerCode = String
~~~

If `CustomerCode` is merely a transparent alias that creates no distinct type, the canonical model can resolve it to `String` while preserving the alias for documentation and diagnostics. If it is a distinct domain type, its type identity must not be erased.

### 9.2. Explicit Type Conversions

A DSL might allow implicit conversions:

~~~text
let amount: Decimal = 10
~~~

A post-type-checking normalizer can insert an explicit conversion node:

~~~text
let amount: Decimal = Convert(Integer(10), Decimal)
~~~

Inserting conversions must be grounded in type compatibility rules, not just type names.

### 9.3. Optionals and Nulls

Declarations such as:

~~~text
email: String?
email: Optional<String>
~~~

can be normalized to the same representation if the DSL defines them as synonymous. However, `Optional`, nullable types, and empty collections do not always share the same semantics.

### 9.4. Collections and Element Types

Declarations such as:

~~~text
tags: String[]
tags: List<String>
~~~

can be normalized to `List<String>` if the DSL defines the same structure and semantics. If one form is a `Set` and the other is a `List`, they must not be merged because ordering and uniqueness can differ.

### 9.5. Units and Domain Types

Values such as:

~~~text
5 seconds
5000 milliseconds
~~~

can be normalized to a canonical unit such as milliseconds if the conversion is exact. For `Money`, the currency unit must be preserved; `100 USD` and `100 VND` must never be treated as the same value.

## 10. Normalizing Properties, Default Values, and Collections

Models can represent omitted properties, defaults, empty collections, or null values in multiple ways.

### 10.1. Filling In Default Values

Suppose the DSL specifies a default timeout of 30 seconds:

~~~text
task "send_report" {
    action = sendReport()
}
~~~

and:

~~~text
task "send_report" {
    action = sendReport()
    timeout = 30 seconds
}
~~~

If the specification states the default timeout is 30 seconds, the two models can be normalized to the same value. Clearly record which default supplied the value so diagnostics and editors can explain it.

### 10.2. Do Not Conflate Default Values with Missing Values

An omitted field may mean "use default," whereas `null` may mean "not applicable." An empty collection may mean "no items." These three states must be kept distinct if business logic distinguishes them.

### 10.3. Empty Collections vs. Omitted Collections

~~~text
tags = []
~~~

differs from omitting `tags` if omission triggers a default value or inheritance. The normalizer may merge the two only if the DSL contract defines them as equivalent.

### 10.4. Collection Ordering

If a collection has meaningful order, elements must not be re-sorted merely to create a canonical form. If a collection is an unordered set, a deterministic ordering can be used during serialization or fingerprinting without altering semantics.

### 10.5. Uniqueness

A collection may or may not permit duplicates. Normalization must not silently deduplicate elements if the DSL specifies a `List` or `Bag`. If the type is a `Set`, uniqueness checking and a deterministic representation order may be required.

## 11. Structural Model Normalization

Beyond expressions and types, a model may need a uniform structure for high-level constructs.

### 11.1. Normalizing Statement Lists

A rule might allow writing a single action directly or a block:

~~~text
then approve(order)
~~~

and:

~~~text
then {
    approve(order)
}
~~~

If both forms share the same semantics, the canonical model can always store `actions` as a list, even when there is only one element.

### 11.2. Normalizing Empty Blocks

An empty block can be represented as an empty statement list. If the DSL distinguishes an omitted block from an explicitly provided empty block, those two states should not be merged.

### 11.3. Normalizing Conditional Branches

Forms such as `if-else`, `when-case`, or `match` can be converted to a canonical conditional structure if their semantics are compatible:

~~~text
Conditional(
  branches = [
    Branch(conditionA, bodyA),
    Branch(conditionB, bodyB)
  ],
  otherwise = bodyDefault
)
~~~

Constructs with different fall-through, branch priority, or condition-evaluation rules should not be merged.

### 11.4. Normalizing Process Definitions

A workflow might allow declaring sequential steps or branches. A canonical model can represent every step as a `Step` node and every transition as a `Transition` edge. This keeps cycle detection, reachability analysis, and engine generation independent of source syntax.

### 11.5. Normalizing Special Nodes

Control constructs such as `return`, `throw`, `break`, or `continue` can be represented as dedicated nodes in IR. They should not be modeled as ordinary function calls when control-flow semantics differ.

## 12. Normalization and Canonical Form

A canonical form is a prescribed representation to which equivalent models can be reduced within the scope of defined transformations.

For example, a DSL supports:

~~~text
age >= 18
18 <= age
~~~

If the two expressions are known to be equivalent in the corresponding domain and type, a canonicalizer can reduce both to `GreaterOrEqual(age, 18)`.

### 12.1. Canonical Form Is Not Always Globally Unique

There can be multiple canonical forms depending on purpose:

- Canonical form for type checking.
- Canonical form for optimization.
- Canonical form for model comparison.
- Canonical form for serialization.
- Canonical form for cache key generation.

A form suited for an optimizer is not necessarily suited for displaying back to users. For instance, an optimizer may reorder pure expressions, whereas a formatter needs to preserve the user's written order and style.

### 12.2. Layered Normalization

Instead of forcing one canonical form to serve all purposes, multiple representations with clear contracts can be used:

~~~text
Source AST
  -> Semantic Model
  -> Canonical IR
  -> Optimized IR
  -> Target Representation
~~~

Each representation solves a different problem and retains the metadata it needs.

### 12.3. Canonicalization and Hashing

A system can serialize a canonical model in a deterministic order and compute a hash for caching or change detection. For the hash to be meaningful, serialization must specify:

- Property ordering.
- Literal representation.
- Type and reference representation.
- Handling of ordered vs. unordered collections.
- Which non-semantic metadata to strip or keep.

If source locations or comments do not affect semantics, they can be excluded from the semantic hash while still being stored separately for developer tooling.

## 13. Ordering of Normalization Steps

Normalizations can depend on one another. Wrong ordering can yield incorrect results or discard needed information.

An illustrative pipeline:

1. Parse and build AST with source spans.
2. Normalize shorthand syntax.
3. Build symbol table and resolve names.
4. Normalize aliases and references.
5. Type check or annotate types.
6. Insert defined type conversions.
7. Fill in default values per specification.
8. Normalize collections and control structures.
9. Build canonical IR.
10. Run invariant checks and validation.

Not every DSL requires this exact order. For example, defaults can be populated before type checking if their types are already known; conversely, a type-dependent default may need to wait for type resolution.

### 13.1. Analyzing Pass Dependencies

Each pass should declare:

- The input model form it requires.
- Which semantic information must be present.
- Which nodes or metadata it may modify.
- Which invariants are guaranteed afterward.
- Which passes must re-run after transformations.

### 13.2. Avoiding Dependency Cycles

If pass A needs pass B's results and pass B needs pass A's results, the pipeline may lack a simple linear order. One may need to split passes, iterate to a fixed point, or redesign the representation.

### 13.3. Distinguishing Normalization Passes from Optimization Passes

Normalization typically aims to bring the model to a uniform shape, whereas optimization aims to improve execution. Some passes like constant folding can belong to either depending on goals. Define explicit contracts rather than relying solely on pass names.

## 14. Semantic Preservation During Normalization

Normalization often alters model structure, so criteria are needed to determine whether a transformation is valid.

### 14.1. Semantic Equivalence

Let `M` be the model before normalization and `N(M)` be the normalized model. The fundamental requirement is:

~~~text
Semantics(M) = Semantics(N(M))
~~~

This equality is understood with respect to the observations declared by the DSL: values, side effects, exceptions, execution order, or other behaviors.

### 14.2. Preserving Evaluation Order

If the DSL specifies left-to-right condition evaluation:

~~~text
checkInventory() and chargeAccount()
~~~

must not be rewritten to:

~~~text
chargeAccount() and checkInventory()
~~~

if the two calls have side effects or can raise different errors.

### 14.3. Preserving Types and Conversions

When normalizing a literal or expression, preserve its type. For instance, `1` could be `Integer`, `Decimal`, or a domain numeric type depending on context. Converting everything to `Decimal` might alter overload resolution or the selected operation.

### 14.4. Preserving Default Values

If an omitted property uses a schema-versioned default, normalization must attach the matching default. Never pull the latest default if the source targets an older schema version.

### 14.5. Preserving Error Behavior

An expression might throw an error when evaluated. If the normalizer precomputes or removes an expression, verify that error timing and observability do not change.

### 14.6. Preserving Object Identity

If a model contains objects with IDs or objects referenced elsewhere, replacing nodes can break references. Update all links or maintain a mapping from old nodes to new nodes.

## 15. Idempotence and Stability

A normalization pass should remain stable once canonical form is reached.

~~~text
normalize(normalize(model)) = normalize(model)
~~~

### 15.1. Why Idempotence Matters

- Pipelines can be re-run during builds or reloads without continuously mutating the model.
- Results are easy to cache.
- Easy to test and compare.
- Prevents each pass from adding extra wrappers or redundant nodes.

### 15.2. Example Violating Idempotence

Suppose a pass wraps expressions in a `Conversion` node even when one already exists:

~~~text
Convert(IntegerToDecimal, value)
~~~

Running it again might produce:

~~~text
Convert(IntegerToDecimal, Convert(IntegerToDecimal, value))
~~~

Each re-run adds another layer. Passes must recognize already normalized nodes and avoid redundant wrapping.

### 15.3. One-Way Canonicalization Rules

One way to achieve idempotence is choosing an unambiguous target form and transforming strictly in that direction. Never have two passes alternating back and forth between two equivalent forms.

### 15.4. Fixed-Point Checking

For multi-pass pipelines, passes can iterate until no changes remain. Cap iteration counts and detect cycles in case passes cause the model to oscillate.

## 16. Provenance and Traceability

During normalization, a node can be replaced, expanded, merged, or split into multiple nodes. Tooling still needs to know which source segment produced a new node.

For example:

~~~text
retry 3 times
~~~

expands into a `RetryPolicy` with multiple properties. All generated nodes can reference the span of the original `retry` statement.

### 16.1. Source Spans

A source span records start and end positions in the original source. It supports:

- Reporting errors at the exact line and column the user wrote.
- Highlighting nodes in the editor.
- Setting breakpoints.
- Generating source maps.
- Explaining the origin of post-transformation nodes.

### 16.2. Origin Mapping

A mapping can link input nodes to one or more output nodes:

~~~text
SourceNode A -> CanonicalNode X
SourceNode B -> CanonicalNode X
CanonicalNode X -> OptimizedNode Y
~~~

Two different source syntaxes can produce the same canonical node. Thus, mappings may be many-to-one or one-to-many, not necessarily one-to-one.

### 16.3. Synthetic Nodes

Some nodes are synthesized by the normalizer, such as default values or implicit conversions. They have no direct source span. A synthetic origin can be attached along with the rule and reason that created the node.

### 16.4. Retaining Lexemes and Original Notation

A literal may be normalized to a numeric value, yet a formatter still needs to know whether the user wrote `1_000` or `1000`. Both the semantic value and raw lexeme can be retained.

### 16.5. Diagnostics After Transformation

If an error is detected only after normalization, diagnostics should point back to the original source via origin mapping. Without mapping, users might only see an IR position without knowing which DSL line to fix.

## 17. Model Normalization Across Multiple Frontends and Backends

A DSL architecture can have multiple input methods and multiple output targets.

~~~text
Text DSL ----+Visual Editor --+--> Canonical Model --> Backend A
JSON Config ---/                     --> Backend B
                                      --> Interpreter
                                      --> Model Export
~~~

### 17.1. Multiple Frontends

A text parser, visual editor, and JSON loader may produce different initial models. Each frontend must convert to the same canonical model so semantic analysis and execution stages can be shared.

### 17.2. Multiple Backends

The canonical model should not depend on details specific to one backend if the system targets multiple outputs. Backend-specific lowering can occur at a later stage.

### 17.3. Boundary Between Canonical Model and Target Model

A DSL canonical model describes language meaning. A target model describes a representation tailored to the target platform. Avoid pushing target-specific details into the canonical model too early, as that couples frontends to backends.

### 17.4. Normalization on Import and Export

When importing a model from another format, verify schema version and convert to the canonical model. When exporting, convert from the canonical model to the target format's structure. Exporting may drop some metadata if the target format lacks support.

## 18. Normalization and Model Versioning

The canonical model itself can evolve as the DSL or metamodel develops. For instance, an old property might split into two fields, a type might be renamed, or a syntactic construct replaced.

### 18.1. Schema/Metamodel Versioning

The canonical model should carry version information or a version-detection mechanism. Otherwise, the same data could be interpreted differently over time.

### 18.2. Migration

Migration upgrades a model from an older version to a newer version:

~~~text
Model v1
   |
   v
Migration v1 -> v2
   |
   v
Model v2
   |
   v
Normalization for v2
~~~

Migration alters structure to conform to the new metamodel. Normalization brings the migrated model into the canonical form of the new version. The two activities are related but distinct.

### 18.3. Version-Specific Defaults

If default values change between v1 and v2, migration must know which version the source model belongs to. Do not normalize an old model using new defaults if doing so alters its meaning.

### 18.4. Backward Compatibility

A new DSL version may continue accepting old syntax and desugar it into the new canonical model. This lets users migrate gradually, provided clear deprecation notices and support timelines are given.

## 19. Validating Models After Normalization

Normalization does not replace validation. Afterward, invariants of the canonical model can be verified.

For example, a canonical `Rule` might require:

~~~text
Rule {
  name: ResolvedIdentifier
  conditions: List<Expression>
  actions: List<Action>
}
~~~

Invariants:

- `name` has been resolved.
- Every expression has a resolved type or a recorded type error.
- Every action belongs to a supported node kind.
- `conditions` and `actions` lists satisfy the DSL's multiplicity rules.
- References do not point to deleted nodes.
- Synthesized nodes carry origins or synthetic markers.

### 19.1. Pre- and Post-Normalization Validation

Some errors must be caught before normalization, such as unparseable syntax. Other invariants can only be checked after names are resolved or defaults expanded.

Multiple validation layers may exist:

- AST validation: is the parser-generated structure consistent?
- Semantic model validation: are names, types, and references valid?
- Canonical model validation: do all nodes obey canonical invariants?
- Runtime validation: are actual data and runtime state valid?

### 19.2. Do Not Mask Errors with Normalization

If a rule is missing a required action, the normalizer should not insert a `NoOp` action solely to satisfy an invariant unless the specification mandates that behavior. Normally, a clear diagnostic is required.

### 19.3. Diagnostics and Severity Levels

Normalization can emit warnings when encountering legacy syntax, soon-to-be-removed aliases, or implicit defaults. Unrecoverable structural errors should stop downstream stages from proceeding under the assumption of a valid model.

## 20. Implementing a Normalization Pass

A pass can be specified by its inputs, outputs, preconditions, and invariants.

Example pass expanding shorthand syntax:

~~~text
Input:
  RetryShortcut(count = 3)

Output:
  RetryPolicy(
    maxAttempts = 3,
    delay = DefaultDelay
  )

Precondition:
  DefaultDelay is defined for this DSL version.

Postcondition:
  No RetryShortcut nodes remain in the canonical model.
~~~

### 20.1. Visitor Pattern

For tree-shaped ASTs, a visitor can traverse each node and construct new nodes:

~~~text
function normalize(node):
    match node:
        case RetryShortcut(count):
            return RetryPolicy(
                maxAttempts = normalize(count),
                delay = defaultDelay
            )

        case BinaryExpression(op, left, right):
            return normalizeBinary(
                op,
                normalize(left),
                normalize(right)
            )

        case other:
            return normalizeChildren(other)
~~~

This is illustrative pseudocode. An actual implementation must handle source spans, errors, symbol references, and metadata.

### 20.2. Rewrite Rules

A normalization step can be written as replacement rules:

~~~text
Parenthesized(x) -> x
AliasType(T) -> CanonicalType(T)
SingleAction(x) -> ActionList([x])
~~~

Each rewrite rule needs applicability conditions. For example, `Parenthesized` can be dropped only if it solely represents syntactic grouping and precedence is already reflected in the tree.

### 20.3. Functional Transformations

One design builds a new model rather than mutating the old model in place. This helps:

- Retain the source AST for diagnostics.
- Compare before and after.
- Cache easily.
- Avoid unintended shared intermediate state.

However, copying the entire model can consume memory. Immutable nodes, structural sharing, or controlled updates can mitigate this.

### 20.4. In-Place Transformations

Mutating the model directly can be more memory-efficient, though harder to preserve provenance and roll back. If used, manage ownership, cache invalidation, and references to replaced nodes carefully.

### 20.5. Transformation Reporting

A pass can return:

~~~text
NormalizationResult {
  model
  diagnostics
  originMap
  changed
}
~~~

The `changed` flag lets the pass manager know whether dependent passes need to run again.

## 21. Traversal Order and Collection Normalization

When normalizing lists or sets, understand whether the collection preserves order.

### 21.1. Ordered Lists

If actions execute sequentially, element order is part of semantics. Never sort them by name or ID to form a canonical shape.

### 21.2. Unordered Sets

If permissions are an unordered set, they can be serialized in a deterministic order for diffs or hashing. This changes only the representation order, never business processing.

### 21.3. Deduplication

Deduplicate elements only when the collection type and semantics dictate uniqueness. For a `List`, duplicate items can carry meaning via order or multiplicity.

### 21.4. Map Normalization

Maps can be serialized in deterministic key order. However, do not alter key comparison behavior if the DSL specifies case-sensitive or locale-specific comparisons.

## 22. Normalizing Conditional and Logical Expressions

Logical expressions can have multiple equivalent forms. Normalization aids checking, comparison, or execution planning.

### 22.1. Normalizing Parentheses and Precedence

The parser must establish structure first. The normalizer must not re-infer precedence from raw character strings.

For example:

~~~text
a or b and c
~~~

If `and` has higher precedence than `or`, the AST must represent:

~~~text
Or(a, And(b, c))
~~~

Unnecessary parenthesis nodes can then be stripped without altering structure.

### 22.2. Bringing to Canonical Negation Form

De Morgan's laws can be applied:

~~~text
not (a and b) -> (not a) or (not b)
not (a or b)  -> (not a) and (not b)
~~~

Apply only under two-valued Boolean semantics when expressions have no side effects and evaluation order is unaffected. For three-valued logic or nullable expressions, dedicated rules are required.

### 22.3. Normalizing Condition Chains

A DSL may represent:

~~~text
where a and b and c
~~~

as a single `And` node with a list of conditions. This helps the optimizer process conditions as a group. However, do not reorder conditions if they have side effects or can raise different errors.

### 22.4. Normalizing Comparisons

Forms such as:

~~~text
10 < order.quantity
order.quantity > 10
~~~

can be unified into the same comparison direction if the operator and types have well-defined inversion rules. Pay special attention to comparisons with `null`, `NaN`, and domain types.

## 23. Model Normalization for Cross-DSL Transformation

When translating from a source DSL to a target DSL, the canonical model acts as an intermediate layer.

~~~text
DSL A
  |
  v
Parser A
  |
  v
Canonical Model
  |
  v
Transformation / Mapping
  |
  v
Target Model
  |
  v
DSL B or Backend B
~~~

### 23.1. Decoupling Syntax Differences from Semantic Mapping

If Parser A and Parser B both target the canonical model, the mapping logic does not need to know the syntax of each DSL. It works on shared concepts such as `Rule`, `Condition`, `Action`, or `Query`.

### 23.2. Canonical Model Must Be Sufficiently Expressive

If the canonical model cannot represent a feature of the source DSL, information may be lost during conversion. Options include:

- Extending the canonical model.
- Storing extension metadata.
- Creating opaque nodes for unsupported parts.
- Reporting clearly that the feature cannot be converted.

Never silently drop a source construct just because the canonical model lacks a corresponding field.

### 23.3. Mappings Are Not Necessarily One-to-One

One source construct can yield multiple canonical nodes; multiple source constructs can converge to one canonical node. Similarly, one canonical node can generate multiple target constructs.

### 23.4. Lossy vs. Lossless

A transformation is lossless if all required information of the source model can be recovered. If it preserves semantics while dropping formatting, comments, or metadata, it may be semantic-preserving without being source-preserving.

Explicitly document which forms of preservation the pipeline guarantees.

## 24. End-to-End Example: Normalizing a Rule Model

Suppose a DSL supports two ways of writing a rule:

~~~text
rule "priority" when order.total >= 1000 => approve(order)
~~~

and:

~~~text
rule "priority" {
    condition order.total >= 1000
    action approve(order)
}
~~~

Additionally, the DSL specifies:

- Conditions can be introduced by `when` or `condition`.
- A single action can be written directly or inside a list.
- Default timeout is `30 seconds`.
- `approve` is a built-in function.

### 24.1. First Source AST

~~~text
RuleShortcut(
  name = "priority",
  condition = GreaterOrEqual(
    Property(order, total),
    IntegerLiteral(1000)
  ),
  action = Call(approve, [order])
)
~~~

### 24.2. Second Source AST

~~~text
RuleBlock(
  name = "priority",
  condition = GreaterOrEqual(
    Property(order, total),
    IntegerLiteral(1000)
  ),
  action = Call(approve, [order])
)
~~~

### 24.3. Syntactic Normalization

Both are converted into:

~~~text
Rule(
  name = "priority",
  conditions = [
    GreaterOrEqual(
      Property(order, total),
      IntegerLiteral(1000)
    )
  ],
  actions = [
    Call(approve, [order])
  ],
  timeout = Duration(30, seconds)
)
~~~

### 24.4. Name and Type Resolution

The compiler binds `order` to a symbol in scope, `total` to a property of `Order`, and `approve` to the built-in function. After type checking, the literal `1000` can be converted to `Money` if context and DSL rules permit.

### 24.5. Canonical Model

~~~text
Rule(
  name = Symbol("priority"),
  conditions = [
    GreaterOrEqual(
      Property(Symbol(order), Symbol(total)),
      Convert(IntegerToMoney, Integer(1000))
    )
  ],
  actions = [
    Call(Symbol(approve), [Symbol(order)])
  ],
  timeout = Duration(30, seconds)
)
~~~

### 24.6. Metadata to Preserve

- Source spans of the rule and each expression.
- Whether original notation was shorthand or block form.
- Source of `timeout = 30 seconds` as default.
- Symbol IDs of `order`, `total`, and `approve`.
- Inserted types and conversions.

As a result, the backend can use the canonical model while the IDE can still display origins and explain default values.

## 25. Common Design Mistakes

### 25.1. Merging Constructs That Only Look Similar

Two expressions may look alike while having different semantics due to types, nulls, side effects, or evaluation order. Normalize only when an equivalence rule is established.

### 25.2. Filling Defaults Without Provenance

If the normalizer inserts values without knowing which schema version's defaults apply, behavior can silently shift when the schema updates.

### 25.3. Losing Source Spans

After normalization, diagnostics might point to IR rather than the DSL source. Maintain origin mappings from the start.

### 25.4. Normalizing Before Name Resolution

If aliases or short names are still ambiguous, replacing names too early can bind to the wrong symbol. Identify which passes require name resolution first.

### 25.5. Reordering Ordered Collections

Changing the order of actions or workflow steps can alter behavior. Normalize order only for collections defined as unordered.

### 25.6. Stripping Syntactic Info Too Early

Formatters, refactoring tools, and debuggers may need to know whether the user wrote shorthand or full syntax. Retain metadata or keep the source AST alongside when needed.

### 25.7. Non-Idempotent Passes

Re-running the normalizer creates extra wrappers, conversions, or default nodes. Each pass must check invariants so it does not repeat transformations.

### 25.8. Mixing Normalization with Optimization

A single pass that simultaneously expands syntax, reorders expressions, and eliminates instructions is hard to verify and debug. Split passes by goal and invariant.

### 25.9. Making the Canonical Model Too Backend-Dependent

If the canonical model already encodes details specific to one target, other frontends or backends struggle to reuse it. Separate the canonical semantic model from target-specific lowering.

### 25.10. Masking Invalid Models

Do not synthesize dummy nodes or drop erroneous fields just to keep the pipeline running without diagnostics. Invalid models must be explicitly reported.

## 26. Testing Model Normalization

Testing focuses on the correctness of each transformation and the invariants of the output model. Several test categories:

### 26.1. Unit Testing Each Rewrite Rule

For each rule, prepare:

- Models matching the applicability condition.
- Near-miss models that should not match.
- Edge cases.
- Cases with metadata or references.

For example, expand `RetryShortcut` only when a default delay is defined.

### 26.2. Testing Idempotence

~~~text
first = normalize(model)
second = normalize(first)
assert equivalentStructure(first, second)
~~~

Compare semantic structure, not necessarily creation timestamps or synthetic metadata.

### 26.3. Testing Semantic Preservation

Execute models before and after normalization in a reference interpreter and compare:

- Result values.
- Side-effect ordering.
- Exceptions.
- Observable events or I/O operations.

### 26.4. Testing Canonical Equivalence

Two notations specified as equivalent should yield equivalent canonical models:

~~~text
normalize(parse(sourceA)) == normalize(parse(sourceB))
~~~

Compare semantic structures or canonical serializations.

### 26.5. Testing Metadata Preservation

Verify that source spans, origin maps, comments, and raw lexemes are retained when tooling needs them.

### 26.6. Testing References

After nodes are replaced or merged, verify all references point to new nodes or canonical symbols, never to discarded objects.

### 26.7. Testing Versioning

Run models from different schema versions to confirm defaults and aliases are resolved per version.

### 26.8. Property-Based Testing

Generate valid ASTs from the grammar, normalize them, and verify invariants, idempotence, and equivalence. Generate equivalent syntactic variants to verify they converge to the same canonical form.

### 26.9. Regression Testing

When changing the metamodel or rewrite rules, re-run saved models. A small pass change can alter canonical serialization or cache keys.

## 27. Performance and Memory Management

Normalization often adds tree traversals and may allocate new nodes. For large models, weigh the cost.

### 27.1. Multiple Tree Traversals

Many separate passes are easy to understand, but they may scan the whole model repeatedly. Independent transformations can be combined into a single visitor when doing so does not tangle ordering or invariants.

### 27.2. Structural Sharing

If the model is immutable, unchanged subtrees can be reused rather than copying the entire tree. This reduces allocations while requiring careful reference and lifetime management.

### 27.3. Caching Results

The canonical model can be cached keyed by source hash, schema version, and compiler version. The cache key must include every factor affecting normalization output.

### 27.4. Incremental Normalization

In an IDE, only part of a model changes after each edit. Affected regions can be re-normalized if node dependencies are tracked. However, modifying one declaration can still affect many references elsewhere.

### 27.5. Avoiding Context-Blind Caching

If defaults depend on schema or profile, caching solely on source text is insufficient. Include schema version, language version, and relevant configuration in the cache key.

## 28. Model Normalization Design Process

A practical process:

1. Determine the purpose of the canonical model and which stages consume it.
2. List the syntactic or structural variants that must converge.
3. Verify whether differences are genuinely semantically equivalent.
4. Design the output schema and invariants of the canonical model.
5. Split transformations into small passes by responsibility.
6. Define pass order and dependency information.
7. Establish how source spans, origin maps, comments, and raw lexemes are retained.
8. Define policies for defaults, nulls, collections, types, and aliases.
9. Write tests for idempotence, semantic preservation, and canonical equivalence.
10. Measure overhead on representative models and add caching or incremental processing where needed.
11. Version the canonical model and manage migrations.
12. Document normalization rules as part of the language specification.

## 29. Self-Check Exercises

### Exercise 1: Identifying Normalization

A DSL allows writing a single action directly or a list of actions in a block. Propose a canonical model representation and explain why downstream stages become simpler.

### Exercise 2: Desugaring

A `retry 3 times` statement is expanded into a `RetryPolicy`. Identify what information is needed to populate the default delay and which metadata must be preserved.

### Exercise 3: Expression Normalization

Two expressions `a >= b` and `b <= a` are given as equivalent in a DSL. Propose a canonical form and list the type conditions to check before applying it.

### Exercise 4: Aliases and References

A module imports `Customer` under the alias `Client`. Describe how to resolve and normalize references to `Client` while preserving the user-written name for diagnostics.

### Exercise 5: Defaults and Null

A `timeout` property has a default of `30 seconds`. Distinguish omitting the property, setting `timeout = null`, and setting `timeout = 0`. Which cases can be normalized to the same value?

### Exercise 6: Idempotence

A pass always wraps every numeric expression in `Convert(Decimal, expression)`. Explain why running the pass a second time creates nested wrappers and propose a fix.

### Exercise 7: Preserving Order

An `actions` list is executed sequentially. Explain why sorting actions by name to produce a canonical form is unsafe.

### Exercise 8: Traceability

A shorthand syntax expands into three canonical nodes. Propose an origin mapping so each new node traces back to the right source span.

### Exercise 9: Multiple Frontends

A text DSL and a visual editor both produce a single canonical model. State the responsibilities of each frontend and the invariants the shared model must guarantee.

### Exercise 10: Testing

Design tests verifying that two equivalent DSL notations yield the same canonical model, normalization is idempotent, and side effects remain unchanged.

## Conclusion

Model normalization brings an AST or semantic model into a uniform representation so analysis, optimization, code generation, and execution stages handle it consistently. Transformations may expand shorthand syntax and normalize expressions, names, types, references, default values, collections, and control structures. A good canonical model preserves semantics, is deterministic and idempotent, and retains provenance so diagnostics and debuggers can trace back to the DSL source. Normalization should be split into passes with explicit invariants, coordinating with name resolution, type checking, validation, and version migration. When designed properly, it creates a stable boundary between multiple DSL frontends and backends, reduces special cases, and makes the entire language transformation pipeline easier to extend.
