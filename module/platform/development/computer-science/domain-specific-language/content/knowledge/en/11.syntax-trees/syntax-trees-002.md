# AST and Its Purpose

When building a Domain-Specific Language (DSL), the analyzer needs to convert the text written by a user into a structure that a program can understand and process. One of the most important structures for this job is the **Abstract Syntax Tree (AST)**.

An AST represents the core syntactic structure and meaning of a program using nodes with parent-child relationships. It preserves essential elements such as declarations, expressions, operations, function calls, and conditions, while typically omitting purely textual details like parentheses or delimiters that are unnecessary for subsequent processing steps.

In a DSL, the AST serves as the bridge between the syntax visible to the user and operations such as name checking, type checking, domain rule validation, interpretation, code generation, optimization, or building supporting tools. A well-designed AST allows these steps to operate on a structured model rather than repeatedly parsing raw text.

## 1. What Is an AST?

An AST is a tree-shaped data structure describing the meaningful components of a program. Each node represents a syntactic construct, such as:

- A program or module.
- A declaration of an entity, rule, workflow, or function.
- An assignment statement or an action call.
- An arithmetic or logical expression.
- A comparison, property access, or literal.

For example, the expression:

```text
order.total >= 1_000_000
```

can be represented by a tree consisting of a greater-than-or-equal comparison node, with two child branches for the property access `order.total` and the numeric literal `1_000_000`.

```text
       GreaterThanOrEqual
          /        \\
 MemberAccess      NumberLiteral
    /    \\          1_000_000
 Identifier  Property
   order      total
```

The tree shows that the comparison has two operands. The left operand is the `total` property of the `order` object; the right operand is a numeric value. A program can traverse the tree to check types, evaluate the expression, or transform it into another form.

An AST is "abstract" because it does not need to keep every character from the original text. Spaces, newlines, parentheses used for grouping expressions, and semicolons may not appear as separate nodes if they do not affect the structure to be processed. However, compilers usually store source location information alongside nodes for error reporting and editing tools.

## 2. Where Does the AST Sit in DSL Processing?

A typical pipeline from DSL text to execution results may consist of the following steps:

```text
DSL source file
     |
     v
Character decoding and input normalization per policy
     |
     v
Lexer: produces tokens
     |
     v
Parser: syntactic analysis
     |
     v
Parse tree / AST
     |
     v
Name resolution and semantic, type checking
     |
     v
Validated AST or IR
     |
     v
Interpreter / Code generator / Optimizer
     |
     v
Execution result or target program
```

Not every system has all these steps or uses the exact names shown in the diagram. A parser might create an AST directly; another system might create a parse tree and then convert it into an AST. A small DSL might skip a separate IR and evaluate the AST directly.

### 2.1. Lexer Produces Tokens

The lexer (lexical analyzer) reads a sequence of characters and groups them into tokens such as keywords, identifiers, literals, operators, and delimiters.

With the expression:

```text
order.total >= 1_000_000
```

the lexer might produce a conceptual token sequence:

| Token | Content |
|---|---|
| `IDENTIFIER` | `order` |
| `DOT` | `.` |
| `IDENTIFIER` | `total` |
| `GREATER_EQUAL` | `>=` |
| `NUMBER` | `1_000_000` |

The lexer does not need to decide whether `order` is a declared entity or whether `total` exists. Those tasks belong to semantic analysis later.

### 2.2. Parser Determines Structure

The parser (syntactic analyzer) receives tokens and checks whether they follow the DSL grammar. It identifies `order.total` as a property access expression and the entire expression as a comparison.

The parser also handles operator precedence and expression grouping. For instance, `A or B and C` needs to be parsed according to the precedence table defined by the DSL. The AST will reflect the determined grouping.

### 2.3. The AST Undergoes Semantic Analysis

Once the syntactic structure is available, the system can check whether names exist, whether properties have the right types, whether operators are applicable, and whether rules satisfy domain constraints.

For example, the expression `order.total >= 1_000_000` is syntactically valid, yet it can still be semantically invalid if `total` is of type `Date` or `order` does not have a `total` property.

## 3. How Does an AST Differ from a Parse Tree?

A parse tree, often also called a concrete syntax tree (CST), closely reflects the grammar structure used by the parser. An AST preserves the abstract structure important for program processing and usually omits nodes that only serve grammar rules.

For instance, an expression grammar might define:

```text
Expression  -> Expression ">=" Term
Expression  -> Term
Term        -> IDENTIFIER "." IDENTIFIER
Term        -> NUMBER
```

The parse tree may contain intermediate nodes `Expression`, `Term`, the dot token, and the operator token. The AST can simplify this to `GreaterThanOrEqual(MemberAccess(...), NumberLiteral(...))`.

| Criterion | Parse tree / CST | AST |
|---|---|---|
| Purpose | Show structure according to the grammar | Show abstract structure of the program |
| Level of detail | Usually retains many syntactic elements | Keeps only elements needed for processing |
| Intermediate nodes | May have many nodes matching grammar rules | Usually simplified by language concepts |
| Punctuation and parentheses | May be explicitly represented | Usually needs no separate nodes if only for syntactic grouping |
| Usage | Syntax parsing, formatters, tools needing to preserve text structure | Semantic checking, execution, code generation, optimization |

The boundary between CST and AST is not absolute. Some parsers create a structure that both preserves source details and has abstract nodes. Some tools call their structure an AST even though it still stores tokens and punctuation. What matters is understanding what information is retained and the intended purpose of that structure.

## 4. Example of Building an AST from an Expression

Suppose a DSL has the expression:

```text
(order.total >= 1_000_000) and (order.status == PAID)
```

According to precedence rules and parentheses, the expression has a logical AND node at the root. The left branch is the total amount comparison; the right branch is the status comparison.

```text
                 And
                /   \\
              Gte   Equal
             /  \\   /  \\
       Member  Number Member EnumValue
        / \\    1M   / \\    PAID
     order total    order status
```

The nodes can be represented with data types as follows (Kotlin-style pseudocode):

```kotlin
sealed interface Expr

data class Identifier(val name: String) : Expr
data class NumberLiteral(val value: Long) : Expr
data class EnumLiteral(val name: String) : Expr
data class MemberAccess(val target: Expr, val member: String) : Expr
data class Equal(val left: Expr, val right: Expr) : Expr
data class GreaterEqual(val left: Expr, val right: Expr) : Expr
data class And(val left: Expr, val right: Expr) : Expr
```

The corresponding AST can be constructed by nesting the objects:

```kotlin
val condition = And(
    left = GreaterEqual(
        left = MemberAccess(Identifier("order"), "total"),
        right = NumberLiteral(1_000_000)
    ),
    right = Equal(
        left = MemberAccess(Identifier("order"), "status"),
        right = EnumLiteral("PAID")
    )
)
```

The example above illustrates the node structure; a real parser builds them automatically from tokens rather than having the programmer write the tree by hand. Afterward, other steps can traverse `condition` to type-check or evaluate the result.

## 5. Designing AST Nodes

An AST needs to reflect the concepts supported by the DSL. If the DSL is used to describe business rules, nodes might include `RuleDeclaration`, `Condition`, `Action`, `EntityReference`, and various expression kinds. If the DSL is used for querying, nodes might include `Select`, `From`, `Join`, `Filter`, `GroupBy`, and `Sort`.

### 5.1. Program Nodes and Statement Nodes

A model typically has a root node representing the program or module, with a list of declarations underneath:

```kotlin
data class Program(val declarations: List<Declaration>)

sealed interface Declaration
data class EntityDeclaration(
    val name: String,
    val attributes: List<AttributeDeclaration>
) : Declaration

data class RuleDeclaration(
    val name: String,
    val condition: Expr,
    val action: Action
) : Declaration
```

This is a simplified model. A real DSL might also include imports, namespaces, comments, annotations, modifiers, and source locations.

### 5.2. Separating Expressions and Statements

An expression produces a value or result that can be used inside a larger expression. A statement represents an action or a control structure. Not every DSL needs to distinguish these two like a general-purpose programming language, but separating them clearly often makes AST design easier to understand.

For example:

- `order.total >= 1_000_000` is a Boolean expression.
- `shipping.fee = 0` can be an assignment statement or an action node depending on DSL semantics.
- `if condition then action` can be a control statement.
- `Money(100, VND)` can be an expression creating a monetary value.

### 5.3. Strongly Typed Nodes

Separate node types should be used for concepts with different semantics. `NumberLiteral`, `StringLiteral`, `BooleanLiteral`, and `NullLiteral` may all be literals, but they need to store values with appropriate types. `MemberAccess` differs from `FunctionCall`; `Assignment` differs from `EqualityComparison`.

Using a single generic node containing an arbitrary string name like `Operation("and", ...)` may seem simple initially, but it easily leads to scattered checks and bugs when adding operators. A typed node system helps the compiler and IDE handle each case with clear structure.

### 5.4. Lists and Parent-Child Relationships

A program node usually has a list of declarations; a block node has a list of statements; a function node has a parameter list and a body; a function call node has a callee expression and an argument list.

Not every relationship in the domain model should become a child node in the AST if it is a reference link to another declaration. For example, an `Identifier` in an expression can be resolved to a symbol or declaration via a symbol table. This link is usually stored in an annotation or a separate semantic structure.

## 6. Source Location Information in the AST

Although an AST omits many syntactic details, nodes usually need to keep source location (or source span) information. This information indicates which segment of the DSL file a node came from.

A span can contain:

- Source file or module.
- Start and end offsets.
- Start/end lines and columns, if the system needs them.
- Reference to the original token or text region.

Example data type:

```kotlin
data class SourceSpan(
    val file: String,
    val startOffset: Int,
    val endOffset: Int
)

data class NumberLiteral(
    val value: Long,
    val span: SourceSpan
) : Expr
```

When `order.total` does not exist, the checker can report an error right at the span of `MemberAccess`. When a user selects a node in an IDE, the tool can locate the exact corresponding text region.

With Unicode, offsets can be measured in bytes, code units, or code points. The parser and editor must agree on the conversion method. Otherwise, error messages may point to shifted positions when a file contains multi-byte characters or characters outside the BMP.

## 7. What Is an AST Used For?

An AST is not merely an intermediate output of the parser. It is a shared structure for many operations of the compiler, interpreter, and DSL development tools.

### 7.1. Semantic Checking

The parser can determine whether an expression is syntactically well-formed, but cannot always determine whether it makes sense in the domain. An AST allows the semantic analyzer to visit each node and check:

- Is the identifier declared?
- Does the property exist on the object type?
- Does the called function receive the right number and types of arguments?
- Can the operator be applied to the operand types?
- Is the value within a valid domain range?
- Does a rule reference an allowed state or action?

For example, `order.total >= 1_000_000` can be valid if `order` is an `Order` and `total` is `Money` or a numeric type with a compatible unit. If `total` is a `Date`, the semantic analyzer must reject comparing it with a numeric literal.

### 7.2. Name Resolution and Symbol Tables

The AST contains name-reference nodes, but to know which declaration a name points to, the system needs name resolution. A symbol table stores declarations in scope and enables identifier lookup.

For example, in:

```text
entity Order {
    total: Money
}

rule highValue {
    when order.total >= 1_000_000
    then markForReview(order)
}
```

The parser creates nodes for the identifier `order` and the member `total`. The name resolver looks up `order` in the rule's context, determines its type is `Order`, and then looks up the `total` property in the `Order` entity definition. The resolution result can be attached to the AST or stored in a semantic model.

### 7.3. Type Checking

The type checker determines the type of each expression and validates operations. For example:

- `Money + Money` may be valid when currencies match or conversion rules are defined.
- `Date + Integer` may mean adding a number of days if explicitly supported by the DSL.
- `String and Boolean` is typically invalid.
- The condition of `when` may be required to be Boolean.

The AST helps the type checker process expression structure by node kind. Check results can be recorded in the semantic model so the interpreter or code generator does not have to infer them again.

### 7.4. Execution with an Interpreter

An interpreter can traverse the AST and compute results directly. For example, for an `And` node, the interpreter evaluates the left branch and the right branch according to short-circuit rules if specified by the DSL. For a `MemberAccess` node, it reads the property from the execution environment.

Pseudocode:

```text
evaluate(NumberLiteral(value)) = value
evaluate(BooleanLiteral(value)) = value
evaluate(Equal(left, right)) = evaluate(left) == evaluate(right)
evaluate(And(left, right)) =
    evaluate(left) AND evaluate(right)
evaluate(MemberAccess(target, name)) =
    readProperty(evaluate(target), name)
```

The interpreter needs to clearly define how to handle runtime errors, missing values, division by zero, accessing nonexistent properties, and resource limits.

### 7.5. Code Generation or Translation to Another Language

A code generator can translate the AST into target-language source code, SQL, JSON, infrastructure configuration, or another representation. For example, a query DSL AST can be converted into parameterized SQL rather than arbitrary string concatenation.

```text
Query DSL AST
      |
      v
Name and type checking
      |
      v
SQL generator
      |
      v
SELECT ... WHERE ...
```

Generating code from a structured AST avoids manual text parsing and concatenation across multiple places. The generator must ensure escaping, parameterization, and type mapping suited to the backend.

### 7.6. Optimization

An AST can be transformed to simplify expressions or eliminate unnecessary work, provided semantics are preserved.

For example:

```text
not (A == B)
```

can be transformed into:

```text
A != B
```

This transformation may only be applied if the DSL defines `not`, equality, and inequality compatibly under the corresponding logic rules. With null/unknown values or types having special comparison behavior, the transformation might no longer be equivalent.

Other optimizations include constant folding, dead branch elimination, condition normalization, and merging filter operations. Every transformation needs clear semantic rules and equivalence tests.

### 7.7. Documentation Generation and IDE Tooling

The AST is the foundation for many tools:

- Syntax highlighting and navigation to declarations.
- Autocompletion of properties, functions, and keywords.
- Finding where an entity or rule is referenced.
- Renaming symbols across the entire program.
- Displaying structure trees or rule diagrams.
- Generating reference documentation from declarations.
- Providing quick fixes for common errors.

To support these features, the AST needs to link with source spans, symbols, and resolved data types. An AST that only holds string names without source info or a semantic model may not be enough for a good IDE experience.

## 8. AST in a Business Rules DSL Example

Suppose a DSL has the rule:

```text
rule freeShipping {
    when order.total >= 1_000_000 and order.status == PAID
    then shipping.fee = 0
}
```

The parser can generate a conceptual AST structure:

```text
RuleDeclaration
├── name: "freeShipping"
├── condition: And
│   ├── GreaterEqual
│   │   ├── MemberAccess(order, total)
│   │   └── NumberLiteral(1000000)
│   └── Equal
│       ├── MemberAccess(order, status)
│       └── EnumLiteral(PAID)
└── action: Assignment
    ├── target: MemberAccess(shipping, fee)
    └── value: NumberLiteral(0)
```

Subsequent processing steps can proceed as follows:

1. **Name resolution:** determine which entities or contexts `order`, `shipping`, `total`, `status`, and `fee` belong to.
2. **Type checking:** verify `total` can be compared with a monetary amount; `status` can be compared with the `OrderStatus` enum; the combined condition returns Boolean; `shipping.fee` accepts a valid monetary value.
3. **Domain checking:** confirm the rule has permission to modify the shipping fee, the condition violates no constraints, and the action is valid in the current stage.
4. **Build semantic model:** attach types and resolved symbol links to the structure.
5. **Execute or generate code:** the interpreter applies the rule to an order; or the compiler translates the rule into code for another rules engine.

The AST makes these steps independent of how the user wrote spaces or newlines. Two expressions with the same structure and semantics can produce equivalent ASTs regardless of differences in formatting.

## 9. Traversing and Transforming an AST

When an AST has many node kinds, a program needs an organized way to traverse it. Two common techniques are the visitor pattern and recursive traversal.

### 9.1. Recursive Traversal

For simple trees, each node-handling function can recursively call child nodes:

```kotlin
fun countNodes(expr: Expr): Int = when (expr) {
    is Identifier -> 1
    is NumberLiteral -> 1
    is MemberAccess -> 1 + countNodes(expr.target)
    is Equal -> 1 + countNodes(expr.left) + countNodes(expr.right)
    is GreaterEqual -> 1 + countNodes(expr.left) + countNodes(expr.right)
    is And -> 1 + countNodes(expr.left) + countNodes(expr.right)
}
```

This is a condensed example; a real AST needs to handle every node kind. Recursive traversal is easy to understand when the structure is small, but having many different operations can duplicate traversal logic.

### 9.2. Visitor Pattern

A visitor separates node structure from the operations to be performed on nodes. There can be visitors for printing the AST, type checking, evaluating expressions, generating code, or collecting symbols.

```kotlin
interface ExprVisitor<R> {
    fun visitIdentifier(node: Identifier): R
    fun visitNumber(node: NumberLiteral): R
    fun visitMemberAccess(node: MemberAccess): R
    fun visitEqual(node: Equal): R
    fun visitGreaterEqual(node: GreaterEqual): R
    fun visitAnd(node: And): R
}
```

Visitors are suitable when the AST has a relatively stable structure but requires many different operations. If new node kinds are added frequently, every visitor may need updating. Some languages use sealed classes, pattern matching, or algebraic data types to make the cases to handle explicit.

### 9.3. AST Transformations

A pass can take an AST and produce a new AST after modifying some nodes. For example, constant folding turns a pre-computable numeric expression into a single literal:

```text
Add(NumberLiteral(2), Multiply(NumberLiteral(3), NumberLiteral(4)))

-- after constant folding -->

NumberLiteral(14)
```

In systems that need to preserve source locations or comments, transformations must specify how source spans are preserved or merged. If the AST is used to print code back out, a parallel CST or original tokens may be needed so formatting details are not lost.

## 10. How Do AST, Semantic Model, and IR Differ?

These terms often appear together, yet serve different roles:

| Structure | Role | Examples of contained info |
|---|---|---|
| Parse tree / CST | Keeps structure close to the grammar and source text | Grammar nodes, tokens, parentheses, delimiters |
| AST | Represents abstract syntactic structure | Rules, AND expressions, comparisons, literals |
| Semantic model | Adds resolved meaning | Referenced symbols, expression types, entity relationships |
| IR (Intermediate Representation) | Representation suited for analysis, optimization, or code generation | Control flow, normalized operations, resolved references |

Not every project needs to split all four structures into four separate data types. An AST can be augmented with semantic annotations; an IR can look similar to an AST. Separating them is helpful when each stage has different requirements or multiple backends are needed.

For instance, the AST holds `MemberAccess(Identifier("order"), "total")`. After name resolution, the semantic model knows `order` is a variable of type `Order` and `total` is a property of type `Money`. The IR can lower that access into a field-read operation bound to a specific symbol ID.

## 11. AST in Internal and External DSLs

ASTs are commonly associated with external DSLs because a parser reads text and creates a tree. However, internal DSLs can also build an AST or a similar model.

With an external DSL:

1. The user writes text following a custom grammar.
2. The parser converts tokens into an AST.
3. Analysis and execution steps operate on the AST.

With an internal DSL:

1. The user writes function calls, builders, or lambdas in the host language.
2. DSL functions can execute immediately or create objects representing structure.
3. Builder objects can form an AST, query model, or workflow graph.

For example, a fluent query API:

```kotlin
query {
    from(Orders)
    select(Order::total)
    where { status == PAID }
}
```

can create a query tree containing `From`, `Select`, and `Where`. Even though the Kotlin parser handles the outer syntax, the DSL library can still build a domain AST to validate, optimize, and translate into SQL.

This demonstrates that an AST is a useful structural model for DSL processing, regardless of whether the syntax is external or embedded in a host language.

## 12. Designing a Good AST for a DSL

### 12.1. Reflect Domain Concepts

Nodes should carry names and structures that accurately express the concepts supported by the DSL. If the DSL has `Rule`, `Condition`, and `Action`, the AST should represent them clearly rather than merely storing a list of token strings.

### 12.2. Do Not Tie the AST Too Tightly to Text

An AST should not simply be a tree-shaped copy of the source file. Keep the information needed for semantic processing and tooling. If comments, whitespace, or original spelling need to be preserved, tokens/CST or source spans can be stored separately.

### 12.3. Use Clear Node Types

Node kinds should clearly distinguish expressions, declarations, statements, and literals. Clear node types help visitors and compilers handle each case in a controlled manner while minimizing invalid states.

### 12.4. Keep Source Spans and Diagnostic Information

Nodes should be able to link back to source locations for reporting errors, displaying warnings, and supporting IDEs. If a transformation builds a new node from multiple old nodes, define the source span of the resulting node.

### 12.5. Prefer Immutable Structures When Appropriate

An immutable AST prevents analysis steps from accidentally mutating data that another step is using. A pass can produce a new tree instead of modifying the old tree in place. This supports caching, parallel execution, and result comparison, though allocation overhead may need consideration.

### 12.6. Separate Semantic Links from Syntactic Structure

Avoid cramming all name resolution, type, permission, and runtime state information into syntax nodes if they have different lifecycles. A separate semantic model or annotations can keep the AST compact and reusable.

### 12.7. Define Error Policies and Error Nodes

The parser may encounter errors mid-file. For interactive tools like an IDE, stopping completely can disable support for the rest of the text. Some parsers generate an `ErrorNode` or incomplete node to continue parsing and provide multiple diagnostics. For batch compilers, the policy can be simpler, yet still needs accurate error reporting.

## 13. Limitations and Costs of Using an AST

An AST is useful, but it also introduces extra structures and processing steps to maintain.

- **Design cost:** nodes, data fields, types, and relationships must be defined for every DSL component.
- **Transformation cost:** the parser, semantic analyzer, interpreter, and generator must agree on the AST.
- **Language evolution:** adding new syntax may require adding nodes and updating every visitor or pass.
- **Source preservation:** a simplified AST can lose comments and formatting unless tokens/CST are stored separately.
- **Performance and memory:** large programs can create many nodes; structure, allocations, and caching need consideration.
- **Unnecessary complexity:** a very small DSL with only a few operations may use a simple representation directly without needing a large AST framework.

Therefore, an AST should be built according to actual processing needs. There is no need to design a general-purpose compiler system if the DSL only needs a small filter and can use a simple data structure.

## 14. Conclusion

An AST is an abstract syntax tree representing the meaningful structure of a DSL program. It is typically created after parsing and becomes the shared input for name resolution, type checking, domain rule validation, execution, code generation, optimization, and IDE tooling.

An AST differs from a parse tree in its level of abstraction and intended purpose: a parse tree closely follows the grammar, whereas an AST focuses on the structures required for program processing. A useful AST should have clearly typed nodes, preserve source location info when needed, separate semantic data appropriately, and have a consistent traversal or transformation mechanism.

When designing a DSL, start from the concepts the language needs to express, determine the operations to perform on that structure, and then choose a sufficient AST model. A well-designed tree makes DSL processing steps easier to extend, easier to test, and less dependent on how users format the text.
