# Concrete and Abstract Syntax

When designing a Domain-Specific Language (DSL), a team needs to define both how users write or view programs and the semantic structure that tools process internally. These two aspects are commonly referred to as **concrete syntax** and **abstract syntax**.

**Concrete syntax** specifies the surface representation that users directly interact with: keywords, punctuation, naming conventions, element ordering, brackets, layout, or graphical notation. **Abstract syntax** describes the meaningful constructs of the language and how they combine with each other, independent of many specific presentation details. When processing a textual DSL, a parser typically transforms text written in concrete syntax into a syntax tree or abstract syntax model for subsequent checking and processing steps.

For example, a user may write a rule:

~~~text
when order.total > 1000 then approveOrder;
~~~

The concrete grammar defines the keyword `when`, the condition expression, the keyword `then`, the action, and the semicolon. The corresponding abstract structure can be a `ConditionalRule` node consisting of a comparison condition and an approval action. The execution engine cares about the condition–action relationship and business meaning, without needing to rely on how the user wrote the semicolon or line breaks.

Distinguishing these two aspects helps a DSL have both an understandable representation and a clear internal model that is easy to analyze, validate, transform, execute, and evolve across versions.

## 1. What is Concrete Syntax?

Concrete syntax is the set of rules defining how a program is written or presented. For a textual DSL, it describes the symbols and how they are arranged into valid constructs.

Common elements include:

- **Keywords:** reserved words that carry meaning in the language, such as `policy`, `when`, `then`, `otherwise`.
- **Identifiers:** names chosen by the author for variables, entities, rules, or components, such as `order`, `approveOrder`.
- **Constants and literals:** numeric, string, date-time, boolean, or domain values, such as `1000`, `"priority"`, `true`.
- **Operators:** symbols or words representing computations and comparisons, such as `+`, `>`, `and`, `in`.
- **Delimiters and grouping symbols:** parentheses, commas, semicolons, colons, or curly braces.
- **Combination rules:** the ordering and structure that allow elements to be composed into expressions, declarations, or statements.
- **Layout rules:** whitespace, newlines, indentation, or the arrangement of elements on screen.

For example, the following two snippets can be designed to represent the same rule:

~~~text
when order.total > 1000 then approveOrder;
~~~

~~~text
rule {
    condition: order.total > 1000
    action: approveOrder
}
~~~

The first snippet uses a conditional-sentence-like construct; the second uses a block labeled with `condition` and `action`. They differ in form, yet they can map to the same abstract structure if their semantics are defined identically.

### Textual Concrete Syntax

This is the common form in programming and configuration DSLs. Users enter text, and tools analyze characters, tokens, and structures according to a grammar.

For example:

~~~text
entity Customer {
    id: CustomerId
    email: EmailAddress
    status: CustomerStatus
}
~~~

Concrete syntax determines the `entity` keyword, how `Customer` is named, curly braces, colons, and how properties are listed. These choices affect readability, writability, formatting, and error detection.

### Graphical Concrete Syntax

Concrete syntax does not have to be textual. A graphical DSL can use boxes, connectors, icons, colors, and positions to represent a workflow or model.

For example, in a workflow DSL, a rectangle can represent an activity, a diamond can represent a decision, and arrows can represent control flow. Users drag and drop elements on screen; the tool converts that diagram into the corresponding abstract structure.

### Tabular or Form-Based Concrete Syntax

Some DSLs use tables, forms, or fixed-column structures. For instance, a pricing-rule DSL might use a table with columns `Condition`, `Discount`, and `Priority`. This representation still has a concrete syntax: column headers, cell types, row grouping, required-value rules, and how conditions are expressed.

Therefore, "concrete syntax" should be understood as a rule-governed presentation form, not synonymous with "character string."

## 2. What is Abstract Syntax?

Abstract syntax describes the kinds of meaningful constructs a DSL program can contain and the relationships between them. It focuses on the semantic components that must be retained while omitting many details that only serve writing or presentation.

For the example:

~~~text
when order.total > 1000 then approveOrder;
~~~

The abstract model can be described as:

~~~text
ConditionalRule
  condition:
    GreaterThan
      left: PropertyAccess(Name("order"), "total")
      right: NumberLiteral(1000)
  action:
    ActionCall("approveOrder")
~~~

This model expresses the essential structure and relationships: a rule has a condition; the condition is a greater-than comparison; the left side accesses the `total` property of `order`; the right side is the number `1000`; and the action calls `approveOrder`.

It does not need to store the semicolon, whitespace, or where the user placed line breaks to represent the meaning. If a tool needs to reformat the text or display errors at the exact location, source information can be kept in an auxiliary structure.

### Types of Abstract Nodes

An abstract syntax model typically has node types corresponding to constructs of the language:

| Node Type | Role | Example |
|---|---|---|
| `Program` or `Module` | Root of a program or compilation unit. | A policy file containing multiple declarations. |
| `Declaration` | Declares a concept, variable, entity, or rule. | `EntityDeclaration`, `PolicyDeclaration`. |
| `Statement` | An action or control construct. | `ConditionalRule`, `Assignment`, `ActionCall`. |
| `Expression` | An expression that produces a value or logical result. | `GreaterThan`, `LogicalAnd`, `PropertyAccess`. |
| `Type` | Type of a value or object. | `MoneyType`, `DateType`, `OrderStatusType`. |
| `Literal` | A constant value written in the program. | `NumberLiteral(1000)`, `BooleanLiteral(true)`. |
| `Reference` | A reference to a declaration or domain element. | Reference to `Customer` or `approveOrder`. |

Not every DSL needs all of these node types. The model should reflect the concepts actually present in the domain and the operations tools need to support.

### Abstract Syntax Is Not Full Semantics

An abstract structure shows how a program is organized, but it does not necessarily explain all business rules. For example, a `GreaterThan` node indicates a greater-than comparison; whether comparing two `Money` values requires the same currency unit may require separate type checking and domain semantics.

Thus, it is necessary to distinguish:

- **Abstract syntax:** valid structure and relationships between components.
- **Static semantics:** conditions that can be checked without execution, such as referenced names existing, compatible types, non-duplicate declarations, and structural rules.
- **Dynamic semantics:** behavior and outcomes when the program executes, such as fee calculation, state transitions, or exception handling.

A structurally valid AST can still contain a nonexistent reference or a mistyped expression. Conversely, an AST that passes static checking can still produce undesired business results if dynamic semantics or input data are incorrect.

## 3. How Do Concrete Syntax and Abstract Syntax Differ?

| Criterion | Concrete Syntax | Abstract Syntax |
|---|---|---|
| Goal | Defines how users write or view programs. | Defines the semantic structure of programs. |
| Elements | Keywords, tokens, punctuation, layout, symbols, or UI components. | Declaration nodes, expressions, statements, types, relationships, and references. |
| Presentation dependence | Directly depends on the representation form. | Largely independent of presentation details. |
| Primary stakeholders | DSL authors, DSL readers, UX designers, and parser/editor builders. | Language designers, semantic checkers, execution engines, code generators, and analysis tools. |
| Common changes | Changing keywords, delimiters, field ordering, formatting style, or symbols. | Adding or modifying node types, properties, relationships, or structural rules. |
| Role in processing | Serves as input for parsing and building structure. | Serves as the intermediate representation for checking, transformation, and execution. |
| Example | `when ... then ...;` | `ConditionalRule(condition, action)` |

Concrete syntax can be thought of as "the way it is said," and abstract syntax as "the structure of what is said." One meaning can be represented in multiple concrete ways; a written form is valid only if it follows the defined concrete syntax rules.

## 4. From Concrete Syntax to Abstract Syntax

For a textual DSL, the transformation process typically consists of lexical analysis, parsing, and building the abstract representation. Afterward, a semantic checker handles deeper constraints.

~~~mermaid
flowchart LR
    A[DSL Text] --> B[Lexical Analysis]
    B --> C[Token Stream]
    C --> D[Parsing]
    D --> E[Parse Tree / CST]
    E --> F[Build AST]
    F --> G[Semantic Checking]
    G --> H[Validated Model]
    H --> I[Execution or Code Generation]
~~~

Different tools and architectures may merge or split stages. A parser may build the AST directly without exposing a CST. For a graphical DSL, instead of a text lexer and parser, a UI handler can construct the model from the elements and connections manipulated by the user.

### 4.1. Lexical Analysis

Lexical analysis reads a character stream and groups characters into units called **tokens**. A token typically has a type, a value, and a source location.

For the DSL line:

~~~text
when order.total > 1000 then approveOrder;
~~~

The token stream might be:

| Order | Token Type | Value |
|---:|---|---|
| 1 | `WHEN` | `when` |
| 2 | `IDENTIFIER` | `order` |
| 3 | `DOT` | `.` |
| 4 | `IDENTIFIER` | `total` |
| 5 | `GREATER_THAN` | `>` |
| 6 | `NUMBER` | `1000` |
| 7 | `THEN` | `then` |
| 8 | `IDENTIFIER` | `approveOrder` |
| 9 | `SEMICOLON` | `;` |

Whitespace and newlines are usually skipped or retained as trivia depending on tooling needs. Tokens should still carry position information so error messages can point to the exact line and column.

### 4.2. Parsing

The parser receives the token stream and verifies whether it conforms to the grammar. It determines which tokens belong to declarations, expressions, statements, or other constructs.

If the DSL specifies that a statement must have the form `when Expression then Action ;`, a snippet missing `then` or missing an action will raise a syntax error. The parser can construct a parse tree reflecting how the grammar rules were applied.

### 4.3. Building the Abstract Structure

From the parse tree, a tool can construct an AST keeping only the components needed for subsequent steps. Parentheses, delimiters, and intermediate grammar nodes can be discarded if they do not carry independent meaning.

For instance, the parse tree may contain nodes for `WHEN`, `Expression`, `THEN`, `Action`, and `SEMICOLON`. The AST might retain only `ConditionalRule(condition, action)` along with the expression and action nodes.

### 4.4. Semantic Checking

After building the AST, the semantic checker can verify that:

- `order` is declared or provided in the current context.
- `total` is a valid property of type `Order`.
- The type of `total` can be compared with the literal `1000` according to domain rules.
- `approveOrder` is an action allowed to be invoked in this context.
- The author has permission to use that action if the DSL enforces authorization rules.
- The rule does not conflict with other constraints in the same policy.

These checks cannot be determined solely from whether tokens appear in the right order.

## 5. Concrete Grammar in EBNF

A formal grammar describes how concrete elements can combine into valid programs. A common notation is EBNF (*Extended Backus–Naur Form*).

For example, a policy DSL might have a simple grammar:

~~~ebnf
Program        = { Declaration } ;
Declaration    = PolicyDeclaration ;
PolicyDeclaration
               = "policy", Identifier, "{", { Rule }, "}" ;
Rule           = "when", Expression, "then", Action, ";" ;
Action         = Identifier ;
Expression     = Comparison ;
Comparison     = Primary, [ CompareOperator, Primary ] ;
Primary        = Identifier, [ ".", Identifier ]
               | Number
               | "(", Expression, ")" ;
CompareOperator = ">" | ">=" | "<" | "<=" | "==" | "!=" ;
Identifier     = Letter, { Letter | Digit | "_" } ;
Number         = Digit, { Digit } ;
~~~

Under this grammar, the program:

~~~text
policy OrderPolicy {
    when order.total > 1000 then approveOrder;
}
~~~

is a policy declaration containing one rule. The grammar governs element ordering and which tokens are allowed to appear.

### Terminals and Non-Terminals

- **Terminal:** a final symbol appearing in the program, such as `policy`, `{`, `}`, `when`, `then`, `;`, `>`, or an `Identifier` token recognized by the lexer.
- **Non-terminal:** a symbol representing a construct that can be expanded by other rules, such as `Program`, `PolicyDeclaration`, `Rule`, or `Expression`.

In EBNF, curly braces `{ ... }` typically denote zero or more repetitions; square brackets `[ ... ]` typically denote an optional element. Exact conventions can vary across tools, so grammar documentation should clearly state the notation used.

### Concrete Grammar Does Not Define All Meaning on Its Own

The grammar tells us that `order.total > 1000` is a syntactically valid comparison structure. It does not tell us what object `order` is, what type `total` has, what currency unit applies, or whether `approveOrder` is allowed to be called. Those conditions belong to the abstract model, semantic checking, and domain rules.

## 6. Parse Tree, CST, and AST

The concepts **parse tree**, **Concrete Syntax Tree (CST)**, and **Abstract Syntax Tree (AST)** are related, though not always used completely uniformly across tools.

### Parse Tree

A parse tree shows how a token stream is derived from grammar rules. It usually preserves both non-terminal and terminal nodes to explain why a string is considered syntactically valid under the grammar.

For the rule:

~~~text
when order.total > 1000 then approveOrder;
~~~

the parse tree can look conceptually like:

~~~text
Rule
├── "when"
├── Expression
│   └── Comparison
│       ├── Primary
│       │   ├── Identifier("order")
│       │   ├── "."
│       │   └── Identifier("total")
│       ├── ">"
│       └── Number("1000")
├── "then"
├── Action
│   └── Identifier("approveOrder")
└── ";"
~~~

This tree is useful for understanding the parsing process and diagnosing syntax errors.

### Concrete Syntax Tree (CST)

A CST typically retains structural details according to the concrete grammar. Depending on the tool, it may preserve tokens, punctuation, parentheses, comments, whitespace, or formatting information. A CST is especially useful for code editing tools that need to preserve the user's original writing style.

For example, if a user writes:

~~~text
when (order.total > 1000) then approveOrder ; // urgent orders
~~~

a CST or syntax structure with source information can preserve the parentheses around the expression, the space before the semicolon, and the comment `// urgent orders` so a formatter or editor retains them.

### Abstract Syntax Tree (AST)

An AST retains the abstract structure needed for analysis, transformation, or execution. It usually omits presentation details that do not affect meaning.

The AST for the example above can be represented as:

~~~text
ConditionalRule
├── condition: GreaterThan
│   ├── PropertyAccess
│   │   ├── Name("order")
│   │   └── Property("total")
│   └── NumberLiteral(1000)
└── action: ActionCall("approveOrder")
~~~

Forms written with or without parentheses can produce the same AST if the parentheses are only used for grouping without changing structure. Comments and whitespace are also typically omitted from a standard AST.

### Comparing CST and AST

| Criterion | CST | AST |
|---|---|---|
| Goal | Preserves structure according to concrete syntax. | Preserves semantic structure needed for processing. |
| Terminals and punctuation | Usually retained or accessible. | Usually removed if they carry no independent meaning. |
| Intermediate grammar nodes | Usually retained according to parser structure. | Can be simplified or merged. |
| Comments and whitespace | Can be preserved along with source positions. | Usually not stored in a basic AST. |
| Code reformatting | Useful for preserving original formatting. | Requires extra source information or a separate formatter. |
| Semantic analysis and execution | Usable, but contains many syntactic details. | Typically more convenient because the structure is condensed. |
| Common tools | IDE parsers, formatters, refactoring tools, and concrete syntax processors. | Type checkers, optimizers, interpreters, code generators, and analyzers. |

Not every system creates both a CST and an AST. Some parsers construct an AST directly; some tools store a rich CST and expose APIs to access the abstract structure. What matters is identifying what data must be retained for each tooling goal.

## 7. Designing the Abstract Syntax Model

The abstract syntax model should be designed as a language model, not merely an ad-hoc data structure. It determines what concepts can be represented and how subsequent processing steps interpret them.

### Identifying Core Construct Types

Start from the concepts and behaviors in the domain. For an order-policy DSL, the model might include:

- `Policy`: a policy consisting of a name and a list of rules.
- `Rule`: a rule consisting of a condition and an action.
- `Expression`: an expression producing a value or logical result.
- `PropertyAccess`: accessing a property of an object.
- `Comparison`: comparing two expressions.
- `Action`: an action permitted in the domain.
- `Literal`: a constant value.
- `Reference`: a reference to a declared variable, property, or action.

These construct types need clear relationships and types. For instance, `Rule.condition` must be an expression yielding a boolean result; `Rule.action` must be a valid action in the policy context.

### Representing with Data Types

One way to model abstract syntax in Java is by using sealed interfaces and records:

~~~java
sealed interface Expr
    permits NameExpr, PropertyExpr, NumberExpr, GreaterThanExpr {}

record NameExpr(String name) implements Expr {}

record PropertyExpr(Expr target, String property) implements Expr {}

record NumberExpr(java.math.BigDecimal value) implements Expr {}

record GreaterThanExpr(Expr left, Expr right) implements Expr {}

record ActionCall(String name) {}

record ConditionalRule(Expr condition, ActionCall action) {}

record Policy(String name, java.util.List<ConditionalRule> rules) {}
~~~

This is an illustrative model. In a real design, you may need more expression types, result types, stable identifiers, source location info, annotations, and structures for error reporting.

### Representing with a Metamodel

For large DSLs or model-driven DSLs, abstract syntax can be defined using a **metamodel**. A metamodel describes what element types can exist, their attributes, relationships between them, data types, and constraints.

For example, a metamodel might specify:

| Element | Attributes | Relationships and Constraints |
|---|---|---|
| `Policy` | `name: String` | Has 0 or more `Rule`; name is non-empty. |
| `Rule` | `description: String` | Has exactly one `condition` and one `action`. |
| `Condition` | — | Must produce a boolean result. |
| `Action` | `name: String` | Must reference a registered action. |
| `PropertyReference` | `name: String` | Must reference a property present on the target object's type. |

Metamodels are commonly used in Model-Driven Engineering (MDE) platforms, where models are treated as structured artifacts that can be validated, transformed, or used for code generation.

## 8. Relationship Between Abstract Syntax and DSL Semantics

The AST tells us what constructs a program consists of. To understand and execute the program, the DSL must define the meaning of each construct.

For example, the node:

~~~text
GreaterThan(left, right)
~~~

only expresses a greater-than comparison. Semantics must answer:

- Must both sides have the same type?
- Can `Money` be compared with an integer?
- How should two money values in different currencies be handled?
- If a property has no value, is the result `false`, an error, or an unknown value?
- Is the comparison evaluated at compile time or runtime?

### Static Semantics

Static semantics are rules that can be determined without running the program. For example:

- Referenced entity or action names must exist.
- The type of a condition expression must be boolean.
- A property may only be accessed on a type that defines that property.
- Declarations must not have duplicate identifiers within the same scope.
- An action must be permitted inside the rule type under consideration.

### Dynamic Semantics

Dynamic semantics describe behavior when the program executes. For example:

- Evaluating the condition against current order data.
- Invoking the approval action when the condition is true.
- Handling errors when the inventory service does not respond.
- Deciding whether subsequent rules continue to execute.
- Recording outcomes, events, or execution history.

### Validated Abstract Model

In some architectures, after semantic checking, the AST is enriched with type information, resolved references, or metadata. This can be seen as a semantic model or a resolved/typed AST. It saves the interpreter and code generator from having to re-resolve name and type information from scratch.

For example, `NameExpr("order")` after resolution can hold a reference to a variable or parameter of type `Order`. `PropertyExpr(..., "total")` can be annotated with type `Money`. The checker then has enough information to determine whether the comparison is valid.

## 9. One Meaning, Multiple Concrete Representations

An advantage of separating concrete and abstract syntax is that presentation can be changed without altering the semantic model as long as the semantics remain intact.

For example, a DSL can allow two declaration styles:

~~~text
when order.total > 1000 then approveOrder;
~~~

~~~text
rule {
    if: order.total > 1000
    do: approveOrder
}
~~~

Both can map to:

~~~text
ConditionalRule(
    GreaterThan(PropertyAccess(order, total), NumberLiteral(1000)),
    ActionCall(approveOrder)
)
~~~

This is useful when a DSL supports multiple interfaces: textual syntax for developers, a graphical UI for business users, or forms for simple configurations. Each representation can share the same abstract model and semantic checker.

However, two written forms should only map to the same structure when their meanings are genuinely equivalent. If one representation implies a different precedence or behavior, an abstract construct or metadata must capture that difference.

## 10. One Concrete Syntax Can Have Multiple Normalized Forms

Conversely, the same program can be written with differences in whitespace, line breaks, or parentheses while retaining the exact same meaning.

~~~text
when order.total>1000 then approveOrder;
~~~

~~~text
when (order.total > 1000)
then approveOrder ;
~~~

If the grammar permits both forms, the parser can generate the same AST. A formatting tool can select a canonical style, for instance:

~~~text
when order.total > 1000 then approveOrder;
~~~

This is why source formatting should be separated from the semantic model. The AST makes it possible to compare program structure without being affected by inconsequential formatting differences.

## 11. Expressions, Precedence, and Associativity

An important part of designing concrete syntax is defining the evaluation order of expressions. If a grammar does not clarify **precedence** and **associativity**, the same expression can be interpreted in multiple ways.

For example:

~~~text
a + b * c
~~~

Normally, multiplication has higher precedence than addition, so the abstract structure is:

~~~text
Add
├── Name(a)
└── Multiply
    ├── Name(b)
    └── Name(c)
~~~

Corresponding to `a + (b * c)`, rather than `(a + b) * c`.

### Stratified Grammar by Precedence

An expression grammar can be described in layers:

~~~ebnf
Expression  = Additive ;
Additive    = Multiplicative, { ("+" | "-"), Multiplicative } ;
Multiplicative
            = Primary, { ("*" | "/"), Primary } ;
Primary     = Number
            | Identifier
            | "(", Expression, ")" ;
~~~

In the example, `Multiplicative` sits deeper than `Additive`, so multiplication and division operators are grouped before addition and subtraction. Different parser implementations can use a precedence table or Pratt parser algorithm instead of an explicitly stratified grammar.

### Associativity

For the expression:

~~~text
a - b - c
~~~

if subtraction is left-associative, the AST will be:

~~~text
Subtract
├── Subtract
│   ├── Name(a)
│   └── Name(b)
└── Name(c)
~~~

Meaning `(a - b) - c`. If right-associative, the structural result would be `a - (b - c)`. A DSL must specify associativity rules for each operator, especially for non-associative operations like subtraction or division.

### Avoiding Ambiguous Grammars

An ambiguous grammar allows the same input string to produce multiple distinct parse trees. This makes it difficult for a parser to decide the semantic structure. This can be addressed by:

- Writing a grammar with clearly stratified precedence levels.
- Defining precedence and associativity in the parser.
- Requiring parentheses where explicit grouping is needed.
- Avoiding syntactic constructs that can be parsed in multiple unnecessary ways.

## 12. Abstract and Concrete Syntax in Graphical DSLs

In graphical DSLs, users manipulate shapes and connectors rather than typing character strings. Even so, presentation must still be separated from semantic structure.

For example, a workflow diagram has:

- A rectangle representing the `ReserveInventory` action.
- A diamond representing the `InventoryAvailable` decision.
- Arrows labeled `yes` and `no` representing branches.
- Start and end shapes representing entry/exit points of the workflow.

That is the graphical concrete syntax. The abstract model may contain:

~~~text
Workflow
├── Step(ReserveInventory)
└── Decision(InventoryAvailable)
    ├── Branch(condition = true, target = CreateShipment)
    └── Branch(condition = false, target = RequestReplenishment)
~~~

If a user moves a rectangle to another position without changing connections or meaning, the abstract model does not need to change. If the user changes the `yes` branch to a different activity, the abstract model must change.

### Is Graphical Position Semantic?

Usually, coordinates, sizes, background colors, and display positions are presentation information. They can be stored in metadata or a separate notation model. However, some graphical DSLs may assign meaning to position or spatial layout. In such cases, position is part of the semantics and must not be discarded as decorative metadata.

For example, in a UI layout DSL, component coordinates and sizes may directly determine the generated UI. In a workflow DSL, box positions on screen typically only make the diagram readable, while control order is expressed by connectors.

## 13. Mapping Between Concrete and Abstract Syntax

The relationship between the two syntax layers is commonly called a **mapping**. For textual DSLs, the parser performs the mapping from concrete structures to the AST. For modeling tools, a UI handler can construct the AST from graphical objects.

### One-to-One, One-to-Many, and Many-to-One Mappings

The relationship is not always one-to-one:

- **One concrete construct to one abstract node:** an `entity Customer` declaration can produce one `EntityDeclaration` node.
- **One concrete construct to many nodes:** a shorthand syntax can expand into multiple AST nodes or a normalized node structure.
- **Many concrete constructs to one node:** multiple equivalent written forms can produce the same AST type.
- **One abstract node to many concrete forms:** the same AST can be serialized to text, JSON, a table, or a graphical diagram.

For example, the shorthand syntax:

~~~text
allowPaidOrders;
~~~

can be normalized into an equivalent structure:

~~~text
when order.payment.status == ACCEPTED then allowOrder;
~~~

If both written forms are defined to have the same meaning, the parser can generate the same AST. Shorthand syntax helps users write common cases quickly; the AST preserves a canonical structure for uniform processing.

### Normalization

Normalization converts multiple valid representations into a single unified structural form. For example, aliases or shorthand syntax can be expanded into canonical structures before semantic checking.

Normalization helps:

- Reduce the number of cases the semantic checker must handle.
- Simplify the execution engine or code generator.
- Make program comparison easier.
- Allow multiple concrete syntaxes to share the same model.

However, normalization needs to preserve source information if tools must display the original written form or pinpoint exact error locations.

## 14. Source Information and Diagnostics

ASTs usually drop presentation details, yet DSL developer tooling still needs to know which text span an AST node came from. Therefore, many systems store a **source location** or **source span** on each node.

Source information can include:

- File name or document identifier.
- Start and end positions by character or byte offset.
- Start/end line and column numbers.
- Corresponding original token or text snippet.
- Links to associated comments or trivia if needed.

For example, if `order.total` is invalid because `total` does not exist, the error message can point directly to the `total` segment instead of merely reporting "invalid program."

~~~text
policy OrderPolicy {
    when order.totla > 1000 then approveOrder;
                 ^^^^^
}

Error: Order does not have property 'totla'. Did you mean 'total'?
~~~

To achieve this, the parser or AST must preserve source locations, and the semantic checker must associate errors with the corresponding nodes.

### Comments, Whitespace, and Trivia

Comments and whitespace generally do not affect semantics, yet they matter for formatters, documentation, and code refactoring. A compiler-oriented parser might discard them; an IDE-oriented parser might store them in a CST or a separate trivia structure.

For example, an identifier-renaming tool needs to update the right token in source while preserving comments and formatting. If only an AST without locations or source structure exists, rewriting code can lose the original layout.

## 15. Abstract Syntax in Downstream Processing Steps

Once an AST is available, multiple tools can operate on the same model:

| Tool or Processing Step | How the AST Is Used |
|---|---|
| Name resolution | Traverses declarations and references to build a symbol table, detecting undeclared names or duplicate declarations. |
| Type checking | Assigns types to expressions and verifies operators and parameter types. |
| Domain rule checking | Verifies invariants, states, permissions, and business constraints. |
| Interpreter | Traverses the AST and executes behavior according to DSL semantics. |
| Code generator | Translates the AST into target platform source code or configuration. |
| Optimizer | Transforms structure while preserving semantics. |
| Static analysis | Finds unreachable code, conflicting rules, or unused references. |
| Visualizer | Displays the DSL structure as a tree, graph, or diagram. |
| Version comparison | Compares nodes and relationships rather than merely diffing raw text strings. |

For example, a code generator can translate `ConditionalRule` into Java code, a workflow configuration, or an API call. Because it works on the AST, it does not need to know whether the user wrote `when ... then ...` syntax or `rule { ... }` block syntax.

## 16. Separating the Abstract Model from Storage Format

An AST or metamodel describes the structure of a program, whereas a storage format describes how data is serialized. The two concepts are related but not identical.

For example, a policy can be saved as JSON:

~~~json
{
  "kind": "ConditionalRule",
  "condition": {
    "kind": "GreaterThan",
    "left": {
      "kind": "PropertyAccess",
      "target": { "kind": "Name", "value": "order" },
      "property": "total"
    },
    "right": { "kind": "NumberLiteral", "value": 1000 }
  },
  "action": {
    "kind": "ActionCall",
    "name": "approveOrder"
  }
}
~~~

JSON is a serialization format. The `kind`, `condition`, `left`, `right`, and `action` values reflect the chosen abstract model. That same AST can be stored in binary format, XML, a database, or constructed directly in memory.

A DSL can have multiple interchange formats while still sharing a single metamodel. This is useful when integrating with external systems, versioning models, or building graphical interfaces.

## 17. Validating Concrete and Abstract Syntax

Validating a DSL program should be performed across multiple layers.

### Concrete Syntax Validation

Common questions include:

- Are the tokens valid?
- Are keywords placed in the right positions?
- Are brackets balanced?
- Do declarations conform to the grammar structure?
- Can expressions be parsed deterministically?
- Do symbols or names follow lexical rules?

### Abstract Structure Validation

After constructing the AST, verify:

- Do nodes have the right types and expected number of relationships?
- Are required attributes present?
- Does a `Policy` contain only allowed declaration types?
- Does a `Rule` have exactly one condition and one action?
- Do lists and relationships satisfy specified multiplicities?

### Semantic Checking

Next, verify names, types, business rules, permissions, and dependencies. For instance, an `ActionCall` might be structurally valid while its action name is unregistered; a `GreaterThan` might be structurally valid while its two sides cannot be compared.

Layering errors helps users fix the right issue. A missing `;` is a syntax error; referencing a nonexistent `approveOrdre` is a name-resolution error; comparing `Money` with `Date` is a type error; approving an unpaid order is a domain rule violation detected at runtime or during semantic checking depending on available data.

## 18. Designing Usable Concrete Syntax

Concrete syntax is what users see regularly, so readability and writability in real work must be considered.

### Use Consistent Domain Terminology

Keyword, property, and action names should reflect the terms established in the domain. If the business team calls it an "order," avoid arbitrarily mixing `order`, `purchase`, and `transaction` for the same concept.

### Keep Syntax Consistent

Constructs of the same kind should follow the same conventions. For example, if property declarations use a colon, avoid using an equals sign for the same purpose in another construct without a clear reason.

### Minimize Ambiguity

The grammar should avoid situations where a string can be interpreted in multiple ways. Whenever possible, clearly specify precedence, expression grouping, block scope, and statement termination.

### Provide Error Messages Close to Domain Terminology

A message like "expected token 17" is less helpful than "Missing keyword `then` after rule condition." Tools should attach errors to the source span and explain valid constructs.

### Support Standard Formatting

A formatter ensures programs share a uniform layout. The formatter should preserve semantics, handle comments sensibly, and never silently alter business structure.

### Consider Extensibility

New keywords, new constructs, and shorthand syntax can affect legacy programs. Avoid keywords likely to collide with user identifiers, and maintain clear versioning rules.

## 19. Syntax Changes and Their Impact on the AST

Not every concrete syntax change requires changing the abstract syntax.

| Change | Does the AST Need to Change? | Reason |
|---|---|---|
| Changing whitespace or indentation rules | Usually no | Only formatting changes. |
| Making `;` optional | Usually no | Statement structure and semantics do not change. |
| Renaming keyword `when` to `if` | Possibly no | If it still represents the same rule type without changing meaning. |
| Adding shorthand syntax for a common rule | Possibly no | The new syntax can normalize into the existing AST. |
| Adding a new expression type | Usually yes | The AST must represent the new construct and semantics. |
| Adding a new state to a domain concept | Possibly yes | The metamodel or domain type must support the new state. |
| Changing the meaning of an operator | Possibly needed | AST semantics change even if the surface form stays the same. |
| Switching from sequential rules to parallel rules | Usually yes | The model must represent new execution relationships or control structures. |

Distinguishing syntax changes from model changes helps control compatibility. A parser can support both old and new syntax while producing the same AST; conversely, if the AST changes, checkers, execution engines, code generators, and related tools may need updates.

## 20. Versioning Syntax and Models

Long-lived DSLs often need to evolve both concrete syntax and the abstract model. Language versions and policies for handling programs written in older versions must be established.

Several strategies include:

- Tagging the DSL version in files or project configuration.
- Maintaining backward-compatible parser support for old syntax during a transition period.
- Migrating old ASTs to the new metamodel via a migration step.
- Marking old syntax as deprecated and providing a replacement form.
- Building formatters or migration tools to rewrite source code to new syntax.
- Testing that old programs preserve behavior when changes are purely presentational.
- Documenting semantic changes that could alter execution outcomes.

For example, version 1 uses:

~~~text
when order.paid then confirm;
~~~

Version 2 normalizes it to:

~~~text
when order.payment.status == ACCEPTED then confirm;
~~~

If both forms are defined as equivalent in the domain, the version 2 parser can support the old syntax as an alias and build the same canonical abstract structure. If the meaning of `paid` has changed, it cannot be treated merely as a syntax rename; migration rules and business impact must be specified.

## 21. Design Process from Concrete to Abstract Syntax

A practical workflow can follow these steps:

1. **Discover domain concepts:** identify entities, actions, conditions, states, and rules to be represented.
2. **Identify users and use cases:** who will write or edit the DSL, what work they need to express, and what tools will be used.
3. **Sketch concrete syntax:** write representative examples; choose keywords, operators, delimiters, grouping, and formatting.
4. **Define the grammar:** describe valid structure using EBNF or an appropriate notation; specify expression precedence and associativity.
5. **Design the abstract model:** define node types, attributes, relationships, multiplicities, and structural constraints.
6. **Define the mapping:** specify which abstract node or relationship each concrete construct translates into.
7. **Build the parser or converter:** construct the CST/AST and retain needed source information.
8. **Add semantic checking:** name resolution, type checking, domain rules, and permissions.
9. **Integrate execution or code generation:** process validated ASTs according to defined semantics.
10. **Validate with examples:** test valid syntax, invalid syntax, expected ASTs, semantic errors, and execution results.
11. **Maintain versions:** manage changes across syntax, metamodel, parser, and existing DSL programs.

Syntax examples and the abstract model should be designed together. Focusing solely on syntax without knowing the required internal structure can produce a hard-to-parse language. Designing only an AST without trying to write real programs can yield a clunky concrete syntax unsuitable for users.

## 22. End-to-End Example: Order Policy DSL

Suppose we need a DSL for declaring order confirmation rules. A concrete program:

~~~text
policy OrderPolicy {
    when order.payment.status == ACCEPTED
         and order.items.count > 0
    then confirmOrder;
}
~~~

### Main Tokens

| Token | Value |
|---|---|
| `POLICY` | `policy` |
| `IDENTIFIER` | `OrderPolicy` |
| `LBRACE` | `{` |
| `WHEN` | `when` |
| `IDENTIFIER` | `order` |
| `DOT` | `.` |
| `IDENTIFIER` | `payment` |
| `DOT` | `.` |
| `IDENTIFIER` | `status` |
| `EQUALS_EQUALS` | `==` |
| `IDENTIFIER` | `ACCEPTED` |
| `AND` | `and` |
| `IDENTIFIER` | `order` |
| `DOT` | `.` |
| `IDENTIFIER` | `items` |
| `DOT` | `.` |
| `IDENTIFIER` | `count` |
| `GREATER_THAN` | `>` |
| `NUMBER` | `0` |
| `THEN` | `then` |
| `IDENTIFIER` | `confirmOrder` |
| `SEMICOLON` | `;` |
| `RBRACE` | `}` |

The list above is simplified for illustration; a real lexer also stores token types, source positions, and may distinguish identifiers from keywords depending on language rules.

### Conceptual AST

~~~text
Policy(name = "OrderPolicy")
└── Rule
    ├── condition: LogicalAnd
    │   ├── Equal
    │   │   ├── PropertyAccess(order.payment, status)
    │   │   └── EnumLiteral(ACCEPTED)
    │   └── GreaterThan
    │       ├── PropertyAccess(order.items, count)
    │       └── NumberLiteral(0)
    └── action: ActionCall(confirmOrder)
~~~

### Semantic Checks

After constructing the AST, the tool needs to verify:

1. `OrderPolicy` is a valid name and does not collide with another declaration in scope.
2. `order` exists in the policy's execution context.
3. `payment` and `status` are valid properties under the `Order` model.
4. The type of `status` allows comparison with `ACCEPTED`.
5. `items.count` returns a numeric type comparable with `0`.
6. Both sub-expressions of `and` return booleans.
7. `confirmOrder` is a registered action and permitted to be called in this policy.
8. Order confirmation conditions align with approved business rules.

### Execution Meaning

If the condition evaluates to true, the interpreter or execution component can invoke the order confirmation action. If the condition is false, the action is not invoked. The policy must define how results are recorded, how errors are handled when confirmation fails, and whether other rules continue to be evaluated.

### An Alternative Concrete Syntax

If the DSL provides a block form:

~~~text
policy "OrderPolicy" {
    rule {
        condition = order.payment.status == ACCEPTED and order.items.count > 0
        action = confirmOrder
    }
}
~~~

the parser can construct the exact same AST structure. This lets the team alter the written style or provide a graphical editor without rewriting the semantic checker and execution engine, provided the mapping preserves semantics.

## 23. Common Pitfalls

**Equating concrete syntax with abstract syntax.** A team might assume an AST is merely a copy of bracketed text. In reality, an AST should express semantic structure and can strip away many syntactic details.

**Assuming the AST is all of semantics.** The AST describes structure; types, references, constraints, and runtime behavior must be defined through other semantic steps.

**Designing the parser before understanding the domain.** A grammar can look clean yet fail to express domain terminology and business rules accurately. Start from domain examples and concepts.

**Designing an AST too close to concrete syntax.** If the AST contains excessive nodes just to mirror punctuation or keywords, downstream processors become coupled to concrete formatting and struggle to support multiple representations.

**Discarding all source information.** Stripping positions, comments, and original tokens makes formatters, IDEs, and error messages work poorly. Decide what information belongs in a CST or metadata.

**Leaving the grammar ambiguous.** Failing to specify precedence, associativity, or block scope can cause the parser to build unexpected structures.

**Mapping syntaxes with different meanings to the same AST.** When a mapping drops semantic distinctions, programs can execute incorrectly. Only normalize forms that are truly equivalent.

**Confusing the AST with the storage format.** JSON or XML are serialization formats; they are not automatically the abstract model. Define a format-independent metamodel if multiple persistence formats are needed.

**Changing syntax without considering compatibility.** A new keyword can conflict with old identifiers; an AST change can impact the parser, validator, and interpreter. Maintain versioning and migration rules.

## 24. Design Review Questions

When reviewing a DSL, a team can discuss the following questions:

- Does the concrete syntax fit the users and domain terminology?
- Can a DSL program be read without understanding implementation details?
- Does the grammar clearly specify keywords, identifiers, expressions, and block structures?
- Do expressions have explicit precedence and associativity?
- Does the abstract syntax reflect domain concepts rather than copying every punctuation mark?
- Do abstract nodes have clear types, attributes, and relationships?
- How does each concrete syntax form map to the AST?
- Do multiple concrete forms represent the same meaning?
- Does the AST retain sufficient source information for errors, formatting, and editing?
- How are syntax, structural, type, and business-rule checks divided?
- Which legacy programs and tools are affected by changes to syntax or the metamodel?
- Are there test examples proving the parser builds the right AST and the AST is processed properly?

## 25. Expected Deliverables When Designing Both Syntax Layers

A clear DSL design typically produces the following outputs:

1. **Concrete syntax specification:** program examples, token list, lexical rules, grammar, and formatting rules.
2. **Abstract syntax model:** list of node types, attributes, relationships, types, and structural constraints.
3. **Mapping specification:** how each concrete construct translates into an AST node or corresponding model element.
4. **Semantic rules:** name resolution, type checking, domain constraints, and execution behavior.
5. **Source information and diagnostics:** how locations, comments, or metadata needed by tools are retained.
6. **Example suite and tests:** valid programs, syntactically invalid programs, expected ASTs, and semantic check outcomes.
7. **Versioning rules:** how changes to syntax, models, parsers, and existing DSL programs are handled.

When the two syntax layers are cleanly separated and connected by verifiable mapping rules, a team can improve the DSL authoring experience while keeping the semantic model stable. Concrete syntax helps users express their work; abstract syntax provides a unified structure for analysis, validation, transformation, and execution. This is an essential foundation for building DSLs that are usable, semantically clear, and maintainable over the long term.
