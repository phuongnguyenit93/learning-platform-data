# Precedence, Associativity, and Handling Ambiguous Grammars

## 1. Why Can an Expression Have Multiple Interpretations?

In a declarative language or DSL, authors often express rules using concise expressions such as:

```text
a + b * c
```

Without conventions, the expression can be interpreted in two ways:

```text
(a + b) * c
a + (b * c)
```

The two interpretations yield different syntax trees and results. The parser must know how to group operands before the engine can type-check, optimize, or evaluate the expression.

Three concepts should be distinguished:

- **Precedence:** determines which operator binds to its operands first when comparing operators of different priority levels. Higher-precedence operators typically bind more tightly.
- **Associativity:** determines how to group a sequence of operators at the same precedence level, such as grouping left-to-right or right-to-left.
- **Ambiguous grammar:** a valid input string has more than one parse tree under the same grammar.

Precedence and associativity are grammatical rules or language conventions for selecting how to parse. They are commonly used to eliminate ambiguity in expressions, though not every form of ambiguity involves operators alone.

## 2. Parse Trees Show How Expressions Group

A parser typically constructs an abstract syntax tree (AST) or similar representation. Each node is an operator, function call, variable, constant, or language construct; child branches represent operands and nesting order.

For `a + b * c`, if multiplication has higher precedence than addition, the AST has the shape:

```text
       +
      / \
     a   *
        / \
       b   c
```

That is, `a + (b * c)`. If addition were grouped first, the AST would be:

```text
        *
       / \
      +   c
     / \
    a   b
```

That is, `(a + b) * c`.

The AST allows downstream phases to work with a resolved structure rather than re-interpreting character strings. A type checker can verify operands; an optimizer can transform the tree preserving semantics; an evaluator or compiler can generate an execution plan.

## 3. Formal Ambiguity in Context-Free Grammars

A context-free grammar (CFG) is called ambiguous if there exists at least one string for which the grammar produces more than one distinct parse tree. Two trees can lead to two different structures or meanings.

Consider a simple expression grammar:

```ebnf
Expr ::= Expr "+" Expr
       | Expr "*" Expr
       | IDENTIFIER
```

The string `a + b * c` can be parsed into:

```text
          Expr                  Expr
         / | \                 / | \
        Expr + Expr           Expr * Expr
         |    / | \          / | \    |
         a   Expr * Expr    Expr + Expr c
                  | |        |      |
                  b c        a      b
```

The grammar does not say multiplication must group before addition, so the parser cannot deduce a unique tree from these rules alone.

An ambiguous grammar can be handled in several ways:

- Redesign the grammar so each string has one parse tree.
- Add precedence and associativity rules in a parser generator tool.
- Use parser-level disambiguation rules, if supported by the tool.
- Retain multiple parses in a parse forest if the language or application genuinely needs to consider multiple interpretations.

For business DSLs, it is usually best to pick a single interpretation and report an error when an expression is unclear. Keeping multiple trees is only suitable when ambiguity is an intentional part of the problem, such as natural language processing or general-purpose parsing.

## 4. Operator Precedence

Precedence determines how different operators group when parentheses are absent. For instance, in most arithmetic expression languages:

```text
* and /   have higher precedence than + and -
```

Therefore:

```text
a + b * c
```

is interpreted as:

```text
a + (b * c)
```

Precedence order is commonly described in layers. The table below is a common illustrative convention for an expression DSL; it is not a universal standard for every language:

| Precedence Level | Operator Group | Examples |
| --- | --- | --- |
| Highest | Parentheses, member access, function call | `(x + y)`, `user.name`, `f(x)` |
| High | Exponentiation | `x ^ y` |
| High | Arithmetic unary | `-x`, `+x` |
| Medium | Multiplication, division, modulo | `*`, `/`, `%` |
| Lower | Addition, subtraction | `+`, `-` |
| Low | Comparison | `<`, `<=`, `=`, `!=` |
| Lower | Logical NOT | `NOT p` |
| Even lower | AND | `p AND q` |
| Lowest | OR | `p OR q` |

With this table, `a + b * c < d AND enabled OR fallback` is grouped in the order:

```text
((a + (b * c)) < d AND enabled) OR fallback
```

Parentheses are always the clearest way to express intent when an expression is complex or readers may not remember the DSL's precedence table.

### Precedence Is a Property of the Language

Do not infer a precedence table from mathematics or from another familiar language. SQL, Java, JavaScript, shell, regular expressions, and custom DSLs can use different tables. Even within SQL, certain predicate groups or specialized operators can differ in detail across dialects.

Language documentation should publish the precedence table, and the parser must implement that exact table. If a DSL borrows syntax from another language, explicitly state what is compatible and what differs.

## 5. Associativity: Grouping Operators at the Same Precedence Level

Precedence resolves cases involving different kinds of operators. Associativity resolves sequences of operators at the same level.

### Left-Associative

With left-associative operators, a sequence is grouped from left to right:

```text
a - b - c
```

is interpreted as:

```text
(a - b) - c
```

AST:

```text
        -
       / \
      -   c
     / \
    a   b
```

Subtraction is typically defined as syntactically left-associative. This does not mean subtraction is algebraically associative: `(a - b) - c` generally differs from `a - (b - c)`. Associativity here is a syntactic grouping rule, not an algebraic property of the operation.

### Right-Associative

With right-associative operators, a sequence is grouped from right to left:

```text
a ^ b ^ c
```

is interpreted as:

```text
a ^ (b ^ c)
```

This is commonly used for exponentiation and assignment in many languages. For instance, `a = b = c` is typically grouped as `a = (b = c)` if assignment in the language is right-associative.

### Non-Associative Operators

Some languages disallow chaining multiple operators from the same group without parentheses. Comparisons are a common example:

```text
a < b < c
```

In many languages, this expression is rejected or does not mean "a is less than b and b is less than c." To express that, write explicitly:

```text
(a < b) AND (b < c)
```

A DSL can declare the comparison group non-associative so the parser reports an error instead of silently picking a misleading grouping.

## 6. Parentheses Override Grouping and Clarify Intent

Parentheses typically have the highest precedence: the expression inside is parsed first and becomes an operand of the surrounding expression.

```text
a + b * c       => a + (b * c)
(a + b) * c     => (a + b) * c
a - (b - c)     => a - (b - c)
```

Parentheses are not just for authors who forget precedence tables. They also document business rules and prevent confusion when multiple operators sit at the same level or when expressions are maintained by others.

The parser must verify balanced parentheses and report clear error locations when `)` is missing or extra parentheses appear. Avoid letting a syntax error at the start of an expression produce a cryptic message at the end of the file.

## 7. Designing Stratified Grammars by Precedence Level

A common way to eliminate ambiguity in expressions is to create a separate nonterminal for each precedence level. The following EBNF example describes arithmetic expressions with add/subtract, multiply/divide, unary, and exponentiation:

```ebnf
Expr       ::= Add
Add        ::= Add ("+" | "-") Multiply
             | Multiply
Multiply   ::= Multiply ("*" | "/") Unary
             | Unary
Unary      ::= ("+" | "-") Unary
             | Power
Power      ::= Primary ["^" Unary]
Primary    ::= NUMBER
             | IDENTIFIER
             | "(" Expr ")"
```

In this grammar:

- `Add` is the addition/subtraction layer.
- `Multiply` is the multiplication/division layer, thus binding more tightly than `Add`.
- `Unary` handles unary signs.
- `Power` handles exponentiation whose right-hand side can be a unary expression.
- `Primary` is a number, name, or parenthesized expression.

Left recursion in `Add` and `Multiply` expresses left-associativity. The structure `Power ::= Primary ["^" Unary]` allows the right-hand side to keep nesting exponentiation, so `a ^ b ^ c` groups right. The placement of `Unary` and `Power` also defines the meaning of expressions such as `-2^2` and `2^-2`.

### Left Recursion and Parser Type

The grammar above suits LR-style parsers or tools supporting left recursion. Pure recursive descent typically cannot call a left-recursive rule like `Add ::= Add ...` directly, because the parser would loop infinitely before consuming a token.

For recursive descent, rewrite it into iterative or right-recursive form and build the AST left-associatively. Example:

```ebnf
Add        ::= Multiply { ("+" | "-") Multiply }
Multiply   ::= Unary { ("*" | "/") Unary }
```

The parser reads the first operand and then loops over subsequent operator-and-operand pairs. When building nodes, it attaches the current tree on the left and the new operand on the right, still yielding a left-associative result.

## 8. Example: Parsing Expressions with a Left-Associative Loop

An add/subtract parsing function can look like:

```text
parseAdd():
    node = parseMultiply()

    while next token is "+" or "-":
        operator = consume()
        right = parseMultiply()
        node = BinaryExpression(node, operator, right)

    return node
```

With `a - b - c`, the parser builds sequentially:

```text
initial node: a
after iteration 1: (a - b)
after iteration 2: ((a - b) - c)
```

The key point is that on each iteration, the previous `node` becomes the left-hand side of the new node. If instead operands were accumulated and attached from right to left, the AST would represent right-associativity.

## 9. Precedence Table for Boolean Expressions

In many query DSLs or rule engines, Boolean operators typically follow the order:

```text
NOT  >  AND  >  OR
```

Example:

```text
isAdmin OR isOwner AND isActive
```

is interpreted as:

```text
isAdmin OR (isOwner AND isActive)
```

If the intent is that the user must be active and be either an admin or an owner, the expression must be written:

```text
(isAdmin OR isOwner) AND isActive
```

In SQL, comparison predicates such as `=`, `<`, `IN`, `BETWEEN`, `LIKE`, and `IS NULL` group before `NOT`; `NOT` takes precedence over `AND`, and `AND` takes precedence over `OR`. Hence `NOT salary > 50000` is understood as `NOT (salary > 50000)`. Full tables differ across dialects and include specialized operators, so read the grammar/documentation of the target database. When writing business rules, parentheses express conditions with certainty.

### Relation to Three-Valued Logic

If a DSL uses three-valued logic like SQL, precedence only determines tree structure; it does not alter truth tables. Example:

```sql
NOT active OR blocked AND verified
```

is syntactically grouped as:

```text
(NOT active) OR (blocked AND verified)
```

After the parser builds the AST, the evaluator computes `TRUE`, `FALSE`, or `UNKNOWN` per three-valued logic rules. Separate the two questions: how the parser groups the expression and how the evaluator computes the logical value.

## 10. Dangling Else Ambiguity

Not all ambiguity comes from operators. A classic example is the dangling else:

```text
if (A)
    if (B)
        doX();
    else
        doY();
```

Does `else` belong to `if (B)` or `if (A)`? If the grammar does not specify, the same string can have two parse trees.

A common convention binds `else` to the nearest `if` lacking a matching `else`. A language can encode this convention in the grammar by distinguishing matched statements (with full branches) from open statements.

Another approach requires braces or explicit closing keywords:

```text
if A then {
    if B then {
        doX();
    } else {
        doY();
    }
}
```

For configuration DSLs or rule engines, explicit block syntax typically reduces ambiguity and improves error messages.

## 11. Ambiguity from Names, Function Calls, and Shorthand Syntax

A DSL can be ambiguous when the same token serves multiple roles. For instance, `name(x)` could be a function call or a special access construct; `A.B` could be a field name, module name, or string concatenation depending on the language.

Some principles for reducing ambiguity:

- Reserve distinct keywords for control constructs and special operators.
- Clearly define how the lexer handles names, numbers, strings, and keywords.
- Use delimiters or braces for nested structures.
- Avoid two constructs sharing the same prefix without a clear disambiguation rule.
- Specify precedence among function calls, property access, indexing, and operators.
- When syntax can be read multiple ways, report an error asking the author to clarify rather than guessing if guessing could alter business meaning.

## 12. Precedence Climbing and Pratt Parsers

Stratified grammars are a clear way to express precedence in a grammar. For languages with many operators or extensible DSLs, precedence climbing or a Pratt parser can reduce the number of parse functions.

### Precedence Climbing

The idea is that the parser accepts a minimum precedence level. It reads the first operand and continues consuming operators as long as the next operator has high enough precedence. For left-associative operators, the threshold for the right-hand side is raised so an operator at the same level is not pulled into the right operand. For right-associative operators, the threshold is kept so same-level operators enter the right operand.

Illustrative pseudocode:

```text
parseExpression(minPrecedence):
    left = parsePrefix()

    while next token is an infix operator
          and precedence(next token) >= minPrecedence:
        op = consume()
        nextMin = precedence(op) + 1   // left-associative
        right = parseExpression(nextMin)
        left = BinaryExpression(left, op, right)

    return left
```

For right-associative operators, `nextMin` typically equals `precedence(op)` rather than adding 1. For non-associative operators, the parser must add a check rejecting consecutive operators of the same group if disallowed by the language.

### Pratt Parser

A Pratt parser assigns binding power to tokens and uses two handler kinds:

- **Prefix parselet:** handles tokens starting an expression, such as negative signs, `NOT`, parentheses, or literals.
- **Infix/postfix parselet:** handles tokens appearing after an expression, such as addition, function calls, property access, or indexing.

The parser continues reading while the next token's binding power is strong enough relative to the current threshold. This approach is convenient when a DSL has many operators and plugin-extensible syntax.

A Pratt parser does not solve business semantics on its own. It only builds the AST according to binding power; type checking and semantic validation remain separate steps.

## 13. Shunting-Yard: Converting Infix Expressions to Postfix

Another approach is Dijkstra's shunting-yard algorithm. It uses an operator stack to convert an infix expression to postfix, or directly build an expression tree.

Example:

```text
Infix:   a + b * c
Postfix: a b c * +
```

The multiplication operator is emitted before addition because it has higher precedence. When two operators share the same precedence, the algorithm uses associativity to decide whether to pop the stacked operator.

Shunting-yard suits arithmetic expression evaluators or compact rule DSLs. For languages with statement structures, complex data types, and rich nested syntax, grammar-based parsers or Pratt parsers are usually easier to extend.

## 14. Unary and Binary Operators Sharing a Symbol

The `-` symbol can be a binary subtraction operator or a unary minus sign:

```text
a - b
-a
a * -b
```

The lexer typically emits just a `MINUS` token; the parser determines the role from syntactic position. At the start of an expression or after an opening operator, `-` can be prefix unary. After a complete expression, it can be infix binary.

Example:

```text
a * -b
```

is parsed as multiplication between `a` and the unary expression `-b`.

Precedence between unary minus and exponentiation must also be defined. If exponentiation has higher precedence than unary minus:

```text
-2^2  =>  -(2^2)
```

If unary minus has higher precedence:

```text
(-2)^2
```

The two interpretations yield different results. The parser and documentation must agree on the rule; test cases should include `-2^2`, `(-2)^2`, and `2^-2` if the language supports exponentiation.

## 15. Comparing Syntax, AST Structure, and Evaluation Order

These three concepts are related yet distinct:

- **Syntax/parsing:** determines what tree an expression groups into.
- **AST structure:** records operators and relationships among operands after parsing.
- **Evaluation order:** dictates at runtime which operand or call is evaluated first and whether short-circuiting occurs.

For example, the AST of `A AND B` may have `A` as the left child and `B` as the right child. Whether the evaluator always evaluates `A` before `B`, or skips `B` when `A` is false, is a separate semantic rule of the language.

Similarly, syntactic associativity of addition does not mean the evaluator can freely reorder evaluation in every situation. If expressions have side effects, throw errors, or use floating-point arithmetic, reordering can alter observable behavior.

For declarative DSLs, avoid side effects in expressions so the engine has greater freedom to optimize without changing results. If the language permits side effects, clearly define evaluation order and which transformations are prohibited.

## 16. Precedence Declarations in Parser Generators

Some parser generators allow declaring precedence and associativity directly rather than writing multiple grammar layers.

Yacc/Bison-style example:

```yacc
%left '+' '-'
%left '*' '/'
%right '^'
%right UMINUS

%%
expr:
      expr '+' expr
    | expr '-' expr
    | expr '*' expr
    | expr '/' expr
    | expr '^' expr
    | '-' expr %prec UMINUS
    | '(' expr ')'
    | NUMBER
    ;
```

In many yacc-style parser generators, precedence declarations are ordered from lowest to highest; `%left` and `%right` specify associativity; `%prec` assigns a precedence level to a specific production such as unary minus.

Exact syntax and rules vary by tool. Check the documentation of the parser generator in use, especially when pseudo-tokens like `UMINUS` are involved or when a production contains multiple terminals.

The advantage is a more concise source grammar. The drawback is that part of the precedence semantics lives outside the production rules, making it harder for readers to see grouping at a glance. For small DSLs, stratified grammars are often easier to read; for large grammars, precedence declarations can be more convenient.

## 17. When to Retain Ambiguity Rather Than Eliminating It Immediately?

In most rule-execution DSLs, an expression needs a single interpretation. However, certain domains require preserving multiple parses:

- Natural language analysis, where a sentence can have multiple structures.
- Refactoring tools or IDEs wishing to present multiple possible interpretations.
- Query languages using metadata or types to disambiguate certain constructs.
- Code-generation systems keeping multiple candidates until more semantic information is available.

General parsers such as Earley or GLR can produce a parse forest containing multiple parses without picking a single tree right away. Later stages can use types, symbol tables, or context to prune invalid interpretations.

This strategy adds complexity: the number of parses can grow rapidly, error reporting becomes harder, and downstream stages must handle multiple branches. Retain ambiguity only when the application genuinely requires it.

## 18. Testing Precedence and Associativity

A parser needs deliberate tests. Do not check only that expressions parse successfully; verify that the AST has the right structure and the evaluator produces results matching published semantics.

A basic test suite:

| Expression | Expected Structure |
| --- | --- |
| `a + b * c` | `a + (b * c)` |
| `(a + b) * c` | `(a + b) * c` |
| `a - b - c` | `(a - b) - c` |
| `a ^ b ^ c` | `a ^ (b ^ c)` if `^` is right-associative |
| `a AND b OR c` | `(a AND b) OR c` |
| `a OR b AND c` | `a OR (b AND c)` |
| `a < b < c` | Error if comparisons are non-associative |
| `-2^2` | Per published unary/power rules |
| `a + (b * c` | Error for missing closing parenthesis |

### Testing the AST Tree

Parse expressions and compare the resulting tree against an expected AST. This catches parser bugs even when some expressions happen to evaluate to the same value on test data.

### Testing the Precedence Table

Generate operator pairs across every precedence level and verify grouping. Also test operators at the same level with different associativity: left, right, and non-associative.

### Property-Based Testing and Fuzzing

Generate random expressions with parentheses, unary, binary, and function calls. Verify the parser does not crash, does not consume invalid tokens, and produces ASTs obeying precedence rules. If a pretty-printer exists, test parse-print-parse to ensure AST structure is preserved across supported syntax.

### Error Testing

Test expressions missing operands, consecutive operators, unbalanced parentheses, unclosed string literals, and chained non-associative operators. Error messages should point to the location and offending token while avoiding confusing cascading errors.

## 19. Documenting the Grammar So Users Never Have to Guess

A good DSL should publish:

1. Token list and lexical rules.
2. Precedence table ordered from highest to lowest.
3. Associativity of each operator group.
4. Non-associative operator groups and how to write alternatives.
5. Rules for parentheses, function calls, property access, and indexing.
6. Unary/binary rules for shared symbols.
7. AST examples or grouped expression examples.
8. Evaluation order and short-circuiting rules, if any.
9. Differences from SQL or familiar languages if syntax is borrowed.
10. Expected error messages for ambiguous or invalid expressions.

In particular, never write only "follows standard precedence." "Standard" differs across users coming from Java, SQL, Python, or shell. Publish a concrete table.

## 20. Expression Processing Pipeline in a DSL

A parser pipeline can be organized as follows:

1. **Lexing:** convert character strings into tokens, recognizing identifiers, literals, keywords, and operators.
2. **Parsing:** apply grammar and precedence/associativity rules to build an AST.
3. **Disambiguation:** if multiple parses remain, apply permitted language rules or context.
4. **Name resolution:** resolve variables, functions, fields, and name scopes.
5. **Type checking:** check operands, result types, and conversions.
6. **Semantic validation:** verify business rules and non-syntactic conditions.
7. **Lowering/IR:** convert the AST into an intermediate representation for optimization or execution.
8. **Evaluation/planning:** evaluate the expression or build an engine-appropriate plan.

Precedence and associativity belong to the parsing phase. Type and semantic checking take place once structure is clear. Do not rely on a type checker to silently patch an ambiguous grammar unless the language intentionally defines type-directed disambiguation.

## Conclusion

Precedence determines which operator groups first; associativity determines how operators at the same level group; an ambiguous grammar is one that allows a string to have multiple parse trees. Stratified grammars, parser-generator precedence declarations, precedence climbing, Pratt parsers, and shunting-yard are common techniques for constructing unambiguous expression structures.

For declarative DSLs, publish a concrete precedence table, choose associativity deliberately, reject misleading non-associative chains, and test the AST rather than only final outputs. When syntax is unambiguous, downstream type checking, optimization, and execution have a stable foundation to preserve the meaning of the specification.
