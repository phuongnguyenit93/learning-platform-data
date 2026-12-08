# Associativity

In the grammar of a DSL (*Domain-Specific Language*), **associativity** specifies how operators at the same precedence level are grouped when they appear consecutively in an expression. This rule tells the parser whether a sequence like `a - b - c` is interpreted as `(a - b) - c` or `a - (b - c)`.

Associativity is part of the expression syntax specification. It works alongside **operator precedence** to determine the structure of the syntax tree. Precedence answers which operator is grouped before other operators; associativity answers how operators at the same level are grouped when they appear consecutively.

A DSL can specify operators as left-associative, right-associative, or non-associative. The choice should reflect domain meaning, avoid ambiguous expressions, and ensure that the parser, formatter, interpreter, or backend interpret programs in the same way.

## 1. What Is Associativity?

Consider an expression with three operands:

```text
a op b op c
```

If both `op` operators have the same precedence, the parser needs to know which structure to build. There are three common choices:

- **Left-associative**: groups from left to right, equivalent to `(a op b) op c`.
- **Right-associative**: groups from right to left, equivalent to `a op (b op c)`.
- **Non-associative**: disallows chaining operators at the same level in that form without parentheses or an explicit construct.

Example with subtraction:

```text
a - b - c
```

If subtraction is left-associative, the expression is interpreted as:

```text
(a - b) - c
```

If right-associative, the expression is interpreted as:

```text
a - (b - c)
```

With `a = 10`, `b = 3`, `c = 2`, the two groupings produce different results:

- `(10 - 3) - 2 = 5`
- `10 - (3 - 2) = 9`

Therefore, associativity can directly affect program results.

## 2. Left Associativity

A left-associative operator groups a chain of operators at the same precedence level from left to right. This is the common rule for subtraction, division, and many other binary operators.

Example:

```text
a - b - c - d
```

is interpreted as:

```text
(((a - b) - c) - d)
```

Similarly:

```text
100 / 10 / 2
```

is interpreted as:

```text
(100 / 10) / 2
```

The result is `5`, whereas `100 / (10 / 2)` yields `20`.

### 2.1. Syntax Tree of Left Associativity

For the expression `a - b - c`, the AST can take the form:

```text
        Subtract
        /      \
    Subtract    c
     /    \
    a      b
```

The left `Subtract` node is constructed first, and its result becomes the left operand of the next subtraction. This is why this grouping is called left-associative.

### 2.2. Example in a DSL

A computation DSL can define consecutive subtractions under left-associative rules:

```text
remaining = stock - reserved - damaged
```

The corresponding semantics are:

```text
remaining = (stock - reserved) - damaged
```

This rule is easy to implement by scanning left to right and updating an intermediate result. However, the DSL still needs to define data types, overflow handling, missing values, and division-by-zero errors if applicable operations exist.

## 3. Right Associativity

A right-associative operator groups a chain of operators at the same precedence level from right to left.

Example:

```text
a ^ b ^ c
```

If `^` is a right-associative exponentiation operator, the expression is interpreted as:

```text
a ^ (b ^ c)
```

With `a = 2`, `b = 3`, `c = 2`:

- `2 ^ (3 ^ 2) = 2 ^ 9 = 512`
- `(2 ^ 3) ^ 2 = 8 ^ 2 = 64`

Another example is assignment in many programming languages:

```text
a = b = c
```

which is usually grouped as:

```text
a = (b = c)
```

The value `c` is assigned to `b`, and the result of the assignment expression is used to assign to `a` according to the language's semantics.

### 3.1. Syntax Tree of Right Associativity

For `a ^ b ^ c`, a right-associative AST takes the form:

```text
        Power
        /   \
       a    Power
            /   \
           b     c
```

The exponentiation node on the right is created first in the tree structure. When interpreting the tree, `b ^ c` is the second operand of the outer exponentiation.

### 3.2. Example in a Declarative DSL

A DSL with assignment expressions might allow:

```text
primary = fallback = default_value
```

If assignment is right-associative, the structure is:

```text
primary = (fallback = default_value)
```

However, not every DSL should allow nested assignments. For configuration DSLs, writing separate declarations can be easier to read and less error-prone:

```text
primary = default_value
fallback = default_value
```

Whether to make assignment right-associative or disallow chained assignments is a language design decision.

## 4. Non-Associative Operators

An operator or group of operators is called non-associative if the DSL disallows repeating chains at the same precedence level in a potentially misleading way. Authors must use parentheses or another syntax to make intent explicit.

For example, a DSL can forbid:

```text
a < b < c
```

Because this expression could be interpreted in multiple ways:

```text
(a < b) < c
a < (b < c)
```

If `<` returns a Boolean, subsequent comparisons may be type-invalid. If the domain wants to express a range, the DSL should have a dedicated syntax or require writing explicitly:

```text
(a < b) and (b < c)
```

Some languages support chained comparisons like `a < b < c` with special semantics: checking both `a < b` and `b < c`, with `b` evaluated only once. That is a special language rule, not an automatic consequence of left or right associativity.

### 4.1. Why Choose Non-Associative?

Non-associativity is useful when:

- Chaining the operators has no clear domain meaning.
- Grouping could produce invalid data types.
- Authors can easily confuse different interpretations.
- The DSL wants to force users to express intent explicitly with parentheses.

For example, comparison operators can be declared non-associative to compel authors to express multi-part conditions using `and` or `or`.

### 4.2. Non-Associative Does Not Mean Unusable

A non-associative operator can still be used in a single expression:

```text
age >= minimum_age
```

What is forbidden is chaining multiple operators from the non-associative group in a structure disallowed by the grammar:

```text
age >= minimum_age >= 18
```

Users can write it explicitly using parentheses or logical operators:

```text
(age >= minimum_age) and (minimum_age >= 18)
```

## 5. Associativity Differs from Operator Precedence

These two concepts are often taught together but solve two different problems.

- **Precedence** determines which operator groups before other operators.
- **Associativity** determines how operators at the same precedence level group when repeated.

Consider the expression:

```text
a + b * c
```

If multiplication has higher precedence than addition, the expression is:

```text
a + (b * c)
```

Here, precedence dictates grouping `b * c` first. Associativity is not needed because there is only one multiplication and one addition.

Consider the expression:

```text
a - b - c
```

The two subtractions have the same precedence, so associativity decides whether the expression is grouped left or right.

### 5.1. Example Table

| Expression | Rule | Grouping |
|---|---|---|
| `a + b * c` | `*` has higher precedence than `+` | `a + (b * c)` |
| `a - b - c` | `-` is left-associative | `(a - b) - c` |
| `a ^ b ^ c` | `^` is right-associative | `a ^ (b ^ c)` |
| `a < b < c` | `<` is non-associative | Invalid unless a special chained-comparison rule exists |
| `a = b = c` | `=` is right-associative | `a = (b = c)` |

### 5.2. Expressions with Multiple Precedence Levels

Suppose a DSL defines:

1. `*` and `/` have high precedence.
2. `+` and `-` have lower precedence.
3. Operators in each group are left-associative.

The expression:

```text
a - b / c * d + e
```

is grouped as:

```text
(a - ((b / c) * d)) + e
```

The parser first processes the `/` and `*` chain at the higher precedence level, applying left associativity within that group; it then processes `-` and `+` at the lower level, also left-associatively.

## 6. Associativity Differs from Evaluation Order

Associativity determines the **grouping structure** of an expression. **Evaluation order** specifies when and in what order operands or subexpressions are computed. The two concepts are related but not synonymous.

For example, in the expression:

```text
left() + right()
```

The `+` operator may be structurally left-associative. Yet the language still needs to specify whether `left()` or `right()` is called first, especially if the functions have side effects such as logging, state mutation, or throwing exceptions.

Some languages specify left-to-right evaluation order; others leave some cases unspecified. Do not deduce evaluation order solely from an operator being left-associative.

### 6.1. Example with Side Effects

Suppose:

```text
result = updateA() + updateB()
```

If both functions modify shared state, the call order can affect the result. The associativity rule of `+` only specifies how addition is grouped; it does not by itself decide the order in which the two functions are called.

### 6.2. Short-Circuiting and Logical Operators

For `and` or `or` operators, a DSL can specify **short-circuit** evaluation: the right-hand side is only evaluated when necessary.

Example:

```text
is_valid and check_permission()
```

If `is_valid` is `false` and `and` uses short-circuiting, `check_permission()` may not be called. This is a separate evaluation rule for logical operators, alongside precedence and associativity.

## 7. Operator Associativity vs. Mathematical Associativity

In mathematics, an operation `op` is associative if:

\[
(a \; op \; b) \; op \; c = a \; op \; (b \; op \; c)
\]

For example, integer addition in mathematics is associative:

\[
(2 + 3) + 4 = 2 + (3 + 4) = 9
\]

However, **mathematical associativity of an operation** and **syntactic associativity of an operator** are two different concepts.

- Mathematical associativity concerns whether changing grouping preserves the value.
- Syntactic associativity concerns how the parser groups a chain of operators without parentheses.

An operator can be defined as syntactically left-associative even if the operation is mathematically associative. For example, addition is usually parsed left-associatively, even though non-overflowing integer addition gives the same result whether grouped left or right.

Conversely, subtraction is not mathematically associative, so choosing left or right associativity changes the result.

### 7.1. Floating-Point Numbers

Even addition may fail to yield the same result when regrouped in floating-point arithmetic due to precision and rounding limits.

Illustrative example in machine arithmetic:

```text
(1e20 + (-1e20)) + 3.14
```

can produce a different result from:

```text
1e20 + ((-1e20) + 3.14)
```

Therefore, a compiler or optimizer must not arbitrarily regroup floating-point operations if doing so alters semantics guaranteed by the DSL. A scientific or financial DSL needs to clearly specify its arithmetic model, precision, and permitted transformations.

## 8. Expressing Associativity in a Grammar

Associativity can be expressed directly in the grammar or specified via operator metadata in the parser.

### 8.1. Left-Associative Grammar

An EBNF way to write a left-associative chain of addition and subtraction:

```ebnf
Additive = Multiplicative, { ("+" | "-"), Multiplicative } ;
```

This rule allows an initial multiplicative operand, followed by zero or more pairs of operator and operand. The parser needs to build the AST by combining from left to right.

Pseudocode example:

```text
parseAdditive():
    expr = parseMultiplicative()

    while next_token is PLUS or MINUS:
        operator = consume()
        right = parseMultiplicative()
        expr = BinaryExpression(expr, operator, right)

    return expr
```

For `a - b - c`, the loop builds sequentially:

```text
expr1 = Subtract(a, b)
expr2 = Subtract(expr1, c)
```

The result is `Subtract(Subtract(a, b), c)`, which is left-associative.

### 8.2. Right-Associative Grammar

A right-recursive rule can express right-associative assignment or exponentiation operators:

```ebnf
Assignment = Identifier, "=", Assignment | Conditional ;
```

This is only a general example; a real grammar must ensure the `Conditional` branch does not create ambiguity or accept invalid assignment targets.

Parser pseudocode:

```text
parseAssignment():
    left = parseConditional()

    if match(EQUALS):
        right = parseAssignment()
        return AssignmentExpression(left, right)

    return left
```

Because the parser calls `parseAssignment()` again for the right-hand side, `a = b = c` produces `Assign(a, Assign(b, c))`.

### 8.3. Non-Associative Grammar

If the DSL allows only a single comparison in an expression, the grammar can be:

```ebnf
Comparison = Additive, [ CompareOperator, Additive ] ;
```

This rule allows zero or exactly one comparison operator. The sequence `a < b < c` will not be parsed as a valid `Comparison`.

If multiple comparisons are desired, the DSL can define a dedicated construct with clear semantics, such as `RangeTest(a, b, c)` or a special chained comparison. Do not accidentally allow such chains merely by using repetition in the grammar.

## 9. Associativity in Parser Generators

Some parser generator tools allow declaring operator precedence and associativity without writing separate grammar levels.

Conceptual declaration example:

```text
left:  PLUS, MINUS
left:  MULTIPLY, DIVIDE
right: POWER
nonassoc: LESS, GREATER, EQUALS
```

This is hypothetical syntax to illustrate the idea; actual syntax depends on the parser generator. Rules typically allow the tool to resolve parsing conflicts based on precedence level and associativity direction.

When using a parser generator, clearly understand:

- Whether precedence declaration order means ascending or descending priority.
- Which tokens and productions the rules apply to.
- How the tool handles shift/reduce conflicts.
- Which operator chains `nonassoc` rejects.
- How source locations are attached and ASTs constructed according to declared rules.

Do not simply add precedence declarations to silence parser warnings without inspecting the generated AST. A parser reporting no conflicts can still interpret a program in a way that does not fit the domain.

## 10. Parentheses and Explicit Grouping

Parentheses allow authors to explicitly specify expression grouping, usually taking higher precedence than default associativity rules.

Example:

```text
a - (b - c)
```

This expression requires grouping `b - c` first, even though subtraction defaults to left-associative.

Similarly:

```text
(a ^ b) ^ c
```

can enforce left grouping for the `^` operator, which is right-associative.

Parentheses are useful when:

- Overriding the default grouping.
- An expression has many operators and needs improved readability.
- Making intent explicit in important business rules.
- Avoiding reliance on readers memorizing the exact precedence table.

A formatter may remove some redundant parentheses, but only when certain that the AST structure and semantics do not change. In configuration documents or business rules, keeping parentheses is sometimes still better because it helps readers see the intent.

## 11. Choosing Associativity for a DSL by Domain

Do not mechanically copy the rules of a general-purpose language. Associativity should match the meaning of operations in the domain.

### 11.1. Computation DSLs

Common arithmetic operators:

| Operator | Common Rule | Reason |
|---|---|---|
| `+` | Left-associative | Common convention in arithmetic expressions |
| `-` | Left-associative | Changing grouping changes the result |
| `*` | Left-associative | Common syntactic convention; watch for floats and overflow |
| `/` | Left-associative | Consecutive division is normally grouped left to right |
| `^` | Usually right-associative | Matches how chained exponentiation is understood in many math and computing languages |

These are common conventions, not mandatory for every DSL. The specification must state the choice clearly.

### 11.2. Query and Condition DSLs

Logical operators `and` and `or` are usually parsed left-grouped or treated as logical chains that can be normalized. However, if there is short-circuiting or side effects, regrouping and evaluation order must be clearly specified.

Comparison operators such as `<`, `>`, `==` are usually set to non-associative to prevent expressions like `a < b < c` from being interpreted ambiguously. If the DSL wants to support chained comparisons, separate semantics must be defined.

### 11.3. Configuration and Declarative DSLs

A configuration DSL might have an assignment operator `=`. If chained assignment is allowed, right associativity is a common choice. However, many configuration DSLs do not allow assignments as expressions; each declaration is an independent key/value pair. In that case, assignment associativity may not arise.

### 11.4. Workflow or Pipeline DSLs

A workflow DSL might use a step-chaining operator such as `->`:

```text
source -> validate -> transform -> publish
```

If steps form a sequential pipeline, the operator can be syntactically defined as left- or right-associative. If the semantics of chaining are associative composition, the grouping may not affect the outcome, yet the DSL still needs consistent parser rules.

If steps have dependencies, side effects, or run in parallel, execution order should not be deduced solely from the associativity of the chaining operator. The engine needs explicit semantics for the workflow graph.

## 12. Associativity and Expression Transformations

When a compiler or engine optimizes expressions, changing grouping is only valid if it preserves semantics.

For example, with non-overflowing integers:

```text
(a + b) + c
```

can be transformed into:

```text
a + (b + c)
```

if addition is associative under the arithmetic model specified by the DSL.

However, with subtraction:

```text
(a - b) - c
```

cannot arbitrarily be changed into:

```text
a - (b - c)
```

because the results generally differ.

### 12.1. Optimization Rules Must Be Based on Semantics

An optimizer needs to know:

- Whether an operator is semantically associative.
- Whether the data type can overflow, round, or raise exceptions.
- Whether the operation has side effects.
- Whether evaluation order is guaranteed.
- Whether the target backend follows the same rules as the IR.

An operator being syntactically left-associative does not mean the optimizer is allowed to arbitrarily regroup it. Conversely, an operator whose mathematical operation is associative still requires the parser to build a structure matching the specified syntax rules.

### 12.2. Example with String Concatenation

If a DSL defines `+` for strings, the expression:

```text
"A" + "B" + "C"
```

can be left-grouped. If pure string concatenation has no side effects, different groupings may yield the same final content. However, execution may differ in memory allocation or performance. The engine can optimize it into a multi-part concatenation as long as observable results are preserved.

## 13. Common Mistakes

**Confusing associativity with precedence.** Precedence compares different operator types; associativity handles operators at the same level.

**Confusing syntactic associativity with mathematical associativity.** An operator grouped left by the parser does not mean the operation always gives the same result when grouped right.

**Assuming left-associative implies left-to-right evaluation.** AST structure and evaluation order are two distinct rules; a DSL must specify both if relevant.

**Allowing comparison chains without defining their meaning.** `a < b < c` can be misunderstood or type-invalid. Forbid it, require parentheses, or explicitly define chained comparisons.

**Using the wrong recursion direction in the parser.** A parser that builds a left-leaning AST for a right-associative operator produces results contrary to the specification.

**Fixing parser conflicts without checking the AST.** Precedence declarations may get the parser generator to accept the grammar, yet the generated structure can still have the wrong meaning.

**Optimizing by arbitrarily regrouping.** Subtraction, division, floating-point numbers, and operators with side effects usually prohibit free regrouping.

## 14. Key Takeaways

- Associativity determines how operators at the same precedence level are grouped when appearing consecutively.
- Left associativity creates the structure `(a op b) op c`; right associativity creates `a op (b op c)`.
- Non-associative operators do not allow corresponding chains without parentheses or special rules.
- Precedence and associativity collaborate to build the AST, but answer two different questions.
- Syntactic associativity is not synonymous with evaluation order or mathematical associativity.
- Grammars, parsers, and parser generators must produce the exact structure required by the specification.
- Optimizers may only regroup when the DSL's semantics guarantee the transformation is valid.

## 15. Self-Check Questions

1. What problem does operator associativity solve when parsing expressions?
2. How is `a - b - c` grouped if subtraction is left-associative?
3. Why is `a ^ b ^ c` usually defined as right-associative in computation DSLs?
4. Why might a DSL choose comparison operators to be non-associative?
5. Distinguish precedence from associativity using the examples `a + b * c` and `a - b - c`.
6. Why does associativity not decide the call order of `left()` and `right()` in `left() + right()`?
7. How does mathematical associativity differ from syntactic associativity?
8. An EBNF grammar uses repetition for an addition/subtraction chain. How must the parser construct the AST to ensure left associativity?
9. Why must an optimizer be careful when regrouping floating-point addition?
10. Propose an associativity rule for a step-chaining operator in a workflow DSL and explain what additional execution conditions need to be specified.
