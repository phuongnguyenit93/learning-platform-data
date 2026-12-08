# Operator Precedence in DSLs

When an expression contains multiple operators, the parser and executor need to know which operator is grouped with its operands first. That rule is called **operator precedence**. It determines how an expression's structure is interpreted when the author does not use parentheses to explicitly specify the grouping order.

For example, the expression:

```text
2 + 3 * 4
```

could be understood as adding 2 to the result of multiplying 3 and 4, or multiplying the sum of 2 and 3 by 4. If the DSL specifies that multiplication has higher precedence than addition, the expression is interpreted as:

```text
2 + (3 * 4)
```

and yields 14. To add first, the author uses parentheses:

```text
(2 + 3) * 4
```

and gets 20.

In a DSL, operator precedence is part of the **grammar** and expression interpretation. Designers must clearly specify the precedence order, associativity, the meaning of parentheses, and how invalid combinations are handled. Users need to be able to predict the structure produced from the expressions they write.

## 1. What Is Operator Precedence?

**Operator precedence** is the rule that determines which operator binds to its operands before lower-precedence operators in the same expression are considered.

For example, suppose a DSL defines the order:

1. Grouping with parentheses.
2. Multiplication and division.
3. Addition and subtraction.

Then:

```text
10 + 6 / 2 * 3
```

is grouped as:

```text
10 + ((6 / 2) * 3)
```

Division and multiplication share the same precedence level, so the order between them is further determined by **associativity**. If they are left-associative, division is performed first according to a left-to-right structure.

Precedence is not execution speed or the importance of an operator. It is a structural rule indicating how an expression is grouped.

### Why Are Precedence Rules Needed?

Without clear precedence or grouping rules, an expression can have multiple syntactic parses. This causes:

- Authors not knowing what meaning an expression has.
- Two DSL processors producing different syntax trees.
- Inconsistent interpretations between validator and runtime.
- Error messages and tooling struggling to explain expressions.
- Users having to add parentheses everywhere, making syntax verbose and hard to read.

A well-defined precedence table keeps the language concise while ensuring a deterministic interpretation.

## 2. Precedence, Associativity, and Grouping

These three concepts work together to determine expression structure.

### 2.1. Precedence

Precedence determines which operator group is considered first. For example, if `*` has higher precedence than `+`, the expression `a + b * c` is interpreted as `a + (b * c)`.

### 2.2. Associativity

Associativity determines how operators at the same precedence level are grouped when they appear consecutively.

**Left-associative:**

```text
a - b - c
```

is grouped as:

```text
(a - b) - c
```

If a = 10, b = 3, and c = 2, the result is 5.

**Right-associative:**

```text
a = b = c
```

in a language with right-associative assignment can be grouped as:

```text
a = (b = c)
```

The exact meaning depends on the semantics of assignment in the DSL. Not every DSL permits chained assignments.

**Non-associative:**

Some operators are not allowed to appear consecutively at the same level without parentheses. For example, a DSL may reject:

```text
a < b < c
```

and require the author to write explicitly:

```text
(a < b) AND (b < c)
```

or use a separately defined chained-comparison syntax. Rejecting it avoids misleading interpretations as in mathematics or another language.

### 2.3. Grouping

Grouping determines which operands and operators belong to the same subexpression. Parentheses are commonly used to specify grouping explicitly.

Example:

```text
a + b * c
(a + b) * c
a + (b * c)
```

These three expressions can produce different syntax trees. Parentheses allow authors to state intent clearly and usually have the highest precedence in an expression.

### Comparison Table

| Concept | Question Answered | Example |
|---|---|---|
| Precedence | Which operator groups first? | `*` vs. `+` |
| Associativity | Group left or right at the same level? | `a - b - c` |
| Grouping | Which components belong to the same subexpression? | `(a + b) * c` |

## 3. Precedence Is Not the Same as Execution Order

Precedence determines the structure of an expression, usually represented as an AST. It does not by itself decide every detail of evaluation timing or the ordering of side effects.

For example, if a DSL allows function calls:

```text
loadA() + loadB() * loadC()
```

precedence can determine that the AST is an addition whose right-hand side is a multiplication. However, the call order of loadA, loadB, and loadC also depends on the DSL's evaluation rules.

A pure expression DSL might specify left-to-right evaluation order. Another DSL might permit optimizations or lazy evaluation. Therefore, the specification must separate:

- **Syntactic structure:** how operators and operands are grouped.
- **Evaluation semantics:** when and in what order subexpressions are evaluated.
- **Side-effect semantics:** in what order function calls, state updates, or resource accesses can occur.

Do not infer execution order solely from a precedence table.

## 4. Common Operator Groups and Precedence Orders

There is no single precedence order that applies to every DSL. Each language must define its own table based on domain goals and how users expect expressions to behave.

A general expression DSL might choose the following illustrative order, from highest precedence to lowest:

| Level | Operator Group | Example | Illustrative Associativity |
|---:|---|---|---|
| 1 | Parenthesized grouping, member access, function call | `(x)`, `order.total`, `f(x)` | Structural |
| 2 | Unary operators | `!x`, `-x`, `NOT x` | Right |
| 3 | Exponentiation | `x ** y` | Right |
| 4 | Multiplication, division, modulo | `*`, `/`, `%` | Left |
| 5 | Addition, subtraction | `+`, `-` | Left |
| 6 | Relational comparison | `<`, `<=`, `>`, `>=` | Non-associative |
| 7 | Equality, inequality | `==`, `!=` | Non-associative |
| 8 | AND | `AND`, `&&` | Left |
| 9 | OR | `OR`, `||` | Left |
| 10 | Ternary conditional | `condition ? a : b` | Usually right |
| 11 | Assignment | `=`, `+=` | Usually right |

This table is only a design example. A query, policy, or configuration DSL may not support exponentiation, assignment, or ternary operators. Some languages place NOT at a different level or have dedicated string, set, and null comparison operators.

### 4.1. Unary Operators

A unary operator takes one operand. Example:

```text
-amount
NOT active
!enabled
```

The DSL must define which expressions unary operators can combine with and their precedence relative to other operators. For instance, if unary minus has higher precedence than exponentiation, `-2 ** 2` may be grouped as `(-2) ** 2`. If exponentiation has higher precedence, it may be grouped as `-(2 ** 2)`. Do not rely on habits from another language; the specification must state this explicitly.

### 4.2. Arithmetic Operators

Multiplication, division, and modulo are usually given higher precedence than addition and subtraction. Example:

```text
base + quantity * unitPrice
```

is grouped as:

```text
base + (quantity * unitPrice)
```

This is useful in pricing DSLs, financial expressions, or data formulas. When operators are at the same level, associativity further determines grouping.

### 4.3. Comparison Operators

Comparison operators typically yield a Boolean value:

```text
age >= 18
status == "ACTIVE"
price != 0
```

Many DSLs treat comparison operators as non-associative. Consequently, an expression like `a < b < c` must be rejected or given separate semantics. If chained comparisons are desired, the specification must explicitly define whether `a < b < c` means `(a < b) AND (b < c)` or another operation.

### 4.4. Logical Operators

Logical operators combine Boolean conditions. A common rule is that NOT has higher precedence than AND, and AND has higher precedence than OR:

```text
NOT blocked AND active OR admin
```

is grouped as:

```text
((NOT blocked) AND active) OR admin
```

If the intent is that the condition requires active and either not blocked or admin, the author should write:

```text
active AND (NOT blocked OR admin)
```

Parentheses help express intent clearly and avoid relying on whether readers remember the precedence table.

### 4.5. Conditional and Assignment Operators

A DSL may provide a ternary conditional operator to select one of two values:

```text
discount = isMember ? 10 : 0
```

In DSLs supporting assignment, specify whether assignment has lower precedence than computations and is right-associative. Some purely declarative DSLs have no assignment expressions; instead, they use property syntax like `discount = 10` inside a block.

## 5. Representing Precedence with Syntax Trees

Parsers typically represent expressions using an **Abstract Syntax Tree (AST)**. Each operator becomes a node, and operands or subexpressions become child nodes.

For the expression:

```text
a + b * c
```

if multiplication has higher precedence than addition, the AST takes the form:

```text
       Add
      /   \
     a    Multiply
          /      \
         b        c
```

This structure shows that multiplication is grouped first. A parenthesized expression:

```text
(a + b) * c
```

produces a different AST:

```text
      Multiply
      /      \
    Add       c
   /   \
  a     b
```

The AST allows subsequent stages to understand the structure without re-inferring it from character strings. An interpreter can evaluate child nodes first according to semantics; a compiler can translate the tree into an intermediate representation or target code.

### Parse Tree and AST

A parse tree typically shows the full details of applying the grammar, including intermediate nonterminals. An AST focuses on meaningful structure and usually omits unnecessary syntactic nodes.

Both can represent grouping, but an AST is generally more convenient for type checking, optimization, and execution.

## 6. Parentheses and Stating Intent Clearly

Parentheses are an explicit expression-grouping mechanism. In most expression DSLs, parentheses have higher precedence than the binary operators inside them.

Example:

```text
total * (1 - discountRate)
```

indicates that `1 - discountRate` must be computed before multiplying by total.

Parentheses are helpful in the following cases:

- Expressions with multiple groups of operators.
- When the author wants to emphasize business structure.
- Expressions with same-level operators whose grouping is not obvious.
- When an expression goes into documentation, review, or long-term maintenance.
- When readers may be accustomed to another language's precedence.

Users should not be forced to put parentheses around every operation if the grammar is already clear. However, examples and style guides can encourage parentheses when expressions are long or contain multiple logic layers.

### Parentheses Do Not Fix Type or Semantic Errors

Example:

```text
(order.total + "shipping") * 2
```

Parentheses can clarify grouping, but if `order.total` is Decimal and `"shipping"` is String, the expression may still be type-invalid. Grouping resolves structure; type checking and semantic analysis resolve validity.

## 7. Describing Precedence in a Grammar

A common approach is to divide expressions into multiple nonterminal levels. Each level represents one precedence group. Higher-precedence levels are used as components inside lower-precedence levels.

For example, a simplified EBNF grammar for arithmetic expressions:

```ebnf
expression  = term, { ("+" | "-"), term } ;
term        = factor, { ("*" | "/"), factor } ;
factor      = number | identifier | "(", expression, ")" ;
```

Here:

- expression handles addition and subtraction.
- term handles multiplication and division.
- factor handles numbers, identifiers, and parenthesized expressions.
- expression contains term, so multiplication and division are grouped before addition and subtraction.

For `a + b * c`, the parser recognizes `a` as a factor, then recognizes `b * c` as a term, and finally constructs an addition expression of the two parts.

### 7.1. Multi-Level Grammars and Associativity

The grammar above uses left-iterated repetition to express left grouping. A similar structure can be written with left recursion:

```ebnf
expression = expression, ("+" | "-"), term
           | term ;
term       = term, ("*" | "/"), factor
           | factor ;
factor     = number | identifier | "(", expression, ")" ;
```

This is a natural way to express it in some parser types, especially LR parsers. For pure recursive descent parsers, direct left recursion can cause infinite calls; implementers usually convert it into a loop as in the first grammar.

For right-associative operators, the grammar structure can use right recursion:

```ebnf
assignment = identifier, "=", assignment
           | conditional ;
```

The illustrative grammar above allows a chain of assignments to be grouped from right to left. The specification still needs to define the types and semantics of assignment.

### 7.2. Why Does Stratifying Levels Work?

Each level only combines operators belonging to one precedence level. A lower level receives expressions already parsed at a higher level as its operands.

For example, if the grammar specifies:

- expression contains term,
- term contains factor,
- factor contains primary,

then an operator at term cannot pull a full expression as an operand unless parentheses are present. This organization creates the precedence structure without requiring a separate operator-sorting pass.

## 8. Expression Parsing Algorithms

Beyond writing a multi-level grammar, a parser can handle precedence using specialized algorithms.

### 8.1. Recursive Descent with Multiple Levels

Each precedence level has its own parsing function. The expression function calls term; term calls factor; factor handles literals, identifiers, calls, or parenthesized expressions.

Pseudocode example:

```text
parseExpression():
    node = parseTerm()
    while nextToken is "+" or "-":
        op = consume()
        right = parseTerm()
        node = Binary(op, node, right)
    return node

parseTerm():
    node = parseFactor()
    while nextToken is "*" or "/":
        op = consume()
        right = parseFactor()
        node = Binary(op, node, right)
    return node
```

The loop updates node by placing the current node on the left. Thus, operators at the same level are left-grouped. This is an easy-to-understand and controllable approach for DSLs with a moderate number of precedence levels.

### 8.2. Precedence Climbing

**Precedence climbing** is an expression-parsing algorithm based on the minimum precedence level accepted by a parser call. The parser reads a left operand, then continues consuming operators as long as the operator has sufficiently high precedence. It recursively parses the right operand with an appropriate threshold.

General idea:

```text
parseExpression(minPrecedence):
    left = parsePrefix()

    while next token is an infix operator
          and precedence(next token) >= minPrecedence:
        op = consume()
        nextMin = precedence(op) + 1
        right = parseExpression(nextMin)
        left = Binary(op, left, right)

    return left
```

The pseudocode above illustrates left-associative binary operators. For right-associative operators, the calculation of nextMin needs to differ so that an operator of the same level can enter the right operand. A general implementation usually stores both precedence and associativity in an operator metadata table.

The advantage of precedence climbing is that it can handle many precedence levels without needing a separate function for each level. It fits expression DSLs with a relatively clear operator table.

### 8.3. Pratt Parser

A **Pratt parser**, also called a top-down operator precedence parser, parses expressions by attaching rules to tokens in prefix and infix positions. Each operator has a binding power or binding strength to decide how far the right-hand expression is allowed to extend.

Pratt parsers are useful when a DSL has many expression forms:

- Prefix: `-x`, `NOT x`.
- Infix: `a + b`, `a AND b`.
- Postfix: `value!` or DSL-defined postfix operators.
- Call: `f(x)`.
- Member access: `order.total`.
- Indexing: `items[0]`.

Each token type can define a handler at the start of an expression (*nud*) or after an existing expression (*led*). This organization is flexible when the language needs to extend expressions over time.

### 8.4. Shunting-Yard Algorithm

**Shunting-yard** is an algorithm that converts an infix expression into a postfix expression or directly builds an expression tree. The algorithm uses an operator stack and an output to order operators by precedence and associativity.

Example:

```text
a + b * c
```

can be converted to:

```text
a b c * +
```

In a postfix expression, operators appear after their operands. When encountering an operator, the algorithm compares precedence and associativity with the operator at the top of the stack to decide whether to pop to output or keep it on the stack.

Shunting-yard is useful for small expression evaluators, formula DSLs, or expression calculators. For languages with complex constructs such as blocks, declarations, and rich data types, a grammar-based parser is usually better suited to manage the entire syntax.

### Comparison of Approaches

| Approach | Idea | Best Suited When |
|---|---|---|
| Multi-level grammar | Each precedence level has a nonterminal | Small to medium languages wanting a readable grammar |
| Recursive descent | Parser function per level | Fine control over syntax and error messages is needed |
| Precedence climbing | Uses precedence thresholds in an expression parser | Many binary operators and a clear precedence table |
| Pratt parser | Binding power and handlers per token type | Diverse expressions needing flexible extensibility |
| Shunting-yard | Operator stack to convert infix to postfix | Expression evaluators or formula DSLs |

No algorithm defines semantics for a DSL by itself. They only help build structure according to the specified precedence rules.


## 9. End-to-End Expression Parsing Example

Suppose a sales-policy DSL supports the operators:

- Comparison: `>`, `>=`, `==`.
- Arithmetic: `+`, `-`, `*`, `/`.
- Logical: `NOT`, `AND`, `OR`.

The specification defines:

1. Parentheses and property access have highest precedence.
2. NOT sits above AND.
3. AND sits above OR.
4. Multiplication and division sit above addition and subtraction.
5. Comparisons are grouped before logical operators.
6. Comparisons are non-associative; arithmetic operators at the same level are left-associative.

Consider the expression:

```text
customer.active AND order.total >= 500000 OR customer.isVip
```

According to the defined precedence, the structure is grouped as:

```text
(customer.active AND (order.total >= 500000)) OR customer.isVip
```

A simplified AST can be illustrated as:

```text
                 OR
               /    \
             AND   isVip
            /   \
       active   GreaterThanOrEqual
                 /            \
             order.total      500000
```

Suppose customer.active is true, order.total is 300000, and customer.isVip is false:

- Comparing order.total >= 500000 yields false.
- customer.active AND false yields false.
- false OR customer.isVip yields false.

If customer.isVip is true, the whole expression evaluates to true even though the order total has not reached 500000.

### When You Want to Change Grouping

If the business requirement is that the customer must be active and also either be a VIP member or have an order reaching the threshold, the expression must be written:

```text
customer.active AND (customer.isVip OR order.total >= 500000)
```

Parentheses clarify that the OR branch sits inside the AND condition. With the same operators and variables, different grouping leads to potentially different results.

## 10. Operator Precedence in Specialized DSLs

Not every DSL needs a programming-language-style operator table. Operators should reflect the domain and the types of expressions users commonly write.

### 10.1. Query DSLs

A query DSL may support:

- Comparison operators: `==`, `!=`, `>`.
- Set membership checks: `IN`, `NOT IN`.
- Existence checks: `EXISTS`.
- Logical operators: `NOT`, `AND`, `OR`.
- Field or path access: `customer.address.city`.

Example:

```text
status == "PAID"
AND amount >= 100000
AND region IN ["HN", "HCM"]
```

The DSL must specify whether `IN` shares precedence with other comparisons or has its own level, as well as how `NOT IN` is grouped.

### 10.2. Pricing DSLs

A pricing DSL may support currency units, percentages, multiplication, rounding, and taxes:

```text
subtotal + subtotal * taxRate - discount
```

Besides precedence, the DSL must define currency types, decimal precision, rounding order, and rate units. A correct syntax tree is not enough to guarantee accurate business results if arithmetic semantics are unclear.

### 10.3. Policy Condition DSLs

A policy DSL may use domain keywords such as `MATCHES`, `CONTAINS`, `IS NULL`, or `BETWEEN`. It must define how these multi-token keywords are recognized by the lexer and their precedence relative to logical operators.

Example:

```text
country == "VN"
AND age BETWEEN 18 AND 60
AND email MATCHES ".*@example.com"
```

If `BETWEEN` uses the keyword `AND` inside its syntax, the grammar must distinguish the `AND` belonging to BETWEEN's bounds from the logical AND operator joining conditions. This is an example showing that grammar design must account for conflicts between domain keywords and logical operators.

## 11. Custom Operators and Extensible Precedence

A DSL may allow defining custom operators, such as value-merging operators, permission checks, or pattern matching. When supporting custom operators, the system needs to specify:

- Valid operator symbols or names.
- Arity: unary, binary, or multi-operand.
- Precedence.
- Associativity.
- Permitted data types.
- Semantics and error behavior.
- Type overloading capabilities, if any.

For example, a query DSL might define a `contains` operator for strings and lists. Yet the same operator name can have different semantics depending on data type. This must be clearly specified to avoid surprises.

### Should Users Be Allowed to Define Custom Precedence?

Allowing users to define precedence can be useful in an extensible language, but it increases complexity significantly:

- The same expression can be interpreted differently depending on configuration.
- Editors and formatters must know the active precedence table.
- Documentation and error messages depend on operator definitions.
- Modules can conflict when declaring the same symbol or precedence level.
- Upgrading operator definitions can change the AST of existing code.

For DSLs aimed at domain experts, a fixed, documented precedence table is usually easier to learn, review, and maintain. Extensibility should only be allowed if it is a core requirement of the domain.

## 12. Ambiguity in Expressions

**Ambiguity** occurs when an input string can produce multiple valid parse trees. Precedence and associativity are two tools that help reduce ambiguity, though a grammar can still be ambiguous for other reasons.

Example:

```text
a < b < c
```

If the grammar allows repeating comparison operators without defining grouping, there can be two parses:

- `(a < b) < c`
- `a < (b < c)`

These two structures are usually nonsensical if the comparison result is Boolean and the next operand is a number. The DSL can resolve this by specifying comparison operators as non-associative and rejecting this expression.

Another example is subtraction:

```text
a - b - c
```

Without specifying associativity, a parser could build a left-grouped or right-grouped tree. Making subtraction left-associative eliminates this ambiguity.

### Precedence Does Not Resolve Every Kind of Ambiguity

A grammar can be ambiguous because:

- Keywords can also be used as identifiers.
- Multi-character tokens can conflict with shorter tokens.
- Function call syntax and expression grouping look similar.
- A domain keyword can appear as part of an expression.
- Optional constructs prevent the parser from knowing which part belongs to the current clause.

These issues must be resolved through token design, grammar rules, keyword rules, and sometimes syntax changes.

### Tokenization and Longest Match

If a DSL has both `>` and `>=`, the lexer usually needs to recognize the longest valid operator first. Otherwise, `>=` might be split into `>` and `=`, causing a parse error.

Lexical rules specifications must state how operators, multi-character keywords, and identifier conflicts are recognized.

## 13. Short-Circuiting and Precedence Are Different Issues

For logical AND and OR operators, many languages support **short-circuit evaluation**: if the result is already determined by the left operand, the right operand may not be evaluated.

For example, with AND:

```text
isAuthenticated AND hasPermission()
```

if isAuthenticated is false, the DSL may skip calling hasPermission(). This can avoid unnecessary work or errors when accessing unavailable data.

With OR:

```text
isAdmin OR hasPermission()
```

if isAdmin is true, the DSL may not need to evaluate the right-hand side.

Precedence only determines grouping:

```text
a OR b AND c
```

can be grouped as:

```text
a OR (b AND c)
```

Short-circuiting, by contrast, determines which subexpressions are evaluated and in what order. The specification must describe both if the DSL has logical expressions.

If expressions have side effects, short-circuiting can affect behavior. Therefore, the DSL should specify whether conditional expressions are allowed to call state-mutating functions or only read data.


## 14. Declaring Precedence in Parser Generators

Some parser generator tools allow declaring precedence and associativity directly instead of rewriting the grammar into multiple levels. Exact declaration syntax depends on the tool, but the idea typically includes:

- Declaring operator groups in precedence order.
- Marking groups as left-associative, right-associative, or non-associative.
- Attaching precedence rules to tokens or productions.
- Using this information to resolve certain parsing conflicts.

Example in the declaration style commonly seen in Yacc/Bison family tools:

```text
%left '+' '-'
%left '*' '/'
%right '^'
%nonassoc '<' '>' LE GE
```

Precedence declarations are usually read from lowest to highest in many tools of this family: later declaration groups have higher precedence. However, always check the documentation of the specific parser generator because syntax and application rules may differ.

For a recursive expression grammar of the form:

```text
expr:
      expr '+' expr
    | expr '*' expr
    | NUMBER
    ;
```

a parser generator may encounter shift/reduce conflicts when it does not know whether to keep reading operators or reduce the current expression. Precedence declarations can help select the appropriate action.

### Shift/Reduce Conflicts

- **Shift:** read the next token and continue expanding the construct.
- **Reduce:** reduce the current token sequence according to a recognized production.

For `a + b * c`, when the parser has read `a + b` and sees `*`, it needs to know whether to reduce `a + b` first or keep reading the multiplication. If `*` has higher precedence than `+`, the parser should shift to consume the full multiplication operand first.

Do not use precedence declarations just to make warnings disappear without understanding the chosen structure. The designer must inspect the generated AST and ensure it matches the intended semantics.

## 15. Designing Easy-to-Learn and Maintainable Precedence

A good precedence table should be consistent, well-reasoned, and tailored to the DSL's users.

### Keep the Number of Levels Reasonable

If there are too many precedence levels, users struggle to remember them. Only separate levels when there is a real difference in grouping or semantics. Operators frequently used together can share a level if associativity is appropriate.

### Use Familiar Conventions When Beneficial

For DSLs with arithmetic and logical operations, common conventions can help users read faster. However, do not copy the precedence table of Java, Python, or SQL mechanically. A DSL has its own goals and semantics.

### Document with Tables and Examples

Documentation should present:

- Operator groups in precedence order.
- Associativity of each group.
- Which operators are non-associative.
- How parentheses affect grouping.
- Examples with and without parentheses.
- Rejected expressions and the reasons why.

### Do Not Hide Semantics Behind Syntax

Two operators at the same level may differ in data types, null comparison behavior, or short-circuiting. A precedence table does not replace semantic documentation.

### Maintain Consistency Across Tools

The editor, formatter, parser, validator, interpreter, and compiler must use the same rules. If the formatter adds parentheses according to one precedence table while the runtime uses another, tooling can alter expression meaning.

A good practice is to define the operator table in a single shared source or generate related components from the same specification.

## 16. Testing Precedence

Tests must verify the AST or evaluation result corresponding to each rule, not merely check whether the parser accepts the expression.

Recommended test groups:

1. **Different precedence levels:** verify higher-precedence operators are grouped first.
2. **Same level, left-associative:** verify left-to-right structure.
3. **Same level, right-associative:** verify right-to-left structure.
4. **Non-associative:** verify operator chains are rejected when required by the specification.
5. **Parentheses:** verify explicit grouping overrides default precedence.
6. **Unary and binary:** verify unary minus is not confused with subtraction.
7. **Logical operators:** verify NOT, AND, and OR ordering.
8. **Multi-character operators:** verify the lexer recognizes the longest operator properly.
9. **Calls and member access:** verify precedence of call, member access, and indexing.
10. **Syntax errors:** verify diagnostics when operands or parentheses are missing.

### Example Test Suite

Suppose a DSL specifies that multiplication has higher precedence than addition, same-level arithmetic operators are left-associative, and comparisons are non-associative:

| Expression | Expected Result |
|---|---|
| `2 + 3 * 4` | AST groups as `2 + (3 * 4)` |
| `(2 + 3) * 4` | AST groups the addition first |
| `10 - 3 - 2` | AST groups as `(10 - 3) - 2` |
| `a < b < c` | Reports error if comparison is non-associative |
| `a +` | Reports missing operand error |
| `(a + b` | Reports missing closing parenthesis error |

For logical expressions, test both the AST and the result across multiple true/false combinations. If short-circuiting is supported, also test whether the right-hand operand is evaluated or not.

## 17. Common Misconceptions

**Assuming all DSLs use the same precedence table.** Every DSL must define rules suited to its domain. Habits from other languages are not a specification.

**Confusing precedence with associativity.** Precedence compares operator groups at different levels; associativity decides how operators at the same level are grouped.

**Assuming parentheses are purely decorative.** Parentheses change grouping and can change expression results.

**Assuming precedence determines execution order.** Precedence produces the AST structure; evaluation order and side effects depend on separate semantics.

**Assuming a valid grammar means a business-valid expression.** The parser may build an AST successfully, yet the type checker or semantic analyzer can still reject the expression.

**Assuming comparison operators are always associable.** Chained comparison expressions can cause type errors or ambiguity. The DSL must clearly decide whether to support, interpret, or reject them.

**Using precedence declarations to mask every parser conflict.** Some conflicts reflect an ambiguous grammar or poor syntax design. Understand the root cause and inspect the syntax tree after resolving.

**Letting the editor and runtime use different precedence tables.** Inconsistency can cause users to see one grouping in the editor while the runtime executes another.

## 18. Process for Defining Precedence in a DSL

When designing a grammar or adding operators, you can follow this sequence:

1. List the operators the domain genuinely needs.
2. Determine the number of operands and operator kinds: prefix, infix, or postfix.
3. Group operators by how they need to bind to operands.
4. Define precedence between groups.
5. Define associativity for each group.
6. Identify which operators cannot be chained consecutively.
7. Define how parentheses group expressions.
8. Write the grammar or configure the parser according to those rules.
9. Verify the generated AST using representative expressions.
10. Separately define evaluation order and short-circuiting if applicable.
11. Synchronize parser, validator, formatter, editor, and runtime.
12. Document the precedence table and test edge cases.

If changing the precedence of an existing operator, treat it as a change capable of altering the meaning of legacy DSL code. For example, inserting a new operator between two existing levels can alter the grouping of existing expressions if the grammar did not previously specify it clearly.

## 19. Self-Check Questions

1. What is operator precedence, and what problem does it solve?
2. How does precedence differ from associativity?
3. Why is subtraction usually defined as left-associative?
4. What does non-associative operator mean? Give an example.
5. How do parentheses affect the AST?
6. Why does precedence not by itself determine function call order?
7. How does a multi-level grammar represent precedence order?
8. How do precedence climbing and Pratt parsing differ in organization?
9. What is a shift/reduce conflict, and how can precedence help resolve it?
10. Why does a DSL need to clearly define the precedence order of NOT, AND, and OR?
11. How does short-circuit evaluation differ from precedence?
12. When adding a new operator, which components must be updated to keep the parser, editor, and runtime consistent?

By understanding precedence, associativity, and grouping, learners can read DSL expressions and predict their syntax trees. This is also the foundation for designing unambiguous grammars, building consistent parsers, and helping users write understandable domain expressions.
