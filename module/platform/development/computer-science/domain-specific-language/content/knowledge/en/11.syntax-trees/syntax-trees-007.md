# Immutable ASTs in DSLs

An **Abstract Syntax Tree (AST)** is a tree representation of a program's structure after parsing. Each node in the tree represents a meaningful element such as a literal, operation, function call, declaration, or statement. In a DSL, the AST is the bridge between the text a user writes and the steps of semantic checking, interpretation, or compilation.

An **immutable AST** is a syntax tree whose nodes and constituent data cannot be modified after creation. When the program needs to be changed, the processor creates a new tree or part of a new tree. Unchanged branches can be shared with the old tree.

For example, the AST of the expression:

```text
price * quantity + shipping
```

can be represented as follows:

```text
             Add
            /   \
      Multiply  Identifier
       /    \    "shipping"
  Identifier Number
    "price"   "quantity"
```

If we want to replace `quantity` with `itemCount`, an immutable AST does not modify the existing Identifier node. It creates a new Identifier node and new parent nodes along the path to the root. The original tree remains intact.

This organization makes the AST easy to share across multiple processing steps, safer when multiple tasks read concurrently, favorable for caching, and supportive of comparing program versions. However, immutability is only meaningful when data inside nodes is also protected; a record with a `final` field holding a mutable list does not yet form a truly immutable AST.

## 1. What Is an AST and Where Does It Fit in a DSL?

When a user writes a DSL, the initial input is usually text. The processor passes the text through steps:

1. **Lexical analysis:** recognizes tokens such as keywords, identifiers, numbers, strings, and operators.
2. **Parsing:** combines tokens according to the grammar to create a parse tree or AST.
3. **Semantic analysis:** checks names, data types, scopes, and domain rules.
4. **Transformation:** normalizes or converts the AST into a more suitable form.
5. **Interpretation or code generation:** executes directly or generates target code.

An AST typically omits formatting details unnecessary for processing, such as certain delimiters or whitespace. It retains the structure important to program meaning.

For example, the expression `a + b * c` is represented with an Add node at the root and a Multiply node on the right branch if multiplication has higher precedence than addition. The AST expresses the grouping determined by the grammar and precedence.

### Parse Tree and AST

A parse tree shows the derivation process per the grammar and usually retains many intermediate nodes. An AST focuses on meaningful structure for later steps.

| Characteristic | Parse tree | AST |
|---|---|---|
| Goal | Show structure according to the grammar | Show abstract structure of the program |
| Intermediate nodes | Usually retains non-terminals | Usually drops nodes unnecessary for semantics |
| Punctuation details | May retain extensive detail | Usually keeps only essential parts |
| Usage | Parsing verification, diagnostics, tooling | Type checking, transformation, interpretation, compilation |

An AST does not necessarily drop all punctuation or source details. A formatter, refactoring tool, or IDE can additionally keep tokens, comments, and source spans. What matters is distinguishing semantic structure from metadata serving tools.

## 2. What Does Immutability Mean?

An immutable object is an object whose observable state does not change after creation. When an operation needs to produce a different state, it returns a new object.

For an AST, this means:

- Not changing the node kind after creation.
- Not changing a node's operator.
- Not mutating child lists in place.
- Not editing identifier names, literals, or node attributes.
- Not letting an external mutable reference alter data inside the tree.
- Not allowing metadata affecting structure to change unexpectedly.

For example, suppose there is an addition node:

```text
Add(
    left = Number(2),
    right = Number(3)
)
```

If we want to change the number 3 to 5, the result is a new Add node:

```text
Add(
    left = Number(2),
    right = Number(5)
)
```

The old Add node and old child nodes still exist with their original values. They can continue to be used in another analysis or retained as a previous version of the expression.

### Shallow Immutability and Deep Immutability

**Shallow immutability** protects only outer-layer references or fields. Referenced objects can still be mutated.

**Deep immutability** guarantees that all data observable from the AST cannot be modified through any reference.

Java example:

```java
final class UnsafeNode {
    private final List<Node> children;

    UnsafeNode(List<Node> children) {
        this.children = children;
    }

    List<Node> children() {
        return children;
    }
}
```

The `children` field cannot be reassigned after initialization, yet the list can still be modified by whoever holds the original reference or receives the list via the accessor. Therefore, this class is only shallowly immutable.

A safer approach is copying and exposing an unmodifiable list:

```java
final class SaferNode {
    private final List<Node> children;

    SaferNode(List<Node> children) {
        this.children = List.copyOf(children);
    }

    List<Node> children() {
        return children;
    }
}
```

This snippet assumes `Node` elements are also immutable. `List.copyOf` protects the list structure, yet does not automatically make objects inside the list immutable. To achieve deep immutability, each node and all nested data must also follow this principle.

## 3. Why Are Immutable ASTs Useful?

### Safe to Share

Multiple components can read one AST concurrently without worrying that one component mutating the tree will alter another component's results. The parser, validator, formatter, and compiler can work on the same version.

### Easier Concurrency

When data does not change, multiple threads can read the same tree without locks just to protect AST structure. This does not automatically make all runtime operations safe, yet it eliminates a common source of race conditions.

### More Reliable Caching

Analysis or computation results can be cached based on AST structure. If the tree cannot change after the cache is populated, cache keys are not invalidated by a node being silently mutated.

### Easy Version Comparison

When a transformation returns a new tree, the old tree can be retained. Tools can compare two versions, generate diffs, support undo/redo, or explain changes.

### Easy to Test

A transformation function that takes an AST and returns a new AST can be tested in input/output style. There is no need to set up and restore shared mutable state.

### Limiting Side Effects

Processing steps cannot silently alter the tree produced by a previous step. Data flow is clearer: each step takes a value and produces a new value.

## 4. Designing an Immutable Node Model

An AST is usually built from a set of node types with clear relationships. For an expression DSL, they can be divided into:

- **Literal:** numbers, strings, Booleans, dates.
- **Name or Identifier:** references to variables, fields, or objects.
- **Unary expression:** expressions with a unary operator.
- **Binary expression:** expressions with a binary operator.
- **Call expression:** function calls or domain operations.
- **Member access:** accessing properties or members.
- **Collection expression:** lists, maps, or sets.
- **Declaration:** declarations of variables, functions, rules, or configurations.
- **Statement:** actions or control structures if the DSL has statements.

A good design uses distinct types for different node forms rather than one generic class with many optional fields. If a BinaryExpr node always needs operator, left, and right, the model should explicitly represent these three components.

### Example with Java Records

Java records provide concise syntax for data objects. Combining a sealed interface and records, we can represent a small AST:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

sealed interface Expr
    permits NumberExpr, NameExpr, UnaryExpr,
            BinaryExpr, CallExpr {
}

record NumberExpr(BigDecimal value) implements Expr {
    NumberExpr {
        Objects.requireNonNull(value);
    }
}

record NameExpr(String name) implements Expr {
    NameExpr {
        Objects.requireNonNull(name);
        if (name.isBlank()) {
            throw new IllegalArgumentException("name is blank");
        }
    }
}

record UnaryExpr(String operator, Expr operand) implements Expr {
    UnaryExpr {
        Objects.requireNonNull(operator);
        Objects.requireNonNull(operand);
    }
}

record BinaryExpr(
    String operator,
    Expr left,
    Expr right
) implements Expr {
    BinaryExpr {
        Objects.requireNonNull(operator);
        Objects.requireNonNull(left);
        Objects.requireNonNull(right);
    }
}

record CallExpr(String function, List<Expr> arguments)
    implements Expr {
    CallExpr {
        Objects.requireNonNull(function);
        arguments = List.copyOf(arguments);
    }
}
```

In this model:

- Records hold immutable data and automatically provide accessors.
- The sealed interface restricts the set of expression types that may implement it.
- Child references are null-checked upon node creation.
- The arguments list is copied into an unmodifiable list.
- Child nodes are Expr and are also designed to be immutable.

Records only provide immutability at the record-field level. If a field is a mutable object, the record can still observe internal mutations of that object. Therefore, data types used inside the AST must also be chosen or protected appropriately.

### Why Use Specific Node Types?

A generic class such as:

```java
class Node {
    String kind;
    String operator;
    String name;
    Object value;
    List<Node> children;
}
```

can hold many invalid combinations: a Number node might have no value, a Call node might lack a function name, or a Name node might contain unnecessary children. Specific node types help shift many bugs from runtime to compile time or initialization time.

## 5. Ensuring Deep Immutability

Merely declaring `final` fields is not enough. One must examine the entire path from the AST to the data it references.

### 5.1. Defensive Copy

When receiving a collection from outside, make a copy before storing:

```java
record ListExpr(List<Expr> elements) implements Expr {
    ListExpr {
        elements = List.copyOf(elements);
    }
}
```

After creation, callers cannot add or remove elements in the returned list. Copying also prevents changes to the original collection from affecting the AST.

### 5.2. Use Immutable Value Types

Prefer immutable value types such as:

- String.
- BigDecimal and appropriate immutable numeric types.
- Enum.
- Records containing only immutable data.
- Immutable collections or unmodifiable copies.

Avoid directly storing mutable objects such as StringBuilder, mutable Date, writable arrays, or modifiable collections without a protective layer.

### 5.3. Do Not Expose Mutable References

Accessors should not return internal arrays or mutable collections. If array data must be stored, copy on input and on output. For binary data, an immutable wrapper or read-only API can be used.

### 5.4. Validate Values Upon Creation

Constructors or factories should check node invariants. For instance, operators must belong to the supported set, argument lists must not contain null, and identifier names must not be blank.

Validating at creation keeps the AST constantly valid with respect to invariants a node type can guarantee on its own. Program-wide rules, such as whether a variable name is declared, still require semantic analysis.

### 5.5. Distinguish Structural Invariants from Semantic Invariants

An AST can be structurally immutable yet not semantically validated. For example, NameExpr("unknown") is a data-valid immutable node, yet it may reference a name that does not exist in the domain model.

Stages can be represented by different types:

```text
ParsedAst -> ResolvedAst -> TypedAst -> ExecutablePlan
```

Each stage produces a new model. ParsedAst retains raw names; ResolvedAst links names to symbols; TypedAst adds determined types; ExecutablePlan contains a structure ready for execution or compilation.

## 6. Creating Immutable ASTs

An AST can be created directly in the parser, via factories, or via builders. The choice depends on node complexity and how internal callers construct trees.

### 6.1. Constructors or Record Constructors

For small nodes, constructors are straightforward:

```java
Expr expression = new BinaryExpr(
    "+",
    new NumberExpr(new BigDecimal("2")),
    new NumberExpr(new BigDecimal("3"))
);
```

After creation, expression cannot be modified. To change an operand, a new BinaryExpr must be created.

### 6.2. Factory Methods

Factories can centralize node creation rules, normalize operator names, or check conditions:

```java
final class Exprs {
    private Exprs() {}

    static Expr add(Expr left, Expr right) {
        return new BinaryExpr("+", left, right);
    }

    static Expr multiply(Expr left, Expr right) {
        return new BinaryExpr("*", left, right);
    }
}
```

Factories spare the parser and transformations from repeating node-creation details. They are also a suitable place to enforce shared invariants.

### 6.3. Builders

Builders are useful when nodes have many optional attributes or complex structure. However, a builder is only a construction tool; the created object still needs to be immutable.

A good builder:

- Only allows mutating temporary state during the build phase.
- Checks required fields when build is called.
- Copies input collections.
- Returns an immutable node.
- Retains no mutable references that could affect the node after build.

The builder and the node should not share a mutable collection. After build, modifying the builder must not alter the created AST.


## 7. Modifying an AST by Creating a New Tree

With a mutable AST, a transformation can modify a node directly. With an immutable AST, a transformation returns a new node when changes are needed.

For example, to replace the name `quantity` with `itemCount`:

```java
Expr renameQuantity(Expr expr) {
    if (expr instanceof NameExpr name) {
        if (name.name().equals("quantity")) {
            return new NameExpr("itemCount");
        }
        return name;
    }

    if (expr instanceof BinaryExpr binary) {
        Expr newLeft = renameQuantity(binary.left());
        Expr newRight = renameQuantity(binary.right());

        if (newLeft == binary.left()
                && newRight == binary.right()) {
            return binary;
        }

        return new BinaryExpr(
            binary.operator(),
            newLeft,
            newRight
        );
    }

    return expr;
}
```

This is a condensed example for NameExpr and BinaryExpr; a complete implementation needs to handle every node kind. The function does not modify the input tree. If a node needs no change, it returns that exact node. If a branch changes, it creates a new parent node pointing to the new branch.

### Pure Transformations

A pure transformation has the following characteristics:

- The result depends solely on explicit inputs and parameters.
- Does not mutate the input AST.
- Does not modify external variables or state.
- Same input and same parameters produce equivalent results.
- Does not rely on time, environment, or global state unless passed explicitly.

Purity makes transformations easy to test, cache, and compose into pipelines.

For example:

```text
parsedAst
    -> resolveNames
    -> inferTypes
    -> simplifyExpressions
    -> lowerToIntermediateForm
```

Each step receives a tree and returns a new tree or model. Steps do not need to share mutable state to coordinate.

## 8. Structural Sharing

If every transformation copied the entire tree, memory and time costs could be large. Immutable ASTs are often combined with **structural sharing**: the new tree recreates only nodes along the changed path, while unchanged branches are shared with the old tree.

For example, initial tree:

```text
             Add
            /   \
      Multiply   Name("tax")
       /    \
 Name("price") Number(2)
```

When changing `Number(2)` to `Number(3)`, the new tree can:

- Create a new Number(3).
- Create a new Multiply pointing to the old Name("price") and new Number(3).
- Create a new Add pointing to the new Multiply and old Name("tax").

Name("price") and Name("tax") are shared because they did not change. The old tree still references the old Multiply and Number(2).

### Illustration of Two Versions

```text
Old tree:
          Add(old)
          /      \
    Multiply(old) Name("tax")
       /      \
 Name("price") Number(2)

New tree:
          Add(new)
          /      \
    Multiply(new) Name("tax")
       /      \
 Name("price") Number(3)

The Name("price") and Name("tax") nodes are shared.
```

Structural sharing makes transformations on large trees more economical than deep-copying every node. Cost is typically proportional to the number of nodes on the changed path, plus collection data that must be copied.

### Persistent Data Structures

A **persistent** data structure preserves previous versions after updates. Immutable ASTs can be organized this way: each update returns a new root, while old roots remain valid.

Persistent does not mean data must be saved to disk. It refers to the ability to retain multiple logical versions of the structure in memory.

### When Is Structural Sharing Safe?

Share nodes only when the node and all data it references are truly immutable. If a node shares a mutable list, modifying the list can mutate both the old tree and the new tree simultaneously, breaking persistence.

## 9. Traversal – Traversing an Immutable AST

Tree traversal is reading nodes in a defined order. Traversal does not need to modify the tree, so it pairs naturally with immutable ASTs.

Some traversal kinds:

- **Pre-order:** process parent node before child nodes.
- **Post-order:** process child nodes before parent node.
- **In-order:** typically used for binary trees, processing left branch, node, and right branch.
- **Breadth-first:** traverse level by level.
- **Depth-first:** go deep down one branch before backtracking.

For example, counting nodes in an AST:

```java
int countNodes(Expr expr) {
    if (expr instanceof NumberExpr) {
        return 1;
    }
    if (expr instanceof NameExpr) {
        return 1;
    }
    if (expr instanceof UnaryExpr unary) {
        return 1 + countNodes(unary.operand());
    }
    if (expr instanceof BinaryExpr binary) {
        return 1
            + countNodes(binary.left())
            + countNodes(binary.right());
    }
    if (expr instanceof CallExpr call) {
        return 1 + call.arguments().stream()
            .mapToInt(this::countNodes)
            .sum();
    }
    throw new IllegalStateException("Unknown expression");
}
```

The function only reads the structure. No state is mutated and no copy of the tree is needed.

### Visitor Pattern

The **Visitor pattern** separates operations from node structure. Each node kind provides a hook to invoke the visitor; the visitor implements the corresponding behavior.

For example, there can be separate visitors for:

- Printing expressions as text.
- Evaluating expression values.
- Type checking.
- Collecting used names.
- Generating code.
- Producing diagnostics.

Separating visitors lets the same AST serve many goals without cramming every operation into each node class. However, when adding a new node kind, visitors may need updating to handle that node kind completely.

## 10. Rewriting – Rewriting an AST

**AST rewriting** is finding a structural pattern and replacing it with another structure. With an immutable AST, each rewrite produces new nodes and leaves old nodes untouched.

For example, a formula DSL might simplify adding zero:

```text
x + 0  ->  x
0 + x  ->  x
```

Or simplify multiplying by one:

```text
x * 1  ->  x
1 * x  ->  x
```

A condensed rewrite function might look like:

```java
Expr simplify(Expr expr) {
    if (expr instanceof BinaryExpr binary) {
        Expr left = simplify(binary.left());
        Expr right = simplify(binary.right());

        if (binary.operator().equals("+")
                && isZero(right)) {
            return left;
        }

        if (binary.operator().equals("+")
                && isZero(left)) {
            return right;
        }

        if (left == binary.left()
                && right == binary.right()) {
            return binary;
        }

        return new BinaryExpr(
            binary.operator(),
            left,
            right
        );
    }

    return expr;
}
```

This is only an illustrative example. The isZero function must check the exact literal kind and arithmetic semantics of the DSL. Not every familiar mathematical transformation is valid in every DSL; for instance, operations with overflow, special numeric types, or side effects can alter the correctness of a rewrite.

### Local Rewrites vs. Whole-Tree Rewrites

- **Local rewrite:** applies a rule at a single node after its child nodes have been processed.
- **Whole-tree rewrite:** traverses all nodes to find patterns to replace.
- **Fixed-point rewrite:** repeats transformations until no changes remain.
- **Conditional rewrite:** applies only when type, scope, or context is known to be appropriate.

If iterating to a fixed point, ensure rules converge or set a loop limit. Two conflicting rewrite rules can make the AST oscillate between two forms.


## 11. Metadata and Source Locations

ASTs often need to store extra info beyond expression structure. For example:

- Start and end position of a node in the source file.
- File or module that produced the node.
- Related comments or trivia.
- Inferred data types.
- Symbol to which a name is bound.
- Info on which macro, include, or transformation generated the node.

Metadata also needs to follow immutability principles or be stored in a separate structure with clear update rules.

### Immutable Source Spans

Source locations can be modeled with a record:

```java
record SourceSpan(
    String sourceId,
    int startOffset,
    int endOffset
) {
    SourceSpan {
        Objects.requireNonNull(sourceId);
        if (startOffset < 0 || endOffset < startOffset) {
            throw new IllegalArgumentException("Invalid span");
        }
    }
}
```

Spans typically use half-open intervals: startOffset is included in the region, and endOffset sits immediately after the region. This convention makes calculating length as endOffset minus startOffset easy and represents empty regions cleanly.

A node can contain a span:

```java
record LocatedExpr(Expr expression, SourceSpan span) {
    LocatedExpr {
        Objects.requireNonNull(expression);
        Objects.requireNonNull(span);
    }
}
```

If a transformation preserves meaning and provenance, it can keep the old span. If a node is synthesized from multiple nodes or generated, define which source the span represents. Some systems use source maps or origin metadata to store relationships between generated nodes and original source segments.

### Should Metadata Live Directly Inside Nodes?

There are two design directions:

**Metadata inside nodes:** easy to access and immutable along with the node. However, metadata can complicate equality and hashing, and each transformation must decide how to copy metadata.

**Metadata in a side table:** the AST keeps semantic structure; a separate table maps node ID or node identity to type, symbol, or diagnostic. This separates metadata by stage, yet the side table requires a clear lifecycle and synchronization mechanism.

There is no single right way for every DSL. For ASTs used in IDEs or multi-stage compilers, separating source metadata, symbol information, and inferred types often gives better control.

## 12. Name-Resolved ASTs and Typed ASTs

An AST after parsing may contain names only in text form. For example, NameExpr("price") does not yet indicate whether that name is a local variable, a property of order, or a symbol in the environment.

**Name resolution** binds names to corresponding symbols or objects. **Type checking** determines types and validates compatible operations.

An architecture can produce AST forms by stage:

```text
ParsedExpr
    -> ResolvedExpr
    -> TypedExpr
    -> LoweredExpr
```

Each form can be a separate immutable model:

- ParsedExpr retains structure from source and unresolved names.
- ResolvedExpr contains links to symbols.
- TypedExpr adds expression types.
- LoweredExpr represents structure lowered into a simpler set of operations.

### Why Not Mutate Old Nodes to Add Types?

If the semantic analyzer mutates a type field in each node, components reading the AST can observe half-finished states. A concurrent visitor might read a node before its type is assigned or after only part of the tree has been updated.

With an immutable model, the semantic analyzer can return a new Typed AST. Later steps receive a complete tree and can trust that every node in the tree satisfies that stage's invariants.

### Data Types Can Be Part of Nodes or in a Side Table

If each node has only one fixed type in a pipeline, the Typed AST can store types directly. If multiple independent analyses are needed on the same Parsed AST, a side table may be more suitable to avoid creating a new tree for each analyzer.

What matters is not sharing a mutable table without synchronization rules. An immutable table can be built once analysis completes, or a new table can be created per analysis pass.

## 13. Equality, Hashing, and Node Identity

Immutable ASTs can usually be compared by **structural equality**: two trees are considered equal if their node kinds and all their meaningful components are equal.

For example:

```text
Add(Number(2), Number(3))
Add(Number(2), Number(3))
```

The two trees above can be structurally equal even though constructed from different objects.

### Structural Equality

Structural equality is useful for:

- Testing parser and transformation results.
- Detecting an unchanged tree after a rewrite.
- Caching results by structure.
- Comparing ASTs before and after normalization.
- Detecting equivalent expressions according to the data model.

However, one must decide whether metadata participates in equality. Two expressions with identical structure on two different lines can be semantically equal yet have different source spans.

### Identity Equality

Identity equality checks whether two references point to the same object. Structural sharing leverages identity to recognize reused nodes.

A transformation can return the exact input node when nothing changed. In that case, reference comparison quickly detects unchanged branches. However, identity should not be used as the sole definition of semantic equality.

### Hashing and Caching

If nodes are immutable and have structural equality, hash codes can be computed stably from structure. This is useful when using ASTs as cache keys.

Note carefully:

- Fields participating in equals and hashCode must be immutable.
- Do not include mutable metadata in hashes if metadata can change.
- Hash collisions can still occur; hashes do not replace equality.
- For large trees, hashes can be cached after first computation if nodes are truly immutable.
- If source locations do not affect semantics, a separate semantic key can be used instead of hashing the entire node.

## 14. Serialization and Storing ASTs

Immutable ASTs can be serialized into JSON, binary formats, or an intermediate format for storage, exchange, or caching.

When serializing, one must decide:

- Which kind identifies each node?
- How are required and optional fields represented?
- Is source metadata saved?
- What is the AST schema version?
- How are unsupported nodes or fields handled?
- Does child list ordering need to be preserved?

Simple JSON representation example:

```json
{
  "kind": "binary",
  "operator": "+",
  "left": {
    "kind": "number",
    "value": "2"
  },
  "right": {
    "kind": "number",
    "value": "3"
  }
}
```

When deserializing, the processor must build immutable nodes via constructors or factories that check invariants. Objects should not be restored by bypassing validation or assigning directly to internal fields.

### Serialization Does Not Mean Deep Copy

Serializing and deserializing creates a new representation, yet is neither the only nor always efficient way to copy a tree. With an immutable AST, copying the whole tree just to protect data is usually unnecessary. Nodes can be shared safely if every component is immutable.

## 15. Immutable ASTs and Compiler/DSL Architecture

Immutable ASTs fit multi-stage pipelines naturally. Each stage can receive a version and return a new version.

```mermaid
flowchart TD
    A["DSL source"] --> B["Lexer / Parser"]
    B --> C["Parsed AST"]
    C --> D["Name resolution"]
    D --> E["Resolved AST"]
    E --> F["Type checking"]
    F --> G["Typed AST"]
    G --> H["Optimization / Rewriting"]
    H --> I["Lowered AST or IR"]
    I --> J["Interpreter / Code generator"]
    J --> K["Result"]
```

Benefits of stage separation:

- Each stage has clear invariants.
- Errors are detected close to where the cause arises.
- Multiple steps can read the same version without fear of unintended modification.
- Versions can be stored or compared to assist diagnostics.
- Independent analyses can run on the same parsed tree.

For example, a formatter can read the Parsed AST while the type checker creates a new Typed AST. The two tasks do not interfere with each other provided they share no other mutable state.


## 16. Costs and Limitations of Immutable ASTs

Immutability brings many benefits, yet also carries costs. The design must balance safety, performance, and implementation complexity.

### Cost of Creating New Nodes

Every transformation with changes must create new nodes. With large trees and widespread edits, the number of allocated objects can grow.

Structural sharing reduces cost by reusing unchanged branches. If nearly the whole tree changes, sharing yields less benefit.

### Memory Pressure

When retaining multiple AST versions, old nodes stay alive as long as references remain. This is helpful for undo/redo and version comparison, yet can increase memory usage.

Applications must manage root lifecycles and avoid holding references to versions no longer needed.

### Collection Costs

A record containing an immutable List may need to copy the list when creating a new node. For nodes with very many children, copying the whole list can be expensive. Persistent collections or specialized data structures can be used if profiling shows this is a bottleneck.

### Complexity When Updating Metadata

If metadata such as inferred types or diagnostics are added after parsing, an immutable model needs to create new records or a new side table. Designing stages and metadata clearly avoids having to mutate old nodes.

### Comparison Table

| Aspect | Mutable AST | Immutable AST |
|---|---|---|
| Updating nodes | Mutate directly | Create new node |
| Sharing across threads | Needs synchronization if writing | Safer for shared reads |
| Caching | Easily invalidated when nodes change | More stable structure |
| Undo/redo | Needs snapshots or change logs | Can retain old version roots |
| Memory | Can reuse objects | May allocate extra objects |
| Transformations | Easy to write in-place mutations | Typically uses functions returning new trees |
| State control | Must manage mutation | Easier to reason about if deeply immutable |

Not every AST must be immutable. For small parsers with short-lived, unshared trees, a mutable AST can be simple and sufficiently efficient. For multi-stage compilers, IDEs, parallel analysis systems, or tools needing multiple versions, immutable ASTs usually provide clearer benefits.

## 17. Practical Design Principles

### Each Node Should Represent One Clear Concept

Use specific node types for literals, binary expressions, declarations, or calls. Avoid a generic node containing many unrelated fields and allowing invalid states.

### Constructors Protect Invariants

Check null, types, collections, and local constraints immediately upon node creation. If names or operators need normalizing, perform it through a unified factory.

### Guarantee Deep Immutability

Copy collections, avoid exposing mutable arrays, use immutable value types, and do not return internal mutable references.

### Transformations Should Return Old Nodes When Unchanged

When no children change, returning the input node reduces allocations and enables structural sharing. Identity can detect unchanged branches, though structural equality is still needed for value comparisons.

### Separate Structure from Analysis Context

Symbol tables, type environments, and diagnostics can be stored in separate immutable models or side tables. Multiple stages should not write into a shared AST.

### Retain Necessary Source Metadata

Source spans, node IDs, and origin information assist diagnostics and tooling. When a transformation creates a new node, define whether it inherits a source location, combines multiple spans, or is marked synthetic.

### Have a Strategy for Large Nodes

For long lists, consider persistent vectors or balanced tree structures instead of copying large arrays on every update. Only add complex structures once performance needs are confirmed.

### Version the AST

If the AST is serialized or exchanged between processes, node schemas need versioning and compatibility policies. Changing node kinds or field meanings can affect saved data.

## 18. Common Mistakes

**Confusing final fields with deep immutability.** A final field only prevents reassigning the reference. Collections or mutable objects inside can still be modified.

**Assuming records automatically guarantee all data is immutable.** Records only protect component reassignment. If a component is a mutable List and is not copied, the AST can still change.

**Sharing nodes containing mutable state.** Even a single shared mutable branch can compromise the immutability of the entire tree.

**Transformations modifying old nodes through a side reference.** A helper or visitor may accidentally mutate an internal collection. Keep node APIs read-only and create new nodes on change.

**Copying the entire tree for every change.** Deep copying is always safe if done properly, yet can be wasteful. Structural sharing is usually more efficient for local changes.

**Using identity equality instead of structural equality.** Two independently constructed trees can represent the same program without being the same object. Choose the comparison type by purpose.

**Putting mutable metadata into hash keys.** If metadata changes after an object is placed in a HashMap or HashSet, lookup structures can malfunction. Fields used in equals/hashCode must be stable.

**Mixing ASTs from multiple stages.** Parsed nodes, resolved symbols, and typed info have different invariants. Distinguishing models or stages prevents half-finished nodes.

**Dropping source spans during rewrites.** The new AST may still execute correctly, yet diagnostics point to wrong positions if source metadata is not propagated properly.

## 19. Workflow for Building an Immutable AST for a DSL

When designing an AST, the following sequence can be used:

1. Identify syntactic constructs and domain concepts to represent.
2. Group nodes into expressions, statements, declarations, and other specialized categories.
3. Choose data types for each field and define node invariants.
4. Use constructors, records, or factories to build immutable nodes.
5. Copy collections and guard all mutable references.
6. Decide how to store source spans, comments, symbols, and type metadata.
7. Build the parser to construct the AST through validated factories or constructors.
8. Write read-only visitors or traversal functions to analyze the tree.
9. Write pure transformations returning new nodes and reusing unchanged branches.
10. Test structural equality, structural sharing, and that old trees remain unchanged.
11. Measure allocation and memory costs on representative ASTs.
12. Define serialization, versioning, and lifecycle management if ASTs need to be stored or exchanged.

An immutability test suite can hold a reference to the input tree, run a transformation, and verify the old tree retains its exact structure and values. Simultaneously, verify exposed collections cannot be mutated and unchanged branches can be shared when required by the design.

## 20. Self-Check Questions

1. What is an AST and how does it differ from a parse tree?
2. What does an immutable AST mean?
3. Why are final fields not enough to achieve deep immutability?
4. What problem does defensive copying solve when storing child node lists?
5. How does structural sharing work when changing a node deep in the tree?
6. What characteristics does a pure transformation have?
7. How does the Visitor pattern separate AST structure from operations?
8. Why can Parsed AST, Resolved AST, and Typed AST be represented as separate models?
9. How does structural equality differ from identity equality?
10. How must metadata such as source spans be handled when rewriting an AST?
11. How can an immutable AST support caching, concurrency, and undo/redo?
12. When can the cost of creating new nodes and keeping multiple versions become a problem?
13. Design immutable node types for an addition expression, a function call, and a literal list.
14. Describe a transformation that renames an identifier in an AST without mutating the original tree.

Once you understand immutable ASTs, you can design tree models safe for sharing, build analysis and transformation steps without side effects, and leverage structural sharing to control memory and performance costs.
