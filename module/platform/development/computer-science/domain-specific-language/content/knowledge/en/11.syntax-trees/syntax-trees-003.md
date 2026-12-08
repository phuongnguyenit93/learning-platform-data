# Nodes and Tree Relationships

## 1. What Does a Syntax Tree Represent?

In a Domain-Specific Language (DSL), source text is organized into meaningful constructs: declarations, statements, expressions, names, values, and component groups. After the parser analyzes the text according to the grammar, the tool typically produces a tree-shaped data structure to represent those components. This structure forms the foundation for semantic checking, formatting, analysis, code generation, and execution.

A **node** represents a component in the syntactic structure. **Tree relationships** describe how nodes connect to one another, such as which node contains which, which is parent, which is child, and the order of child nodes. A tree has one root node, every other node has exactly one parent node, and there are no cycles along parent-child relationships.

For example, consider a hypothetical DSL:

~~~text
pipeline "daily-revenue" {
    source "orders.csv"
    filter status == "PAID"
    aggregate total = sum(amount)
}
~~~

The parser might create a conceptual tree:

~~~text
Pipeline
├── Name("daily-revenue")
├── Source
│   └── Path("orders.csv")
├── Filter
│   └── Equal
│       ├── Field("status")
│       └── String("PAID")
└── Aggregate
    ├── Target("total")
    └── Sum
        └── Field("amount")
~~~

The Pipeline node is the root of the tree in this example. It contains child nodes representing the pipeline name and declarations. The Filter node contains an Equal condition expression; this expression in turn contains two child nodes: a field reference and a string value. The tree expresses both the structure and containment relationships of the program.

## 2. Nodes Are the Basic Units of a Tree

Each node typically represents a kind of construct defined by the grammar or syntactic model. A node may carry its own data, contain child nodes, or perform both roles.

A node usually has several pieces of information:

| Component | Meaning | Example |
|---|---|---|
| Node kind | Indicates which construct the node represents | Pipeline, Filter, BinaryExpression |
| Value or attributes | Data attached to the node | Pipeline name, operator, literal |
| Child nodes | Components located inside the node | The two operands of a comparison |
| Source location | Corresponding position in the DSL text | File, line, column, character range |
| Metadata | Information for analysis or tooling | Inferred type, identifier ID, annotations |

Not every node kind needs every field. A literal node might contain only a value and a source location; a binary expression node needs an operator and two child nodes; a declaration node might contain a name, a parameter list, and a body.

### 2.1. Node Kind

The node kind determines how later stages understand and process the node. For example:

- PipelineDeclaration: pipeline declaration.
- SourceDeclaration: data source declaration.
- FilterStatement: filter statement.
- AggregateStatement: aggregate statement.
- IdentifierExpression: name reference expression.
- StringLiteral: string value.
- BinaryExpression: expression with a binary operator.

The names and number of node kinds depend on the language. One can create a dedicated node kind for each major construct, or use a few general kinds with a descriptor field. The design should make analysis operations easy to understand and minimize invalid states.

### 2.2. Node Attributes

Attributes are data stored directly on the node. For example:

~~~text
StringLiteral
    value = "PAID"
    sourceStart = 52
    sourceEnd = 58
~~~

The string value is semantic content; the source position lets tools point back to the text segment. For a comparison expression node, an attribute might hold the operator kind such as EQUALS, while the two operands are represented by child nodes.

Data belonging to the node itself should be distinguished from data represented by child nodes. For instance, the function name sum could be an attribute of CallExpression, or it could be a child IdentifierExpression node. Which choice is suitable depends on whether the language needs to treat the function name as an independent reference or just as a fixed part of the call construct.

### 2.3. Leaf Nodes and Internal Nodes

- A **leaf node** has no child nodes. Literals, identifier names, or tokens retained in the tree are usually leaf nodes.
- An **internal node** has at least one child node. Declaration nodes, statements, operations, and function calls are usually internal nodes.

For example:

~~~text
Add
├── Number(2)
└── Multiply
    ├── Number(3)
    └── Number(4)
~~~

Add and Multiply are internal nodes; the three Number nodes are leaf nodes. This structure reflects that multiplication is grouped before addition according to how the expression was parsed.

## 3. Relationships in a Tree

The parent-child relationship is the core relationship of a tree, but working with an AST also requires understanding ordering, arity, and kinds of relationships between nodes.

### 3.1. Parent-Child Relationship

If node A directly contains node B, A is the parent and B is the child. A node may have zero, one, or many child nodes.

~~~text
FilterStatement
└── EqualExpression
    ├── FieldReference
    └── StringLiteral
~~~

In the figure above:

- FilterStatement is the direct parent of EqualExpression.
- EqualExpression is the parent of FieldReference and StringLiteral.
- FieldReference and StringLiteral are siblings, because they share the same parent node.
- FilterStatement is an ancestor of the two leaf nodes.

The parent-child relationship is directed from the enclosing node to the component node. Moving from a node toward the root follows parent links; moving downward traverses child nodes.

### 3.2. Child Ordering

In the AST of a programming language, child order usually carries meaning. For example, in subtraction:

~~~text
Subtract
├── Left: Number(10)
└── Right: Number(3)
~~~

Swapping the two child nodes turns 10 - 3 into 3 - 10. Therefore, child lists must typically preserve the order of appearance or the semantic order specified by the grammar.

Some constructs may treat elements as an unordered set. However, if order affects execution, formatting, or results, the tree model must preserve that order. Data structures that do not guarantee ordering should not be used for a sequential list of statements.

### 3.3. Number of Child Nodes (Arity)

Arity is the number of operands or child nodes a construct takes:

- A unary node has one operand, e.g., NotExpression.
- A binary node has two operands, e.g., AddExpression.
- An n-ary node has a list of operands, e.g., AllExpression.

~~~text
Not
└── Field("enabled")

GreaterThan
├── Field("amount")
└── Number(100)

All
├── Condition A
├── Condition B
└── Condition C
~~~

Arity is usually enforced through data types or constraints when creating nodes. A binary addition node should not be created with only one operand; a list node can allow a variable number of elements per the grammar.

### 3.4. Containment vs. Reference Relationships

The parent-child relationship expresses tree structure. It differs from a reference relationship pointing to another declaration or object in the domain.

For example:

~~~text
let taxRate = 0.08

rule "calculate-tax" {
    set tax = subtotal * taxRate
}
~~~

The IdentifierReference("taxRate") node in the expression can reference the VariableDeclaration("taxRate") node. The two nodes do not necessarily have a direct parent-child relationship. One node is part of the expression; the other resides in a different declaration.

After semantic analysis, the tool can store a link from the reference node to the corresponding symbol, or store the symbol's identifier. This link supplements the syntax tree and often forms a separate relationship graph.

## 4. Parse Trees and ASTs

Two common structures are the Concrete Syntax Tree (CST, also called a parse tree) and the Abstract Syntax Tree (AST). They are closely related yet serve different purposes.

### 4.1. Concrete Syntax Tree

A CST closely reflects the rules of the grammar. It typically retains nodes corresponding to non-terminals, tokens, delimiters, and sometimes formatting elements.

For example, with the expression:

~~~text
amount + 2 * tax
~~~

a simplified CST could look like:

~~~text
Expression
└── AdditiveExpression
    ├── MultiplicativeExpression
    │   └── Primary
    │       └── Identifier("amount")
    ├── PLUS("+")
    └── MultiplicativeExpression
        ├── Primary
        │   └── Number("2")
        ├── STAR("*")
        └── Primary
            └── Identifier("tax")
~~~

The CST keeps the grammar layers and operator tokens. This is useful when mapping source structure accurately, handling syntax errors, or reformatting text.

### 4.2. Abstract Syntax Tree

An AST omits many syntactic details unnecessary for semantic operations. The tree for the same expression can be simplified to:

~~~text
Add
├── Identifier("amount")
└── Multiply
    ├── Number(2)
    └── Identifier("tax")
~~~

The AST highlights the meaningful structure: adding amount to the product of 2 and tax. Parentheses, precedence rules, or intermediate grammar layers do not necessarily need to be stored as separate nodes if they carry no extra meaning for later stages.

### 4.3. Comparing CST and AST

| Criterion | CST / Parse tree | AST |
|---|---|---|
| Goal | Reflect structure according to the grammar | Represent meaningful program structure |
| Token details | Usually retains many tokens and delimiters | May omit formatting tokens or unnecessary punctuation |
| Number of levels | May have many intermediate layers | Usually more compact |
| Relationship to grammar | Tightly coupled to grammar rules | Can be more independent of how the grammar is written |
| Source formatting | Convenient when keeping tokens and trivia | Needs extra source info or a CST to reconstruct verbatim |
| Semantic checking | Possible, but often cluttered with syntactic details | Usually more convenient for analyzing expressions and declarations |

Not every parser creates both a CST and an AST. Some parsers create an AST directly; some tools keep a CST for the IDE or formatter and convert it to an AST for analysis. The choice depends on whether whitespace, comments, and original spelling need to be preserved.

## 5. Modeling Common Node Kinds

When building an AST for a DSL, node groups should be identified based on domain constructs and the grammar.

### 5.1. Program and Declaration Nodes

The root node typically represents the entire file or compilation unit:

~~~text
Program
├── ImportDeclaration
├── VariableDeclaration
├── PipelineDeclaration
└── RuleDeclaration
~~~

The Program node can contain a list of top-level declarations. Declarations can be pipelines, rules, variables, modules, or other constructs depending on the DSL.

### 5.2. Statement Nodes

A statement represents an operation or a control structure:

~~~text
PipelineBody
├── SourceStatement
├── FilterStatement
├── GroupByStatement
└── OutputStatement
~~~

Each kind of statement can have its own set of child nodes. For example, FilterStatement contains a Boolean expression; OutputStatement contains the destination and output format.

### 5.3. Expression Nodes

An expression represents a value or a computation:

~~~text
GreaterThan
├── FieldReference("amount")
└── NumberLiteral(100)
~~~

An expression can be a literal, a name reference, a function call, an operation, a property access, or a conditional expression. Expression nodes are typically nested recursively, so the tree can have variable depth.

### 5.4. Literal and Identifier Nodes

Literals contain values written directly in the source:

- StringLiteral: character string.
- NumberLiteral: number.
- BooleanLiteral: true or false.
- NullLiteral: null value if supported by the DSL.

Identifiers name variables, fields, functions, or domain components. An identifier node in a declaration should be distinguished from an identifier reference node in an expression if they have different processing rules.

### 5.5. List Nodes and Optional Nodes

A declaration may contain a list of parameters, statements, or elements:

~~~text
FunctionCall("sum")
└── Arguments
    └── FieldReference("amount")
~~~

A list node may contain zero, one, or many child nodes. An optional component can be represented using a nullable value, an Optional type, or a specific node kind. A consistent representation should be chosen to distinguish "not provided" from "provided with an empty value".

## 6. Tree Relationships Through an Expression Example

Consider the expression:

~~~text
(price - discount) * quantity >= 100
~~~

Following precedence rules and parentheses, the AST can be:

~~~text
GreaterThanOrEqual
├── Multiply
│   ├── Subtract
│   │   ├── Identifier("price")
│   │   └── Identifier("discount")
│   └── Identifier("quantity")
└── Number(100)
~~~

The structure can be read from the root down:

1. The root node is a greater-than-or-equal comparison.
2. The left-hand side is multiplication.
3. The left operand of the multiplication is the subtraction of discount from price.
4. The right operand of the multiplication is quantity.
5. The right-hand side of the comparison is the number 100.

If the parentheses are changed:

~~~text
price - (discount * quantity) >= 100
~~~

the AST changes:

~~~text
GreaterThanOrEqual
├── Subtract
│   ├── Identifier("price")
│   └── Multiply
│       ├── Identifier("discount")
│       └── Identifier("quantity")
└── Number(100)
~~~

The two trees have different relationships and therefore represent two different calculations. An AST does not merely store tokens; it expresses how operands are combined.

## 7. Modeling Nodes in Java

In a DSL tool written in Java, interfaces, classes, records, or sealed hierarchies can be used to represent node kinds. The suitable structure depends on the Java version and expected extensibility.

### 7.1. Using Interfaces and Records

Simplified example with Java 17:

~~~java
sealed interface Expr
    permits NameExpr, NumberExpr, StringExpr, BinaryExpr {
}

record NameExpr(String name) implements Expr {
}

record NumberExpr(java.math.BigDecimal value) implements Expr {
}

record StringExpr(String value) implements Expr {
}

record BinaryExpr(
    Expr left,
    BinaryOperator operator,
    Expr right
) implements Expr {
}

enum BinaryOperator {
    ADD,
    SUBTRACT,
    MULTIPLY,
    DIVIDE,
    EQUALS,
    GREATER_THAN
}
~~~

Expr is the root type of the expression group. The records represent each specific node kind. BinaryExpr has two child nodes, left and right, along with an operator attribute.

Example of creating a tree:

~~~java
Expr expression = new BinaryExpr(
    new NameExpr("amount"),
    BinaryOperator.GREATER_THAN,
    new NumberExpr(new java.math.BigDecimal("100"))
);
~~~

A sealed type restricts which expression kinds may implement Expr according to the permits list. This is useful when the DSL has a controlled set of nodes. If external plugins need to define new nodes, an open model using regular interfaces may be more suitable.

### 7.2. Statement and Program Nodes

A separate type hierarchy can be created for statements:

~~~java
sealed interface Statement
    permits FilterStatement, OutputStatement, AggregateStatement {
}

record FilterStatement(Expr condition) implements Statement {
}

record OutputStatement(String path) implements Statement {
}

record AggregateStatement(String name, Expr expression)
    implements Statement {
}

record Program(java.util.List<Statement> statements) {
    Program {
        statements = java.util.List.copyOf(statements);
    }
}
~~~

Program contains an ordered list of statements. Using List.copyOf creates a list that cannot be modified via the record's returned reference, keeping the AST structure more stable after construction.

### 7.3. Enforcing Validity When Creating Nodes

Each node kind should enforce its invariants. For example:

- A binary expression node must have both operands.
- A declaration node needs a valid name.
- A list node should not contain null elements if the grammar forbids them.
- An aggregate node needs a function and an input expression.
- Child lists should preserve source order if order is meaningful.

Invariants can be checked in constructors or factory methods. This helps avoid creating an AST in an invalid state and simplifies subsequent analysis stages.

## 8. Source Locations and Auxiliary Information on Nodes

An AST containing only node kinds and values may suffice for a simple interpreter. However, practical DSL tooling typically needs to link each node to its position in the source text.

### 8.1. Source Span

A source span describes the text segment that produced the node:

~~~text
SourceSpan
    file = "daily.pipe"
    startLine = 4
    startColumn = 12
    endLine = 4
    endColumn = 28
~~~

Start and end character offsets can be stored instead of storing only line/column. From offsets, the tool can compute display positions or extract source snippets. Offsets must consistently count bytes, code points, or UTF-16 units to avoid position mismatches when the source contains Unicode characters.

### 8.2. Why Are Source Locations Needed?

Source locations are useful for:

- Reporting syntax and semantic errors at the exact position.
- Showing warnings on the relevant expression.
- Creating links from the AST back to source code in an IDE.
- Debugging and step-by-step execution tracing.
- Preserving comments or formatting when tools transform code.

For example, if sum(status) is invalid because status has a string type, the message can point directly to the FieldReference("status") node rather than reporting only a generic error on the whole statement.

### 8.3. Metadata and Inferred Data

After semantic analysis, nodes can be augmented with:

- Inferred data types.
- Referenced symbol or declaration identifier.
- Inserted type conversions.
- Constant checking results.
- Relevant warnings or diagnostics.

Analysis metadata should be separated from core syntactic data when possible. For example, the source AST can be immutable; analysis results are stored in a side table keyed by node ID or in an analyzed model. This avoids mutating the tree while multiple tools read it concurrently.

## 9. Trees and Graphs: Boundaries to Understand Clearly

An AST is typically modeled as a tree, yet the complete information of a program after analysis can form a graph.

### 9.1. Why Is an AST a Tree?

Structurally, every AST node has one position in the program:

- There is exactly one root node for a syntactic unit.
- Every other node has one parent node.
- A node may have multiple child nodes.
- There are no cycles along parent-child relationships.

Thanks to this property, recursive traversals can process the tree cleanly.

### 9.2. Why Can a Semantic Model Be a Graph?

A reference can point to a declaration elsewhere. Multiple references can point to the same declaration. Modules can depend on one another. Those links do not fit the parent-child relationship of a single tree.

For example:

~~~text
Declaration: taxRate
    ^ referenced by
    |
Expression in Rule A
    |
    | referenced by
    v
Expression in Rule B
~~~

The diagram above illustrates only reference relationships. In the actual structure, both expression nodes may sit in different branches of the AST yet reference the same symbol. If the same declaration node were made a child of multiple parents, the structure would no longer be a tree in the usual sense.

The common solution is to keep the AST with its own parent-child relationships, and then store semantic links via symbol IDs, a reference table, or an auxiliary graph. The two kinds of relationships should not be mixed without distinction.

### 9.3. Trees Are Not Necessarily Binary Trees

An AST is typically an n-ary tree, not a binary tree. A Program node can have hundreds of declarations; an AllCondition node can contain many subconditions; a FunctionCall node can have an arbitrary number of arguments.

Therefore, a structure with only left and right should not be forced onto every node. Only constructs that truly have two ordered components need two separate fields.

## 10. Tree Traversal

After building an AST, tools typically traverse the tree to check, transform, or execute it. Tree traversal is the process of visiting nodes in a defined order.

### 10.1. Preorder

Preorder visits the parent node first, then its child nodes:

1. Visit the current node.
2. Traverse each child node in turn.

With the tree:

~~~text
Add
├── Number(2)
└── Multiply
    ├── Number(3)
    └── Number(4)
~~~

The preorder sequence is: Add, Number(2), Multiply, Number(3), Number(4).

Preorder is useful when an enclosing declaration needs to be processed before its inner contents, such as creating a scope for a block and then analyzing child declarations.

### 10.2. Postorder

Postorder visits child nodes first before processing the parent node:

1. Traverse each child node.
2. Visit the current node.

With the tree above, the postorder sequence is: Number(2), Number(3), Number(4), Multiply, Add.

Postorder is suitable when a parent node's result depends on the computed results of its child nodes, such as evaluating an expression or generating a piece of code from subexpressions.

### 10.3. Inorder for Binary Trees

Inorder visits the left subtree, the current node, and then the right subtree. This traversal has a familiar meaning for binary trees and can produce infix operand-operator order for expressions.

However, a general AST can have more than two child nodes, so preorder and postorder are usually better suited for describing general traversal. For a specific node kind, a custom traversal order can be defined.

### 10.4. Breadth-First Traversal

Breadth-first traversal visits nodes level by level, starting from the root. It is useful for computing depth statistics, displaying the tree by layer, or finding a node closest to the root matching some criterion.

Not every AST task needs breadth-first traversal. Semantic analysis typically requires an order dependent on scopes and context, so a controlled recursive visitor is usually more appropriate.

## 11. Visitors and Operations on Trees

As the number of node kinds grows, many operations need to handle each node kind. The Visitor pattern separates node data structures from the algorithms executed on nodes.

Simplified visitor interface example:

~~~java
interface ExprVisitor<R> {
    R visitName(NameExpr node);
    R visitNumber(NumberExpr node);
    R visitString(StringExpr node);
    R visitBinary(BinaryExpr node);
}
~~~

Each node can provide an accept method to dispatch processing to the appropriate visitor method. An evaluation visitor can return a value; a tree-printing visitor can return a string; a type-checking visitor can return a data type or emit diagnostics.

### 11.1. Tasks Commonly Using Visitors

| Task | Result |
|---|---|
| Pretty printer | Formatted DSL text |
| Type checker | Data types and type errors |
| Semantic analyzer | Symbols, scopes, and constraints |
| Interpreter | Execution values or side effects |
| Code generator | Target code or configuration |
| Metrics visitor | Node count, depth, expression count, and statistics |
| Documentation visitor | Documentation or structural descriptions |

Visitors are particularly useful when there are many operations over the same set of node kinds. If the DSL is still small, direct recursive functions may be simpler. When choosing Visitor, keep in mind that adding a new node kind may require updating multiple visitors.

## 12. Tree Transformations

Some stages need to create a new tree from an existing AST, such as normalizing expressions, expanding syntactic sugar, optimizing, or lowering to IR.

### 12.1. Structural Transformations

For example, a DSL might allow the expression:

~~~text
amount >= 100
~~~

A normalization step might transform it into:

~~~text
GreaterThanOrEqual
├── FieldReference("amount")
└── NumberLiteral(100)
~~~

If the initial AST already has that exact structure, the normalization step may simply validate and keep it unchanged. For shorthand syntax, a transformer can expand it into the full structure.

### 12.2. Constant Transformations

An optimizer might simplify:

~~~text
Add
├── Number(2)
└── Multiply
    ├── Number(3)
    └── Number(4)
~~~

into:

~~~text
Number(14)
~~~

The transformation is only valid if the DSL's arithmetic semantics permit pre-computation, including type rules, precision, overflow, and side effects. Simplifications must not be applied based solely on tree shape when behavior could change.

### 12.3. Immutable vs. Mutable Trees

An immutable AST does not allow modifying nodes after creation. When transforming, the tool creates new nodes and reuses unchanged subtrees. This reduces bugs caused by state being mutated in multiple places.

A mutable AST allows changing child nodes or attributes directly. It can be convenient for some parsers or editors, but requires managing ownership, caches, and consistency when accessed by multiple components.

## 13. Tree Structure and Source Preservation

An AST typically omits details such as whitespace, unnecessary parentheses, and comments. This is convenient for analysis, yet makes it difficult to write the file back out close to the original.

### 13.1. Trivia

Trivia are components that do not directly participate in semantics but are meaningful for formatting, such as:

- Whitespace.
- Newlines.
- Comments.
- Certain optional delimiters.

A formatter or refactoring tool may need to keep trivia. They can be stored in the token stream, in a CST, or attached as location metadata alongside the AST.

### 13.2. Source Maps

A source map links generated nodes or code segments back to original source positions. When a DSL is compiled into Java, SQL, or another configuration, a source map allows backend errors to be mapped back to the original DSL statement.

For example, if an SQL query generated from a FilterStatement node fails, the tool can point the user to the filter line in the DSL file instead of showing only a position in the generated SQL.

### 13.3. Keeping Both a Source Tree and a Normalized Tree

An architecture may retain two representations:

- A source tree preserving the structure and info needed to link back to the original text.
- A normalized tree or IR representing the analyzed, simplified structure ready for execution.

Separating the two trees avoids losing source info during optimization. However, it increases memory cost and requires a mechanism to link nodes between representations.

## 14. Errors and Error Nodes in Trees

A parser may encounter invalid text yet still wish to continue parsing to report multiple errors. Some tools create error or missing nodes to preserve the structure of the remaining parts.

Source example:

~~~text
pipeline "daily" {
    filter status ==
    output "result.csv"
}
~~~

The parser might create an approximate tree:

~~~text
Pipeline
├── Name("daily")
├── Filter
│   └── ErrorExpression
└── Output("result.csv")
~~~

ErrorExpression indicates where an expression was missing or could not be parsed. Later stages must know how to handle error nodes: they can skip deep analysis, generate additional diagnostics, or refuse execution.

An AST containing error nodes must not be left unrecognized by the runtime. A program with syntax or semantic errors must not execute as if it were completely valid.

## 15. Invariants to Guarantee for a Tree

A reliable AST model needs clear invariants:

1. There is one root node per parsed syntactic unit.
2. Each child node has exactly one parent node in the tree.
3. There are no cycles in parent-child relationships.
4. Child node ordering is preserved when order is meaningful.
5. Node kinds and child counts conform to the grammar.
6. Required attributes are not missing.
7. Reference nodes and symbols are linked in a separate model without breaking tree structure.
8. Source locations are valid or explicitly marked as absent.
9. Error nodes are clearly identified and not treated as valid nodes at runtime.
10. Child node lists are managed consistently, avoiding unintended mutation.

Invariants can be checked in constructors, factories, AST validators, or parser unit tests. Ensuring valid tree structure early reduces repeated defensive checks across visitors and the runtime.

## 16. Workflow for Building a Tree from a DSL

A common processing workflow:

1. **Read source and create tokens.** The lexer recognizes keywords, names, literals, operators, and delimiters.
2. **Parse according to the grammar.** The parser identifies declarations, statements, and expression structures.
3. **Create nodes.** Each valid construct is turned into the appropriate node kind.
4. **Link child nodes.** The parser or AST builder attaches nodes following parent-child relationships and grammar order.
5. **Attach source locations.** Store source spans to support diagnostics and tooling.
6. **Validate AST structure.** Ensure required nodes, child counts, and node kinds match expectations.
7. **Semantic analysis.** Build scopes, resolve names, and check types and domain constraints.
8. **Create auxiliary links.** Store symbol references, type information, or metadata without corrupting tree relationships.
9. **Convert to IR or execute.** Use visitors or transformers to produce results.

Not every tool separates each step explicitly. A small parser might build the AST and check some constraints at the same time. For large DSLs, separating stages makes testing, grammar changes, and supporting multiple backends easier.

## 17. Common Mistakes

### 17.1. Confusing an AST with a Token List

A token stream preserves token order but does not necessarily express the semantic relationships between them. An AST must show which operator combines which operands, which block a statement belongs to, and what components a declaration contains.

### 17.2. Using One Node Kind for Every Construct

A generic node with dozens of nullable fields and Boolean flags can represent many cases, yet very easily creates invalid states. Specific node kinds or a sealed hierarchy usually make the structure clearer.

### 17.3. Failing to Preserve Child Order

Changing the order of statements or operands can alter results. Data structures that preserve order must be used when required by the grammar.

### 17.4. Mixing Reference Relationships into Parent-Child Relationships

A declaration can be referenced by many expressions. Making the same node a child of multiple parents causes the structure to no longer be a normal tree. Use symbol IDs or auxiliary links for references.

### 17.5. Dropping Source Locations Too Early

Without storing source locations, semantic error reporting, IDE linking, and mapping backend errors become difficult. Determine source-preservation needs before discarding information.

### 17.6. Failing to Distinguish CST from AST

A tree full of tokens may be needed for a formatter, while a leaner AST is suitable for runtime. Using a single structure for all purposes can make it overly complex or lose needed information.

### 17.7. Allowing Trees in Invalid States

If a node must have two children yet can be constructed with one, every visitor must handle the missing case. Invariants should be checked upon construction or at the parser boundary.

## 18. Self-Check Questions

1. What is a node in an AST? List the information typically stored on a node.
2. Distinguish leaf nodes from internal nodes using an expression tree.
3. Explain parent, child, sibling, and ancestor relationships.
4. Why does child node ordering matter for subtraction and statement lists?
5. Distinguish AST parent-child relationships from reference relationships to declarations.
6. How do CSTs and ASTs differ in goals and level of retained syntactic detail?
7. Represent the AST for the expression (price - discount) * quantity >= 100.
8. Why is an AST typically an n-ary tree rather than just a binary tree?
9. How do source spans and source maps support diagnostics or IDE tools?
10. What tasks can visitors be used for on a tree?
11. When the parser encounters an invalid expression, what is the role of an error node and how must the runtime handle it?
12. Propose node kinds and tree relationships for a DSL declaration in a domain you know.
