# Tree Transformations

While building a Domain-Specific Language (DSL), programs are typically converted from text or a graphical interface into a tree structure so tools can analyze and process them. This tree may be a parse tree, an Abstract Syntax Tree (AST), or a tree model augmented with type and semantic info. **Tree transformation** (or **AST transformation**) is the operation of creating a new tree structure from an existing tree according to defined rules.

Tree transformations are used across many stages of a DSL pipeline: normalizing syntax, expanding shorthand syntax, validating and clarifying structure, lowering to a simpler model, optimizing expressions, augmenting info for execution, or translating the program into an intermediate form and target code. Each transformation must have a clear goal and preserve program meaning under the DSL's semantics.

For example, a DSL lets users write:

~~~text
unless order.isCancelled then approveOrder;
~~~

This is shorthand syntax equivalent to:

~~~text
if not order.isCancelled then approveOrder;
~~~

A *desugaring* transformation can replace the `UnlessRule` node with a `ConditionalRule` node having the condition `Not(PropertyAccess(order, isCancelled))`. After the transformation, validation and execution steps only need to handle one canonical conditional form.

## 1. Syntax Trees and the Need for Transformation

### Trees Represent Programs

A text-based DSL typically passes through lexical and syntactic analysis to build a tree. For a graphical DSL, tools can build a tree from blocks, nodes, and connections in the UI. The tree structure expresses components and parent–child relationships of the program.

For example, the expression:

~~~text
total + tax * rate
~~~

can be represented as an AST:

~~~text
Add
├── Name(total)
└── Multiply
    ├── Name(tax)
    └── Name(rate)
~~~

This structure indicates multiplication sits on the right side of addition. A tool can traverse the tree to type-check, fold constants, generate code, or convert the expression into another form.

### What Is Tree Transformation?

Tree transformation is an operation taking a tree or tree node as input, applying one or more rules, and producing a result tree. Depending on purpose, a transformation can:

- Replace one node with another node.
- Modify an attribute or literal value.
- Add, remove, reorder, or merge child nodes.
- Replace a complex construct with a simpler construct.
- Expand shorthand syntax into canonical structures.
- Convert a tree from one abstract model to another intermediate model.

A transformation may affect only part of a tree or rebuild the entire tree. The result can be the same AST type as the input, or belong to a different tree model suited for the next stage.

### Distinguishing Tree Transformation from Tree Traversal

**Tree traversal** is the process of visiting nodes in a defined order. **Tree transformation** uses traversal to locate and alter structure. A traversal pass may only gather information, such as counting nodes or finding identifiers; it does not necessarily create a new tree.

For example:

- Traversing to count occurrences of `order.total`: an analysis operation, not necessarily altering the tree.
- Traversing to replace `2 + 3` with `5`: a tree transformation operation.
- Traversing to attach type `Money` to an expression: could be updating metadata or building a resolved tree, depending on design.

Distinguishing these two activities keeps APIs clear: visitors are usually used to observe or compute results; transformers are used to build new structures.

## 2. Why Do DSLs Need Tree Transformations?

Tree transformation is not merely an optimization technique. It is a key mechanism for organizing semantics and separating how users write programs from how the system executes programs.

### Normalizing Multiple Ways of Writing

A DSL may support multiple equivalent syntaxes for user convenience. For instance, `isPaid` can be shorthand for `payment.status == ACCEPTED`. The parser or a normalization pass can translate these forms into one common representation.

### Expanding Convenient Syntax

Constructs such as `unless`, `between`, `within`, `for each`, or domain-specific expressions can be translated into more fundamental constructs. Users get expressive syntax; the runtime only needs to support a core set of constructs.

### Separating High-Level and Low-Level Models

High-level models are usually close to business terms, such as `ReserveInventory` or `ApproveOrder`. During *lowering*, these nodes can be converted into service calls, conditions, data operations, or specific control structures.

### Optimizing Programs

Transformations can simplify expressions, eliminate redundant computations, merge conditions, or create structures favorable to the runtime. For example, `x * 1` can be simplified to `x` if types and multiplication semantics permit.

### Generating Code for Target Platforms

A DSL may run on multiple platforms. Passes transform the AST into an intermediate model or target-platform tree, and then a code generator translates that tree into Java, SQL, workflow configuration, or another format.

### Augmenting Information for Tooling

A pass can attach types, resolved references, metadata, audit info, or source locations to nodes. This is a form of *model enrichment*. Some systems treat this as a tree transformation; others keep the AST immutable and store results in auxiliary tables.

## 3. Common Kinds of Tree Transformations

| Transformation kind | Purpose | Example |
|---|---|---|
| Desugaring | Expand shorthand syntax into core structures. | `unless c then a` into `if not c then a`. |
| Normalization | Bring equivalent representations into canonical form. | Normalize status aliases or condition expressions. |
| Constant folding | Pre-compute expressions containing only constants. | `2 + 3` into `5`. |
| Simplification | Remove redundant components via safe rules. | `x and true` into `x`. |
| Lowering | Convert high-level structures into lower-level ones. | `ReserveInventory(order)` into stock check and warehouse call. |
| Inlining | Replace calls or references with corresponding content. | Expand macros or shared rules. |
| Dead-code elimination | Remove constructs that cannot affect results. | Delete `if false` branch if side-effect-free. |
| Instrumentation | Add monitoring or audit operations. | Insert logging before and after an action. |
| Code generation preparation | Convert AST into a model convenient for the backend. | Convert domain expressions into IR expressions. |

Not every pass should be merged into a single step. Separating independent goals makes testing, benchmarking, and pinpointing where errors arise easier.

## 4. Tree Traversal Strategies

To transform a tree, the tool must decide the order in which to visit nodes. This order can affect the result, especially when transforming a parent node depends on the already-transformed results of child nodes.

### Pre-order: Top-Down Traversal

Pre-order processes the current node first, then descends to child nodes.

~~~text
visit(node):
    process(node)
    for child in node.children:
        visit(child)
~~~

This strategy suits cases where you must decide whether to replace an entire branch before descending, or when info from a parent node sets the context for child nodes.

For example, upon encountering an `UnlessRule` node, the transformer can replace the entire node with a `ConditionalRule` structure and then continue transforming the new tree. However, it must be clearly specified whether newly created child nodes are traversed in the same pass or handled in the next pass.

### Post-order: Bottom-Up Traversal

Post-order processes child nodes first, then processes the parent node.

~~~text
visit(node):
    for child in node.children:
        visit(child)
    process(node)
~~~

This strategy suits constant folding and simplification. When processing an `Add` node, subexpressions have already been transformed, so the tool knows whether both sides have become literals.

For example:

~~~text
Add
├── Number(2)
└── Multiply
    ├── Number(3)
    └── Number(4)
~~~

After transforming child nodes, the tree can become:

~~~text
Add(Number(2), Number(12))
~~~

Then the parent node simplifies to `Number(14)`.

### Breadth-First Traversal

Breadth-first processes nodes level by level: root, direct children, then deeper layers. It is useful when analyzing structure by depth, finding the node closest to the root, or processing sibling elements together. However, for many recursive transformations depending on child results, post-order is usually more natural.

### Selective Traversal

Not every pass needs to visit every node kind. A transformer might process only expressions, only declarations, or skip branches marked as not needing analysis. Selective traversal reduces work and makes the pass's scope explicit.

### Traversal Order Diagram

~~~mermaid
flowchart TD
    A[Root] --> B[Child A]
    A --> C[Child B]
    B --> D[Leaf A1]
    B --> E[Leaf A2]
    C --> F[Leaf B1]
~~~

For the tree above, pre-order visits `Root, Child A, Leaf A1, Leaf A2, Child B, Leaf B1`; post-order visits `Leaf A1, Leaf A2, Child A, Leaf B1, Child B, Root`; breadth-first visits `Root, Child A, Child B, Leaf A1, Leaf A2, Leaf B1`.

## 5. Visitor and Transformer

Visitor and Transformer are two design patterns commonly used to organize operations on ASTs.

### Visitor: Traversing and Collecting Results

A Visitor typically defines a method for each node kind. It allows adding operations like checking, printing trees, counting elements, or analyzing without placing all logic inside AST classes.

Conceptual example:

~~~java
interface ExprVisitor<R> {
    R visitNumber(NumberExpr expr);
    R visitName(NameExpr expr);
    R visitAdd(AddExpr expr);
}

interface Expr {
    <R> R accept(ExprVisitor<R> visitor);
}
~~~

An evaluation visitor can return `BigDecimal`; a tree-printing visitor can return `String`; a node-counting visitor can return `Integer`.

A Visitor does not necessarily create a new tree. It can simply read structure and return an aggregated result.

### Transformer: Creating New Structures

A Transformer usually returns a new node or tree. Each method takes a node, transforms child nodes, and decides whether to keep the original or create a replacement node.

~~~java
interface ExprTransformer {
    Expr transform(NumberExpr expr);
    Expr transform(NameExpr expr);
    Expr transform(AddExpr expr);
}
~~~

With an immutable AST, the transformer creates new nodes when changes occur. If a subtree is unchanged, it can reuse the old node. This reduces unnecessary allocations and preserves shared structure.

### Comparison

| Criterion | Visitor | Transformer |
|---|---|---|
| Goal | Observe, analyze, or compute results on the tree. | Create a new tree or modify tree structure. |
| Return value | Can be metrics, check results, strings, or void. | Usually the transformed node or tree. |
| Modifies AST | Usually no. | Yes. |
| Example | Counting expressions, checking names, printing trees. | Desugaring, constant folding, lowering. |

Some libraries call both visitors and use return types to express transformations. What matters is that the API contract states clearly whether methods build new structure or merely observe.

## 6. Tree Rewriting Rules

Tree transformations are often expressed using *rewrite rules*. Each rule defines a structural pattern to match and a replacement structure.

For example:

~~~text
Add(Number(a), Number(b))  -> Number(a + b)
Multiply(x, Number(1))      -> x
And(x, Boolean(true))       -> x
Not(Not(x))                 -> x
~~~

The left-hand side is the pattern to match; the right-hand side is the replacement structure. Variables such as `a`, `b`, `x` represent matching nodes or values.

### Pattern Matching

A rule applies only when the current node has a matching structure. For instance, the rule `Add(Number(a), Number(b))` matches only when both direct children of `Add` are numeric literals. It does not match `Add(Name(x), Number(2))`.

Pattern matching can also consider types and metadata. For example, `Multiply(x, Number(1)) -> x` is safe only if `1` is the multiplicative identity of the data type in question and multiplication has no side effects.

### Side Conditions

A rewrite rule may require extra conditions. For instance, adding two money literals can only be merged when they share the same currency:

~~~text
Add(Money(a, USD), Money(b, USD))
    -> Money(a + b, USD)
~~~

If the two values have different currencies, the rule must not apply unless the DSL specifies exchange rate conversion. Side conditions prevent transformations from breaking domain meaning.

### A Rule Can Match at Multiple Locations

In a large tree, a rule can match at the root or any child node. A rewrite strategy must define the order of finding match sites and applying rules. For example, if both `Not(Not(x))` and `Not(Boolean(true))` can be simplified, application order may affect the number of passes required, even if the final result is the same.

## 7. Java Example of AST Transformation

Suppose a DSL supports simple arithmetic expressions. The AST is modeled with immutable types:

~~~java
import java.math.BigDecimal;

sealed interface Expr
    permits NumberExpr, NameExpr, AddExpr, MultiplyExpr {}

record NumberExpr(BigDecimal value) implements Expr {}

record NameExpr(String name) implements Expr {}

record AddExpr(Expr left, Expr right) implements Expr {}

record MultiplyExpr(Expr left, Expr right) implements Expr {}
~~~

### Constant-Folding Transformer

A post-order transformer can transform children first, then handle the parent node:

~~~java
final class ConstantFolder {
    Expr transform(Expr expr) {
        return switch (expr) {
            case NumberExpr number -> number;
            case NameExpr name -> name;
            case AddExpr add -> foldAdd(
                transform(add.left()),
                transform(add.right())
            );
            case MultiplyExpr multiply -> foldMultiply(
                transform(multiply.left()),
                transform(multiply.right())
            );
        };
    }

    private Expr foldAdd(Expr left, Expr right) {
        if (left instanceof NumberExpr a
                && right instanceof NumberExpr b) {
            return new NumberExpr(a.value().add(b.value()));
        }
        if (left == right) {
            return new AddExpr(left, right);
        }
        return new AddExpr(left, right);
    }

    private Expr foldMultiply(Expr left, Expr right) {
        if (left instanceof NumberExpr a
                && right instanceof NumberExpr b) {
            return new NumberExpr(a.value().multiply(b.value()));
        }
        return new MultiplyExpr(left, right);
    }
}
~~~

This is an illustrative example for modern Java supporting pattern matching in `switch`; exact syntax depends on the Java version. In a real implementation, the `left == right` branch is unnecessary for addition in this example and can be omitted; the transformer should retain only logic serving defined rules. When the tree carries source locations or resolved types, that info must also be preserved or recomputed per pass policy.

Input:

~~~text
Add(
    Number(2),
    Multiply(Number(3), Number(4))
)
~~~

Result after post-order constant folding:

~~~text
Number(14)
~~~

The `Multiply` nodes are processed first, creating `Number(12)`. Then the `Add` node receives literals `2` and `12`, producing `Number(14)`.

### Transformer Retaining Unchanged Branches

With an immutable AST, a node can be recreated only when one of its children changed:

~~~java
private Expr transformAdd(AddExpr add) {
    Expr newLeft = transform(add.left());
    Expr newRight = transform(add.right());

    if (newLeft == add.left() && newRight == add.right()) {
        return add;
    }

    return new AddExpr(newLeft, newRight);
}
~~~

This enables sharing unchanged nodes. Reference comparison is suitable only if the transformer returns the exact old object when no change occurred. For models with value-based equality, comparison costs and change-detection strategies should be considered.

## 8. Desugaring: Expanding Shorthand Syntax

Desugaring is transforming a convenient or expressive syntactic construct into a simpler core construct whose semantics the DSL has clearly defined.

### Example: `unless`

The DSL allows:

~~~text
unless order.isCancelled then approveOrder;
~~~

AST before transformation:

~~~text
UnlessRule
├── condition: PropertyCall(order, isCancelled)
└── action: ActionCall(approveOrder)
~~~

AST after desugaring:

~~~text
ConditionalRule
├── condition: Not(PropertyCall(order, isCancelled))
└── action: ActionCall(approveOrder)
~~~

After this pass, checking and execution steps do not need to know `UnlessRule` exists. They only handle `ConditionalRule` and `Not`.

### Example: `between` Syntax

The DSL allows:

~~~text
when age between 18 and 65 then allow;
~~~

Can be expanded to:

~~~text
when age >= 18 and age <= 65 then allow;
~~~

AST after transformation:

~~~text
And
├── GreaterThanOrEqual(Name(age), Number(18))
└── LessThanOrEqual(Name(age), Number(65))
~~~

When expanding, define whether bounds are inclusive, how null values are handled, data types, and boundary cases. The word `between` in a domain can carry different meanings; semantics must never be guessed from the syntax name alone.

### Preserving Provenance of Shorthand Syntax

After desugaring, errors may arise in generated nodes. Tools should keep *source origin* info so error messages point to the original `unless` or `between` statement rather than displaying an internal construct the user never wrote.

## 9. Normalization: Bringing Trees into Canonical Form

Normalization converts equivalent or nearly equivalent representations into a unified form. It simplifies later steps because they do not need to handle multiple variants.

For example, if a DSL allows:

~~~text
order.paid
order.paymentAccepted
order.payment.status == ACCEPTED
~~~

and all three are defined with the same meaning, normalization can bring them into a canonical expression such as:

~~~text
PaymentAccepted(order)
~~~

Or normalize into a `PaymentStatusCheck` node with an explicit reference to the order.

### Common Forms of Normalization

- Normalizing alias names into canonical identifiers.
- Normalizing conditional expressions into a consistent structural form.
- Normalizing measurement units or literals per domain conventions.
- Normalizing list structures and declaration order when order has no meaning.
- Expanding abbreviated syntax.
- Normalizing name references into symbol IDs or resolved objects.

### Not Every Similar Spelling Is Equivalent

For instance, `a + b` and `b + a` may be equivalent in ordinary arithmetic, yet not necessarily equivalent for types with overloaded addition, strings, floating-point numbers, or operations with side effects. Normalization should only apply when DSL semantics guarantee the transformation is valid.

## 10. Constant Folding and Simplification

Constant folding pre-computes expressions depending solely on constant values. Simplification applies identities to reduce structure.

### Constant Folding

For example:

~~~text
2 + 3 * 4
~~~

Initial AST:

~~~text
Add(Number(2), Multiply(Number(3), Number(4)))
~~~

After folding:

~~~text
Number(14)
~~~

### Simplifying Logical Expressions

Some basic logical rules:

~~~text
And(x, true)       -> x
And(x, false)      -> false
Or(x, false)       -> x
Or(x, true)        -> true
Not(Not(x))        -> x
If(true, a, b)     -> a
If(false, a, b)    -> b
~~~

These rules are safe only when DSL logic has two-valued Boolean semantics and evaluating expressions causes no side effects. If the DSL has `unknown`, `null`, three-valued logic, or observable short-circuiting, rules must be adjusted.

### Transformations That Can Alter Behavior If Applied Carelessly

Consider:

~~~text
checkA() and checkB()
~~~

If `and` uses short-circuiting, `checkB()` is called only when `checkA()` returns true. Reordering to `checkB() and checkA()` can alter side effects or exceptions. Thus, commutativity of logic does not apply automatically to every DSL expression.

Similarly, `x * 0 -> 0` can be unsafe if `x` can raise an error upon evaluation or has side effects. Evaluation semantics and expression kinds must be determined before applying optimization rules.

## 11. Lowering: Converting High-Level Constructs to Low-Level Ones

Lowering is transforming a tree from an expressive abstract model into a model with simpler structure closer to execution or the target platform.

High-level DSL example:

~~~text
reserveInventory for order;
~~~

High-level AST:

~~~text
ReserveInventory(order)
~~~

AST after lowering might consist of:

~~~text
Sequence
├── ReadAvailableQuantity(order.items)
├── CompareAvailableWithRequested
├── Conditional
│   ├── condition: EnoughInventory
│   ├── then: CallInventoryService.reserve(order)
│   └── else: RaiseDomainError(InsufficientInventory)
└── RecordReservationResult
~~~

At the high level, the user only declares the goal of reserving inventory. At the low level, the model expresses check steps, service calls, error handling, and recording results.

### Benefits of Lowering

- Reduces the number of specialized constructs backends must support.
- Decouples the business model from the execution platform.
- Allows multiple backends to share the frontend and high-level passes.
- Creates opportunities to validate constraints before code generation.
- Makes side effects, control flow, and data passing explicit.

### Multiple IR Layers

A system can use multiple *Intermediate Representations (IRs)*:

~~~mermaid
flowchart LR
    A[High-level AST] --> B[Normalized AST]
    B --> C[Domain IR]
    C --> D[Control-flow IR]
    D --> E[Java / SQL / Workflow backend]
~~~

Each IR should have a clear purpose and set of supported constructs. Do not create too many layers if they bring no benefits in validation, reuse, or code generation.

## 12. Common Optimization Transformations

Once a program has been validated and lowered to an appropriate level, tools can apply optimizations. Several common compiler techniques can also be useful for DSLs.

### Dead-Code Elimination

Removes constructs that cannot execute or cannot affect results under DSL semantics.

For example:

~~~text
if false then approveOrder;
~~~

can be replaced with an empty construct if the condition is constant and evaluating it has no side effects.

### Common Subexpression Elimination

If the same expression is computed multiple times and the computation is *pure*, tools can compute it once and reuse the result.

~~~text
if order.total > threshold and order.total > minimum then ...
~~~

The two accesses to `order.total` can be shared if data does not change between evaluations and access has no side effects. In DSLs with mutable state or dynamic data access, this condition must be proven.

### Inlining

A call to a rule or macro can be replaced with its body. Inlining reduces call overhead or enables further optimizations, yet can enlarge the tree and complicate source info.

### Loop Unrolling

For loops with a small, statically known iteration count, tools can replace the loop with copies of the loop body. This can help backends, yet increases code size and must preserve side-effect ordering.

### Strength Reduction

Replaces an expensive operation with a simpler operation under suitable conditions. For example, multiplying by a power of two can be converted to a bit shift in certain integer types and backends. For business DSLs, apply only when type models and arithmetic semantics guarantee equivalence.

## 13. Designing a Multi-Pass Pipeline

A DSL compiler or interpreter usually organizes transformations into distinct **passes**. Each pass has clear inputs, outputs, and applicability conditions.

Example pipeline:

~~~mermaid
flowchart TD
    A[Source DSL] --> B[Lexer and Parser]
    B --> C[Raw AST]
    C --> D[Desugaring]
    D --> E[Normalized AST]
    E --> F[Name resolution and type checking]
    F --> G[Resolved AST]
    G --> H[Domain rule validation]
    H --> I[Lowering]
    I --> J[IR]
    J --> K[Optimization passes]
    K --> L[Code generation or Interpreter]
~~~

Exact ordering depends on the DSL. For instance, some shorthand syntaxes need type info to expand accurately; in that case, desugaring may need to happen after partial semantic analysis. A pipeline is not a fixed recipe for every language.

### Contract of a Pass

A pass should specify:

- Input tree kind accepted by the pass.
- Output tree kind and guaranteed invariants.
- Which node kinds the pass may create, delete, or modify.
- Whether the pass needs symbol tables, types, or metadata.
- Whether the pass can emit diagnostics.
- How the pass preserves source spans or origins.
- How the pass can fail and report errors.

For instance, `DesugaringPass` can guarantee its output contains no `UnlessRule` or `BetweenExpr`, while `TypeCheckingPass` can guarantee every expression is typed or has a corresponding diagnostic.

### Preconditions and Postconditions

Do not run a pass on a tree that does not yet satisfy its assumed preconditions. For example, an arithmetic optimization pass needs operand types; if types are not yet resolved, the transformation can pick the wrong rule.

Different tree states can be modeled with distinct types, such as `ParsedAst`, `ResolvedAst`, `TypedAst`, and `LoweredIr`. This lets the compiler catch out-of-order pass invocations at compile time if the implementation language supports suitable types.

## 14. Pass Ordering and Interactions Between Transformations

Pass ordering can affect correctness and efficiency.

For example, if a normalization pass turns `order.paid` into `PaymentAccepted(order)`, the type-checking pass may only need to handle the canonical form. Conversely, if normalization needs to know the type of `order`, name and type checking must run first.

Questions to ask:

- Which pass creates the node kinds handled by the next pass?
- Which pass needs the symbol table or type info?
- Which pass might strip source info still needed by a later pass?
- Which pass might produce new structures requiring re-validation?
- Can two passes be swapped while preserving the same result?
- Does any pass need to iterate until no changes remain?

### Dependencies Between Passes

Dependencies can be described as a directed graph. If `TypeCheck` needs an AST already processed by `NameResolution`, the dependency edge is `NameResolution -> TypeCheck`. The pipeline must respect a topological ordering of this graph.

Do not order passes solely by name or implementation convenience. Ordering must derive from their preconditions and postconditions.

### Re-running Passes

Some passes only need to run once. Some rewrites can expose opportunities for other rules to apply, requiring iteration until the tree stabilizes. If iterating, clear termination conditions and safety limits are needed.

## 15. Fixed Points and Rewriting Systems

A transformation can be applied repeatedly until no rule modifies the tree further. The resulting state is called the **fixed point** of the transformation.

For example, an expression simplifier:

~~~text
Add(Number(0), x) -> x
Multiply(Number(1), x) -> x
Not(Not(x)) -> x
~~~

One pass of transformation can uncover simplification opportunities at a parent or child node. Tools can keep running until the tree stops changing.

### Termination Conditions

Iteration can stop when:

- The pass produces no changes.
- The new tree structure equals the old tree structure under the chosen equality check.
- No rules match anymore.
- An iteration limit or time budget is reached.

An iteration limit is a safeguard when a rewrite system does not guarantee convergence. If the limit is hit, the tool must report the appropriate status rather than pretending full normalization completed.

### Risk of Infinite Loops

If there are two rules:

~~~text
Add(x, 0) -> x
x -> Add(x, 0)
~~~

then the system can oscillate back and forth endlessly. The second rule is overly broad and breaks termination.

To prevent loops:

- Direct rewrites strictly toward a normal form of reduced complexity.
- Define rule priority ordering and scope.
- Check whether the tree actually changed before iterating.
- Use iteration limits or cycle detection in complex systems.
- Test groups of rules likely to interact.

### Termination and Confluence

Two important theoretical properties of rewrite systems are:

- **Termination:** every sequence of rule applications terminates.
- **Confluence:** if a structure can be transformed along multiple different paths, those paths can converge to the same result form (after subsequent rewrite steps).

If a system has both termination and confluence, the achieved normal form usually does not depend on rule application order. In practice, not every DSL needs formal proofs of both properties, yet one must understand the risks when multiple rules overlap or conflict.

## 16. Preserving Semantics During Transformations

A correct transformation must preserve observable program behavior per DSL semantics, unless the goal of the pass is to change behavior according to an approved specification.

### Semantic Preservation

Two trees are considered semantically equivalent if they produce the same observable results in every context permitted by the DSL. "Result" is not only the final value; it can include:

- Order of side effects.
- Emitted events.
- Updated domain state.
- Exceptions or business errors.
- Access permissions and audit behavior.
- Interactions with external systems.

For example, transforming:

~~~text
logOrder();
approveOrder();
~~~

into:

~~~text
approveOrder();
logOrder();
~~~

might keep the final order state yet alter the order of logging and approval. If logs are used for auditing or approval can fail, the two programs are not equivalent.

### Assumptions to Clarify

Before applying a rule, determine:

- Is the expression pure or does it have side effects?
- Is evaluation short-circuiting?
- Can values be null or unknown?
- Can operations throw errors?
- Can data change between two reads?
- Are there event-ordering or transaction constraints?
- Do data types have specific rounding, overflow, or unit rules?

These assumptions determine which transformations are safe.

### Example with Arithmetic and Domain Types

For unbounded integers, `x + 0 -> x` is usually valid. For integer types with overflow, the operation may still be equivalent depending on overflow rules. For a `Money` type, addition may require matching currencies. For `Duration`, addition may have special timezone or work-calendar rules. General arithmetic laws must not be applied if the DSL defines different domain operations.

## 17. Tree Invariants Before and After Transformation

Each tree model usually has structural invariants. Passes must preserve those invariants or convert the tree into a new model with its own invariants.

Example for a policy AST:

- Each `Rule` must have exactly one condition and one action.
- Conditions must return boolean after type checking.
- Every `Reference` must point to a valid declaration or domain component.
- Each `Policy` has a valid name and list of rules.
- No `UnlessRule` nodes remain after desugaring.
- No unfolded constant expressions remain if the constant-folding pass guarantees handling its full supported scope.

Pass contracts can be described in a table:

| Pass | Preconditions | Output invariants |
|---|---|---|
| Desugaring | Valid parsed AST, expanded syntaxes recognized. | No shorthand syntax within pass scope remains. |
| Name resolution | Declarations and scopes built. | Valid references are linked to symbols. |
| Type checking | Names and domain types can be looked up. | Expressions are typed or have diagnostics. |
| Normalization | AST has enough info required for normalization rules. | Structures in pass scope are in canonical form. |
| Lowering | High-level AST passed required checks. | Only constructs supported by target IR remain. |
| Code generation | Valid IR and fully lowered. | Target code complies with backend contract. |

If a pass produces an AST violating invariants, bugs may surface only in a later pass and become hard to trace. Assertions or internal validators can be used in development environments to catch them early.

## 18. Immutable vs. Mutable ASTs

There are two common ways to organize trees.

### Mutable AST

A mutable AST allows modifying node attributes or child lists directly. This can be simple and efficient in some compilers, yet easily creates invalid intermediate states if multiple passes access it or a transformation fails halfway.

For example:

~~~java
class AddNode {
    Expr left;
    Expr right;
}

add.left = new NumberNode(5);
~~~

Direct mutation can cause other references to the same node to observe the new result. This must be controlled if the tree is shared.

### Immutable AST

An immutable AST forbids modifying nodes after creation. Transformers create new nodes when changes are needed and can reuse unchanged branches.

~~~java
record AddNode(Expr left, Expr right) implements Expr {}

Expr rewritten = new AddNode(newLeft, newRight);
~~~

Advantages:

- Easy to reason about because nodes do not change after creation.
- Structure can be shared across tree versions.
- Reduces bugs from partial updates.
- Suits parallel processing if auxiliary data is also thread-safe.

The cost is allocating new nodes on change. Structural sharing helps reduce cost by retaining unchanged branches.

### Which to Choose?

Mutable ASTs can suit traditional compilers needing tight performance and memory control. Immutable ASTs typically suit analysis libraries, IDE tools, concurrent processing, and pipelines needing to store multiple tree versions. Hybrid designs are possible: immutable input AST, mutable internal IR inside an optimization pass, then emitting an immutable model at the boundary.

## 19. Source Locations and Provenance After Transformation

Tree transformations can create nodes that do not appear directly in the original text. Without retaining source links, errors in later stages are hard to explain to users.

### Inheriting Spans

When a node is replaced by an equivalent node, the new node can inherit the old node's span. For instance, `UnlessRule` is replaced by `ConditionalRule`; the entire new structure can carry the span of the original `unless` statement.

### Spans of Synthesized Nodes

A shorthand syntax can generate multiple new nodes. These nodes can all reference the span of the original syntax or keep distinct origins to differentiate them.

### Provenance of Generated Code

When lowering produces service-call or condition-check nodes, they can carry metadata linking back to the original DSL action. The code generator can use that metadata to build a source map.

### Do Not Assign Fake Locations

If a node is created entirely by optimization and corresponds to no concrete source snippet, do not arbitrarily assign the start of the file. One can use the parent node's origin, mark it generated, or store multiple related origins.

## 20. Tree Transformations and Symbol Tables

Some transformations need to know which declaration an identifier references. In that case, the AST is usually linked with a **symbol table** or resolved semantic model.

For example:

~~~text
let threshold = 100;
when order.total > threshold then approveOrder;
~~~

The name `threshold` must be resolved to a concrete declaration. If a constant-inlining transformer replaces the reference with literal `100`, it can do so only when knowing that declaration is immutable and its value does not change.

### Avoid Text-Based Name Replacement

Names should not be transformed simply by string find-and-replace. Two identically spelled identifiers can belong to different scopes. A rename or inline operation must rely on symbol identity and scope, not merely on lexemes.

### Capture and Name Scoping

When transforming constructs with bindings, such as lambdas, `let` expressions, or macros, avoid changing how names bind. If a variable is brought into a scope containing an existing variable of the same name, variable capture can occur.

For example:

~~~text
let x = 10 in
    map(items, item -> item.price + x)
~~~

If inlining or moving the expression into a scope with a different `x` variable, the reference can change meaning. Transformers must use symbol IDs, alpha renaming, or capture-avoiding substitution when needed.

## 21. Distinguishing Syntactic Transformations from Domain Model Transformations

In a DSL, not every tree change is a syntactic transformation. Some operations alter representational structure; others alter the domain model or business content.

- **Syntactic transformation:** turning `unless` into `if not`, or normalizing expression syntax.
- **Model transformation:** adding a state, relationship, or attribute to the domain model.
- **Semantic transformation:** changing how a construct is interpreted or executed.
- **Implementation transformation:** lowering domain nodes into API calls or backend structures.

For example, changing `PaymentAccepted` to `PaymentSettled` is a mere rename only if both terms are defined identically. If `settled` means payment has completed reconciliation while `accepted` means only that the payment gateway accepted the transaction, that is a business semantic change. It cannot be treated as a simple tree rename.

## 22. Testing Tree Transformations

A pass must be tested for both output structure and semantics. Checking only that the pass throws no exceptions is insufficient.

### Input–Output Example Tests

Given a specific input AST, check that the post-transformation AST has the expected structure.

~~~text
Input:
Add(Number(2), Number(3))

Expected:
Number(5)
~~~

### Non-Applicability Tests

Provide constructs not matching rules and verify the transformer leaves the tree unchanged or transforms only valid subtrees.

~~~text
Input:
Add(Name(x), Number(3))

Expected:
Add(Name(x), Number(3))
~~~

### Semantic Equivalence Tests

With sample inputs, execute the program before and after transformation in the same context and compare observable results. For DSLs with side effects, compare event ordering, errors, and state mutations too.

### Stability Tests

If a pass is expected to be idempotent, applying it twice must produce a result equivalent to applying it once:

~~~text
T(T(tree)) == T(tree)
~~~

### Property-Based Tests

Generate many random trees conforming to the metamodel, apply the pass, and check properties such as:

- The output tree remains valid per the metamodel.
- None of the node kinds the pass promises to eliminate remain.
- Spans are valid or have specified origins.
- No references are lost or point to invalid symbols.
- Behavior is preserved across executable cases.

### Regression Tests

Store representative DSL programs and expected AST/IR outputs. When changing rules or passes, re-run the suite to catch unintended diffs.

## 23. Profiling and Debugging Transformation Pipelines

When a program yields the wrong result, one must know which pass produced the faulty structure. Debugging can be supported by:

- Saving or printing the tree after each pass in debug mode.
- Logging pass name, execution time, and count of modified nodes.
- Attaching IDs or origins to important nodes.
- Generating diffs between ASTs before and after transformation.
- Allowing individual passes to be toggled off to isolate causes.
- Storing diagnostics of each pass along with source spans.

Log example:

~~~text
Pass: Desugaring
  Nodes visited: 124
  Nodes replaced: 3
  Output contains UnlessRule: false

Pass: ConstantFolding
  Nodes visited: 121
  Expressions folded: 8
  Output contains constant arithmetic: 0
~~~

Numbers are illustrative. Metrics help identify passes that are too slow, ineffective, or allocating too many new nodes.

## 24. Performance and Scalability

For large ASTs, how trees are traversed and built significantly impacts performance.

### Complexity

A single traversal across an entire tree usually has complexity O(n), where `n` is the number of nodes. If every node creates a deep copy of its entire subtree, total cost can be much higher. Recreate only affected branches and reuse the rest whenever possible.

### Avoiding Unnecessary Repeated Traversals

If multiple passes only gather similar info, they can be combined into one analysis pass. However, do not merge passes with different dependencies or goals merely to reduce pass counts; clarity and testability also matter.

### Structural Sharing

With immutable trees, unchanged branches can be shared between the old tree and the new tree. This saves memory and is helpful when an IDE needs to keep multiple AST versions.

### Avoiding Excessive Recursion Depth

A DSL allowing deeply nested expressions can overflow the stack if transformers use recursion. Use an explicit stack or bound input depth. If a DSL accepts untrusted programs, consider resource limits and how extremely large trees are handled.

## 25. Comprehensive Example: Transforming an Order Policy

Suppose a DSL allows describing:

~~~text
policy OrderPolicy {
    unless order.isCancelled then
        when order.payment.status == ACCEPTED
             and order.items.count > 0
        then approveOrder;
}
~~~

A pipeline might perform:

1. The parser creates an AST with `Policy`, `UnlessRule`, `ConditionalRule`, `And`, `Equal`, `PropertyAccess`, and `ActionCall`.
2. Desugaring converts `UnlessRule` into `ConditionalRule` with a `Not(...)` condition.
3. Normalization resolves alias `ACCEPTED` to the resolved enum symbol.
4. Name resolution binds `order`, properties, and `approveOrder` to corresponding definitions.
5. Type checking verifies condition expressions return boolean and actions fit context.
6. Domain validation checks whether the policy satisfies order-approval rules.
7. Lowering translates `approveOrder` into concrete check and state-update steps.
8. Optimization can simplify expressions or eliminate redundant constructs if conditions permit.
9. The backend generates code or the interpreter executes the IR.

Diagram:

~~~mermaid
flowchart TD
    A[AST with UnlessRule] --> B[Desugaring]
    B --> C[AST with only ConditionalRule]
    C --> D[Resolve names and types]
    D --> E[Typed AST]
    E --> F[Domain validation]
    F --> G[Lowering]
    G --> H[Order workflow IR]
    H --> I[Optimization]
    I --> J[Interpreter or Code Generator]
~~~

Each pass must preserve source info so if an error arises during type checking, lowering, or execution, tools can still guide users back to the original DSL statement. Simultaneously, each pass must preserve output invariants so the next step can rely on a clear contract.

## 26. Common Design Mistakes

**Using one pass for too many jobs.** A single pass that desugars, type-checks, optimizes, and generates code makes isolating bugs and testing hard. Separate by goal and contract.

**Not defining traversal order.** Transforming parent nodes before or after child nodes can yield different results. Pick pre-order, post-order, or another strategy as required.

**Applying overly broad rewrite rules.** A generic rule may match cases with side effects or special data types. Add side conditions based on types and semantics.

**Failing to control pass iteration.** Rules can loop or fail to converge. Add termination conditions, limits, and tests for rule interactions.

**Losing source spans.** The new tree loses links to original text, making error messages and debugging hard to use.

**Transforming identifiers by string.** Renaming or inlining solely by textual names can replace references in other scopes by mistake. Use symbol identity and understand scope.

**Failing to preserve side effects.** Reordering conditions or actions can change the order of events, exceptions, and domain state.

**Optimizing before knowing types.** Arithmetic or logical transformations can be wrong when types have special rules. Run after steps providing required info.

**Creating too many tree copies.** Deep-copying on every pass increases time and memory. Consider immutable ASTs with structural sharing or controlled updates.

**Not verifying output invariants.** A pass can produce an invalid AST whose error surfaces only in the backend. Use validators or assertions during development.

## 27. Workflow for Designing a Tree Transformation

Before implementing a pass, define:

1. **Goal:** which problem must be solved — normalization, syntax expansion, optimization, or lowering?
2. **Node scope:** which node kinds may be read, replaced, created, or deleted?
3. **Preconditions:** does it need a parsed AST, resolved names, attached types, or domain-rule validation?
4. **Rewrite rules:** which patterns are matched and what structures replace them?
5. **Side conditions:** which types, side effects, permissions, or data must be verified?
6. **Traversal strategy:** pre-order, post-order, breadth-first, or selective?
7. **Iteration policy:** single run or fixed point? What is the stopping condition?
8. **Output invariants:** which constructs must remain or be gone after the pass?
9. **Provenance:** how are spans, symbol references, and metadata preserved or created?
10. **Testing:** are there valid, invalid, boundary, side-effect, and semantic equivalence tests?
11. **Performance:** what are complexity, traversal count, allocations, and depth limits?

A well-designed pass can be understood and tested independently. When multiple passes exist, clear contracts let teams compose them into a pipeline without relying on implicit assumptions.

## 28. Deliverables Needed After Designing Tree Transformations

A tree transformation design for a DSL usually needs the following deliverables:

- **Pass specifications:** goals, inputs, outputs, and dependency ordering.
- **Rewrite rule set:** matching patterns, replacement structures, and applicability conditions.
- **Traversal strategy:** parent/child processing rules and how newly created nodes are handled.
- **Stage invariants:** permitted constructs and constructs that must be eliminated.
- **Semantic preservation policy:** conditions ensuring results and side effects do not change.
- **Source origin policy:** how source locations, references, and origins of generated nodes are kept.
- **Test suite:** before/after AST examples, edge tests, idempotence tests, and semantic tests.
- **Observability tools:** ability to print trees, diff trees, and record per-pass statistics.

Tree transformation is the bridge between the structure a user writes and a representation the DSL can validate, optimize, or execute. When rewrite rules, traversal order, invariants, and semantic preservation requirements are clearly defined, the pipeline can scale while remaining easy to understand and control.
