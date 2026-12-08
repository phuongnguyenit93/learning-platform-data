# Recursion and Repetition

In grammar design for a **Domain-Specific Language (DSL)**, recursion and repetition are two ways of describing constructs that can appear multiple times or be nested. Recursion allows a grammar rule to reuse itself, directly or through another rule. Repetition allows a component to appear zero times, once, or multiple times within specified bounds. These two techniques enable a grammar to describe lists, statement sequences, nested expressions, nested blocks, and many structures commonly found in programming languages.

For example, a configuration DSL may allow a service to contain multiple properties, a pipeline to contain multiple steps, and a conditional expression to contain subexpressions. If the grammar describes only a single property or a single step, the language is severely limited. If the grammar does not properly describe nesting, the parser may fail to parse natural structures such as parenthesized expressions or conditional blocks inside other blocks.

## 1. Why Do Grammars Need Recursion and Repetition?

Languages commonly have repeating structures or structures of unbounded depth:

- A file can contain multiple declarations.
- A block can contain multiple statements.
- A list can have an arbitrary number of elements.
- An expression can consist of multiple operands and operators.
- An expression can contain subexpressions inside parentheses.
- A block can contain another block, creating multiple levels of nesting.

A grammar needs to describe those structures without writing a separate rule for every element count or every nesting depth. Recursion and repetition provide a general way to describe them.

For example, a rule that allows only one statement:

```ebnf
block = "{", statement, "}" ;
```

cannot describe an empty block or a block with multiple statements. Repetition can be used:

```ebnf
block = "{", { statement }, "}" ;
```

Or a statement list can be described using recursion:

```ebnf
block = "{", statementList, "}" ;
statementList = statement, [ statementList ] ;
```

Both representations can describe the same family of structures, but the notation, parse tree, and convenience of parser implementation can differ.

## 2. What Is Recursion in a Grammar?

A grammar rule is **recursive** when expanding the rule can lead back to the same rule. There are two basic forms:

- **Direct recursion**: the rule appears directly on its own right-hand side.
- **Indirect recursion**: the rule leads to one or more other rules, which then lead back to the original rule.

Example of direct recursion:

```ebnf
expression = "(", expression, ")"
           | number ;
```

An `expression` can be a number or another expression enclosed in parentheses. The rule allows expressions nested to arbitrary depth, as long as there is ultimately a base case of `number`.

Example of indirect recursion:

```ebnf
expression = term
           | term, "+", expression ;

term = number
     | "(", expression, ")" ;
```

`expression` can lead to `term`, and `term` can in turn contain `expression`. Thus, `expression` returns to itself through `term`.

### 2.1. Base Case and Recursive Case

A useful recursive rule usually has two components:

1. **Base case**: a form of the construct that can terminate without further recursive expansion.
2. **Recursive case**: a form of the construct that contains the component being defined again, usually making the structure larger or deeper.

Example:

```ebnf
expression = number
           | "(", expression, ")" ;
```

`number` is the base case. The `"(", expression, ")"` branch is the recursive case. When parsing `(42)`, the parser can go from `expression` to the parenthesized branch, then parse `42` using the base case.

Without a proper base case, a rule can expand infinitely or the parser can never find a way to terminate. Example:

```ebnf
expression = "(", expression, ")" ;
```

This rule always requires another `expression` inside parentheses without defining how to produce a simple expression. It cannot generate any valid finite string.

## 3. Left Recursion and Right Recursion

The position of the recursive rule on the right-hand side affects how a parser processes it.

### 3.1. Left Recursion

A rule has **left recursion** if it can expand into itself at the first position on the right-hand side.

Direct left recursion:

```ebnf
expression = expression, "+", term
           | term ;
```

This rule describes an expression consisting of a preceding expression, a `+` sign, and a `term`, or just a `term`. This notation is natural when expressing left-associative addition: `a + b + c` is grouped as `(a + b) + c`.

However, a naive recursive descent parser can run into trouble. When calling `parseExpression()`, the first branch immediately calls `parseExpression()` again before consuming any tokens. That causes an infinite loop of calls and can lead to a stack overflow.

### 3.2. Right Recursion

A rule has **right recursion** when the recursive component appears at the end of the right-hand side.

```ebnf
expression = term, [ "+", expression ] ;
```

This rule can parse `a + b + c` by reading `a`, then reading `+`, and continuing to parse the remainder. For a recursive descent parser, the recursive call happens after the parser has consumed part of the input, thereby avoiding the immediate loop of left recursion.

Right recursion is often convenient for recursive descent parsers, though it can produce a different parse tree than left recursion. If the construct requires left associativity, the parser may have to rebuild the AST using a loop or a left fold.

### 3.3. Comparison

| Characteristic | Left Recursion | Right Recursion |
|---|---|---|
| Position of self-call | Beginning of right-hand side | End of right-hand side |
| Naive recursive descent parser | Can cause infinite calls | Usually more convenient to handle |
| Operator chain grouping | Often naturally expresses left associativity | Often produces right-nested structure if parse tree is kept as-is |
| Handling in LL parsers | Usually needs elimination or transformation | Can be suitable if the grammar satisfies LL conditions |
| Handling in LR parsers | Can be supported naturally | Also supported |

Left recursion is not wrong in every grammar. Many LR-style parsers handle left recursion efficiently, and this rule style can help the grammar express left-associative operators naturally. The choice should be based on the parser type and the desired AST structure.

## 4. Repetition in Grammars

Repetition describes a component that can appear multiple times. In EBNF, curly braces usually denote zero-or-more repetition; exact syntax may vary by grammar tool.

Common forms of repetition:

| EBNF Notation | Meaning | Common Equivalent Notation |
|---|---|---|
| `{ item }` | Zero or more times | `item*` |
| `item, { item }` | At least once | `item+` |
| `[ item ]` | Zero or one time | `item?` |

For example, a file can contain zero or more declarations:

```ebnf
program = { declaration } ;
```

A list requires at least one element:

```ebnf
nonEmptyList = item, { ",", item } ;
```

A declaration can have an optional comment:

```ebnf
declaration = "let", identifier, "=", expression,
              [ "#", string ] ;
```

### 4.1. Zero-or-More Repetition

Zero-or-more repetition allows the component to be absent. Example:

```ebnf
arguments = "(", [ expression, { ",", expression } ], ")" ;
```

This rule allows calls with no arguments like `run()` and calls with multiple arguments like `run(a, b, c)`. The part in square brackets is optional; if a first expression is present, subsequent expressions can be repeated after commas.

### 4.2. One-or-More Repetition

If a construct must have at least one element, one element must be placed outside the repetition group:

```ebnf
items = item, { ",", item } ;
```

As a result, `items` cannot be empty. Using `{ item }` would allow the parser to accept an empty sequence and might force semantic rules to handle unwanted cases.

### 4.3. Repetition with Separators

Lists often have separators such as commas or semicolons. A common mistake is placing the separator inside the repetition group in a way that causes a separator to appear after the last element even when the language disallows a trailing separator.

List disallowing a trailing comma:

```ebnf
argumentList = expression, { ",", expression } ;
```

List allowing a trailing comma:

```ebnf
argumentList = expression, { ",", expression }, [ "," ] ;
```

A valid example for the first rule is `f(a, b, c)`. Under the second rule, `f(a, b, c,)` is also valid. This policy should be chosen deliberately and applied consistently to lists across the DSL.

## 5. Relationship Between Recursion and Repetition

Recursion and repetition can represent many equivalent structures. For example, a list can be described using repetition:

```ebnf
identifierList = identifier, { ",", identifier } ;
```

Or using recursion:

```ebnf
identifierList = identifier
               | identifier, ",", identifierList ;
```

Both describe one or more comma-separated identifiers. The repetition form is usually easier to read and implement in many practical grammars. The recursive form directly expresses the list structure as a first element plus the rest of the list.

A simple right-recursive form can be converted into a loop in a parser. Conversely, an EBNF repetition group can be expanded into a recursive rule. Which form to choose depends on the parser tool, AST representation, and readability for maintainers.

Grammar repetition must not be confused with loops when the DSL program runs. Grammar repetition specifies that a textual construct can appear multiple times, such as multiple statements in a block. A loop construct in a DSL program is a language feature that causes the runtime to execute an action multiple times, such as `for each item in items`. Both concepts can appear together, but they belong to different phases.

## 6. Using Recursion to Describe Nested Structures

One of the most important applications of recursion is describing structures that can nest to arbitrary depth.

For example, a DSL representing arithmetic expressions can define:

```ebnf
expression = number
           | identifier
           | "(", expression, ")"
           | expression, "+", expression
           | expression, "*", expression ;
```

The rule above illustrates the idea but is not sufficient to specify operator precedence and associativity. It can permit multiple parses for a string such as `a + b * c`. The grammar needs to be stratified to make clear that multiplication is processed before addition.

A clearer way to write it:

```ebnf
expression = additive ;

additive = multiplicative,
           { ( "+" | "-" ), multiplicative } ;

multiplicative = primary,
                 { ( "*" | "/" ), primary } ;

primary = number
        | identifier
        | "(", expression, ")" ;
```

In this grammar:

- `primary` describes a number, an identifier, or a parenthesized expression.
- `multiplicative` describes a `primary` followed by zero or more multiplication/division operations.
- `additive` describes a `multiplicative` followed by zero or more addition/subtraction operations.
- `expression` is the entry point of the expression system.

Because `additive` contains `multiplicative` and `multiplicative` contains `primary`, multiplication and division are grouped at a deeper level than addition and subtraction. Thus, `a + b * c` is understood as `a + (b * c)`.

### 6.1. Parenthesized Expressions

The `primary` rule has the branch `"(", expression, ")"`. This branch allows a full expression to appear inside parentheses. Since `expression` can again contain `primary`, parentheses can nest:

```text
(a + b)
((a + b) * c)
(a * (b + (c - d)))
```

There is no need to prescribe a maximum depth in the grammar. However, the parser and runtime can still enforce depth limits to protect resources when handling overly large or abnormal inputs.

### 6.2. Nested Blocks

Recursion is also commonly used to describe blocks containing statements, where a statement can be another block:

```ebnf
block = "{", { statement }, "}" ;

statement = assignment
          | ifStatement
          | block ;

ifStatement = "if", "(", expression, ")", block,
              [ "else", block ] ;
```

Because `statement` can be `block`, and `block` contains multiple `statement`s, the grammar allows multi-level block nesting. Example:

```text
if (user.isActive) {
    if (user.isAdmin) {
        grant "manage-users"
    }
}
```

The parser must properly track opening and closing block delimiters so it does not confuse the scope of inner and outer statements.

## 7. Recursion and Repetition in Recursive Descent Parsers

A recursive descent parser typically maps each grammar rule to a function. A function parsing one rule can call another function; if the grammar has recursion, functions can call themselves or each other.

Example for an expression grammar without left recursion:

```ebnf
expression = term, { ( "+" | "-" ), term } ;
term = number | identifier ;
```

Pseudocode:

```text
parseExpression():
    node = parseTerm()

    while nextToken is "+" or "-":
        operator = consume()
        right = parseTerm()
        node = BinaryExpression(node, operator, right)

    return node

parseTerm():
    if nextToken is NUMBER:
        return NumberLiteral(consume())

    if nextToken is IDENTIFIER:
        return NameReference(consume())

    error("Expected a number or identifier")
```

The code uses a `while` loop to handle the repeating part of `expression`. Each time it reads an operator and a `term`, the parser creates a new node with the previous node as the left-hand side. For `a - b - c`, the AST is built toward `(a - b) - c`, matching the usual left associativity of subtraction.

### 7.1. Why Does Left Recursion Cause Issues for Recursive Descent?

Suppose the grammar is:

```ebnf
expression = expression, "+", term
           | term ;
```

A function generated directly from the first branch might behave as follows:

```text
parseExpression():
    left = parseExpression()
    consume("+")
    right = parseTerm()
    return BinaryExpression(left, "+", right)
```

The function immediately calls `parseExpression()` before reading any token. The next call does the same, leading to infinite recursion. In practice, the parser may overflow the stack before reporting a useful error.

### 7.2. Eliminating Direct Left Recursion

A rule of the form:

```ebnf
A = A, alpha | beta ;
```

can be transformed into:

```ebnf
A = beta, { alpha } ;
```

This is a common transformation to eliminate direct left recursion in suitable cases. For the addition example:

```ebnf
expression = term, { "+", term } ;
```

The parser reads a `term` first, then loops over pairs of plus signs and `term`s. When constructing the AST, a loop is needed to fold left as in the previous example if the operator is left-associative.

This transformation cannot always be applied mechanically. For indirect left recursion or grammars with multiple branches, FIRST/FOLLOW sets and expansion order must be analyzed. Some parser generators support left recursion directly; in that case, the natural grammar can be kept if the tool and configuration allow it.

## 8. Indirect Recursion and Rule Cycles

Indirect recursion occurs when a rule loops back to itself through a chain of other rules. Example:

```ebnf
statement = declaration | expressionStatement ;
expressionStatement = expression, ";" ;
expression = primary | "(", statement, ")" ;
```

`statement` can lead to `expressionStatement`, then `expression`, then back to `statement` via the parenthesized branch. This is a cycle among rules.

Not every cycle is wrong. Cycles can be a valid way to describe nested structures. What needs to be examined is whether the expansion process consumes a token before returning to the same state, and whether the chosen parser supports that form of recursion.

### 8.1. Indirect Left Recursion

An indirect cycle can produce left recursion even when no rule obviously calls itself as its first symbol:

```ebnf
A = B, "x" | "a" ;
B = A, "y" | "b" ;
```

`A` leads to `B`, while `B` has a branch starting with `A`. Depending on the expansion, the parser can return to `A` without consuming a token. For LL or recursive descent parsers, this cycle must be detected and transformed if the tool does not support left recursion.

### 8.2. Nullable Rules and Loop Risks

A rule is called **nullable** if it can derive the empty string. Example:

```ebnf
optionalLabel = [ identifier ] ;
```

Nullable rules can be useful, but when combined with recursion or repetition, an expansion loop that consumes no tokens must be avoided. Example:

```ebnf
items = { optionalLabel } ;
```

If `optionalLabel` can be empty, the repetition group could repeat without consuming input. A parser generated from a grammar needs a mechanism to avoid this loop, and the designer should revise the grammar so each iteration consumes an actual construct.

## 9. Parse Trees and ASTs Under Recursion and Repetition

Recursion and repetition affect not only whether a parser recognizes a string; they also affect the shape of the parse tree.

For example, the list:

```text
alpha, beta, gamma
```

can be represented as a list tree with a single node containing three elements, or as a recursive structure consisting of the head element and the rest of the list. For an AST used in later stages, the list form is usually more convenient because it can be traversed with a loop.

The expression:

```text
a + b + c
```

when parsed with left associativity has the tree:

```mermaid
flowchart TD
    A[+] --> B[+]
    A --> C[c]
    B --> D[a]
    B --> E[b]
```

If grouped to the right, the tree would have a `+` node at the root, `a` on the left branch, and another `+` node on the right branch. The two trees can yield different results for non-associative operations such as subtraction or division. Therefore, the grammar and AST must agree with operator semantics.

With repetition, the parser can usually store elements in a list or collection. With recursion, the parser can create nested nodes. Which representation is suitable depends on the domain structure and how semantic analysis, the interpreter, or the code generator will use the AST.

## 10. Distinguishing Syntactic Repetition from Runtime Loop Constructs

This is a common point of confusion when reading DSL grammars. There are two different kinds of repetition:

**Repetition in a grammar** specifies how many times a textual construct can appear. Example:

```ebnf
program = { declaration } ;
```

This rule allows a file to contain multiple declarations.

**A loop construct in a DSL** is syntax written by users to instruct the program to perform an operation multiple times. Example:

```text
for each item in order.items {
    print item.name
}
```

The grammar might describe the `for each` construct as follows:

```ebnf
forStatement = "for", "each", identifier,
               "in", expression, block ;
```

Here, the grammar only states that a `forStatement` consists of keywords, a loop variable, a source expression, and a block. How many times the loop actually runs depends on runtime data and semantics, not on `{ ... }` in EBNF.

Similarly, recursion in a grammar does not mean the DSL program must make recursive function calls at runtime. A grammar can use recursion to describe nested blocks while the runtime processes those blocks using a stack, a queue, or another data structure.

## 11. Choosing Between EBNF Repetition and Recursive Rules

In grammar documentation, EBNF often helps express repeating constructs concisely. For example:

```ebnf
parameterList = identifier, { ",", identifier } ;
```

is usually easier to read than a recursive rule:

```ebnf
parameterList = identifier
              | identifier, ",", parameterList ;
```

However, one form should not always be treated as superior to the other. Some parser tools use pure BNF-style grammars and do not support EBNF curly braces or square brackets. In that case, repetition groups need to be expanded into recursive rules. Some grammars also need to reflect a specific tree structure, in which case recursion can be more intuitive.

| Situation | Usually Convenient Representation |
|---|---|
| Lists with separators | EBNF repetition or a dedicated list rule |
| Parenthesized nested expressions | Recursion |
| Blocks containing statements and sub-blocks | Recursion combined with repetition |
| Files containing multiple declarations | Zero-or-more repetition |
| Simple LL parsers | Avoid left recursion; use repetition or suitable right recursion |
| LR parsers | Can keep left recursion if the grammar and generator support it |

## 12. Common Mistakes When Designing Recursion and Repetition

| Mistake | Consequence | Fix |
|---|---|---|
| Recursive rule without a base case | Cannot produce finite strings or parser fails to terminate | Add a clear base branch |
| Left recursion in naive recursive descent | Infinite parser function calls before consuming tokens | Eliminate left recursion or use a parser that supports it |
| Repetition containing a nullable component | Parser loop may fail to consume input | Ensure every iteration consumes a token or construct |
| Using `{ item }` for a list requiring elements | Parser accepts empty lists unexpectedly | Use `item, { separator, item }` |
| Not specifying trailing separators | Different parsers or tools interpret differently | Explicitly specify whether trailing separators are valid |
| Not stratifying operator precedence | Expressions have multiple parses | Use separate grammar levels or clear precedence rules |
| Choosing right recursion without rebuilding AST with right associativity | Evaluation results may be wrong for non-associative operators | Use left folding or build AST according to semantics |
| Allowing unbounded nesting without safeguards | Deep inputs can overflow the stack or exhaust resources | Enforce depth limits and handle errors gracefully |
| Confusing grammar repetition with runtime loops | Specification and implementation misallocate responsibilities | Clearly separate syntax, semantics, and execution |

## 13. Process for Designing Recursive and Repetitive Rules

When describing a construct that can repeat or nest, you can follow this sequence:

1. **Collect real examples**: write strings with one element, multiple elements, empty cases, and nested cases if applicable.
2. **Determine valid multiplicity**: can the component appear zero times, at least once, at most once, or within specific bounds?
3. **Identify the base case**: what is the simplest structure that forms a valid component?
4. **Identify the expansion step**: how is a larger structure built by adding elements, separators, or nested parts?
5. **Choose the representation**: use EBNF repetition, direct recursion, or multi-level combined rules.
6. **Consider the parser type**: does the grammar have left recursion, indirect recursion, or nullable cycles?
7. **Define the AST shape**: will lists become collections or recursive nodes; will operators be left- or right-associative?
8. **Check boundary inputs**: empty strings, single element, many elements, trailing separators, missing parentheses, and deep nesting.
9. **Test the parser**: verify valid strings are accepted, invalid strings are rejected, and diagnostics point to the right location.

For example, with a parameter list, the test suite should include:

```text
run()
run(a)
run(a, b)
run(a, b, c)
run(a,)
```

If the grammar allows an empty list and disallows a trailing comma, the first four cases are valid, while `run(a,)` is invalid. These examples help confirm the exact meaning of square brackets and curly braces in EBNF.

## 14. Recursion and Repetition in the DSL Lifecycle

As a DSL evolves, the grammar may add repeating constructs, allow nested blocks, or extend expressions. These changes affect the parser, AST, semantic validator, formatter, syntax highlighting, and documentation.

A change from a mandatory list to an optional list can cause previously invalid programs to be accepted. Conversely, changing from unbounded repetition to a bounded count can make old programs invalid. Therefore, semantic compatibility—not just syntactic compatibility—must be considered.

Maintain grammar example suites and parser tests per version. When adding a recursive branch or changing precedence, verify whether previously valid strings still yield the same AST and the same behavior. If a change alters meaning, document the language version or provide a migration guide.

## 15. Criteria for a Grammar with Good Recursion and Repetition

A grammar that uses recursion and repetition effectively should describe both simple and complex constructs while giving the parser a clear way to terminate. Rules need base cases, repetition rules need minimum counts and separators specified, and expression structures must reflect proper precedence and associativity.

Maintainers should be able to look at the grammar and immediately recognize: which components can repeat, which components can nest, which cases terminate, and where the parser needs to consume tokens. When these rules are clear, a DSL can support multi-level lists, expressions, and nested blocks while retaining reliable parsing and error diagnostics.
