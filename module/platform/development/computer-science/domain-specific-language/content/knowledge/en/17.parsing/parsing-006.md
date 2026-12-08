# Precedence Analysis

In a **Domain-Specific Language (DSL)**, expressions frequently combine multiple operators such as addition, multiplication, comparison, logic, property access, and function calls. When an expression contains multiple operators, the parser must determine which constructs group together first. This rule is called **operator precedence**. The process of determining how expressions are grouped based on those rules is called **precedence analysis**.

Example:

~~~text
total = basePrice + quantity * unitPrice
~~~

If multiplication has higher precedence than addition, the expression is interpreted as:

~~~text
total = basePrice + (quantity * unitPrice)
~~~

Without clear precedence rules, the same sequence of tokens can yield multiple different parse trees and lead to different results. Precedence analysis is therefore an important part of grammar design, parser implementation, and expression semantics. A good DSL must define precedence, associativity, how unary operators and parentheses are handled, and cases where chaining is disallowed.

## 1. What Is Operator Precedence?

Precedence specifies which operator is grouped first before the expression is evaluated. Higher-precedence operators bind more tightly to their operands.

Example:

~~~text
2 + 3 * 4
~~~

By familiar arithmetic rules, multiplication is grouped first:

~~~text
2 + (3 * 4)
~~~

The result is 14. If addition were grouped first, the expression would become:

~~~text
(2 + 3) * 4
~~~

and the result would be 20. The two groupings produce two different ASTs, so the parser cannot simply read operators and leave the runtime to guess.

Precedence is a property of the grammar or language specification, not an automatic property of symbols. A DSL may choose familiar rules like multiplication before addition, or define a different order if suited to the domain. What matters is that the rules are consistent and clearly documented.

## 2. Precedence and Associativity Are Distinct Concepts

Precedence answers the question **which operator is grouped first when different kinds of operators are present**. Associativity answers the question **which direction to group when the same operators appear consecutively**.

Example:

~~~text
a - b - c
~~~

Subtraction is usually left-associative:

~~~text
(a - b) - c
~~~

If grouped to the right:

~~~text
a - (b - c)
~~~

the result can differ. With `a = 10`, `b = 3`, and `c = 2`:

- Left-associative: `(10 - 3) - 2 = 5`.
- Right-associative: `10 - (3 - 2) = 9`.

Therefore, specifying precedence without specifying associativity is insufficient to fully describe how expressions are parsed.

### 2.1. Three common forms of associativity

**Left-associative:** operators at the same level group from left to right.

~~~text
a - b - c  =>  (a - b) - c
a / b / c  =>  (a / b) / c
~~~

**Right-associative:** operators at the same level group from right to left.

~~~text
a = b = c  =>  a = (b = c)
a ^ b ^ c  =>  a ^ (b ^ c)
~~~

**Non-associative:** chaining the same group of operators without parentheses is forbidden.

~~~text
a < b < c
~~~

A DSL can reject this expression and require writing explicitly:

~~~text
(a < b) and (b < c)
~~~

Do not assume all operators with similar symbols share the same associativity. For instance, subtraction is typically left-associative, assignment is typically right-associative, and comparison may be non-associative depending on the DSL design.

## 3. Precedence Tables

A simple way to document precedence is a table ordered from highest precedence to lowest. Example for a common expression DSL:

| Level | Operator group | Examples | Associativity |
|---:|---|---|---|
| 1 | Function call, member access, indexing | `f(x)`, `a.b`, `a[i]` | Left |
| 2 | Postfix | `x++`, `x!` | Left or as defined |
| 3 | Unary | `-x`, `not x`, `!x` | Right |
| 4 | Multiplication, division, modulo | `*`, `/`, `%` | Left |
| 5 | Addition, subtraction | `+`, `-` | Left |
| 6 | Ordering comparison | `<`, `<=`, `>`, `>=` | Non-associative |
| 7 | Equality comparison | `==`, `!=` | Non-associative |
| 8 | Logical AND | `and`, `&&` | Left |
| 9 | Logical OR | `or`, `\|\|` | Left |
| 10 | Conditional | `?:` | Right |
| 11 | Assignment | `=`, `+=` | Right |

This is only an illustrative table. A DSL may lack some of these operators, or require domain-specific operators such as filtering, string concatenation, querying, piping, or domain conditions. Each level must be defined by the DSL's semantics rather than blindly copying another language's table without considering users and the domain.

### 3.1. Operators at the same precedence level

When multiple operators share the same precedence level, associativity decides how they group. For example, if addition and subtraction share a level and are left-associative:

~~~text
a + b - c
~~~

is grouped as:

~~~text
(a + b) - c
~~~

Similarly, if multiplication and division share a level:

~~~text
a * b / c
~~~

is typically grouped as:

~~~text
(a * b) / c
~~~

### 3.2. Parentheses override grouping

Parentheses allow authors to specify expression grouping explicitly:

~~~text
2 + 3 * 4       // 2 + (3 * 4)
(2 + 3) * 4
~~~

In most DSLs, a parenthesized expression is parsed as an independent expression and then used as an operand in the outer construct. Parentheses usually do not need a separate AST node if the tree structure already preserves the grouping, though a CST or source-preserving model may retain parentheses for formatters and IDEs.

## 4. Why Can a Grammar Be Ambiguous?

Consider a simple grammar:

~~~ebnf
expression = expression, "+", expression
           | expression, "*", expression
           | number ;
~~~

For the string:

~~~text
2 + 3 * 4
~~~

the grammar above allows at least two ways to parse:

~~~text
Add(2, Multiply(3, 4))
Multiply(Add(2, 3), 4)
~~~

This is **syntactic ambiguity**: a single input sequence has more than one valid parse tree according to the grammar. If each tree carries a different meaning, programs become ambiguous unless the specification adds rules.

A parser can resolve this by:

- Designing a layered grammar to express precedence.
- Using a parser that supports precedence and associativity declarations.
- Using an expression-parsing algorithm such as precedence climbing or Pratt parsing.
- Requiring explicit parentheses in cases where the language prefers not to pick a grouping automatically.

Do not rely merely on branch order in the grammar or default behavior of a parser generator if that rule is undocumented. How the parser resolves conflicts must reflect the language specification.

## 5. Precedence-Layered Grammars

A common way to eliminate ambiguity is creating one nonterminal per precedence level. Each level calls only the next higher-precedence level for its operands, then combines operators belonging to the current level.

Example:

~~~ebnf
expression = additive ;

additive = multiplicative,
           { ("+" | "-"), multiplicative } ;

multiplicative = unary,
                 { ("*" | "/"), unary } ;

unary = ("+" | "-" | "not"), unary
      | primary ;

primary = number
        | identifier
        | "(", expression, ")" ;
~~~

In this grammar:

- `primary` represents basic elements such as literals, names, or parenthesized expressions.
- `unary` handles unary operators.
- `multiplicative` handles multiplication and division.
- `additive` handles addition and subtraction.
- `expression` is the entry point of the expression system.

Because `additive` calls `multiplicative`, and `multiplicative` calls `unary`, multiplication and division group before addition and subtraction. Parentheses in `primary` loop back to full `expression`, so nested expressions remain supported.

### 5.1. Reading the grammar

For the expression:

~~~text
2 + 3 * 4
~~~

The parser starts at `expression`, goes to `additive`. `additive` reads a first `multiplicative`, which is `2`, then sees the plus sign. It requires another `multiplicative`. `multiplicative` reads `3`, sees the multiplication sign, and reads `4`. The result is the tree:

~~~text
Add
├── Number(2)
└── Multiply
    ├── Number(3)
    └── Number(4)
~~~

The grammar layers forced multiplication to become a child node of addition without the parser guessing from the token stream.

### 5.2. Layered grammars and associativity

The iterative rule:

~~~ebnf
additive = multiplicative,
           { ("+" | "-"), multiplicative } ;
~~~

is typically implemented as a loop updating the left-side node. That creates left associativity:

~~~text
a - b - c
~~~

AST:

~~~text
Subtract
├── Subtract
│   ├── Name(a)
│   └── Name(b)
└── Name(c)
~~~

If right associativity is desired, the grammar or AST construction must express it. For instance, an exponentiation operator could use:

~~~ebnf
power = primary, [ "^", unary ] ;
~~~

or an equivalent right-recursive rule, depending on how the DSL chooses to handle unary operators and precedence.

### 5.3. Advantages and limitations

Advantages:

- The grammar directly displays precedence order.
- A recursive descent parser can be implemented fairly simply.
- Each layer is easy to inspect and explain.
- Well suited to DSLs with a stable set of operators.

Limitations:

- The grammar grows long when there are many precedence levels.
- Adding a new operator may require changing multiple rules.
- Grammar structure can become cumbersome with user-defined operators.
- Care is needed to eliminate left recursion if the recursive descent parser does not support it.

## 6. Recursive Descent Parsers for Precedence Grammars

With a layered grammar, each nonterminal can be implemented as a parser function. Functions at lower levels handle higher-precedence operators.

Pseudocode example:

~~~text
parseExpression():
    return parseAdditive()

parseAdditive():
    node = parseMultiplicative()

    while nextToken is "+" or "-":
        operator = consume()
        right = parseMultiplicative()
        node = BinaryExpression(node, operator, right)

    return node

parseMultiplicative():
    node = parseUnary()

    while nextToken is "*" or "/":
        operator = consume()
        right = parseUnary()
        node = BinaryExpression(node, operator, right)

    return node

parseUnary():
    if nextToken is "+" or "-" or "not":
        operator = consume()
        operand = parseUnary()
        return UnaryExpression(operator, operand)

    return parsePrimary()

parsePrimary():
    if nextToken is NUMBER:
        return NumberLiteral(consume())

    if nextToken is IDENTIFIER:
        return NameReference(consume())

    if match("("):
        expression = parseExpression()
        expect(")")
        return expression

    error("Expected a primary expression")
~~~

The two `while` loops in `parseAdditive` and `parseMultiplicative` create left associativity. `parseUnary` calls itself after a unary operator so expressions like `---x` parse nested to the right. `parsePrimary` calls `parseExpression` upon seeing parentheses to support nested expressions.

The parser does not just validate tokens; it also builds the AST. How `node` is updated inside the loop is what determines associativity.

## 7. Precedence Climbing

When a DSL has many operators, creating a separate parser function for every layer introduces lots of repetitive code. **Precedence climbing** is an expression-parsing algorithm that uses one shared function and a precedence threshold parameter.

Idea:

1. Parse an atomic expression or initial operand.
2. Check whether the next operator has high enough precedence to belong to the current expression.
3. If so, consume the operator and parse the right-hand side with the appropriate precedence threshold.
4. Combine the left and right sides into an AST node.
5. Continue until the next operator has lower precedence than the current threshold or is not a valid operator at that position.

Example metadata table:

| Operator | Precedence | Associativity |
|---|---:|---|
| `+`, `-` | 10 | Left |
| `*`, `/` | 20 | Left |
| `^` | 30 | Right |

General pseudocode:

~~~text
parseExpression(minPrecedence):
    left = parsePrefix()

    while nextToken is an infix operator:
        operator = nextToken
        precedence = precedenceOf(operator)

        if precedence < minPrecedence:
            break

        consume(operator)

        if associativityOf(operator) is LEFT:
            nextMinimum = precedence + 1
        else:
            nextMinimum = precedence

        right = parseExpression(nextMinimum)
        left = BinaryExpression(left, operator, right)

    return left
~~~

For a left-associative operator, the threshold for the right side increases by one, causing same-level operators to be handled by the outer loop. For a right-associative operator, the threshold stays the same so the right side can keep absorbing same-level operators.

### 7.1. Addition and multiplication example

With:

~~~text
2 + 3 * 4
~~~

The algorithm reads `2` as the left side. Upon encountering `+` at precedence 10, it parses the right side with threshold 11. During that parse, `3 * 4` is consumed because `*` has precedence 20. Upon returning, the AST becomes:

~~~text
Add(2, Multiply(3, 4))
~~~

### 7.2. Right-associative example

With:

~~~text
a ^ b ^ c
~~~

If `^` has precedence 30 and is right-associative, the right side is parsed with threshold 30. Hence the expression becomes:

~~~text
a ^ (b ^ c)
~~~

If the operator were declared left-associative, the algorithm would produce:

~~~text
(a ^ b) ^ c
~~~

### 7.3. Advantages and limitations

Precedence climbing has concise code, is easy to extend via a precedence table, and fits hand-written expression parsers well. However, prefix, postfix, conditional operators, non-associative operators, and multi-token operator syntax require careful design.

## 8. Pratt Parsing and Binding Power

A **Pratt parser** (top-down operator precedence parser) is an expression-parsing method based on handler functions keyed by token role. It commonly uses two concepts:

- **Prefix parse function (nud)** handles tokens appearing at the start of an expression, such as literals, identifiers, parentheses, or unary operators.
- **Infix/postfix parse function (led)** handles tokens appearing after an existing expression, such as addition operators, function calls, property access, or indexing.

Each operator can be assigned a binding power specifying how tightly it binds to adjacent expressions. An implementation often takes the form:

~~~text
parseExpression(minBindingPower):
    token = consume()
    left = parsePrefix(token)

    while nextToken can continue an expression:
        (leftPower, rightPower) = bindingPower(nextToken)

        if leftPower < minBindingPower:
            break

        operator = consume()
        left = parseInfixOrPostfix(operator, left, rightPower)

    return left
~~~

For left-associative addition, the binding power pair can be `(10, 11)`. For right-associative exponentiation, `(30, 30)` can be used. Exact numbering conventions may differ between implementations; what matters is that the relationship between the two binding powers captures the right associativity.

### 8.1. Prefix and infix with the same symbol

A single symbol can play different roles depending on position:

~~~text
-5
a - b
~~~

`-` at the start of an expression is a unary prefix operator. `-` after a left expression is a binary infix operator. A Pratt parser can assign both a prefix handler and an infix handler to the same minus token.

### 8.2. Function calls and property access

Constructs such as:

~~~text
service.start()
items[index]
customer.address.city
~~~

can be handled as postfix or `led` operators. Because they usually have high precedence, they attach to the left expression before the parser processes outer addition or comparison operators.

### 8.3. When is a Pratt parser useful?

A Pratt parser is especially convenient when a DSL has many expression forms, many prefix/infix/postfix operators, or needs to extend operators via a configuration table. It can reduce the number of grammar layers and consolidate expression-parsing logic into one shared framework.

In return, the parser structure is less directly visible in an EBNF grammar. The development team must document binding powers and parse functions so maintainers understand how each token is interpreted.

## 9. Shunting-Yard and Postfix Expressions

Dijkstra's **shunting-yard** algorithm converts infix expressions into postfix (RPN) or builds an expression tree using a stack. It uses an operator stack to handle precedence and associativity.

Example:

~~~text
2 + 3 * 4
~~~

Postfix expression:

~~~text
2 3 4 * +
~~~

When evaluating postfix, the parser/runtime reads operands and applies operators as they are encountered. The result is still 14.

General rules when reading a new operator:

1. Compare the new operator's precedence with the operator on top of the stack.
2. If the operator on the stack has higher precedence, pop it to the output first.
3. If both operators have equal precedence and the new operator is left-associative, pop the operator on the stack first.
4. When encountering an opening parenthesis, push it onto the stack; when encountering a closing parenthesis, pop operators until the matching opening parenthesis.
5. Push the new operator onto the stack after processing operators that must take precedence first.

Shunting-yard is useful for relatively simple mathematical expressions and stack-based evaluators. For DSLs with lambdas, member access, generics, pattern matching, or complex nested expression syntax, Pratt parsing or a general grammar parser can be more convenient.

## 10. Declaring Precedence in Parser Generators

Some parser generators allow keeping expression grammars concise and declaring precedence and associativity separately. The parser generator uses this metadata to resolve parse conflicts, typically shift/reduce conflicts in LR parsers.

Illustrative example of declaration-style syntax:

~~~text
%left "+" "-"
%left "*" "/"
%right "^"
%nonassoc "<" ">" "==" "!="
~~~

Line order can specify increasing precedence in some tools. In that case, `*` and `/` have higher precedence than `+` and `-`; `^` is right-associative; comparison operators disallow direct chaining.

The expression grammar can remain short:

~~~ebnf
expression = expression, operator, expression
           | number
           | identifier
           | "(", expression, ")" ;
~~~

The parser generator uses the precedence table to choose how to resolve conflicts. Exact declaration syntax and precedence rules depend on the tool, so consult the documentation of the generator in use.

Advantages:

- The grammar is concise and close to general expression structure.
- Leverages an already implemented and optimized LR algorithm.
- Centralized precedence table, easy to review.

Limitations:

- Conflict-resolution rules depend on the parser generator.
- Conflict messages or warnings can be hard to understand in large grammars.
- Adding an operator requires updating both the grammar and metadata.
- Not all parser generators support the same syntax or default policies.

## 11. Unary, Postfix, and Function Call Operators

Real-world expressions do not consist solely of infix operators. A DSL must specify precedence for other constructs as well:

- Prefix unary: `-x`, `not enabled`, `!ready`.
- Postfix: `value!`, `counter++` if supported by the language.
- Function call: `calculate(x)`.
- Member access: `order.total`.
- Indexing: `items[0]`.
- Null-safe access: `customer?.address`.
- Type cast: `value as Decimal`.

Example:

~~~text
-a.b * calculate(c)[index]
~~~

The parser needs to determine:

1. `a.b` is a property access expression.
2. Which expression the minus sign applies to.
3. `calculate(c)` is a function call.
4. `[index]` applies to the function call result.
5. Multiplication combines the parsed sub-expressions.

A precedence table might place call, indexing, and member access higher than unary, and unary higher than multiplicative. However, edge cases such as casts or postfix operators must be examined. The richer the syntax, the more important it is to test combined examples.

## 12. Conditional and Assignment Operators

The ternary conditional operator typically has the syntax:

~~~text
condition ? whenTrue : whenFalse
~~~

It usually has lower precedence than logical operators but higher than assignment, and is typically right-associative to support:

~~~text
a ? b : c ? d : e
~~~

interpreted as:

~~~text
a ? b : (c ? d : e)
~~~

The assignment operator is also typically right-associative:

~~~text
a = b = c
~~~

which can be interpreted as:

~~~text
a = (b = c)
~~~

However, many declarative DSLs forbid nested assignments or do not treat assignment as an expression. In such cases, do not add assignment precedence merely because popular programming languages have that operator. Design syntax suited to the DSL's goals.

## 13. Comparison and Non-Associative Operators

Some operators should not allow chaining if the semantics are unclear. Example:

~~~text
a < b < c
~~~

There are at least two interpretations:

- `(a < b) < c`: comparing a Boolean result with `c`.
- `a < b and b < c`: checking whether `b` lies between `a` and `c`.

If the DSL intends mathematical chained comparisons, clearly define chained-comparison semantics. Otherwise, mark comparison operators as non-associative and require:

~~~text
(a < b) and (b < c)
~~~

Similarly, a DSL can forbid:

~~~text
a == b == c
~~~

unless chained equality semantics are explicitly defined. Non-associative rules help the parser report errors early instead of building an AST that could cause confusion.

## 14. Logical Operators and Short-Circuiting

Logical precedence typically places NOT higher than AND, and AND higher than OR:

~~~text
not a or b and c
~~~

is grouped as:

~~~text
(not a) or (b and c)
~~~

Yet precedence only defines grouping; it does not by itself define evaluation order or short-circuiting. The DSL must specify separately:

- Does `and` stop when the left side is false?
- Does `or` stop when the left side is true?
- Can the right side contain function calls or side effects?
- Does an error on the right side occur if the left side already determined the result?

Example:

~~~text
isAuthorized and loadSensitiveRecord()
~~~

If `and` short-circuits, `loadSensitiveRecord` is called only when `isAuthorized` is true. This is an evaluation-semantics issue, not solely a precedence issue.

## 15. User-Defined Operators

Some DSLs allow plugins or users to declare new operators. Example:

~~~text
operator "within" precedence 15 left
operator "matches" precedence 25 nonassoc
~~~

This feature can be useful for mathematical, query, or business-rule DSLs, but makes the parser more complex because precedence is no longer completely fixed in the grammar.

Questions to resolve:

- Are operators declared at the module, file, or project level?
- Can built-in operator precedence be overridden?
- What happens if two modules declare the same symbol?
- Can users define prefix, postfix, and infix operators?
- Must syntax be known before parsing the entire file?
- Where do the formatter and IDE obtain the precedence table?
- Does a precedence change alter the meaning of existing source code?

If precedence is user-declared, the parser often needs to collect operator declarations before parsing affected expressions. This may require multiple passes or a configurable expression grammar.

### 15.1. Compatibility when changing precedence

Changing the precedence of an existing operator can cause the same source to produce a different AST. For example, if a new version swaps the precedence of `and` and `or`, an old condition can change behavior without any syntax error.

Thus, a precedence change is a semantic change and can break compatibility. The DSL may need language versioning, warnings, or to require authors to add parentheses in affected expressions.

## 16. Distinguishing Precedence from Evaluation Order

Precedence determines tree structure. Evaluation order determines which sub-expression is computed first at execution time. The two concepts are related but not identical.

Example:

~~~text
f() + g() * h()
~~~

Precedence determines the AST:

~~~text
Add(
    Call(f),
    Multiply(Call(g), Call(h))
)
~~~

Yet that AST alone does not dictate whether `f()` is called before `g()` or `h()`. The DSL must specify evaluation order, such as left-to-right, or allow unspecified order if expressions have no observable side effects.

With short-circuiting AND, evaluation order even affects whether the right side executes at all. With pure arithmetic operators, order may not affect the result if there are no errors or side effects; however, that guarantee must be enforced by the semantics.

## 17. Building ASTs from Precedence Expressions

The AST must accurately reflect the grouping dictated by precedence and associativity. Example:

~~~text
a + b * c - d
~~~

With multiplication higher than addition/subtraction, and addition and subtraction at the same level and left-associative:

~~~text
Subtract(
    Add(
        Name(a),
        Multiply(Name(b), Name(c))
    ),
    Name(d)
)
~~~

A tree visualization:

~~~mermaid
flowchart TD
    A["-"] --> B["+"]
    A --> C[d]
    B --> D[a]
    B --> E["*"]
    E --> F[b]
    E --> G[c]
~~~

Once the AST is constructed, semantic analysis and evaluation stages do not need to re-read the precedence table. They traverse a tree whose structure is already explicit.

This also aids compiler optimizations. Any AST transformation must preserve semantic structure, rather than merely manipulating a token stream.

## 18. Precedence Climbing Implementation Example

The following pseudocode shows how a parser can use a precedence table to parse infix operators. This is a conceptual example; a full implementation must manage token spans, syntax errors, prefix, postfix, and other operator types.

~~~text
precedence = {
    "+": 10,
    "-": 10,
    "*": 20,
    "/": 20,
    "^": 30
}

associativity = {
    "+": LEFT,
    "-": LEFT,
    "*": LEFT,
    "/": LEFT,
    "^": RIGHT
}

parseExpression(minPrecedence):
    left = parsePrimary()

    while nextToken is in precedence:
        op = nextToken
        p = precedence[op]

        if p < minPrecedence:
            break

        consume(op)

        if associativity[op] == LEFT:
            nextMin = p + 1
        else:
            nextMin = p

        right = parseExpression(nextMin)
        left = BinaryExpression(left, op, right)

    return left

parsePrimary():
    if nextToken is NUMBER:
        return NumberLiteral(consume())

    if nextToken is IDENTIFIER:
        return NameReference(consume())

    if match("("):
        node = parseExpression(0)
        expect(")")
        return node

    error("Expected expression")
~~~

For `2 + 3 * 4`, the parser produces `Add(2, Multiply(3, 4))`. For `a ^ b ^ c`, because `^` is right-associative, the parser produces `Power(a, Power(b, c))`.

If a new operator is added, the development team updates the precedence and associativity tables. Still, operand types, semantics, and formatter display must also be specified; adding a single row to the table alone does not make an operator a complete part of the DSL.

## 19. Testing Precedence Analysis

Tests should verify that the parser builds the right AST, not merely that the source is accepted. An expression can parse successfully yet be grouped incorrectly.

Test categories to include:

- Two operators at different precedence levels.
- Two left-associative operators at the same level.
- Right-associative operators.
- Non-associative operators.
- Parentheses altering grouping.
- Unary operators combined with binary operators.
- Function calls, member access, and indexing combined.
- Nested conditionals and assignments if supported by the DSL.
- Long expression chains and multiple levels of parentheses.
- Invalid expressions or missing operands.

Example test suite:

| Source | Expected structure |
|---|---|
| `a + b * c` | `Add(a, Multiply(b, c))` |
| `a * b + c` | `Add(Multiply(a, b), c)` |
| `a - b - c` | `Subtract(Subtract(a, b), c)` |
| `a ^ b ^ c` | `Power(a, Power(b, c))` |
| `(a + b) * c` | `Multiply(Add(a, b), c)` |
| `-a * b` | `Multiply(Negate(a), b)` |
| `a < b < c` | Error if comparison is non-associative |

### 19.1. Testing the AST rather than just the evaluated result

If you only check the computed result, some precedence bugs can be masked by special input values. For instance, expressions with operands `0` or `1` sometimes yield the same result under different groupings. Thus, testing the AST directly verifies that the parser produces the right structure.

You can also test evaluation to ensure the right AST is interpreted properly. The two test layers complement each other:

- Parser tests verify structure.
- Semantic/evaluation tests verify behavioral execution of that structure.

### 19.2. Property-based testing

For an expression parser, you can generate random ASTs, serialize them into source with required parentheses, re-parse them, and compare structures. This tests the relationship between the formatter/printer and the parser.

Another property is that adding parentheses around a sub-expression must preserve meaning:

~~~text
a + b * c
a + (b * c)
~~~

If parentheses are used solely for grouping and have no other effect, both sources should yield semantically equivalent ASTs.

## 20. Error Messages When Precedence Is Unclear

The parser should provide specific messages when an expression violates associativity rules or lacks parentheses.

Example for a non-associative comparison operator:

~~~text
rules.dsl:8:19
Chained comparison is not allowed for '<'.
Write an explicit logical expression:
    (a < b) and (b < c)
~~~

For an operator missing an operand:

~~~text
rules.dsl:12:15
Expected an expression after '*'.
~~~

For a user-defined operator with unknown precedence:

~~~text
rules.dsl:4:12
Operator 'within' has no precedence declaration in this module.
Declare its precedence and associativity before using it.
~~~

Good diagnostics should point out the relevant token, location, violated rule, and how it might be fixed. If the parser detects multiple plausible groupings, the tool can require parentheses instead of silently picking an unspecified interpretation.

## 21. Choosing a Precedence Analysis Method for a DSL

No single algorithm fits every language.

| Method | Strengths | Best suited when |
|---|---|---|
| Layered grammar | Rules are visibly explicit in the grammar, easy to inspect | Stable number of precedence levels, recursive descent parser |
| Precedence climbing | One shared function, easy to drive with a metadata table | Expressions with many infix operators |
| Pratt parsing | Flexible with prefix, infix, postfix, and extensible syntax | DSLs with rich expressions or extensible operators |
| Shunting-yard | Stack-based, can output RPN or AST | Simple math expressions, stack-based evaluators |
| Precedence in parser generator | Leverages existing LR tool and grammar | Project already uses a parser generator supporting precedence |

When choosing, consider:

- Parser type and existing technology.
- Number of operators and how frequently they change.
- Whether user-defined operators are supported.
- How many prefix, postfix, and infix forms exist.
- What level of diagnostics and IDE support is required.
- Whether the grammar serves as official documentation.
- Whether the development team can maintain a hand-written algorithm.

For small DSLs, a layered grammar is usually clear enough. For rich expressions, Pratt parsers or precedence climbing can reduce repetitive code. If an LR parser generator is already in use, precedence declarations can be a natural fit.

## 22. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Not defining precedence | One string can have multiple ASTs | Specify a precedence table or layered grammar |
| Specifying precedence without associativity | Chains of the same operator remain ambiguous | Specify left, right, or non-associative |
| Relying on grammar branch order | Unpredictable and non-portable parser behavior | Express precedence explicitly in grammar or metadata |
| Putting all operators at one level | Expressions hard to read and misgrouped | Separate into semantic layers |
| Not handling prefix and infix with the same symbol | Minus or other symbols parsed wrongly | Distinguish roles by token position |
| Treating precedence as evaluation order | Side-effecting functions may run in unexpected order | Define evaluation order separately |
| Not handling chained comparisons | AST may contain invalid comparisons | Pick non-associative or define chain semantics |
| Changing precedence without versioning | Legacy source may silently change behavior | Manage semantic changes and migrations |
| Testing only final evaluated results | AST bugs can be hidden by data | Test AST and evaluation separately |
| Formatter not sharing the same precedence table | May drop parentheses and alter meaning | Share precedence metadata between parser and printer |

## 23. Workflow for Designing a Precedence Table

When adding or changing operators, follow these steps:

1. **List operators:** record symbols, prefix/infix/postfix forms, and arity.
2. **Define semantics:** does the operator perform arithmetic, comparison, access, or control?
3. **Group by precedence level:** decide which operators should bind tighter.
4. **Choose associativity:** left, right, or non-associative.
5. **Define operand and result types:** coordinate with the DSL's type system.
6. **Define evaluation order:** especially for logical operators and side-effecting expressions.
7. **Choose parser strategy:** layered grammar, precedence climbing, Pratt, or parser generator.
8. **Update formatter and IDE:** ensure consistent parenthesization and completion support.
9. **Write examples and expected ASTs:** cover expressions combining multiple operator groups.
10. **Assess compatibility:** determine whether changes alter how legacy source code is grouped.

One precedence table should serve as the single source of truth for the parser, formatter, pretty-printer, syntax highlighter, and documentation. If each component maintains its own table, the same expression may be displayed or interpreted inconsistently.

## 24. Criteria for a Good Precedence Analysis Mechanism

A good precedence analysis mechanism helps authors predict how an expression will be grouped without adding parentheses everywhere. It must also give the parser a way to determine a unique AST, or report an error when the language intentionally rejects a chained sequence.

Key questions:

- Which precedence level does each operator belong to?
- Do operators at the same level associate left, right, or are they non-associative?
- How can parentheses override grouping?
- What is the order among unary, postfix, function call, and member access operators?
- Is precedence user-extensible?
- Is evaluation order defined independently of grouping?
- Do the parser, formatter, and IDE share the exact same rules?
- Do changes to the precedence table affect existing source code?

Precedence analysis turns a sequence of expression tokens into a deterministic meaningful structure. When precedence, associativity, and evaluation order are clearly distinguished, the grammar is unambiguous, the parser produces consistent ASTs, and DSL users can write expressions that are readable, predictable, and maintainable.
