# AST-Walking Interpreters and Returning Results

A DSL can describe conditions, calculations, or rules without requiring users to write step-by-step procedural code. To evaluate that specification, the system needs a component that understands expression structure and computes its value. One straightforward implementation approach is an **Abstract Syntax Tree (AST) interpreter**.

The interpreter takes an AST parsed from source, traverses each node, computes values for child nodes, and applies the semantics of the current node. For example, for the expression:

~~~text
order.total > 100000 and order.status == "PAID"
~~~

the interpreter evaluates the comparisons, combines their results with `AND`, and returns a Boolean value. Because the AST preserves the expression structure, the interpreter knows which parts are comparisons, property accesses, literals, and operators. It does not need to guess meaning from a fragmented text string.

A solid interpreter must clearly define:

- Which AST nodes are supported.
- Which environment holds variables and fields.
- What semantics values and operations have.
- How evaluation order and short-circuiting behave.
- Which functions may be called.
- Which node errors are reported on.
- Limits on time, depth, and operation count.
- Which side effects, if any, are allowed.

This lesson walks from AST to evaluator, builds a small interpreter for an expression DSL, and explains error handling, data access, functions, resource limits, and testing.

## 1. Interpreters in DSL Architecture

An interpreter is a component that executes a program or expression representation directly according to language semantics. For an AST-based DSL, the flow typically looks like this:

~~~text
DSL source
    |
    v
Lexer / Parser
    |
    v
AST
    |
    v
Name resolution / Type checking
    |
    v
Interpreter / Evaluator
    |
    v
Value or Evaluation Error
~~~

Different stages have different responsibilities:

| Stage | Responsibility |
|---|---|
| Lexer | Convert characters into tokens |
| Parser | Check grammar and construct the AST |
| Resolver | Look up variables, fields, functions, and scopes |
| Type checker | Check type compatibility if the DSL has a type system |
| Interpreter | Traverse the AST and compute values |
| Host application | Consume the result and perform external actions |

Not every DSL requires a separate resolver or static type checker. A dynamic interpreter can look up names and check types at runtime. Yet when upfront checking is possible, separating stages catches errors early and keeps the evaluator simpler.

### 1.1. The Interpreter Should Not Execute Source Directly

Do not take raw source and call the host language's `eval`. That can accidentally grant the DSL full access to the runtime: reflection, filesystem, network, processes, or internal objects.

Instead, the parser accepts only the DSL grammar and constructs a dedicated AST. The interpreter understands only the nodes and functions explicitly defined. Thus, the DSL maintains semantics independent of the interpreter's implementation language.

### 1.2. The AST Is the Contract Between Parser and Interpreter

The parser is responsible for producing a structurally valid AST. The interpreter assumes each node belongs to a known type and applies that node type's rules.

For example, the parser should not construct a `BinaryExpression` node with an arbitrary operator if the grammar only allows `AND`, `OR`, addition, subtraction, and comparisons. If ASTs can originate from multiple sources, the interpreter must still validate nodes and limits at the trust boundary.

## 2. A Small Expression DSL Example

Suppose the DSL supports:

- Literals: numbers, strings, Booleans.
- Variable and property access.
- Unary operators: `NOT`, unary minus.
- Binary operators: `AND`, `OR`, comparisons, and arithmetic.
- Calls to functions registered in a function registry.
- Conditional expressions with `if`/`then`/`else`.
- Parentheses to group expressions.

A compact grammar:

~~~ebnf
expression   = conditionalExpr ;
conditionalExpr = "if", orExpr, "then", expression, "else", expression
               | orExpr ;
orExpr       = andExpr, { "or", andExpr } ;
andExpr      = equalityExpr, { "and", equalityExpr } ;
equalityExpr = compareExpr, { ("==" | "!="), compareExpr } ;
compareExpr  = additiveExpr, [ comparator, additiveExpr ] ;
additiveExpr = multiplyExpr, { ("+" | "-"), multiplyExpr } ;
multiplyExpr = unaryExpr, { ("*" | "/"), unaryExpr } ;
unaryExpr    = ("not" | "-"), unaryExpr | primary ;
primary      = literal
             | identifier, { ".", identifier }
             | identifier, "(", [ arguments ], ")"
             | "(", expression, ")" ;
arguments    = expression, { ",", expression } ;
~~~

Example source:

~~~text
order.total >= money("100000", "VND")
and order.status == "PAID"
and customer.active == true
~~~

This expression evaluates to a Boolean. It does not save the order, send an email, or process a payment. The host application uses the result to decide the next step.

### 2.1. Precedence Must Match Between Parser and Interpreter

The grammar specifies that `AND` has lower precedence than comparisons; multiplication/division is higher than addition/subtraction; and unary operators apply before multiplication. The interpreter receives an AST already reflecting that precedence.

Do not let the evaluator re-analyze precedence. If the parser groups an expression one way while the evaluator interprets it another way, the same source can have two meanings.

### 2.2. Operator Associativity

The grammar must also define whether operators associate left or right. For example, subtraction is typically left-associative:

~~~text
10 - 3 - 2
~~~

is interpreted as:

~~~text
(10 - 3) - 2
~~~

rather than:

~~~text
10 - (3 - 2)
~~~

The parser encodes this grouping into the AST. The interpreter simply evaluates nodes according to the constructed tree.

## 3. AST Represents Expression Structure

An AST is a tree of nodes representing the meaningful structure of the source. It typically omits syntactically non-semantic details like whitespace and redundant parentheses, while preserving source location metadata for error reporting.

For the expression:

~~~text
order.total > 0 and order.status == "PAID"
~~~

The AST can be depicted as:

~~~text
                 AND
                /   \
              GT     EQ
             /  \   /   \
          FIELD  0 FIELD  "PAID"
            |          |
       order.total  order.status
~~~

Core nodes:

| Node | Data to keep | Result on evaluation |
|---|---|---|
| `Literal` | Literal value | Corresponding `Value` |
| `Variable` | Variable name | `Value` from environment |
| `PropertyAccess` | Target object expression and field name | Field `Value` |
| `Unary` | Operator and operand | `Value` after operation |
| `Binary` | Operator, left, right | `Value` after operation |
| `Call` | Function name and arguments | `Value` returned by function |
| `Conditional` | Condition, then, else | `Value` of selected branch |

### 3.1. Literal Nodes

Literals carry parsed values:

~~~text
NumberLiteral(125)
StringLiteral("PAID")
BooleanLiteral(true)
NullLiteral
~~~

The interpreter does not need to re-parse literal strings. The parser or semantic analyzer already converted them into appropriate values.

### 3.2. Variable Nodes

A variable node holds either a name or a symbol tagged by the resolver:

~~~text
Variable("order")
~~~

In a post-resolution AST, textual names can be replaced by `SymbolId`s to avoid repeated name lookups and prevent confusion across scopes with shadowing names.

### 3.3. Property Access Nodes

Accessing:

~~~text
order.customer.address.city
~~~

can be a nested chain of `PropertyAccess` nodes. Another option is storing a path of segments. Either way, the evaluator needs the schema and the rules for handling `missing`/`null` at each step.

### 3.4. Binary Nodes

The expression:

~~~text
a + b
~~~

becomes a `BinaryExpression` with operator `ADD`, left `Variable(a)`, and right `Variable(b)`.

Do not store operators as arbitrary strings and invoke reflection. Using an enum or closed node types lets the compiler and interpreter handle cases exhaustively.

### 3.5. Source Spans

Every node should store a source span: start/end offsets, line/column, or equivalent metadata. When division by zero or missing property access happens, the interpreter can attach the error to the exact expression.

If the AST is transformed, maintain a mapping from new nodes back to original source spans.

## 4. AST Model in Java

An AST can be modeled using sealed interfaces and records. The example below uses modern Java with sealed types and `instanceof` pattern matching.

~~~java
sealed interface Expr
    permits LiteralExpr, VariableExpr, PropertyExpr,
            UnaryExpr, BinaryExpr, CallExpr, ConditionalExpr {
    SourceSpan span();
    <R> R accept(ExprVisitor<R> visitor);
}

record LiteralExpr(Value value, SourceSpan span) implements Expr {
    @Override
    public <R> R accept(ExprVisitor<R> visitor) {
        return visitor.visitLiteral(this);
    }
}

record VariableExpr(String name, SourceSpan span) implements Expr {
    @Override
    public <R> R accept(ExprVisitor<R> visitor) {
        return visitor.visitVariable(this);
    }
}

record PropertyExpr(
    Expr target,
    String property,
    SourceSpan span
) implements Expr {
    @Override
    public <R> R accept(ExprVisitor<R> visitor) {
        return visitor.visitProperty(this);
    }
}

record UnaryExpr(
    UnaryOperator operator,
    Expr operand,
    SourceSpan span
) implements Expr {
    @Override
    public <R> R accept(ExprVisitor<R> visitor) {
        return visitor.visitUnary(this);
    }
}

record BinaryExpr(
    BinaryOperator operator,
    Expr left,
    Expr right,
    SourceSpan span
) implements Expr {
    @Override
    public <R> R accept(ExprVisitor<R> visitor) {
        return visitor.visitBinary(this);
    }
}

record CallExpr(
    String functionName,
    List<Expr> arguments,
    SourceSpan span
) implements Expr {
    @Override
    public <R> R accept(ExprVisitor<R> visitor) {
        return visitor.visitCall(this);
    }
}

record ConditionalExpr(
    Expr condition,
    Expr thenBranch,
    Expr elseBranch,
    SourceSpan span
) implements Expr {
    @Override
    public <R> R accept(ExprVisitor<R> visitor) {
        return visitor.visitConditional(this);
    }
}
~~~

A sealed hierarchy keeps the node set controlled. When adding a new node, the compiler helps locate every place needing updates. For ASTs with extension plugins, a different contract is required for intentional extensibility.

### 4.1. A Dedicated Value Model for the DSL

Do not directly treat arbitrary Java objects as DSL values. Define a closed set of values:

~~~java
sealed interface Value
    permits NumberValue, StringValue, BooleanValue,
            MoneyValue, ListValue, NullValue, UnknownValue {}

record NumberValue(BigDecimal value) implements Value {}

record StringValue(String value) implements Value {}

record BooleanValue(boolean value) implements Value {}

record MoneyValue(
    BigDecimal amount,
    String currency
) implements Value {}

record ListValue(List<Value> values) implements Value {}

enum NullValue implements Value {
    INSTANCE
}

enum UnknownValue implements Value {
    INSTANCE
}
~~~

A dedicated value model clarifies operations, equality, serialization, and data bounds. For example, `Money` adds only with `Money` of the same currency; it cannot arbitrarily be added to `String` or `Number`.

### 4.2. Do Not Let `Value` Hold Arbitrary Runtime Objects

If `Value` holds a raw `Object` field, users could inadvertently expose `ApplicationContext`, database connections, or sensitive objects inside the DSL. Convert only permitted types into the `Value` model.

For complex business objects, provide immutable projections containing only the fields the DSL is permitted to read.

## 5. Environment and Evaluation Context

The interpreter needs to know which variables exist and what their values are. The structure holding those bindings is typically called the environment or evaluation context.

Context example:

~~~text
order:
  id: "O-104"
  status: "PAID"
  total: Money(125000, "VND")

customer:
  active: true
  tier: "GOLD"
~~~

The expression:

~~~text
order.total >= money("100000", "VND")
~~~

looks up variable `order`, then reads field `total`.

### 5.1. Environment as a Binding Table

An environment can be modeled as:

~~~java
interface Environment {
    Optional<Value> find(String name);
}
~~~

A `lookupRequired` helper can be built on top of `find`: if no binding exists, it produces an `UNDEFINED_VARIABLE` error with a source span. `NullValue` is still an existing binding whose value happens to be null.

In practice, distinguish:

- Undeclared name.
- Declared name with `null` value.
- Name with a value of the wrong type.
- Name forbidden in the current scope.

Do not return Java `null` for all cases, as that loses diagnostic information.

### 5.2. Nested Scopes

A DSL can support local variables inside expressions such as:

~~~text
let subtotal = order.lines.sum(line.total)
in subtotal > 100000
~~~

The environment can be a scope chain:

~~~text
Local scope
    |
    v
Parent scope
    |
    v
Global / built-in scope
~~~

When looking up a name, the interpreter searches the innermost scope first. When creating new bindings, it creates a child environment rather than mutating a shared parent scope.

### 5.3. Snapshot Inputs for Stable Results

If the context holds data that mutates while an expression runs, reading the same field twice can return different values.

To preserve determinism, the host application can build an immutable snapshot before evaluation. For example, read `order` and `customer` from an appropriate transaction/snapshot and pass them into the interpreter.

Snapshots also make it easier to cache results or explain decisions afterward.

### 5.4. Environment Is Not a Service Locator

Do not let variable lookups fetch Spring beans, query databases, or read environment variables. The context should hold data already authorized by the host application. External capabilities should be exposed through a contracted function registry.

## 6. Recursive AST Evaluator

A tree-walk interpreter typically uses an `evaluate` function taking a node and environment, dispatching by node type.

Pseudocode:

~~~text
evaluate(expr, environment):
    if expr is Literal:
        return literal.value

    if expr is Variable:
        return environment.lookup(expr.name)

    if expr is PropertyAccess:
        target = evaluate(expr.target, environment)
        return readProperty(target, expr.property)

    if expr is Unary:
        operand = evaluate(expr.operand, environment)
        return applyUnary(expr.operator, operand)

    if expr is Binary:
        return evaluateBinary(expr, environment)

    if expr is Call:
        return evaluateCall(expr, environment)

    if expr is Conditional:
        condition = evaluate(expr.condition, environment)
        if condition is true:
            return evaluate(expr.thenBranch, environment)
        return evaluate(expr.elseBranch, environment)
~~~

Each node returns a `Value` or a structured evaluation error.

### 6.1. Recursion Follows Tree Structure

For a `BinaryExpression`, the evaluator calls `evaluate` on `left` and `right`. Other nodes recursively evaluate their children.

Call depth scales with AST depth. An overly deeply nested expression can cause stack overflow unless depth is bounded or the evaluator uses an explicit stack.

### 6.2. Evaluation Order Is Part of Semantics

For normal operations, the DSL must define whether left or right evaluates first. With short-circuit `AND`/`OR`, both operands are not always evaluated.

If functions have side effects, evaluation order affects observable behavior. A straightforward way to keep semantics clear is allowing only pure functions in an expression DSL and defining evaluation order explicitly.

### 6.3. Visitor Pattern

A common implementation pattern is Visitor: each node invokes the corresponding method on the visitor.

~~~java
interface ExprVisitor<R> {
    R visitLiteral(LiteralExpr expr);
    R visitVariable(VariableExpr expr);
    R visitProperty(PropertyExpr expr);
    R visitUnary(UnaryExpr expr);
    R visitBinary(BinaryExpr expr);
    R visitCall(CallExpr expr);
    R visitConditional(ConditionalExpr expr);
}
~~~

The evaluator implements the visitor and returns `Value`. The advantage is that AST nodes do not need to know how evaluation works; other visitors can pretty-print, validate, or generate plans.

With a closed AST, pattern matching or `switch` can also suffice. Choose an approach where adding a new node exposes every visitor that needs updating.

## 7. Evaluating Literals, Variables, and Property Access

### 7.1. Literals

Literals return their pre-parsed value:

~~~java
Value visitLiteral(LiteralExpr expr) {
    return expr.value();
}
~~~

No extra computation happens. Still, the parser must bound string, number, and collection literal sizes if the DSL supports them.

### 7.2. Variable Lookup

~~~java
Value visitVariable(VariableExpr expr) {
    return environment.lookupRequired(
        expr.name(),
        expr.span()
    );
}
~~~

If the name does not exist, return an `EvaluationError` with a code like `UNDEFINED_VARIABLE` and a source span. Do not silently return `NullValue`, because a typo could turn into a false condition.

### 7.3. Property Access

~~~java
Value visitProperty(PropertyExpr expr) {
    Value target = evaluate(expr.target());

    return propertyReader.read(
        target,
        expr.property(),
        expr.span()
    );
}
~~~

`propertyReader` should rely on a schema or accessor registry. Avoid free-form reflection on Java objects.

If `target` is `NullValue`, the DSL must specify whether to raise `NULL_DEREFERENCE`, return `Unknown`, or support safe navigation. Both the static checker and the interpreter must agree on those semantics.

### 7.4. Non-Existent Fields Differ from Null Field Values

Two situations:

- The schema does not define a `status` field.
- The schema defines an optional `status` field, and the current record has no value.

The first is a name/schema error. The second is missing/null according to data semantics. Distinguishing them yields accurate diagnostics and avoids masking configuration errors.

## 8. Evaluating Unary and Binary Operators

### 8.1. Unary Operators

Example `NOT`:

~~~text
not customer.active
~~~

Evaluator:

1. Evaluate the operand.
2. Check that the operand is a Boolean or supported logical type.
3. Apply `NOT` according to semantics.
4. Return `BooleanValue` or `UnknownValue` if the DSL uses three-valued logic.

If the operand is `Money` or `String`, report `TYPE_MISMATCH`.

### 8.2. Arithmetic Operators

For `Decimal` numbers, use `BigDecimal` with a configured `MathContext`:

- Precision.
- Rounding mode.
- Division by zero.
- Scale.
- Digit count limits.

Do not let division rely on undocumented default rounding. For `Money`, include currency and rounding policy rules.

### 8.3. Comparison Operators

Comparisons need rules per type:

- `Number` with `Number`.
- `String` with `String`, case-sensitive or case-insensitive.
- `Date` with `Date`.
- `Money` of the same currency.
- `Enum` of the same domain.
- `Null` or `Missing`.

Never compare arbitrary `Value`s via `toString`. Two values with identical string representations are not necessarily the same type or meaning.

### 8.4. Equality

Equality can be structural equality, identity, or domain equality. For `Money`, equality usually requires both amount and currency. For lists, decide whether order and duplicates matter.

The interpreter and optimizer must share the same equality semantics.

## 9. Short-Circuiting for `AND` and `OR`

`AND` and `OR` can often determine the result without evaluating both operands.

With two-valued Booleans:

- `false AND x` is always `false`.
- `true OR x` is always `true`.

The evaluator can skip the second operand once the outcome is determined.

~~~java
Value evaluateAnd(BinaryExpr expr, EvaluationContext context) {
    Value left = evaluate(expr.left(), context);

    if (!asBoolean(left, expr.left().span())) {
        return new BooleanValue(false);
    }

    Value right = evaluate(expr.right(), context);
    return new BooleanValue(asBoolean(right, expr.right().span()));
}
~~~

Similarly for `OR`:

~~~java
Value evaluateOr(BinaryExpr expr, EvaluationContext context) {
    Value left = evaluate(expr.left(), context);

    if (asBoolean(left, expr.left().span())) {
        return new BooleanValue(true);
    }

    Value right = evaluate(expr.right(), context);
    return new BooleanValue(asBoolean(right, expr.right().span()));
}
~~~

### 9.1. Why Short-Circuiting Matters

- Avoids unnecessary expression evaluation.
- Supports guard conditions.
- Reduces computation cost.
- Preserves standard Boolean operator semantics.
- Avoids certain errors in unused branches.

Example:

~~~text
customer != null and customer.active
~~~

If `customer` is `null` and the DSL uses short-circuit two-valued Booleans, the right-hand side is not evaluated. However, if the DSL uses `Missing`/`Unknown`, define those semantics explicitly.

### 9.2. Three-Valued Logic

A DSL can support `TRUE`, `FALSE`, and `UNKNOWN` to model missing data. The truth table must be defined explicitly.

Example under SQL-style semantics:

| A | B | A AND B |
|---|---|---|
| `FALSE` | `UNKNOWN` | `FALSE` |
| `TRUE` | `UNKNOWN` | `UNKNOWN` |
| `UNKNOWN` | `UNKNOWN` | `UNKNOWN` |

Do not apply two-valued Boolean code if the DSL has `UnknownValue`.

### 9.3. Short-Circuiting and Side Effects

If the second expression sends a message or increments a counter, short-circuiting means that side effect sometimes does not happen. That is part of the semantics, not an invisible optimization detail.

Best practice is forbidding side-effecting functions in Boolean expressions of a policy DSL.

## 10. Conditional Expressions and Lazy Branch Evaluation

A conditional expression looks like:

~~~text
if customer.active then "ALLOW" else "DENY"
~~~

The interpreter evaluates `condition` first and then evaluates only the selected branch:

~~~text
condition = evaluate(expr.condition)

if condition is true:
    return evaluate(expr.thenBranch)
else:
    return evaluate(expr.elseBranch)
~~~

Do not eagerly evaluate both branches if the DSL defines conditionals as lazy. The unchosen branch may contain division by zero or access a field absent from the context.

### 10.1. Static Checking Can Still Check Both Branches

Even though runtime evaluates only one branch, static type checkers typically check both branches to ensure valid source. For instance, both `then` and `else` must return types compatible with the conditional's result type.

This catches errors before knowing whether the condition will evaluate to `true` or `false`.

### 10.2. Lazy Does Not Mean Unbounded Deferral

The interpreter still needs budgets and cancellation. A selected branch might run slowly or call expensive functions. Lazy evaluation only decides which branch runs; it does not guarantee low cost.

## 11. Calling Functions Through a Registry

`CallExpr` contains the function name and argument list. The interpreter must not call arbitrary methods by name. It looks up functions in an allowlisted registry.

Contract example:

~~~java
interface DslFunction {
    String name();
    List<DslType> parameterTypes();
    DslType returnType();
    Value invoke(List<Value> arguments, EvaluationContext context);
}
~~~

Registry:

~~~java
interface FunctionRegistry {
    Optional<DslFunction> find(String name);
}
~~~

Evaluator:

1. Look up the function.
2. Check whether the function is permitted in the current context.
3. Check arity.
4. Evaluate arguments in the specified order.
5. Check parameter types.
6. Deduct from the resource budget.
7. Invoke the function.
8. Check the return type and translate errors into DSL diagnostics.

### 11.1. Functions Must Declare Semantics

Each function should declare:

- Signature.
- Version.
- Pure/impure.
- Deterministic/non-deterministic.
- Cost or budget policy.
- Exception contract.
- Required capabilities.
- Whether it is allowed inside predicates.

### 11.2. Pure Functions vs. Functions with Side Effects

Functions such as `lower`, `abs`, or code normalization can be pure if they read no hidden state.

Operations such as `sendEmail`, `chargeCard`, or `deleteResource` have side effects. Separate them into actions in the workflow/application layer. Expression interpreters should only evaluate conditions or compute parameters.

### 11.3. Functions Reading Time or External Data

If the current date is needed, pass `evaluationDate` in the context rather than letting a function read the system clock directly. If data from an external service is needed, the host application fetches it upfront and puts a snapshot in the context, or exposes a dedicated capability with explicit timeouts and permissions.

This keeps results explainable and testable.

## 12. The Interpreter's Error Model

Do not let every failure turn into a `NullPointerException` or `IllegalArgumentException` without a source location. The interpreter should have a DSL-specific error model.

An error might hold:

~~~text
EvaluationError
  code: DIVISION_BY_ZERO
  message: Cannot divide by zero
  span: policy.dsl, line 8, column 14
  expression: order.total / discount.factor
  cause: optional internal cause
~~~

Common error categories:

| Category | Examples |
|---|---|
| Resolution | Undefined variable, unknown function |
| Type | Expected Boolean, received Money |
| Value | Division by zero, invalid date |
| Data access | Missing field, null dereference |
| Capability | Function not allowed |
| Resource | Step limit, depth limit, timeout |
| Cancellation | Evaluation cancelled |
| Internal | Bug or broken invariant inside the interpreter |

### 12.1. Distinguishing User Errors from Internal Errors

Syntax, type, or invalid-value errors can usually be traced back to the DSL source. Errors like `AssertionError` or bugs inside the evaluator are internal errors.

Do not catch every `RuntimeException` and convert it into `INVALID_EXPRESSION`, because that hides bugs. Translate only errors defined in the contract; log internal errors with a correlation ID without exposing sensitive data.

### 12.2. Errors Should Carry Source Spans

Whenever evaluating a node, pass that node's span into helpers. When a function fails, attach the error to `CallExpr`; when a property is missing, attach it to `PropertyExpr`; on a type mismatch, attach it to the operator node.

### 12.3. Returning Multiple Errors vs. Stopping at the First

A runtime interpreter usually stops at the first error because a complete result cannot be computed. However, static validation can accumulate multiple independent errors in a single analysis pass.

Distinguish compile/validation-time diagnostics from runtime evaluation errors.

## 13. Resource Limits and Protecting the Evaluator

A finite AST can still be very deep or call expensive functions. The interpreter must control resource usage.

Common limits:

- Maximum AST depth.
- Maximum node count.
- Maximum evaluation steps.
- Maximum function calls.
- Maximum collection size.
- Maximum string length.
- Maximum numeric precision/scale.
- Wall-clock timeout.
- Memory or result-size budget.
- Cancellation token.

### 13.1. Step Budget

Each node evaluation can deduct one budget unit:

~~~text
evaluate(node):
    budget.consume(1)
    evaluate node semantics
~~~

When the budget runs out, return `RESOURCE_LIMIT_EXCEEDED` with the appropriate source span.

The budget must be shared across an entire evaluation so individual nodes cannot allocate fresh budgets and bypass total limits.

### 13.2. Depth Limits

AST recursion can trigger stack overflow. You can:

- Limit nesting depth during parsing.
- Check depth before evaluating.
- Use an explicit stack instead of recursion.
- Limit collection-traversal depth.

### 13.3. Timeouts and Cancellation

Timeouts should be checked at appropriate points, especially before and after potentially slow functions. External calls need their own timeouts; an evaluator cannot safely interrupt a blocking native call if that API does not support cancellation.

### 13.4. Do Not Let Users Set Unlimited Budgets

Budgets are host application or administrator policies. DSL source must not be able to raise its own resource limits to bypass runtime controls.

## 14. Determinism, Purity, and Snapshot Semantics

An interpreter is easy to test when the same AST and context always yield the same result.

This requires:

- No hidden clock reads.
- No unseeded randomness.
- No reliance on unspecified map iteration order.
- No arbitrary external service calls.
- No reading mutable state mid-evaluation.
- No allowing functions to mutate the context.
- Explicitly specified numeric precision and locale.

### 14.1. Snapshot Evaluation

The host application can build an immutable context:

~~~java
EvaluationContext context = new EvaluationContext(
    Map.of(
        "order", orderSnapshot,
        "customer", customerSnapshot,
        "evaluationDate", new DateValue(today)
    )
);
~~~

The same AST and context will produce the same result if the function registry is also deterministic.

### 14.2. Audit and Explainability

You can record:

- DSL version.
- Policy ID/version.
- Context snapshot ID or permitted fields.
- Result.
- Diagnostics.
- Function registry version.
- Evaluation timestamp.

You do not need to store all sensitive data. A redacted decision trace can be recorded instead.

### 14.3. Caching Results Requires a Complete Key

If caching evaluation results, the key must cover every factor affecting semantics: AST/policy version, schema, function registry version, and input snapshot. Do not cache if functions have side effects or depend on unmodeled external state.

## 15. How Can an Interpreter Be Optimized?

A tree-walk interpreter is simple and easy to build, and can be optimized once bottlenecks are measured.

### 15.1. Resolve Names to Symbols Upfront

Instead of looking up variables by `String` at every node, the resolver can attach a `SymbolId` or slot index. Runtime lookup becomes faster and less error-prone.

### 15.2. Precompute Literals and Metadata

Literals are already parsed. The type checker can attach types to nodes. Function calls can resolve to a `FunctionId` instead of searching by name on every call.

### 15.3. Constant Folding

Pure expressions:

~~~text
2 * 60 + 5
~~~

can be precomputed to the literal `125` if numeric semantics do not depend on runtime and computation does not change overflow/rounding behavior.

### 15.4. Compiling the AST to Bytecode

Instead of recursive tree walking, a compiler can lower the AST into bytecode for a stack machine:

~~~text
LOAD_FIELD order.total
PUSH_DECIMAL 100000
COMPARE_GE
LOAD_FIELD order.status
PUSH_STRING "PAID"
COMPARE_EQ
AND
RETURN
~~~

A virtual machine executes instructions sequentially. This can reduce node-dispatch overhead, though it introduces a compiler/VM layer that must be tested.

### 15.5. Caching Compiled ASTs

If the same policy is evaluated repeatedly, you can cache the parsed, resolved, and type-checked AST by version. Never cache an AST without including schema/function versions in the key.

### 15.6. Keep Semantics Unchanged When Optimizing

Every optimization must preserve:

- Result values.
- Meaningful errors per contract.
- Observable evaluation order if guaranteed.
- Side effects if permitted by the DSL.
- Resource limits and cancellation.

For pure expression DSLs, proving equivalence is much simpler.

## 16. Comparing Tree-Walk Interpreters and Other Execution Strategies

| Execution strategy | Mechanism | Advantages | Trade-offs |
|---|---|---|---|
| Tree-walk interpreter | Traverses AST directly | Easy to implement, easy to debug | Recursive dispatch has overhead |
| Bytecode VM | AST lowered to instructions | More efficient repeated execution | Requires bytecode format and VM |
| JIT/compiler | Generates executable code | Can achieve high performance | Complex, harder to sandbox |
| SQL translator | Translates AST to SQL | Leverages database optimizer | Supports only mappable semantics |
| Remote evaluator | Sends AST/plan to a service | Isolates runtime and scaling | Network, versioning, and trust boundaries |

A tree-walk interpreter fits well when the DSL is small, changes frequently, and prioritizes clarity. Move to bytecode or JIT only when profiling shows it is necessary.

## 17. End-to-End Example: Evaluating an Order Policy

Suppose the source is:

~~~text
order.total >= money("100000", "VND")
and order.status == "PAID"
and customer.active == true
~~~

### 17.1. Parse

The parser constructs an AST of nested `AND`s, comparison nodes, `PropertyAccess`, `Literal`, and `Call`.

### 17.2. Resolve and Type-Check

Schema:

~~~text
order.total: Money
order.status: OrderStatus
customer.active: Boolean
~~~

Function registry:

~~~text
money(string, string) -> Money
~~~

The type checker confirms:

- `total` can be compared with `Money`.
- `status` can be compared with `OrderStatus`.
- `active` is `Boolean`.
- The whole expression returns `Boolean`.

### 17.3. Build Context

The application loads a snapshot:

~~~text
order.total = Money(125000, "VND")
order.status = PAID
customer.active = true
~~~

### 17.4. Evaluate

The interpreter:

1. Evaluates `order.total`.
2. Calls `money` with literal arguments.
3. Compares the two `Money` values.
4. If `false`, `AND` can short-circuit.
5. If `true`, evaluates `order.status == PAID`.
6. If still `true`, evaluates `customer.active`.
7. Returns `BooleanValue(true)` if all conditions hold.

### 17.5. Host Application Uses the Result

The application can:

- Accept the order.
- Reject it and return a business reason.
- Record a decision audit.
- Transition to another workflow step.

The interpreter merely evaluates the specification and returns the result. Persisting to the database, sending messages, or executing payments belongs to the authorized host application.

## 18. Testing the Interpreter

An interpreter needs tests at the node level, semantic level, full-expression level, and operational limits level.

### 18.1. Unit Tests per Node

- Literals return the expected values.
- Variables locate the right bindings.
- Property access reads the right fields.
- Unary operators apply the right operation.
- Binary operators check types and results.
- Calls look up the right registry entry and signature.

### 18.2. Testing Precedence and Associativity

Use sources with multiple operators and confirm the AST groups correctly. For example:

~~~text
2 + 3 * 4
~~~

must evaluate as `2 + (3 * 4)`, not `(2 + 3) * 4`.

### 18.3. Testing Short-Circuiting

Verify:

- `false AND rhs` does not evaluate `rhs`.
- `true OR rhs` does not evaluate `rhs`.
- Conditionals evaluate only the selected branch.
- Errors inside an unselected branch do not occur at runtime.
- If the DSL has `Unknown`, truth tables hold.

### 18.4. Testing Types and Errors

Check:

- Unknown variable.
- Unknown property.
- Null dereference.
- Type mismatch.
- Division by zero.
- Unknown function.
- Wrong argument count.
- Function returning an invalid type.
- Resource budget exceeded.

Verify error codes and source spans, not merely that an exception was thrown.

### 18.5. Golden Tests

Maintain a corpus of DSL sources paired with ASTs or expected results. Re-run after parser/interpreter changes to catch unintended semantic drift.

### 18.6. Differential Tests

If you have both a tree-walk evaluator and a bytecode VM, run the same AST/context through both engines and compare results, errors, and effect traces per contract.

### 18.7. Property-Based Tests

Check laws supported by the DSL:

- Literal round-trip.
- Constant folding matches evaluation.
- Associativity or commutativity only on proven operators.
- AST serialization/deserialization preserves semantics.
- Same AST/context yields the same result when the function registry is pure.

### 18.8. Fuzzing

Fuzz the parser and evaluator with malformed sources, deep ASTs, large collections, long literals, and unusual function inputs. The goal is zero crashes, zero hangs, and strict budget adherence.

## 19. Common Implementation Pitfalls

### 19.1. Using Host Language `eval`

This grants the DSL broader permissions than intended, couples semantics to the host language, and complicates security control.

### 19.2. Returning `null` for Every Kind of Error

Failing to distinguish undefined variables, missing fields, explicit `null`, and evaluation errors degrades diagnostics and can turn typos into valid results.

### 19.3. Leaving Evaluation Order Undefined

Short-circuiting, function arguments, and property access may be evaluated inconsistently across implementations.

### 19.4. Invoking Arbitrary Reflection

Allowing method access on arbitrary objects can expose internal APIs or open paths to files, networks, or processes.

### 19.5. Ignoring Resource Limits

Deeply recursive ASTs, expensive regexes, or slow functions can exhaust stack, CPU, or memory.

### 19.6. Mixing Evaluation with Side Effects

If the interpreter both evaluates a policy and updates the database, retries or repeated evaluations can cause duplicate actions.

### 19.7. Caching Without Versions

AST or result caches may use stale schemas or function implementations and make wrong decisions.

### 19.8. Omitting Source Spans

When errors report only internal node names, users struggle to identify which part of the DSL source needs fixing.

## 20. Workflow for Implementing an AST Interpreter

1. **Lock down semantics.** Define types, `null`/`missing`, evaluation order, errors, and side effects.
2. **Design the grammar.** Support only the expressions needed.
3. **Define the AST.** Each node holds its data and source span.
4. **Define the Value model.** Keep arbitrary runtime objects out of the DSL.
5. **Create resolver/environment.** Define scopes, variables, and field access.
6. **Add a type checker if appropriate.** Catch errors before evaluation.
7. **Implement per-node evaluation.** Keep semantics consistent and easy to test.
8. **Add a function registry.** Allowlist functions with signatures and contracts.
9. **Add an error model.** Attach codes, messages, and source spans.
10. **Add resource budgets.** Cap depth, steps, collections, time, and cancellation.
11. **Test semantics.** Unit, golden, property, differential, and fuzz tests.
12. **Measure performance.** Optimize or move to bytecode only with profiling data.
13. **Manage versions.** Key caches with DSL, schema, and function registry versions.
14. **Integrate with the host application.** Receive only the result; authorized application layers perform external actions.

## 21. Interpreter Review Checklist

- [ ] Parser constructs AST according to grammar and precedence.
- [ ] AST nodes carry source spans.
- [ ] Interpreter accepts only supported nodes.
- [ ] Environment distinguishes undeclared names, missing values, and `null`.
- [ ] Property access relies on a schema/accessor allowlist.
- [ ] Value model restricts DSL data types.
- [ ] Arithmetic, comparison, and equality have explicit semantics.
- [ ] `AND`/`OR` and conditionals have deterministic evaluation order.
- [ ] Function calls use a registry rather than arbitrary reflection.
- [ ] Functions declare types, effects, determinism, and cost.
- [ ] Errors carry codes and source spans.
- [ ] Resource budgets are enforced.
- [ ] Cancellation and timeouts have explicit contracts.
- [ ] Immutable context or snapshot semantics are specified.
- [ ] Cache keys include required versions.
- [ ] Optimizer preserves value/error/effect semantics.
- [ ] Unit, golden, property, differential, and fuzz tests are applied appropriately.

## 22. Key Principles to Remember

An AST interpreter executes a DSL by walking expression structure and computing values according to defined semantics. The parser builds the tree; the resolver identifies names; a type checker may verify contracts; the environment supplies data; and the evaluator processes each node to return a `Value` or an `EvaluationError`.

Reliability depends on keeping clear boundaries: a dedicated value model instead of arbitrary objects, a function registry instead of reflection, immutable contexts instead of hidden state, a structured error model instead of generic exceptions, and resource budgets instead of assuming expressions are always small.

**An interpreter is not merely a recursive function walking an AST. It is where the DSL's semantics are enforced consistently.** When semantics, evaluation order, errors, capabilities, and resource limits are explicitly defined, the engine yields results that are easy to test, explain, and optimize.
