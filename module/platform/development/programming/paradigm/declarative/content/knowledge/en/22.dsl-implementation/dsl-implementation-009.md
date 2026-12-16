# Traversing Expressions with Pattern Matching or Visitor

A declarative DSL typically represents intent as an expression tree (Abstract Syntax Tree - AST). For example, an order-filtering condition can be modeled with comparison and logical combination nodes:

~~~text
AND
├── EqualTo(status, "PAID")
└── GreaterThan(total, 1000)
~~~

Once the AST exists, the system needs to perform multiple tasks: validating fields and data types, printing expressions for debugging, evaluating conditions, optimizing the tree, compiling to SQL, or building an execution plan. All of these tasks require traversing nodes. Two common techniques in Java are **pattern matching** and the **Visitor pattern**.

Pattern matching lets you branch on node type and structure directly at the processing site. Visitor uses double dispatch: a node accepts a visitor and calls the method matching that node's type. Both help organize traversal, yet the right choice depends on how stable the node set is, the number of operations, and DSL extensibility requirements.

## 1. The AST Is the DSL's Data Structure

An AST represents the meaning of an expression rather than merely storing the character string the user typed. A condition tree may contain:

- Literals: values such as strings, numbers, or booleans.
- Field references: references to a data field.
- Comparisons: comparing two expressions.
- Logical operators: `AND`, `OR`, and `NOT`.
- Null checks: checking for `null` values.
- Functions or operations: computations permitted by the DSL.

Example:

~~~java
Expr condition = new And(List.of(
    new EqualTo(
        new FieldRef("status"),
        new Literal("PAID")
    ),
    new GreaterThan(
        new FieldRef("total"),
        new Literal(1000)
    )
));
~~~

This is a data specification. It has not executed a query, read the database, or caused side effects. The engine can use the same AST to validate, pretty-print, compile, or evaluate.

An AST should have a clear structure, immutable nodes, and constructors checking local invariants. Metadata such as field types, access permissions, and physical column mappings are usually checked during semantic validation before compilation.

## 2. Declaring Nodes with Sealed Interfaces and Records

In Java 17 or later, sealed interfaces restrict which node types may implement them. Records suit immutable data nodes:

~~~java
public sealed interface Expr
    permits Literal, FieldRef, EqualTo, GreaterThan,
            And, Or, Not, IsNull {
}

public record Literal(Object value) implements Expr {
    public Literal {
        Objects.requireNonNull(value);
    }
}

public record FieldRef(String name) implements Expr {
    public FieldRef {
        Objects.requireNonNull(name);
        if (name.isBlank()) {
            throw new IllegalArgumentException("Blank field name");
        }
    }
}

public record EqualTo(Expr left, Expr right) implements Expr {
    public EqualTo {
        Objects.requireNonNull(left);
        Objects.requireNonNull(right);
    }
}

public record GreaterThan(Expr left, Expr right) implements Expr {
    public GreaterThan {
        Objects.requireNonNull(left);
        Objects.requireNonNull(right);
    }
}

public record And(List<Expr> terms) implements Expr {
    public And {
        Objects.requireNonNull(terms);
        if (terms.isEmpty()) {
            throw new IllegalArgumentException("Empty AND");
        }
        terms = List.copyOf(terms);
    }
}

public record Or(List<Expr> terms) implements Expr {
    public Or {
        Objects.requireNonNull(terms);
        if (terms.isEmpty()) {
            throw new IllegalArgumentException("Empty OR");
        }
        terms = List.copyOf(terms);
    }
}

public record Not(Expr expression) implements Expr {
    public Not {
        Objects.requireNonNull(expression);
    }
}

public record IsNull(Expr expression) implements Expr {
    public IsNull {
        Objects.requireNonNull(expression);
    }
}
~~~

The example uses Java 17+ because sealed types and records have been standard since Java 17. Later examples omit imports and helpers to focus on traversal techniques.

`Literal` rejects `null` in this model. Null checks are represented by a dedicated `IsNull` node, avoiding confusion between ordinary comparisons and SQL `NULL` semantics. If the DSL needs a `null` literal as a data value, define those semantics and the corresponding compilation behavior explicitly.

Top-level records in the example reside in separate Java files matching each public type name. In a real library, `Object` on `Literal` should be restricted to immutable scalar types supported by the DSL, or replaced by a sealed value hierarchy; accepting arbitrary mutable objects allows the AST to change indirectly after creation.

A sealed hierarchy lets the compiler know the exact set of direct node types that can appear. This provides a solid foundation for exhaustiveness-checked `switch` pattern matching.

## 3. What Is Pattern Matching?

Pattern matching checks whether a value matches a given type or structure and binds a typed variable at the same time. In Java, pattern matching for `instanceof` was finalized first; pattern matching for `switch` was finalized in Java 21.

With an AST, `switch` pattern matching lets you write a handling branch for each node type:

~~~java
static String render(Expr expr) {
    return switch (expr) {
        case Literal literal ->
            renderLiteral(literal.value());
        case FieldRef field ->
            field.name();
        case EqualTo equal ->
            "(" + render(equal.left())
                + " = " + render(equal.right()) + ")";
        case GreaterThan greater ->
            "(" + render(greater.left())
                + " > " + render(greater.right()) + ")";
        case And and ->
            and.terms().stream()
                .map(DslRenderer::render)
                .collect(Collectors.joining(" AND ", "(", ")"));
        case Or or ->
            or.terms().stream()
                .map(DslRenderer::render)
                .collect(Collectors.joining(" OR ", "(", ")"));
        case Not not ->
            "(NOT " + render(not.expression()) + ")";
        case IsNull isNull ->
            "(" + render(isNull.expression()) + " IS NULL)";
    };
}
~~~

This is a `switch` expression: each branch returns a `String`. With a sealed `Expr` and branches covering every permitted subtype, the compiler verifies that the `switch` is exhaustive. When adding a new node to `permits`, any `switch` expression missing that node must be updated before compiling successfully.

Pattern matching for `switch` is a standard feature since Java 21 (JEP 441). In earlier Java versions, it appeared as a preview feature requiring the matching JDK version and preview flags. For modern projects, document the target Java release rather than copying legacy preview flags.

## 4. Pattern Matching Helps Write Independent Operations

An AST can be traversed multiple times for different purposes. Each operation is an independent function:

- `render`: converts the AST into a readable string.
- `validate`: checks structure and semantics.
- `evaluate`: computes a result over a context.
- `compile`: translates the AST into SQL or backend expressions.
- `normalize`: builds an equivalent tree in canonical form.
- `collectFields`: gathers referenced fields.

Pattern matching lets each operation use its own `switch`:

~~~java
static Set<String> collectFields(Expr expr) {
    return switch (expr) {
        case Literal ignored -> Set.of();
        case FieldRef field -> Set.of(field.name());
        case EqualTo equal -> union(
            collectFields(equal.left()),
            collectFields(equal.right())
        );
        case GreaterThan greater -> union(
            collectFields(greater.left()),
            collectFields(greater.right())
        );
        case And and -> and.terms().stream()
            .map(DslInspector::collectFields)
            .reduce(Set.of(), DslInspector::union);
        case Or or -> or.terms().stream()
            .map(DslInspector::collectFields)
            .reduce(Set.of(), DslInspector::union);
        case Not not -> collectFields(not.expression());
        case IsNull isNull -> collectFields(isNull.expression());
    };
}
~~~

Each `switch` clarifies the behavior of one operation. Its strength is keeping code right next to its purpose without needing a separate visitor interface when the operation count is small.

However, with many operations, many `switch`es repeat the same branching structure. When adding a node, the compiler locates `switch` expressions missing a branch, yet developers must still review `switch` statements, custom visitors, or reflection-based code that the compiler cannot check.

## 5. Visitor Pattern and Double Dispatch

Visitor separates node structure from operations. Nodes provide an `accept` method; the visitor declares one method per node kind.

~~~java
public interface ExprVisitor<R> {
    R visitLiteral(Literal node);
    R visitFieldRef(FieldRef node);
    R visitEqualTo(EqualTo node);
    R visitGreaterThan(GreaterThan node);
    R visitAnd(And node);
    R visitOr(Or node);
    R visitNot(Not node);
    R visitIsNull(IsNull node);
}
~~~

`Expr` declares `accept`:

~~~java
public sealed interface Expr
    permits Literal, FieldRef, EqualTo, GreaterThan,
            And, Or, Not, IsNull {
    <R> R accept(ExprVisitor<R> visitor);
}
~~~

Each node invokes its matching method:

~~~java
public record Literal(Object value) implements Expr {
    public Literal {
        Objects.requireNonNull(value);
    }

    @Override
    public <R> R accept(ExprVisitor<R> visitor) {
        return visitor.visitLiteral(this);
    }
}

public record FieldRef(String name) implements Expr {
    public FieldRef {
        Objects.requireNonNull(name);
    }

    @Override
    public <R> R accept(ExprVisitor<R> visitor) {
        return visitor.visitFieldRef(this);
    }
}
~~~

The remaining nodes implement `accept` similarly, calling `visitEqualTo`, `visitGreaterThan`, `visitAnd`, `visitOr`, `visitNot`, or `visitIsNull`. These methods can live in the records or in separate node classes.

When invoked:

~~~java
String text = expr.accept(new ExprRenderer());
~~~

`ExprRenderer` is the complete implementation in the next section. Every `ExprVisitor` implementation must supply all node methods; abbreviated examples should be used only when illustrating part of an interface.

Runtime dispatch occurs twice:

1. Java dispatches to the `accept()` implementation of the actual node type.
2. `accept()` calls the matching `visit` method on the visitor.

That is double dispatch. The visitor receives the exact node type without checking class-name strings or casting manually.

## 6. A Recursive Visitor to Render an AST

The visitor is responsible for traversing child nodes. Renderer example:

~~~java
public final class ExprRenderer implements ExprVisitor<String> {
    @Override
    public String visitLiteral(Literal node) {
        return renderLiteral(node.value());
    }

    @Override
    public String visitFieldRef(FieldRef node) {
        return node.name();
    }

    @Override
    public String visitEqualTo(EqualTo node) {
        return "(" + node.left().accept(this)
            + " = " + node.right().accept(this) + ")";
    }

    @Override
    public String visitGreaterThan(GreaterThan node) {
        return "(" + node.left().accept(this)
            + " > " + node.right().accept(this) + ")";
    }

    @Override
    public String visitAnd(And node) {
        return node.terms().stream()
            .map(term -> term.accept(this))
            .collect(Collectors.joining(" AND ", "(", ")"));
    }

    @Override
    public String visitOr(Or node) {
        return node.terms().stream()
            .map(term -> term.accept(this))
            .collect(Collectors.joining(" OR ", "(", ")"));
    }

    @Override
    public String visitNot(Not node) {
        return "(NOT " + node.expression().accept(this) + ")";
    }

    @Override
    public String visitIsNull(IsNull node) {
        return "(" + node.expression().accept(this) + " IS NULL)";
    }
}
~~~

`renderLiteral` is a DSL helper that escapes strings and formats scalars according to the display grammar. Never use this rendered string directly as a SQL literal; the SQL compiler must bind values through parameters.

Usage:

~~~java
String rendered = expr.accept(new ExprRenderer());
~~~

A visitor can hold state such as diagnostic lists, node counters, or parameter lists. However, state needs clear scoping: whether a visitor instance can be reused across ASTs, whether it is thread-safe, and whether state resets on every traversal.

## 7. Pattern Matching vs. Visitor: Different Axes of Extensibility

Both approaches solve the same problem with different trade-offs:

| Criterion | Pattern matching | Visitor |
|---|---|---|
| Dispatch mechanism | `switch` on node type | `accept()` calls `visitX()` |
| Operation location | Inside `switch` / handler function | Inside visitor class |
| Adding a new operation | Add a new function or `switch` | Add a visitor implementation |
| Adding a new node | Update exhaustive `switch`es | Update visitor interface and `accept` |
| Exhaustiveness | Compiler checks `switch` expressions on sealed hierarchies | Visitor interface forces implementations to provide methods if no defaults |
| Boilerplate | Less for small ASTs | More `accept`/`visit` methods |
| Traversal state | Local variables or handler objects | Visitor can hold state |
| Best suited for | Small ASTs, moderate operations, Java 21+ | Stable nodes, many operations, Java 17+ |

Two rules of thumb:

- If the node set changes frequently while operations are few, pattern matching on a sealed hierarchy is often easier to update.
- If the node set is relatively stable while new operations (renderer, compiler, validator, analyzer) are continually added, Visitor groups each operation into its own class.

This is not an absolute rule. AST size, library compatibility requirements, and team familiarity also influence the choice.

## 8. Exhaustiveness and What Happens When a Node Is Added?

Suppose an initial AST has `Literal`, `FieldRef`, and `EqualTo`. A `switch` expression handles all three:

~~~java
static String describe(Expr expr) {
    return switch (expr) {
        case Literal literal -> "literal";
        case FieldRef field -> "field";
        case EqualTo equal -> "comparison";
    };
}
~~~

Later, `IsNull` is added to `permits`. The compiler reports that the `switch` expression does not cover the full hierarchy. The developer must decide how `IsNull` should be described.

With Visitor, adding `visitIsNull` to the interface causes existing visitor implementations to fail compilation until they add that method. This is also a form of compile-time enforcement, provided the interface does not define a default implementation that hides omissions.

Avoid adding `default -> "unknown"` to every `switch` just to silence compiler errors. That lets new nodes flow through the system unhandled, causing silent bugs in validation or compilation.

If a hierarchy has `non-sealed` branches or nodes extended from external modules, exhaustive checking cannot guarantee all runtime subtypes. In that case, design an intentional fallback strategy and report clear errors for unsupported node kinds.

## 9. Visitors Do Not Automatically Traverse Subtrees

The basic Visitor pattern only dispatches to `visitX()`. Each visitor method decides whether to descend into child nodes.

Example:

~~~java
@Override
public String visitNot(Not node) {
    return "NOT " + node.expression().accept(this);
}
~~~

This method explicitly invokes `accept()` on the child. If you forget that step, the visitor processes only the parent node and skips the rest of the tree.

You can extract a base visitor with default traversal:

~~~java
public abstract class ExprWalker<R> implements ExprVisitor<R> {
    protected void walk(Expr expr) {
        expr.accept(this);
    }

    protected void walkAll(List<Expr> expressions) {
        expressions.forEach(this::walk);
    }
}
~~~

This is merely a helper skeleton. For visitors returning results, define how child results are aggregated. For validating visitors, collect diagnostics. For transforming visitors, reconstruct parent nodes from transformed child nodes.

Do not assume every Visitor runs preorder or postorder. Traversal order is part of each operation's semantics and should be documented.

## 10. Preorder, Postorder, and Short-Circuit Traversal

Common traversal orders:

- **Preorder:** process the parent node first, then its child nodes.
- **Postorder:** process child nodes first, then combine at the parent node.
- **Inorder:** typically used for binary trees when left-node-right order is meaningful.

For expression ASTs, compilers and evaluators usually process children first to obtain fragments or values and then combine them at the parent. Pretty printers may handle the parent to open parentheses, then render children.

Evaluators can short-circuit:

~~~java
boolean evaluateAnd(List<Expr> terms, Context context) {
    for (Expr term : terms) {
        if (!evaluateBoolean(term, context)) {
            return false;
        }
    }
    return true;
}
~~~

This snippet illustrates two-state Booleans. If the DSL models SQL three-valued logic, the evaluator needs `TruthValue` and the corresponding truth table; `UNKNOWN` cannot arbitrarily become `false`.

With `AND`, once `FALSE` is encountered in two-state Booleans, the remaining branches need not be evaluated. That is safe only if skipping branches drops no side effects or errors that the contract requires to be observable. Declarative DSLs should favor pure predicates so the engine can optimize evaluation order.

## 11. Visitor for Semantic Validation

A validator can check that fields exist and operators are type-compatible:

~~~java
public final class ExprValidator implements ExprVisitor<Void> {
    private final Map<String, ValueType> fields;
    private final List<String> errors = new ArrayList<>();

    public ExprValidator(Map<String, ValueType> fields) {
        this.fields = Map.copyOf(fields);
    }

    @Override
    public Void visitLiteral(Literal node) {
        return null;
    }

    @Override
    public Void visitFieldRef(FieldRef node) {
        if (!fields.containsKey(node.name())) {
            errors.add("Unknown field: " + node.name());
        }
        return null;
    }

    @Override
    public Void visitEqualTo(EqualTo node) {
        node.left().accept(this);
        node.right().accept(this);
        validateComparable(node.left(), node.right());
        return null;
    }

    @Override
    public Void visitGreaterThan(GreaterThan node) {
        node.left().accept(this);
        node.right().accept(this);
        validateNumeric(node.left(), node.right());
        return null;
    }

    @Override
    public Void visitAnd(And node) {
        node.terms().forEach(term -> term.accept(this));
        return null;
    }

    @Override
    public Void visitOr(Or node) {
        node.terms().forEach(term -> term.accept(this));
        return null;
    }

    @Override
    public Void visitNot(Not node) {
        node.expression().accept(this);
        return null;
    }

    @Override
    public Void visitIsNull(IsNull node) {
        node.expression().accept(this);
        return null;
    }

    public List<String> errors() {
        return List.copyOf(errors);
    }
}
~~~

`validateComparable` and `validateNumeric` helpers are omitted; a real implementation infers each node's type rather than merely comparing field names. The example shows how a validator walks the entire tree and collects multiple errors in a single pass.

Validation should run before compilation or execution. If a field does not exist, the compiler must never emit that field name into SQL.

## 12. Visitor for SQL Compilers and Parameter Binding

A compiler can translate an AST into a SQL fragment paired with a parameter list:

~~~java
public record SqlFragment(
    String sql,
    List<Object> parameters
) {
    public SqlFragment {
        parameters = List.copyOf(parameters);
    }
}
~~~

A visitor returning `SqlFragment`:

~~~java
public final class SqlCompiler implements ExprVisitor<SqlFragment> {
    private final Set<String> allowedFields;

    public SqlCompiler(Set<String> allowedFields) {
        this.allowedFields = Set.copyOf(allowedFields);
    }

    @Override
    public SqlFragment visitLiteral(Literal node) {
        return new SqlFragment("?", List.of(node.value()));
    }

    @Override
    public SqlFragment visitFieldRef(FieldRef node) {
        if (!allowedFields.contains(node.name())) {
            throw new IllegalArgumentException("Field not allowed");
        }
        return new SqlFragment(quoteIdentifier(node.name()), List.of());
    }

    @Override
    public SqlFragment visitEqualTo(EqualTo node) {
        return binary(node.left(), "=", node.right());
    }

    @Override
    public SqlFragment visitGreaterThan(GreaterThan node) {
        return binary(node.left(), ">", node.right());
    }

    private SqlFragment binary(Expr left, String operator, Expr right) {
        SqlFragment a = left.accept(this);
        SqlFragment b = right.accept(this);
        List<Object> parameters = new ArrayList<>(a.parameters());
        parameters.addAll(b.parameters());
        return new SqlFragment(
            "(" + a.sql() + " " + operator + " " + b.sql() + ")",
            parameters
        );
    }

    // visitAnd/visitOr/visitNot/visitIsNull and quoteIdentifier
    // are implemented according to database metadata and dialect.
}
~~~

This is an illustrative skeleton; the remaining visitor methods must be implemented for the class to compile. Literal values are bound via placeholders. Field names must be validated against metadata/allowlist and quoted per dialect, because identifiers cannot be bound as ordinary value parameters.

Never concatenate user input directly into SQL. Neither pattern matching nor Visitor prevents SQL injection on its own; that depends on the compiler, parameter binding, allowlists, and authorization.

## 13. Pattern Matching Can Also Compile the AST

If you prefer not to add `accept()` to every node, you can use a `switch` expression inside the compiler:

~~~java
static SqlFragment compile(Expr expr, SqlContext context) {
    return switch (expr) {
        case Literal literal ->
            context.bind(literal.value());
        case FieldRef field ->
            context.field(field.name());
        case EqualTo equal ->
            binary(
                compile(equal.left(), context),
                "=",
                compile(equal.right(), context)
            );
        case GreaterThan greater ->
            binary(
                compile(greater.left(), context),
                ">",
                compile(greater.right(), context)
            );
        case And and ->
            combine(and.terms(), "AND", context);
        case Or or ->
            combine(or.terms(), "OR", context);
        case Not not ->
            unary(compile(not.expression(), context), "NOT");
        case IsNull isNull -> {
            SqlFragment value = compile(isNull.expression(), context);
            yield new SqlFragment(
                "(" + value.sql() + " IS NULL)",
                value.parameters()
            );
        }
    };
}
~~~

Here `SqlContext` validates identifiers, quotes column names, and collects parameters. Pattern-matching code can be more concise than Visitor when the compiler is a single operation and the hierarchy is small.

When a compiler grows to support multiple targets like SQL dialects, JSON expressions, an in-memory evaluator, and explain plans, each operation can live in its own class; in that case Visitor often organizes the code better.

## 14. AST Transformation: Build a New Tree Instead of Mutating the Old One

Optimization passes often transform the AST. With immutable nodes, transformations should return a new tree:

~~~java
static Expr rewrite(Expr expr) {
    return switch (expr) {
        case And and -> new And(
            and.terms().stream()
                .map(DslOptimizer::rewrite)
                .toList()
        );
        case Or or -> new Or(
            or.terms().stream()
                .map(DslOptimizer::rewrite)
                .toList()
        );
        case Not not ->
            new Not(rewrite(not.expression()));
        case EqualTo equal ->
            new EqualTo(
                rewrite(equal.left()),
                rewrite(equal.right())
            );
        case GreaterThan greater ->
            new GreaterThan(
                rewrite(greater.left()),
                rewrite(greater.right())
            );
        case IsNull isNull ->
            new IsNull(rewrite(isNull.expression()));
        case Literal literal -> literal;
        case FieldRef field -> field;
    };
}
~~~

This is a recursive rebuild without applying concrete optimizations yet. A real optimizer could flatten nested `AND`s or normalize expressions while preserving semantics.

Never mutate lists inside nodes or swap children in place. Creating new nodes:

- Makes comparing before and after ASTs straightforward.
- Makes structural caching easy.
- Prevents one pass from mutating data another pass is reading.
- Enables reusing unchanged subtrees (structural sharing).

A Visitor can perform equivalent transformations by implementing `ExprVisitor<Expr>`; each `visit` method reconstructs the parent node from transformed children.

## 15. Common Compiler Passes

A DSL may have a pipeline:

~~~text
Source / Builder
       |
       v
AST construction
       |
       v
Structural validation
       |
       v
Semantic validation
       |
       v
Normalization
       |
       v
Optimization
       |
       v
Backend lowering / compilation
       |
       v
Execution plan
       |
       v
Executor
~~~

Each pass has a dedicated responsibility:

| Pass | Task | Result |
|---|---|---|
| Structural validation | Valid nodes, no missing children, size limits | Diagnostics or valid AST |
| Semantic validation | Valid fields, types, operators, and permissions | Validated metadata |
| Normalization | Standardize equivalent expression forms | Canonical AST |
| Optimization | Apply safe transformations | Optimized AST or plan |
| Lowering | Translate DSL nodes to backend nodes | Backend AST |
| Compilation | Generate SQL/bytecode/plan | Executable representation |
| Execution | Read/write or evaluate against data | Result and runtime diagnostics |

Pattern matching or Visitor can be used at each pass. Do not cram everything into one giant visitor that validates, queries the database, writes audits, and compiles all at once; those responsibilities have different lifecycles and testing needs.

## 16. Traversing an AST Is Not Evaluating or Executing It

One visitor may only print nodes; another may evaluate nodes against data; a compiler visitor may generate SQL. The name "Visitor" says nothing about an operation's side effects.

Distinguish:

- **Inspection:** reading structure, counting nodes, collecting fields.
- **Validation:** checking structure, types, permissions, and limits.
- **Transformation:** producing an equivalent new AST.
- **Compilation:** generating a backend representation.
- **Evaluation:** computing expression values over a context.
- **Execution:** interacting with databases, filesystems, networks, or external systems.

Passes prior to execution should avoid side effects. If validation calls external services or an optimizer writes data, dry-runs and retries become unpredictable. In declarative DSLs, keep the executor as the explicit boundary for external actions.

## 17. Traversal Order and Expression Purity

The engine can alter evaluation order if the transformation preserves semantics. For instance, two pure conditions joined by `AND` can be reordered so the cheaper condition runs first, reducing work.

This is unsafe if a predicate:

- Writes business logs or increments a counter.
- Calls an external API.
- Reads the current time or randomness.
- Mutates shared state.
- Throws errors where evaluation order alters whether an error occurs.

An AST should allow the optimizer to transform only nodes with known semantics. If the DSL supports function extensions, require metadata on purity, determinism, cost, and error behavior; otherwise, do not optimize across those nodes.

Short-circuiting also needs an explicit contract. Two-state Boolean `AND` can stop at `FALSE`; SQL three-valued logic must follow its truth table. Never skip `UNKNOWN` if doing so changes the result.

## 18. Limiting AST Depth and Size

ASTs may come from config files, query builders, or external users. An overly deep tree can trigger `StackOverflowError` during recursive traversal; a tree with too many nodes can spike CPU and memory.

Enforce limits on:

- Total node count.
- Maximum depth.
- Element count in `AND`/`OR`.
- Field name and string literal length.
- Number of function calls or joins.
- Validation/compilation duration.
- Execution duration.

For potentially very deep ASTs, consider iterative traversal using an explicit stack/queue instead of recursion. If using recursion, check depth limits before passes that could overflow the stack.

Never assume a sealed hierarchy makes input data safe. `sealed` only restricts subtypes in Java's type model; it does not cap node counts or literal sizes.

## 19. Testing Pattern Matching and Visitors

Tests must prove both node coverage and per-operation semantics:

### Coverage

- Every node is handled by the renderer.
- Every node is handled by the validator.
- Every node is handled by the compiler.
- Adding a node triggers failure on any incomplete `switch` expression or visitor implementation.
- No unintentional `default` branches silently swallow exhaustiveness warnings.

### Structural Tests

- ASTs constructed via builders have the expected nodes and grouping.
- Parent nodes hold the right children.
- Child lists are copied and cannot be mutated via external references.
- Rewrites return a new tree without modifying the original.
- Pretty-printing and re-parsing preserve structure/semantics if the DSL supports round-tripping.

### Semantic Tests

- `AND`/`OR`/`NOT` and precedence behave correctly.
- `Null`/`UNKNOWN` follow the truth table.
- Short-circuiting never drops contract-guaranteed side effects.
- The SQL compiler binds values and allowlists identifiers.
- The optimizer preserves equivalent results across test datasets.

### Property-Based and Differential Tests

You can generate many random ASTs within depth limits and compare the unoptimized evaluator against the post-optimization evaluator. With multiple backends, compare results on identical data to uncover semantic discrepancies.

Snapshot tests are useful for SQL or pretty-printing, yet never replace outcome and security testing.

## 20. Choosing Pattern Matching or Visitor?

| Scenario | Recommendation |
|---|---|
| Small AST, few operations | Pattern matching is usually simpler. |
| Java 21+ and sealed hierarchy | Pattern `switch` gives strong exhaustiveness. |
| Must support Java 17 | Classic Visitor or `instanceof` chains; `switch` pattern matching was not final in Java 17. |
| Many operations on stable nodes | Visitor groups each operation into a class. |
| Nodes added frequently | Pattern matching lets the compiler flag `switch` expressions needing updates; Visitor also forces interface and implementation updates. |
| Need a shared traversal framework | Visitor or a base walker enables reusable traversal. |
| Need multiple return types | Generic `Visitor<R>` or per-return-type pattern-matching functions. |
| Untrusted AST inputs | Both require dedicated validation and resource limits. |

There is no universal choice. Decide based on the primary axis of change: the node set or the operation set.

## 21. Combining Pattern Matching and Visitor

The two techniques can coexist:

- Use pattern matching for small, localized operations or quick inspections.
- Use Visitor for large compilers, renderers, or analyzers with substantial state and helpers.
- A visitor can delegate to pattern-matching helpers for certain sub-nodes.
- A module can use a sealed AST while exposing both a visitor adapter and `switch`-based utilities.

What matters is avoiding two conflicting sources of semantics. If a pattern-matching renderer and a visitor renderer handle the same AST, they must produce equivalent results. One implementation can serve as the reference while the other is verified with differential tests.

## 22. Workflow for Implementing AST Traversal

1. **Define the vocabulary:** list nodes and each node's meaning.
2. **Choose the hierarchy:** sealed interfaces/classes and records where appropriate.
3. **Define invariants:** non-null children, non-empty lists, valid literal types.
4. **Pick the dispatch mechanism:** pattern matching or Visitor based on Java version and extensibility direction.
5. **Define traversal:** preorder/postorder, child order, and short-circuiting.
6. **Separate operations:** renderer, validator, evaluator, optimizer, and compiler.
7. **Keep purity:** never hide side effects inside predicates or analysis passes.
8. **Protect backends:** parameter binding, allowlists, and authorization.
9. **Limit resources:** node counts, depth, literal sizes, and timeouts.
10. **Test exhaustiveness:** ensure new nodes are never silently skipped.
11. **Test semantics:** nulls, grouping, optimizations, and backend equivalence.
12. **Observe:** diagnostics point directly to the node/path, pass, and root cause.

## Key Takeaways

An AST turns DSL expressions into a data structure that multiple passes can read and process. Pattern matching dispatches via `switch` on node types; Visitor uses `accept`/`visit` to separate each operation from node structure. Pattern matching is typically concise with strong exhaustiveness on sealed hierarchies in Java 21+; Visitor fits when nodes are stable while operations multiply and benefit from dedicated classes. Both require explicit traversal orders, null semantics, purity rules, and resource limits. Traversing an AST is not executing it: keep inspection, validation, transformation, compilation, evaluation, and side effects separated at the executor. Whenever adding a node, review every pass so no semantics are overlooked.
