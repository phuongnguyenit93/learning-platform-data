# Modeling Operators with Records and Sealed Interfaces in Java

## Objectives

After this lesson, you will be able to:

- Explain the role of operators in a DSL's AST.
- Distinguish operators, expressions, and AST nodes.
- Use sealed interfaces to bound node sets and operator groups.
- Use records to represent literals, field references, unary expressions, and binary expressions.
- Model arity, operand types, and result types.
- Build a well-structured AST that enforces invariants.
- Write a semantic type checker to reject invalid expressions before execution.
- Separate the parser, AST, type checker, and evaluator.
- Understand how to extend operators, diagnostics, and testing.

## 1. Why Model Operators Explicitly?

A DSL often combines values, fields, conditions, and computations to express domain rules.

Example:

~~~text
total >= 1000 AND status == "PAID"
~~~

This expression contains two fields, two literals, two comparisons, and one logical operation. If the parser merely keeps the whole expression as a string, downstream stages have to re-parse it to understand what the user intended.

Instead, the parser can convert the expression into a structure:

~~~text
BinaryExpr(AND)
├── BinaryExpr(GREATER_THAN_OR_EQUAL)
│   ├── FieldExpr("total")
│   └── LiteralExpr(Number(1000))
└── BinaryExpr(EQUALS)
    ├── FieldExpr("status")
    └── LiteralExpr(Text("PAID"))
~~~

This is an Abstract Syntax Tree (AST). Each node represents a syntactic concept with a defined structure. The semantic checker can validate types, and the evaluator can execute without re-parsing text.

## 2. Operators, Expressions, and AST Nodes

- **Operator** describes an operation, such as `AND`, `ADD`, `EQUALS`, or `NEGATE`.
- **Expression** is a construct that can be evaluated to a value.
- **AST node** is the data structure representing a piece of an expression or program.

Given the expression:

~~~text
price + tax
~~~

`ADD` is the operator. `price` and `tax` are field expressions. The entire addition is a binary expression node.

An AST can take these forms:

~~~text
Expression
   |
   +--> Literal
   |
   +--> Field reference
   |
   +--> Unary expression
   |       |
   |       +--> Operator + operand
   |
   +--> Binary expression
           |
           +--> Operator + left + right
~~~

Arity is the number of operands an operator takes:

| Kind | Example | Arity |
|---|---|---:|
| Unary | `NOT active` | 1 |
| Unary | `-amount` | 1 |
| Binary | `price + tax` | 2 |
| Binary | `total >= limit` | 2 |
| N-ary | `COALESCE(a, b, c)` | 3 or more |

If the DSL only supports unary and binary operators, model two separate node types. Functions or multi-argument operations should have their own node type rather than being forced into binary nodes.

## 3. Records and Sealed Interfaces

Records suit data nodes with fixed components. Sealed interfaces restrict which types are permitted to implement an interface.

The snippets assume `java.util.Objects`, `java.util.List`, `java.util.Map`, and `java.math.BigDecimal` are imported.

~~~java
sealed interface Expr
    permits LiteralExpr, FieldExpr, UnaryExpr, BinaryExpr, FunctionCallExpr {
}

record LiteralExpr(LiteralValue value) implements Expr {
    LiteralExpr {
        Objects.requireNonNull(value, "value");
    }
}

record FieldExpr(String name) implements Expr {
    FieldExpr {
        Objects.requireNonNull(name, "name");
        if (name.isBlank()) {
            throw new IllegalArgumentException("Field name is required");
        }
    }
}

record UnaryExpr(UnaryOperator operator, Expr operand) implements Expr {
    UnaryExpr {
        Objects.requireNonNull(operator, "operator");
        Objects.requireNonNull(operand, "operand");
    }
}

record BinaryExpr(
    BinaryOperator operator,
    Expr left,
    Expr right
) implements Expr {
    BinaryExpr {
        Objects.requireNonNull(operator, "operator");
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");
    }
}
~~~

These declarations are package-private so they can be illustrated in one file. In a real project, public types can be placed in separate files.

### 3.1. Records Express Structural Data

Records make required node components explicit. The compiler generates accessors, `equals`, `hashCode`, and `toString` from record components.

For instance, `BinaryExpr` always has `operator`, `left`, and `right`. Readers never have to guess what elements inside a list mean or how many operands are stored.

Value-based equality is valuable for AST tests, comparing parser output, caching, and normalizing expressions.

### 3.2. Sealed Interfaces Bound Variants

Only listed types may directly implement `Expr`, per Java package/module rules. When adding a new node, `permits` and related AST processors must be updated.

`sealed` does not automatically validate node contents. `FieldExpr` could still contain a blank name unless the constructor enforces invariants.

### 3.3. Java Versions

- Records are a standard feature since Java 16.
- Sealed classes and sealed interfaces are standard since Java 17.
- Pattern matching for `switch` was finalized in Java 21.

The examples below use records, sealed interfaces, enums, and `instanceof` pattern matching, requiring no preview features.

## 4. Modeling Operators by Arity

Operators can be split into two groups:

~~~java
sealed interface Operator
    permits UnaryOperator, BinaryOperator {
}

enum UnaryOperator implements Operator {
    NOT,
    NEGATE
}

enum BinaryOperator implements Operator {
    AND,
    OR,
    EQUALS,
    NOT_EQUALS,
    GREATER_THAN,
    GREATER_THAN_OR_EQUAL,
    LESS_THAN,
    LESS_THAN_OR_EQUAL,
    ADD,
    SUBTRACT,
    MULTIPLY,
    DIVIDE
}
~~~

`UnaryOperator` is used only in nodes with one operand. `BinaryOperator` is used only in nodes with `left` and `right`.

~~~java
record UnaryExpr(
    UnaryOperator operator,
    Expr operand
) implements Expr {
}

record BinaryExpr(
    BinaryOperator operator,
    Expr left,
    Expr right
) implements Expr {
}
~~~

This structure eliminates certain invalid states at the type level: you cannot pass `AND` into `UnaryExpr` or `NOT` into `BinaryExpr` without deliberately bypassing the abstraction.

### 4.1. Comparing with a Single Combined Enum

A single enum may be shorter:

~~~java
enum Operator {
    NOT, NEGATE, AND, OR, EQUALS, ADD
}
~~~

However, `BinaryExpr` could still receive `NOT` unless arity is checked manually. Errors then surface only at runtime.

A combined enum may suit a tiny DSL or a system with dynamically registered operators. If you want the compiler to help enforce arity, splitting `UnaryOperator` and `BinaryOperator` is clearer.

### 4.2. Multi-Argument Operators

Not every invocation is unary or binary. A function like `COALESCE` can take multiple arguments. Model it separately:

~~~java
record FunctionCallExpr(
    String name,
    List<Expr> arguments
) implements Expr {
    FunctionCallExpr {
        Objects.requireNonNull(name, "name");
        if (name.isBlank()) {
            throw new IllegalArgumentException("Function name is required");
        }
        arguments = List.copyOf(arguments);
    }
}
~~~

`FunctionCallExpr` was already listed in `Expr`'s `permits` clause in the initial declaration. `List.copyOf` prevents callers from mutating the argument list via a held reference.

## 5. Typed Literals

Do not store every literal as `Object` if the DSL supports a known set of types.

~~~java
sealed interface LiteralValue
    permits NumberLiteral, TextLiteral, BooleanLiteral {
}

record NumberLiteral(BigDecimal value) implements LiteralValue {
    NumberLiteral {
        Objects.requireNonNull(value, "value");
    }
}

record TextLiteral(String value) implements LiteralValue {
    TextLiteral {
        Objects.requireNonNull(value, "value");
    }
}

record BooleanLiteral(boolean value) implements LiteralValue {
}
~~~

Concrete types clarify the data: `NumberLiteral` holds `BigDecimal`, `TextLiteral` holds `String`, and `BooleanLiteral` holds `boolean`.

Records provide only shallow immutability. Component references are `final`, yet referenced objects may still be mutable. For collections or maps, perform defensive copies as in `FunctionCallExpr`.

For `BigDecimal`, `compareTo` is usually appropriate for numeric equality because `equals` also considers scale. Numeric semantics should be defined explicitly rather than relying solely on record `equals`.

## 6. Constructing an AST for an Expression

Suppose the DSL needs to express:

~~~text
total >= 1000 AND status == "PAID"
~~~

We can construct the AST:

~~~java
Expr expression = new BinaryExpr(
    BinaryOperator.AND,
    new BinaryExpr(
        BinaryOperator.GREATER_THAN_OR_EQUAL,
        new FieldExpr("total"),
        new LiteralExpr(
            new NumberLiteral(new BigDecimal("1000"))
        )
    ),
    new BinaryExpr(
        BinaryOperator.EQUALS,
        new FieldExpr("status"),
        new LiteralExpr(new TextLiteral("PAID"))
    )
);
~~~

`AND` is the root node, and its two branches are the two comparisons. This structure captures precedence and grouping without keeping parentheses in the AST.

The AST only describes the expression. It does not prove that fields exist, types match, the user has read permission, or runtime data is present.

## 7. Attaching Types to Fields and Expressions

A query DSL needs to know field types:

~~~text
id       : TEXT
total    : NUMBER
status   : TEXT
paid     : BOOLEAN
~~~

We can define:

~~~java
enum ValueType {
    NUMBER,
    TEXT,
    BOOLEAN
}

Map<String, ValueType> orderFields = Map.of(
    "id", ValueType.TEXT,
    "total", ValueType.NUMBER,
    "status", ValueType.TEXT,
    "paid", ValueType.BOOLEAN
);
~~~

This is a symbol table. The type checker looks up `FieldExpr` to verify whether a field exists and what type it has.

Do not infer types from field names or from the first record in data. Types must come from an authoritative schema or symbol table; otherwise, the same expression could be interpreted differently across records.

### 7.1. Operator Type Signatures

| Operator | Operand types | Result type |
|---|---|---|
| `NOT` | `BOOLEAN` | `BOOLEAN` |
| `NEGATE` | `NUMBER` | `NUMBER` |
| `AND`, `OR` | `BOOLEAN`, `BOOLEAN` | `BOOLEAN` |
| `EQUALS`, `NOT_EQUALS` | Two compatible types | `BOOLEAN` |
| `GREATER_THAN` and variants | `NUMBER`, `NUMBER` | `BOOLEAN` |
| `ADD`, `SUBTRACT` | `NUMBER`, `NUMBER` | `NUMBER` |
| `MULTIPLY`, `DIVIDE` | `NUMBER`, `NUMBER` | `NUMBER` |

These are the semantics of our example DSL. Other DSLs may support comparing strings, dates, `Money`, or domain-specific operators.

The parser only recognizes syntax and builds the AST. The type checker verifies that operands match the operator.

For example, `status + 10` may be grammatically valid yet must be rejected by the type checker if `status` is `TEXT` and `10` is `NUMBER`.

## 8. Type Checker for the AST

The type checker walks the tree and infers the result type of each expression. Simplified example:

~~~java
final class TypeChecker {
    private final Map<String, ValueType> fields;

    TypeChecker(Map<String, ValueType> fields) {
        this.fields = Map.copyOf(fields);
    }

    ValueType check(Expr expression) {
        if (expression instanceof LiteralExpr literal) {
            return typeOf(literal.value());
        }

        if (expression instanceof FieldExpr field) {
            ValueType type = fields.get(field.name());
            if (type == null) {
                throw new IllegalArgumentException(
                    "Unknown field: " + field.name()
                );
            }
            return type;
        }

        if (expression instanceof UnaryExpr unary) {
            ValueType operandType = check(unary.operand());

            return switch (unary.operator()) {
                case NOT -> {
                    require(operandType, ValueType.BOOLEAN, "NOT");
                    yield ValueType.BOOLEAN;
                }
                case NEGATE -> {
                    require(operandType, ValueType.NUMBER, "NEGATE");
                    yield ValueType.NUMBER;
                }
            };
        }

        if (expression instanceof BinaryExpr binary) {
            ValueType left = check(binary.left());
            ValueType right = check(binary.right());

            return checkBinary(binary.operator(), left, right);
        }

        throw new IllegalStateException(
            "Unsupported expression: " + expression.getClass()
        );
    }

    private static ValueType typeOf(LiteralValue value) {
        if (value instanceof NumberLiteral) return ValueType.NUMBER;
        if (value instanceof TextLiteral) return ValueType.TEXT;
        if (value instanceof BooleanLiteral) return ValueType.BOOLEAN;
        throw new IllegalStateException("Unsupported literal");
    }

    private static ValueType checkBinary(
            BinaryOperator operator,
            ValueType left,
            ValueType right) {

        return switch (operator) {
            case AND, OR -> {
                require(left, ValueType.BOOLEAN, operator.name());
                require(right, ValueType.BOOLEAN, operator.name());
                yield ValueType.BOOLEAN;
            }
            case ADD, SUBTRACT, MULTIPLY, DIVIDE -> {
                require(left, ValueType.NUMBER, operator.name());
                require(right, ValueType.NUMBER, operator.name());
                yield ValueType.NUMBER;
            }
            case GREATER_THAN, GREATER_THAN_OR_EQUAL,
                 LESS_THAN, LESS_THAN_OR_EQUAL -> {
                require(left, ValueType.NUMBER, operator.name());
                require(right, ValueType.NUMBER, operator.name());
                yield ValueType.BOOLEAN;
            }
            case EQUALS, NOT_EQUALS -> {
                if (left != right) {
                    throw new IllegalArgumentException(
                        "Incompatible equality operands: " + left + " and " + right
                    );
                }
                yield ValueType.BOOLEAN;
            }
        };
    }

    private static void require(
            ValueType actual,
            ValueType expected,
            String operator) {
        if (actual != expected) {
            throw new IllegalArgumentException(
                operator + " requires " + expected + " but received " + actual
            );
        }
    }
}
~~~

This is a minimal checker for the example's types and operators. In production systems, return diagnostics with error codes and source locations instead of only throwing `IllegalArgumentException`.

### 8.1. Bottom-Up Checking

The type checker processes child nodes first and then determines the parent node's type:

~~~text
BinaryExpr(AND)
    |
    +--> check left  -> BOOLEAN
    |
    +--> check right -> BOOLEAN
    |
    v
AND accepts BOOLEAN + BOOLEAN
    |
    v
Result type = BOOLEAN
~~~

If one branch yields `NUMBER`, the checker rejects the entire expression before execution.

### 8.2. Typed AST

Another design transforms an unchecked AST into a typed AST:

~~~text
Parsed AST
    |
    v
Type checker
    |
    v
Typed AST
    |
    v
Evaluator
~~~

A typed AST can store result types on every node or use dedicated node types to signify validated expressions. The evaluator accepts only expressions that have passed semantic validation.

## 9. Parser Creates Unary and Binary Nodes

The parser distinguishes operators by position:

- Prefix operators appear before their operand, such as `NOT active` or `-amount`.
- Infix operators sit between two operands, such as `total >= limit`.

Compact grammar:

~~~text
expression  ::= orExpression
orExpression ::= andExpression ("OR" andExpression)*
andExpression ::= comparison ("AND" comparison)*
comparison ::= additive (compareOperator additive)?
additive ::= multiplicative (("+" | "-") multiplicative)*
multiplicative ::= unary (("*" | "/") unary)*
unary ::= ("NOT" | "-") unary | primary
primary ::= identifier | number | string | boolean | "(" expression ")"
~~~

The grammar defines precedence in layers: unary, multiply/divide, add/subtract, comparison, `AND`, then `OR`.

The parser can use recursive descent or a Pratt parser to construct the AST.

### 9.1. Tokens and Nodes

Token stream for the example expression:

~~~text
IDENT(total)
GREATER_THAN_OR_EQUAL
NUMBER(1000)
AND
IDENT(status)
EQUALS
STRING("PAID")
EOF
~~~

The parser creates `FieldExpr` for identifiers, `LiteralExpr` for literals, and `BinaryExpr` to combine them according to precedence and associativity.

### 9.2. Parentheses Change the AST

~~~text
a OR b AND c
(a OR b) AND c
~~~

If `AND` has higher precedence than `OR`, the first expression has `OR` at the root and `AND` as its right branch. The second has `AND` at the root and `OR` as its left branch.

Do not evaluate expressions by scanning tokens left to right while ignoring precedence. The AST must accurately reflect the grammar.

## 10. Interpreter Evaluates the AST

Once the AST is parsed and type-checked, the interpreter traverses the tree to compute a result.

For Boolean operators, specify short-circuiting:

- `AND`: if the left side is `false`, do not evaluate the right side.
- `OR`: if the left side is `true`, do not evaluate the right side.

~~~java
boolean evaluateAnd(
        Expr left,
        Expr right,
        Map<String, LiteralValue> row) {

    boolean leftValue = asBoolean(evaluate(left, row));

    if (!leftValue) {
        return false;
    }

    return asBoolean(evaluate(right, row));
}
~~~

Short-circuiting avoids unnecessary data reads. However, if expressions have side effects, skipping the right-hand side changes behavior. Query and policy DSLs should generally use pure expressions.

### 10.1. Operator Semantics Must Be Consistent

`ADD` can mean different things:

- `NUMBER + NUMBER`.
- `TEXT + TEXT`.
- `DATE + DURATION`.
- `MONEY + MONEY` with matching currency.

The type checker and evaluator must share the exact same semantic table. Never let runtime guess which addition semantics to apply.

### 10.2. Runtime Errors

The type checker can confirm both operands are `NUMBER`, yet may not know their concrete values. `DIVIDE` must still handle division by zero. Integer types can overflow; `BigDecimal` needs an explicit `MathContext` and rounding mode.

Static validation does not replace runtime checks for value-dependent conditions.

## 11. Visitor Pattern for Processing the AST

An AST often needs multiple operations:

- Type checking.
- Evaluation.
- Pretty printing.
- SQL translation.
- Constant folding.
- Authorization analysis.
- Collecting field references.

You can use the Visitor pattern:

~~~java
interface ExprVisitor<R> {
    R visitLiteral(LiteralExpr expression);
    R visitField(FieldExpr expression);
    R visitUnary(UnaryExpr expression);
    R visitBinary(BinaryExpr expression);
}
~~~

Each node implements `accept` and invokes the corresponding method.

Advantages:

- Separates AST structure from individual algorithms.
- Allows adding new visitors without modifying every node.
- Gives each node kind a clear handler.

The trade-off is that adding a new node requires updating the visitor interface. For small ASTs, an `instanceof` chain or pattern `switch` can be simpler.

### 11.1. Exhaustive Handling

A sealed hierarchy pins down the set of nodes to handle. When `FunctionCallExpr` is added, visitors and checkers must be updated.

Java 21 supports pattern matching for `switch` to traverse sealed hierarchies more concisely. With Java 17, use `instanceof` chains or Visitor.

Avoid broad `default` branches that merely skip new nodes, as they can let unhandled expressions pass through without clear errors.

## 12. Operator Metadata

As the operator count grows, the parser, pretty printer, and evaluator need shared metadata:

- Arity.
- Precedence.
- Associativity.
- Operand types.
- Result type.
- Short-circuiting.
- Constant-foldability.
- SQL translatability.

You can enrich the `BinaryOperator` enum declared earlier with precedence and associativity. The snippet below is a replacement version containing metadata; in real code, extend the existing enum rather than declaring a second enum with the same name:

~~~java
enum BinaryOperator {
    OR(1, Associativity.LEFT),
    AND(2, Associativity.LEFT),
    EQUALS(3, Associativity.LEFT),
    GREATER_THAN(3, Associativity.LEFT),
    ADD(4, Associativity.LEFT),
    MULTIPLY(5, Associativity.LEFT);

    private final int precedence;
    private final Associativity associativity;

    BinaryOperator(
            int precedence,
            Associativity associativity) {
        this.precedence = precedence;
        this.associativity = associativity;
    }

    int precedence() {
        return precedence;
    }

    Associativity associativity() {
        return associativity;
    }
}

enum Associativity {
    LEFT,
    RIGHT
}
~~~

This illustrates metadata; in complete code, the enum can also hold type signatures or an `OperatorSpec` reference.

Do not cram the entire evaluator into the enum if logic is complex. Enums fit stable metadata well; execution strategies can reside in visitors or separate engines.

### 12.1. Precedence and Associativity

Precedence determines which operator binds first. Associativity determines how operators of equal precedence group.

Subtraction is usually left-associative:

~~~text
a - b - c
~~~

is interpreted as:

~~~text
(a - b) - c
~~~

Not:

~~~text
a - (b - c)
~~~

The DSL must publish these rules explicitly.

## 13. AST Optimizations

After semantic validation, the engine can apply safe optimizations.

### 13.1. Constant Folding

~~~text
(10 + 5) * 2
~~~

can simplify to:

~~~text
30
~~~

### 13.2. Boolean Simplification

~~~text
true AND x  -> x
false AND x -> false
true OR x   -> true
false OR x  -> x
~~~

Rules must respect semantics. If expressions have side effects or observable errors, skipping a branch can alter behavior.

### 13.3. Conditional Optimizations

`x == x` is not always `true` if numeric types include `NaN` or reading `x` can mutate/vary. Nulls, errors, and precision also affect transformations.

Apply optimizations only when semantics are clearly defined and rewrites preserve results and observable behavior.

## 14. Translating the AST to SQL

A query DSL can translate its AST into SQL:

~~~sql
SELECT id, total, status
FROM orders
WHERE total >= ?
  AND status = ?;
~~~

Literal values must be bound as parameters, never concatenated directly into strings. Table and column names must resolve through a schema allowlist because parameter binding does not apply directly to identifiers.

The translator must handle:

- Field-to-column mapping.
- Type and operator mapping.
- Null semantics.
- Database-specific identifier quoting.
- Parameter ordering.
- Supported functions.
- Operators without backend equivalents.

If the backend does not support an operator, the translator must report an error or choose a different backend. Never silently translate to an expression with different semantics.

## 15. Diagnostics Attached to the AST

Error messages should point to source positions:

~~~text
policy.dsl:8:17
TYPE_MISMATCH: operator AND requires BOOLEAN operands
left operand has type NUMBER
~~~

The parser can attach a source span to every node:

~~~java
record SourceSpan(
    int startOffset,
    int endOffset,
    int line,
    int column
) {
    SourceSpan {
        if (startOffset < 0 || endOffset < startOffset) {
            throw new IllegalArgumentException("Invalid source span");
        }
    }
}
~~~

Nodes can contain a `SourceSpan` or be wrapped in a structure carrying source locations. When the type checker finds an error on a node, the diagnostic references that node's source span.

| Stage | Error example |
|---|---|
| Lexing | Invalid character |
| Parsing | Missing operand or parenthesis |
| Name resolution | Field does not exist |
| Type checking | `AND` received `NUMBER` |
| Domain validation | `Money` currency mismatch |
| Authorization | Field not permitted to read |
| Runtime | Division by zero or missing data |

## 16. Extending Operators and Sealed Hierarchies

### 16.1. Adding an Operator in an Existing Group

When adding `MODULO` to `BinaryOperator`, update:

- Parser mapping for token `%`.
- Precedence and associativity.
- Type checker.
- Interpreter.
- SQL translator.
- Pretty printer.
- Tests.

If a switch expression does not handle the new enum constant, the compiler reports missing cases when the switch is exhaustive.

### 16.2. Adding a New Expression Kind

A conditional expression has three components:

~~~java
record ConditionalExpr(
    Expr condition,
    Expr whenTrue,
    Expr whenFalse
) implements Expr {
}
~~~

This is a distinct expression kind, not something to force into `BinaryOperator`. When adding the node, update `Expr`'s `permits`, parser, type checker, evaluator, and visitors.

### 16.3. Sealed Hierarchies and Plugins

Sealed interfaces restrict direct subtypes. If external plugins need to register expression types at runtime, a sealed hierarchy may be unsuitable at that extension point.

You can keep the core AST sealed while letting plugins register functions/operators in a registry. Another option is an extension node with an explicit identifier and payload, validated prior to execution.

## 17. Safety When Evaluating Expressions

A typed AST does not automatically make expressions safe. Control:

- Permitted fields to access.
- Permitted functions to call.
- Maximum node count and depth.
- Evaluation time limit.
- Collection and result sizes.
- Data access permissions by tenant or user.
- Permitted side effects.

For policy/query DSLs, prefer pure expressions and field/function allowlists. Never convert DSL source into arbitrary Java code or shell commands and execute it.

### 17.1. Null Semantics

Specify:

- Does `EQUALS` with `null` return `Boolean` or `Unknown`?
- Do `AND`/`OR` use three-valued logic?
- How does a non-existent field differ from a field holding `null`?
- Does `NULL` in SQL have the same semantics as the evaluator?

If the DSL translates to SQL, ensure AST semantics match SQL or document the differences.

### 17.2. Numeric Semantics

Specify:

- Integer, `BigDecimal`, or floating point?
- Are implicit conversions allowed?
- How is overflow handled?
- How is inexact division rounded?
- How are `Decimal`s of differing scales compared?
- Can `Money` of different currencies be added?

If left unspecified, the same expression may yield different results between the interpreter and the SQL backend.

## 18. Testing the Operator Model

### 18.1. AST Construction Tests

Check operators and operands, null components, blank field names, defensive copying of collections, and structural equality.

### 18.2. Parser Tests

Check token mappings, unary/binary positions, precedence, associativity, parentheses, string escaping, and decimal numbers.

### 18.3. Type Checker Tests

Valid:

- `NUMBER + NUMBER`.
- `BOOLEAN AND BOOLEAN`.
- `TEXT == TEXT`.
- `NUMBER >= NUMBER`.

Invalid:

- `NUMBER AND BOOLEAN`.
- `TEXT - NUMBER`.
- Non-existent field.
- `EQUALS` between incompatible types.
- Operator disallowed in context.

### 18.4. Interpreter Tests

Check per-operator results, short-circuiting, division by zero, null semantics, numeric precision, missing fields, and diagnostics.

### 18.5. Differential Tests

If both an interpreter and a SQL translator exist, run the same expressions on identical datasets and compare results. Pay special attention to `null`, decimals, string collation, and timezones.

### 18.6. Property-Based and Fuzz Tests

Generate random ASTs or source strings to verify the parser never crashes, the type checker rejects invalid nodes, the evaluator obeys resource limits, pretty-printing then re-parsing produces an equivalent AST, and optimizations preserve results.

## 19. Common Misconceptions

**"Records make every component immutable."** False. Records hold component references as `final`, yet referenced objects may be mutable. Perform defensive copies on collections.

**"Sealed interfaces enforce semantics."** False. `sealed` restricts the subtype set; the type checker still must validate operand types and domain rules.

**"An operator is the whole expression node."** False. An operator is the operation; the expression node also contains operands and structure.

**"A single combined enum is always enough."** Not always. When operators differ in arity, separate node types prevent malformed structures.

**"A parsed AST is ready to execute."** False. Name resolution, type checking, domain validation, and authorization are still required.

**"Compiler type checks suffice for runtime data."** False. Field values, nulls, division by zero, and database state still need runtime checks.

**"Adding an enum constant only requires editing the enum."** False. Parser, checker, evaluator, translator, formatter, and tests may all need updates.

**"Sealed hierarchies fit every plugin system."** False. `sealed` limits subtypes; dynamic extensions may need a registry or different abstraction.

**"AST optimizations always preserve results."** False if null, side-effect, error, or numeric semantics are not clearly defined.

**"Translating an AST to SQL by string concatenation is enough."** Unsafe. Bind literal parameters and validate identifiers against a schema allowlist.

## 20. Operator Implementation Workflow

When adding a new operator, follow these steps:

1. Define domain meaning.
2. Determine arity.
3. Define type signature and result type.
4. Define `null`, overflow, short-circuit, and runtime-error rules.
5. Update AST nodes and invariants.
6. Update `sealed` `permits` or enums.
7. Update parser, tokens, precedence, and associativity.
8. Update the semantic checker.
9. Update the evaluator or translator.
10. Update diagnostics and source spans.
11. Update security policies and resource limits.
12. Write AST, parser, checker, execution, and backend tests.
13. Verify existing expressions retain identical semantics.
14. Document examples and limits.

## Conclusion

Records and sealed interfaces provide a strong foundation for modeling a DSL's AST in Java. Records capture each node's data; sealed interfaces bound permitted expression and operator kinds. Separating `UnaryOperator` and `BinaryOperator` encodes arity in node types rather than checking element counts only at runtime.

Type structure alone only guards AST shape. The parser still needs to construct accurate trees per the grammar; the semantic checker must verify fields, operand types, and invariants; and the evaluator or translator must apply accurate semantics. Nulls, numeric precision, side effects, access permissions, and resource limits must be defined clearly before running expressions.

When adding an operator, update the entire path from tokens to AST, type checking, execution, and tests. A clean operator model makes a DSL easy to extend while keeping structures valid, errors diagnosable, and behavior predictable.
