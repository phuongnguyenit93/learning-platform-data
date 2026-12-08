# Tree Normalization

When a parser converts DSL source code into an Abstract Syntax Tree (AST), the resulting tree typically reflects the structure the user wrote. The same intent can be expressed using multiple syntactic forms: shorthand syntax and full syntax, nested expressions and flat expressions, or intermediate nodes that serve only parsing purposes. To allow subsequent processing steps to work on a uniform structure, the system can perform **AST normalization**.

Tree normalization is the process of transforming an AST into a canonical representation according to defined rules. The goal is usually to reduce unnecessary syntactic differences, make the structure easier to analyze, simplify nodes, or bring equivalent ways of writing into the same form. For a DSL, a normalized tree can be more convenient for semantic checking, optimization, execution, code generation, comparison, and caching.

Normalization is not arbitrary modification just to make the tree look cleaner. Each transformation must preserve program meaning within the assumptions and semantic rules of the DSL. A normal form is also only meaningful when the language clearly defines which rules apply and the order in which they execute.

## 1. What Is AST Normalization?

**AST normalization** is applying a set of rule-based transformations to a syntax tree to produce a more uniform representation. The input and output are usually ASTs, though some systems transform the AST into a normalized Intermediate Representation (IR).

For example, suppose a DSL allows two ways of writing a condition:

```text
order.total >= 1_000_000

order.total >= (1_000_000)
```

If parentheses are used only to group expressions and create no distinct meaningful structure, both ways of writing can produce the same AST:

```text
GreaterEqual
├── MemberAccess(order, total)
└── NumberLiteral(1000000)
```

In this case, the parser already eliminated syntactic differences when creating the AST. Other normalizations can be performed in later steps, such as converting shorthand syntax into a full structure or normalizing chains of logical expressions.

### 1.1. Normal Form

A normal form is a representation format defined by the rules of the system. If two trees have the same meaning within a defined scope, the goal of normalization can be to bring them into the same structural shape.

However, there is no single normal form suitable for every DSL. A rules language, a query DSL, and a workflow-description DSL have different constructs and transformations. The normal form must serve concrete processing steps.

### 1.2. Normalization Can Happen at Multiple Levels

Normalization can occur at:

- **Syntactic level:** dropping intermediate nodes, removing unnecessary parentheses, converting shorthand syntax into full nodes.
- **Structural level:** flattening nested nodes, standardizing how lists or operator chains are represented.
- **Name and literal level:** normalizing how resolved names, numbers, strings, or enum values are stored per DSL rules.
- **Semantic level:** replacing expressions with equivalent representations once required types and properties are known.
- **IR level:** reducing the program to primitive operations that the backend handles easily.

Not every project needs all these levels. Only transformations that serve real compiler or DSL tooling needs should be included.

## 2. Why Is Tree Normalization Needed?

### 2.1. Reducing the Number of Cases Later Steps Must Handle

If a single concept has multiple representations in the AST, the semantic analyzer, interpreter, or code generator may have to handle every variant. Normalization unifies them into one common structure so later steps are simpler.

For example, a DSL might allow writing `unless condition { action }` as shorthand syntax. If the system converts it into an `If` node with a negated condition, the interpreter only needs to handle one conditional construct.

### 2.2. Providing a Foundation for Analysis and Optimization

Optimizations are usually easier to write on a tree with a uniform structure. When `A and (B and C)` and `(A and B) and C` are normalized into an `And` node with an operand list, condition analyses can operate on the exact same form.

### 2.3. Comparison and Change Detection

Two ASTs may differ due to how they were written, even though their meanings are identical. If the system normalizes before comparing, it can detect actual changes in rules more easily. This is useful for configuration reviews, duplicate checks, hashing, or deciding whether recompilation is needed.

### 2.4. Consistent Code Generation

A code generator can rely on a canonical set of nodes instead of handling many surface syntaxes. That reduces special-case logic in the backend and helps multiple backends generate consistent results from the same model.

### 2.5. Tooling and Diagnostics Support

A normalized AST can help tools display rule structure, generate documentation, analyze dependencies, or find equivalent expressions. However, if the original user writing needs to be preserved so a formatter or IDE can display the text again, the system must preserve tokens, a CST, or source info alongside it.

## 3. How Does Normalization Differ from Optimization?

Normalization and optimization are often performed close together, yet they have different purposes.

| Aspect | Normalization | Optimization |
|---|---|---|
| Primary goal | Bring the tree into a uniform, easy-to-process form | Improve performance or reduce execution work |
| Motivation | Reduce representational and syntactic differences | Reduce time, memory, or number of operations |
| Result | Canonical, more stable structure | More efficient structure or execution plan |
| Example | Desugaring `unless` into `if not` | Eliminating repeated calculations or choosing an efficient filter order |
| Semantic preservation | Mandatory within language scope | Mandatory within language scope |

There are transformations that both normalize and optimize, such as constant folding. Classification depends on the pass's goal. What matters is not treating every transformation that shortens the tree as a safe optimization.

For example, transforming `x * 1` into `x` may be an algebraic simplification rule. However, if the `*` operator is overloaded or has side effects, or if numeric types have special rules, the transformation must be semantically verified before applying.

## 4. Common AST Normalization Transformations

### 4.1. Desugaring: Converting Shorthand Syntax into Core Syntax

**Desugaring** is converting convenient syntax (syntactic sugar) into a core construct that the system handles uniformly.

Suppose a DSL supports:

```text
unless order.isCancelled {
    notifyWarehouse(order)
}
```

The language may define `unless C { A }` as equivalent to `if not C { A }`. AST after desugaring:

```text
IfStatement
├── condition: Not
│   └── MemberAccess(order, isCancelled)
└── thenBranch
    └── Call(notifyWarehouse, order)
```

As a result, the interpreter only needs to understand `IfStatement` and `Not`; there is no need to separately implement `UnlessStatement` across every backend.

Desugaring must preserve variable scoping, evaluation order, and branch behavior. If shorthand syntax has different semantics from core syntax, one cannot simply swap nodes based on appearance.

### 4.2. Flattening Associative Expressions

A logical expression can produce a nested binary tree:

```text
A and (B and C)
```

Binary AST:

```text
And
├── A
└── And
    ├── B
    └── C
```

If the DSL defines `and` as associative with evaluation order preserved, it can be normalized into a list node:

```text
And
├── A
├── B
└── C
```

A flat representation makes it easier to traverse conditions, generate code, or apply analyses across multiple operands. Ordering must be preserved if evaluation is short-circuiting or subexpressions have side effects. Operands must not be arbitrarily reordered just because AND is considered commutative in pure Boolean logic.

### 4.3. Normalizing Access Chains

A DSL may allow multiple forms of property references. For instance, shorthand syntax `customerName` might be converted to `customer.name` if the DSL's semantics and scope clearly define that alias.

```text
// Surface syntax
customerName == "Lan"

// Normalized AST
Equal(
    MemberAccess(Identifier("customer"), "name"),
    StringLiteral("Lan")
)
```

Aliases should not be guessed merely from similar names. Conversion must rely on explicit declarations or language rules; otherwise, it may point to the wrong property.

### 4.4. Normalizing Literals

Literals can be written in multiple equivalent forms. For example, a DSL might accept digit separators `1_000_000` and `1000000`. The AST can store the parsed numeric value as the same numeric type rather than keeping two different strings.

For strings, extra care is needed. Different escapes can produce the same string value, yet not every string that looks alike is Unicode-equivalent. If the AST uses the decoded string value, raw text or source spans should be kept if formatters and diagnostics need the original spelling.

### 4.5. Normalizing Operators and Expressions

The parser can convert multi-syntax constructs into a canonical set of nodes. For example, if a DSL supports both `and` and `&&` as synonymous spellings, both can produce an `And` node. However, if two syntaxes have different semantics, they need separate nodes or distinguishing info.

Another example is a negated comparison:

```text
not (status == PAID)
```

which can be represented as:

```text
Not(Equal(status, PAID))
```

It can be converted further to `NotEqual(status, PAID)` if the DSL guarantees the two forms are equivalent across the types and missing values under consideration. If the DSL uses three-valued logic or custom equality, equivalence conditions must be proven before changing.

### 4.6. Constant Folding

Constant folding pre-computes expressions that depend solely on constants:

```text
2 + 3 * 4
```

can be transformed into:

```text
14
```

This transformation is useful once types and arithmetic rules are clear. Overflow, decimal precision, rounding, units, and error-producing operations must be considered. For instance, division by 0 must not silently turn into an arbitrary value.

### 4.7. Normalizing Declaration Structures

A DSL might allow declaring attributes in multiple forms, such as a short form and a full form:

```text
// Short form
name: String

// Full form
attribute name: String required
```

If the short form means the attribute is required by default, the parser or a desugaring pass can convert both into the same `AttributeDeclaration` node with `required = true`. Default rules must be explicitly defined; never guess them.

## 5. Normal Forms and Semantic Equivalence

The most important condition of normalization is semantic preservation. Two trees may differ in structure yet produce the same result in every permitted context. In that case, they can be considered semantically equivalent under the DSL's definition.

### 5.1. Equivalence Is Not Just Matching Results in One Example

Suppose `A and B` and `B and A` yield the same Boolean result in a specific case. That is not enough to conclude the two branches can be swapped in every program. If `A` or `B` has side effects, throws an error, or depends on short-circuiting, evaluation order can affect behavior.

Therefore, normalization must be based on operator semantics, data types, and subexpressions, not just a familiar algebraic rewrite.

### 5.2. Some Transformations Requiring Conditions

| Transformation | Conditions to examine |
|---|---|
| `x + 0` -> `x` | Numeric type and addition must guarantee identity; no unusual overloads or side effects |
| `A and (B and C)` -> `And(A, B, C)` | Associative semantics match and evaluation order is preserved |
| `not (A == B)` -> `A != B` | Compatible equality/inequality, including handling of null or unknown |
| `if true then X else Y` -> `X` | Condition is a pure constant and dropping the branch loses no required side effects |
| `1_000` -> `1000` | Both literals parse to the same value and original formatting need not be preserved on the node |
| `unless C { A }` -> `if not C { A }` | Same semantics for scope, ordering, and execution branches |

### 5.3. Normalization Can Depend on Types

A transformation may be safe for integers yet unsafe for other types. For example, `x * 1 = x` is a familiar rule for ordinary arithmetic, but a DSL might overload `*` for matrices, measurement units, or custom types. The transformation needs to know the resolved type.

Consequently, some passes should only run after name resolution and type checking. Rules based on type assumptions should not be applied before the system knows node types.

## 6. Ordering of Normalization Steps

Not every normalization can run immediately after the parser. A pipeline can be organized as follows:

```text
DSL text
    |
    v
Lexer and Parser
    |
    v
Initial syntactic AST
    |
    v
Syntactic desugaring
    |
    v
Name resolution and semantic checking
    |
    v
Type checking
    |
    v
Type-dependent / constant normalization
    |
    v
Normalized AST or IR
    |
    v
Interpreter / Code generator
```

This is a reference pipeline. Some syntactic normalizations can run before semantic analysis; those needing types or constants can only run after semantic info is available. A simple DSL might combine several steps into the same pass.

### 6.1. Splitting into Small Passes

Instead of writing one large function performing every transformation, split into passes with clear goals:

1. `DesugarPass`: convert shorthand syntax into core structures.
2. `ResolveNamesPass`: bind identifiers to corresponding declarations.
3. `TypeCheckPass`: determine types and check operations.
4. `NormalizeExpressionsPass`: normalize expressions according to known semantics.
5. `ConstantFoldPass`: pre-compute safe constant expressions.
6. `LowerToIRPass`: convert high-level AST into IR suited for the backend.

There does not necessarily have to be a separate pass for each item. Splitting passes should keep responsibilities clear, make testing easy, and avoid unnecessary repeated traversals.

### 6.2. Pass Ordering and Dependencies

For instance, constant folding needs to know numeric types and overflow rules. Desugaring an alias syntax may need to know which scope the alias is declared in. A pass should not run before the information it depends on is ready.

Dependencies can be described as:

```text
Parse
  |
  v
Desugar
  |
  v
Resolve names
  |
  v
Type check
  |
  +-------> Normalize typed expressions
                 |
                 v
             Constant fold
                 |
                 v
               Lower IR
```

## 7. How to Implement a Normalization Pass

A pass typically traverses the tree, inspects each node kind, and creates a new node or keeps the existing node if no change is needed.

### 7.1. Visitor or Recursive Transformer

Kotlin-style pseudocode example:

```kotlin
sealed interface Expr
data class NumberLiteral(val value: Long) : Expr
data class Add(val left: Expr, val right: Expr) : Expr
data class Multiply(val left: Expr, val right: Expr) : Expr

fun normalize(expr: Expr): Expr = when (expr) {
    is NumberLiteral -> expr
    is Add -> {
        val left = normalize(expr.left)
        val right = normalize(expr.right)

        when {
            left is NumberLiteral && right is NumberLiteral ->
                NumberLiteral(left.value + right.value)
            else -> Add(left, right)
        }
    }
    is Multiply -> {
        val left = normalize(expr.left)
        val right = normalize(expr.right)

        when {
            left is NumberLiteral && right is NumberLiteral ->
                NumberLiteral(left.value * right.value)
            else -> Multiply(left, right)
        }
    }
}
```

This is a minimal constant-folding example. A real compiler must check overflow and use the DSL's exact arithmetic types; the example above should not be treated as a complete rule set for all numeric types.

### 7.2. Creating New Nodes Instead of Mutating Arbitrarily

An immutable AST is usually convenient for writing passes: each transformation creates a new node if there is a change and reuses the old node if unchanged. This prevents one step from mutating a tree that another step is referencing.

With a mutable AST, node ownership, how parent-child links are updated, and how caches or semantic annotations are invalidated after changes must be clearly specified.

### 7.3. Passes Should Have Clear Inputs and Outputs

Each pass should document:

- The AST kind it accepts.
- Nodes or structures it may modify.
- Semantic assumptions required before running.
- Invariants the output tree must satisfy.
- Which source info and metadata are preserved.
- How errors are reported if input does not satisfy conditions.

This enables passes to compose without relying on implicit assumptions.

## 8. Termination, Idempotence, and Stability

A normalization system must ensure passes do not transform back and forth endlessly or produce unstable results.

### 8.1. Termination

For example, if one pass turns `A` into `B` while another turns `B` back into `A`, iterating until no changes remain will never terminate.

To prevent this:

- Define a clear transformation direction, e.g., from high-level syntax to core structures.
- Do not recreate shorthand syntax after desugaring it.
- Use a decreasing metric after each transformation if possible.
- Limit or detect cycles if iterating to a fixed point.

### 8.2. Idempotence

A normalization should generally be idempotent: running it again on an already-normalized result changes nothing further.

```text
normalize(normalize(AST)) = normalize(AST)
```

This property makes the pipeline predictable and supports caching. Not every pass needs standalone idempotence, but a canonical normalization pass should generally aim for it.

### 8.3. Determinism

The same input and the same rule version should produce the exact same normalized AST. Map iteration order, thread scheduling, or random time data must not affect tree shape.

Determinism is helpful for hashing, caching, reproducible builds, and change comparison. If the DSL intentionally allows declaration order to carry meaning, normalization must preserve that order.

## 9. Preserving Source Locations, Comments, and Formatting

A normalized AST may no longer retain the original text structure. This causes difficulties for diagnostics, formatters, refactoring, and IDEs if source info is lost.

### 9.1. Source Spans

Each node can store a span pointing to the source segment that produced it. When a node is replaced by multiple nodes, the system must specify whether new nodes inherit spans from the old node or from child nodes.

For example, `unless condition { action }` is transformed into `if not condition { action }`. The `If` node can keep the span of the entire `unless`; the `Not` node can keep the span of the condition or be marked as a compiler-generated synthetic node.

### 9.2. Synthetic Nodes

Nodes created during normalization may not correspond directly to user-written text. They can be marked synthetic while storing the origin or original node that generated them.

This helps the compiler distinguish errors originating in user code from errors caused by an internal transformation. When needed, error messages can point back to the original expression rather than a nonexistent position in the text.

### 9.3. Comments and Trivia

Comments, whitespace, and newlines usually do not affect semantics, yet matter to code-editing tools. If the AST discards them, formatters or refactoring tools may be unable to reconstruct text close to the original.

One solution is keeping a CST or token stream alongside the AST; another is attaching trivia to nodes/tokens. The choice depends on whether the DSL needs format-preserving transformations or only compilation and execution.

## 10. Name Normalization and Symbol Binding

An initial AST typically holds names in textual form. After name resolution, identifiers can be bound to a unique symbol instead of keeping only name strings.

For instance, two references to `total` in different scopes may point to different properties. After name resolution, the semantic model can attach a symbol ID to each node. Later steps working with symbol IDs avoid repeatedly comparing text names.

For DSLs supporting Unicode, name normalization must follow published policies, such as NFC and case-sensitivity rules. Declarations and references must go through the same pipeline. Case folding or normalization should not be silently applied to business string literals just because identifiers have their own rules.

## 11. Normalization Can Affect Ordering and Side Effects

This is one of the most important limits of AST normalization. A transformation that looks reasonable algebraically can alter program behavior.

### 11.1. Short-Circuiting

Suppose a DSL defines `and` with short-circuit semantics: if the left side is false, the right side is not evaluated. The expression:

```text
A and B
```

may not be equivalent to a form that evaluates both sides first and combines results if `B` has side effects or can raise an error.

When flattening an `And` tree, operand order and short-circuit semantics must be preserved.

### 11.2. Non-Commutative or Overloaded Operations

One must not automatically turn `A + B` into `B + A` if addition is not commutative for that data type, or if either expression has side effects.

### 11.3. Missing Values and Three-Valued Logic

With logic having `unknown` or `null`, familiar Boolean laws may need adjustment. For example, `not (A == B)` is not necessarily equivalent to `A != B` if equality and inequality handle missing values differently.

### 11.4. Exceptions and Runtime Errors

Evaluating a constant expression ahead of time can cause an error to occur at compile time instead of runtime. This may or may not be acceptable depending on DSL semantics. The compiler must clearly specify at which stage constant expression errors are reported.

## 12. Comparing AST Before and After Normalization

Example of a rule DSL with shorthand syntax:

```text
rule remoteShipping {
    unless destination.zone == "local" {
        shipping.fee += 15_000
    }
}
```

Initial syntactic AST could be:

```text
RuleDeclaration
└── UnlessStatement
    ├── Equal
    │   ├── MemberAccess(destination, zone)
    │   └── StringLiteral("local")
    └── Block
        └── AddAssignment
            ├── MemberAccess(shipping, fee)
            └── NumberLiteral(15000)
```

After desugaring:

```text
RuleDeclaration
└── IfStatement
    ├── Not
    │   └── Equal
    │       ├── MemberAccess(destination, zone)
    │       └── StringLiteral("local")
    └── Block
        └── AddAssignment
            ├── MemberAccess(shipping, fee)
            └── NumberLiteral(15000)
```

The interpreter only needs to support `IfStatement` and `Not` if `UnlessStatement` no longer exists after the pass. Source spans of the new nodes should link to the original `unless` position so errors and IDE tools can still point back to source code.

## 13. Normalization and Canonical Representation

When needing to compare two programs or compute a hash, a system can generate a canonical representation from the normalized AST.

For example, numeric literals with different digit separators can all be stored as the integer value `1000000`. Expressions with redundant parentheses can yield the same structure. A canonical serializer can write nodes, types, and values in a deterministic order to produce a stable hash.

Applications:

- **Caching:** using the normalized AST hash as a cache key for analysis or code generation results.
- **Deduplication:** identifying structurally equivalent rules within supported scope.
- **Diff:** focusing on structural changes rather than whitespace changes or equivalent literal spellings.
- **Audit:** recording rule versions and the processed representation.
- **Reproducible builds:** ensuring the same input and same compiler version produce a stable intermediate representation.

A canonical representation should not discard meaningful information. If declaration order affects execution priority, declarations must not be reordered merely to get a stable hash. Two forms can be generated: one keeping full semantics and one serving comparison in a narrowly defined scope.

## 14. Testing Normalizations

Testing a pass does not just verify that the output tree has the desired shape. Applicability conditions, stability, and semantic preservation must also be tested.

Useful test types:

1. **Structural tests:** specific inputs must yield the exact node kinds and parent-child relationships after the pass.
2. **Semantic tests:** evaluating the AST before and after on the same dataset must produce equivalent results per specification.
3. **Idempotence tests:** normalizing twice must yield the same result as once.
4. **Pass-ordering tests:** verify passes do not run before dependencies such as type info are available.
5. **Source-mapping tests:** errors on synthetic nodes still point to useful source positions.
6. **Edge-case tests:** null/unknown, overflow, side effects, short-circuiting, Unicode, and deeply nested structures.
7. **Non-applicability tests:** if rewrite conditions are unmet, the tree must remain unchanged or report appropriate errors.

For complex transformations, property-based testing can generate many valid ASTs and compare execution results before and after. This helps catch cases missed by manual examples.

## 15. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Treating any pass that shrinks the tree as safe normalization | Can alter results or side effects | Define semantic conditions for each rewrite |
| Normalizing before knowing types | Applies rules incompatible with actual types | Run passes after type checking when needed |
| Arbitrarily reordering operands | Alters short-circuiting or side-effect order | Keep order unless commutativity is proven allowed |
| Failing to keep source spans | Diagnostics point wrongly or cannot trace to original code | Preserve origin and source mapping |
| Merging all passes into one big function | Hard to understand dependencies and hard to test | Split passes by purpose and contract |
| Passes transforming back and forth | Pipeline never terminates or results are unstable | Set transformation direction, check cycles and idempotence |
| Implicitly normalizing string literals as well | Alters user data | Distinguish identifier policy from string contents |
| Using normalized AST to reconstruct original source | Loses comments, parentheses, and formatting | Keep CST/tokens/trivia alongside if needed |

## 16. Practical Design Principles

When building tree normalization for a DSL, the following principles can be applied:

- Define the specific purpose of the normal form: semantic analysis, execution, code generation, caching, or tooling.
- Only normalize meaningless differences or ones proven semantically equivalent.
- Split transformations into small passes with clear inputs, outputs, and preconditions.
- Run type-dependent passes after required type and symbol info are available.
- Preserve evaluation order and side effects strictly according to DSL semantics.
- Preserve source spans, origins, and trivia when tools need to trace back to text.
- Ensure passes terminate, are deterministic, and aim for idempotence.
- Test both tree structure and semantic equivalence.
- Version normalization rules because pass changes can affect caches and build outputs.

## 17. Conclusion

Tree normalization is the process of bringing an AST into a canonical representation so DSL processing steps operate more simply and consistently. Common techniques include desugaring, expression flattening, literal and name normalization, constant folding, and lowering to IR.

The core requirement is semantic preservation. Each transformation must account for data types, evaluation order, short-circuiting, missing values, side effects, and runtime errors. The pipeline also needs clear pass ordering, termination guarantees, and sufficient source info for diagnostics or IDEs.

A well-normalized AST makes semantic checking, execution, code generation, optimization, comparison, and caching easier. Choose a normal form tailored to the DSL's goals, apply only well-founded transformations, and test to ensure the normalized tree still expresses the author's original intent.
