# Left Recursion

## 1. What Is Left Recursion?

In the formal grammar of a Domain-Specific Language (DSL), a nonterminal is called **left-recursive** if it can derive a string starting with itself.

Notation:

\[
A \Rightarrow^+ A\alpha
\]

Where:

- \(A\) is the nonterminal under consideration.
- \(\Rightarrow^+\) means performing one or more derivation steps.
- \(\alpha\) is a part that may be empty or non-empty depending on the rule form.

The direct case typically has the form:

~~~text
Expression -> Expression "+" Term
           | Term
~~~

The right-hand side of the first branch starts with Expression, which is the nonterminal on the left-hand side. This is **direct left recursion**.

Left recursion can also occur indirectly through one or more other nonterminals:

~~~text
A -> B "x"
B -> A "y"
  | "b"
~~~

From A, we can derive:

~~~text
A => B "x"
  => A "y" "x"
~~~

The derived sequence starts with A again, so A has indirect left recursion. B also participates in this recursive cycle.

Left recursion is a property of a grammar; it does not automatically mean the grammar is wrong or ambiguous. It only becomes an issue when the parsing strategy being used cannot handle that form of recursion.

## 2. Why Does Left Recursion Matter When Building Parsers?

The impact depends on the type of parser.

### 2.1 Recursive Descent and LL Parsers

Recursive descent usually implements each nonterminal as a function. A nonterminal's function reads the current token and calls functions corresponding to constructs on the right-hand side.

With the grammar:

~~~text
Expression -> Expression "+" Term
           | Term
~~~

A naive function might be written as follows:

~~~java
Expression parseExpression() {
    Expression left = parseExpression();
    expect(PLUS);
    Term right = parseTerm();
    return new AddExpression(left, right);
}
~~~

The first call to parseExpression immediately calls itself without consuming any token. The next call does the same. The parser can loop infinitely until the stack overflows.

This is why grammars for LL recursive descent typically need left recursion eliminated or transformed into a form the parser can handle.

### 2.2 LR Parsers

LR parsers parse bottom-up. Left recursion is usually natural and can be efficient for left-associative operand chains.

Example:

~~~text
Expression -> Expression "+" Term
           | Term
~~~

This grammar is commonly used in LR parsers to represent left-associative addition. Do not eliminate left recursion merely because you see it; consider the parser type and the grammar's goals.

### 2.3 Parser Generators and PEG

Support for left recursion varies across tools:

- Many LL parser generators require grammars without left recursion in top-down parsed rules.
- Some tools support direct left recursion by transforming the grammar automatically or using specialized algorithms.
- ANTLR 4 supports certain forms of direct left recursion, which is especially useful for expression grammars; do not assume every form of indirect recursion is supported.
- Traditional recursive-descent PEG parsers can enter infinite recursion; some extended implementations support left recursion, though behavior depends on the tool.

Before changing a grammar, read the parser generator documentation and test a small grammar. Do not apply left-recursion elimination mechanically if the tool already supports that form and keeping the original grammar expresses semantics more clearly.

## 3. Forms of Left Recursion

### 3.1 Direct Left Recursion

A nonterminal calls itself immediately at the start of a branch:

~~~text
A -> A alpha
   | beta
~~~

Example:

~~~text
List -> List "," Item
     | Item
~~~

The branch List "," Item starts with List, so List has direct left recursion.

### 3.2 Indirect Left Recursion

A nonterminal leads back to itself through other nonterminals:

~~~text
A -> B "x"
B -> C "y"
C -> A "z"
  | "c"
~~~

We have:

~~~text
A => B "x"
  => C "y" "x"
  => A "z" "y" "x"
~~~

A derives a string starting with A, even though A's own rules do not have A at the immediate beginning of any right-hand side.

### 3.3 Left Recursion Through Nullable Nonterminals

A subtler case occurs when a symbol preceding the recursive nonterminal can derive the empty string.

Example:

~~~text
A -> B A "x"
   | "y"

B -> epsilon
   | "b"
~~~

Because B can derive epsilon, we have:

~~~text
A => B A "x"
  => A "x"
~~~

Thus, A still has left recursion. Checking only the first symbol of each right-hand side without accounting for nullability can miss this cycle.

When analyzing left recursion, inspect any leading sequence of nullable nonterminals on each right-hand side, not just the first symbol.

### 3.4 Non-Progressing Cycles

Example:

~~~text
A -> A
   | "x"
~~~

The branch A -> A consumes no tokens and adds no structure. This is a non-progressing cycle. Such cycles must be detected separately because standard left-recursion elimination assumes the recursive branch has a suffix that makes progress.

## 4. Left Recursion Differs from Left Associativity

These two concepts are often confused:

- **Left recursion** is a property of a grammar: a nonterminal can derive a sequence starting with itself.
- **Left associativity** is a rule determining how operators of the same precedence level are grouped in an expression.

For example, subtraction is usually left-associative:

~~~text
a - b - c
~~~

is interpreted as:

~~~text
(a - b) - c
~~~

The grammar:

~~~text
Expression -> Expression "-" Term
           | Term
~~~

is both left-recursive and expresses a structure suited to left associativity in an LR parser.

If left recursion is eliminated for recursive descent, left associativity must still be preserved in the AST. Transforming the grammar must not alter expression semantics.

## 5. Eliminating Direct Left Recursion

Consider the general form:

~~~text
A -> A alpha
   | beta
~~~

Where beta is a branch not starting with A, and alpha is the part following A in the recursive branch.

We can transform this into:

~~~text
A  -> beta A'
A' -> alpha A'
    | epsilon
~~~

A' is a new nonterminal. The idea is:

1. Parse the base part beta first.
2. Then repeat the extension alpha zero or more times.
3. Stop when no extensions remain.

### 5.1 Simple Example

Initial grammar:

~~~text
Expression -> Expression "+" Number
           | Number
~~~

Set:

- A = Expression
- alpha = "+" Number
- beta = Number

After eliminating left recursion:

~~~text
Expression  -> Number ExpressionTail
ExpressionTail -> "+" Number ExpressionTail
               | epsilon
~~~

A recursive descent parser can implement this as:

~~~java
Expression parseExpression() {
    Expression result = parseNumber();

    while (match(PLUS)) {
        Number right = parseNumber();
        result = new AddExpression(result, right);
    }

    return result;
}
~~~

The loop handles any number of additions without calling parseExpression before consuming a token.

### 5.2 Multiple Recursive and Base Branches

More general form:

~~~text
A -> A alpha1
   | A alpha2
   | beta1
   | beta2
~~~

Transforms into:

~~~text
A  -> beta1 A'
    | beta2 A'

A' -> alpha1 A'
    | alpha2 A'
    | epsilon
~~~

Each base branch can continue with zero or more extensions. The alpha branches must preserve their order or be chosen according to the grammar's precedence rules when order matters.

### 5.3 List Example

Initial grammar:

~~~text
Items -> Items "," Item
       | Item
~~~

Transformed grammar:

~~~text
Items -> Item ItemsTail
ItemsTail -> "," Item ItemsTail
           | epsilon
~~~

The parser can be written as:

~~~java
List<Item> parseItems() {
    List<Item> items = new ArrayList<>();
    items.add(parseItem());

    while (match(COMMA)) {
        items.add(parseItem());
    }

    return List.copyOf(items);
}
~~~

The result is a list in source order. If the grammar allows an empty list, add a corresponding base branch and specify clearly whether trailing commas are permitted.

## 6. Preserving Semantics When Eliminating Left Recursion

Grammar transformations preserve the generated language only under appropriate conditions. They do not automatically preserve parse tree shape or how semantic actions execute.

Consider the expression:

~~~text
a - b - c
~~~

Left-recursive grammar:

~~~text
Expression -> Expression "-" Number
           | Number
~~~

The parse tree naturally reflects left associativity:

~~~text
        -
       / \
      -   c
     / \
    a   b
~~~

After transformation:

~~~text
Expression -> Number ExpressionTail
ExpressionTail -> "-" Number ExpressionTail
               | epsilon
~~~

The parse tree of the tail has an iterative or right-recursive shape. If an AST is built directly following that tree shape, we could accidentally produce right associativity:

~~~text
a - (b - c)
~~~

To preserve left associativity, the parser must **fold from left to right**: take the first operand as the result, then apply each operator with the next operand.

~~~java
Expression parseExpression() {
    Expression left = parseNumber();

    while (match(MINUS)) {
        Expression right = parseNumber();
        left = new SubtractExpression(left, right);
    }

    return left;
}
~~~

For a - b - c, the first step creates Subtract(a, b), and the next creates Subtract(Subtract(a, b), c). The AST remains left-associative.

This is a critical point when converting grammars for recursive descent: check both the accepted string set and the AST structure and evaluation results.

## 7. Eliminating Indirect Left Recursion

Indirect left recursion must be handled by substituting preceding nonterminals to reduce the cycle to a direct form.

Consider the grammar:

~~~text
A -> B "a"
   | "c"

B -> A "b"
   | "d"
~~~

From B -> A "b" and A -> B "a", we have:

~~~text
B => A "b"
  => B "a" "b"
~~~

B has indirect left recursion.

### 7.1 Substituting in Nonterminal Order

Choose an ordering:

~~~text
A1 = A
A2 = B
~~~

Inspect A first. A's branches do not start with A, so there is no direct left recursion yet.

When inspecting B, there is the branch:

~~~text
B -> A "b"
~~~

Substitute A with its right-hand sides:

~~~text
B -> B "a" "b"
   | "c" "b"
   | "d"
~~~

Now the left recursion has become direct.

### 7.2 Eliminating the Direct Left Recursion

Set:

- Recursive part alpha = "a" "b".
- Base branches are "c" "b" and "d".

Transform:

~~~text
B -> "c" "b" B'
   | "d" B'

B' -> "a" "b" B'
    | epsilon
~~~

The new grammar no longer has the left cycle above. When implementing the general algorithm, process all nonterminal pairs in order and eliminate direct left recursion after each substitution step.

### 7.3 General Algorithm

Given nonterminals ordered A1, A2, ..., An:

~~~text
for i = 1 .. n:
    for j = 1 .. i - 1:
        replace each production Ai -> Aj gamma
        with productions Ai -> delta gamma
        for each production Aj -> delta

    eliminate direct left recursion of Ai
~~~

This is a general outline of the standard algorithm. When applying it to real grammars, carefully handle epsilon productions, empty productions, non-progressing cycles, and branches lacking base cases. Do not implement naive text substitution without analyzing production structure.

## 8. Nullable Nonterminals and Detecting Left Recursion

A nonterminal is called **nullable** if it can derive the empty string:

\[
A \Rightarrow^* \epsilon
\]

When checking for left recursion, you must walk past nullable symbols at the start of right-hand sides.

Example:

~~~text
Expression -> OptionalSign Expression "+" Term
            | Term

OptionalSign -> epsilon
              | "+"
~~~

Because OptionalSign can be empty, the first branch can effectively begin with Expression. This is a left cycle even though Expression is not the first written symbol on the right-hand side.

An analytical way to think about it:

1. Compute the nullable set for nonterminals.
2. For each production, scan left to right.
3. If a terminal is encountered, stop because the string definitely starts with a terminal.
4. If a nonterminal is encountered, record a dependency edge; continue if that nonterminal is nullable.
5. Detect cycles in this production-head dependency graph.

This graph helps detect both indirect left recursion and recursion through nullable symbols. A concrete implementation can use DFS or a strongly connected components algorithm to identify cycles.

## 9. Combining Left Recursion with Precedence and Associativity

Expression grammars often use left recursion to express left-associative operations and stratify precedence levels.

Example:

~~~text
Expression -> Expression "+" Term
           | Expression "-" Term
           | Term

Term -> Term "*" Factor
     | Term "/" Factor
     | Factor

Factor -> "(" Expression ")"
        | NUMBER
~~~

In this grammar:

- * and / have higher precedence than + and - because they are at the Term level.
- Additions and subtractions at the same level are left-associative.
- Multiplications and divisions at the same level are left-associative.
- Parentheses allow overriding the grouping order.

### 9.1 Form Suited for Recursive Descent

It can be rewritten using repetition constructs:

~~~text
Expression -> Term (("+" | "-") Term)*
Term       -> Factor (("*" | "/") Factor)*
Factor     -> "(" Expression ")"
            | NUMBER
~~~

Parser:

~~~java
Expression parseExpression() {
    Expression left = parseTerm();

    while (match(PLUS, MINUS)) {
        Token operator = previous();
        Expression right = parseTerm();
        left = new BinaryExpression(operator, left, right);
    }

    return left;
}

Expression parseTerm() {
    Expression left = parseFactor();

    while (match(STAR, SLASH)) {
        Token operator = previous();
        Expression right = parseFactor();
        left = new BinaryExpression(operator, left, right);
    }

    return left;
}
~~~

The loop at the Expression level consumes additions/subtractions; the loop at the Term level consumes multiplications/divisions. Function structure preserves precedence and fold-left preserves associativity.

### 9.2 Right-Associative Operations

Some operators are usually right-associative, such as exponentiation in many languages:

~~~text
a ^ b ^ c
~~~

is typically interpreted as:

~~~text
a ^ (b ^ c)
~~~

The grammar can express this using right recursion:

~~~text
Power -> Unary "^" Power
       | Unary
~~~

Do not apply fold-left to every operator chain. AST construction must follow the associativity specified by the DSL.

### 9.3 Unary Operators and Precedence

Unary minus typically has a grammar like:

~~~text
Unary -> "-" Unary
       | Primary
~~~

However, the precedence relationship between unary minus and exponentiation must be defined. For example, -2^2 can be interpreted as -(2^2) or (-2)^2 depending on the language. The grammar and tests must verify the chosen interpretation.

## 10. Left Recursion and Left Factoring Are Different Transformations

**Left factoring** handles branches that share a common prefix so the parser can defer choosing a production.

Example:

~~~text
Statement -> "if" Expression "then" Statement
           | "if" Expression "then" Statement "else" Statement
~~~

Both branches begin with the same sequence. It can be left-factored:

~~~text
Statement -> "if" Expression "then" Statement OptionalElse
OptionalElse -> "else" Statement
              | epsilon
~~~

This transformation addresses shared prefixes. It is not a way to eliminate left recursion.

Conversely, the grammar:

~~~text
Expression -> Expression "+" Term
           | Term
~~~

requires left-recursion elimination if a top-down parser does not support it. Left factoring cannot resolve a recursive call before consuming any token.

Both transformations may be needed in the same grammar, but you must identify the specific problem before applying either.

## 11. Alternative Ways to Handle Expressions

It is not always necessary to transform a grammar into many nonterminal levels.

### 11.1 Pratt Parser

A Pratt parser parses expressions using operator binding power or precedence. The parser reads a prefix expression and continues extending it with postfix/infix operators according to precedence levels.

General idea:

~~~text
parseExpression(minBindingPower):
    left = parsePrefix()

    while next token is an infix operator
          and precedence(next) >= minBindingPower:
        operator = consume()
        right = parseExpression(rightBindingPower(operator))
        left = makeNode(operator, left, right)

    return left
~~~

Pratt parsers are useful when a DSL has many operators with varying precedence and associativity. They do not eliminate left recursion via grammar transformation; instead, the parser algorithm directly handles expression structure by binding power.

### 11.2 Precedence Climbing

Precedence climbing is a similar technique, usually using one expression-parsing function taking a minimum precedence level. It can be simpler when only infix operators need handling.

### 11.3 Keeping Left Recursion with Supporting Parsers

If the parser generator supports direct left recursion and handles precedence clearly, keeping a left-recursive grammar can keep the grammar shorter and closer to mathematical semantics.

This choice should be based on tool limits, debuggability, error messages, and how the team wants to maintain the grammar.

## 12. Cases Requiring Caution During Transformation

### 12.1 Missing Base Branch

Example:

~~~text
A -> A "x"
~~~

There is no base branch to start a derivation. The generated language contains no finite strings from A. You cannot apply the standard formula with a nonexistent beta and assume you have a useful grammar.

### 12.2 Non-Progressing Recursive Branch

Example:

~~~text
A -> A
   | "x"
~~~

The branch A -> A adds no symbols. Remove non-progressing productions or analyze cycles before applying standard transformations.

### 12.3 Nullable Base Branch

If beta can derive epsilon, the transformation must preserve empty-string derivability and avoid introducing new cycles. Do not apply formulas without checking nullability and generated string sets.

### 12.4 Semantic Actions Attached Directly to Productions

In some parser generators, productions contain semantic actions. When changing grammar structure, the position and execution order of actions can change.

Move actions into an AST construction or visitor stage if appropriate, and inspect the AST after transformation. Do not assume equivalent grammars will cause old actions to automatically produce the same results.

### 12.5 Error Recovery

A transformed grammar can produce a different parse tree and affect where the parser detects errors. Check error messages on invalid inputs as well, especially when the DSL targets business users.

## 13. Testing a Grammar After Eliminating Left Recursion

After transforming, verify that the new grammar accepts the right language and preserves semantics.

### 13.1 Testing Valid Inputs

For arithmetic expressions:

~~~text
1
1 + 2
1 + 2 + 3
1 * 2 + 3
(1 + 2) * 3
~~~

These cases test:

- Base branch.
- Single extension.
- Multiple extensions.
- Precedence order.
- Nested parentheses.

### 13.2 Testing Invalid Inputs

~~~text
+ 1
1 +
1 + * 2
(1 + 2
1 2
~~~

The parser must reject at the right location and provide sufficiently clear messages. After eliminating left recursion, ensure the parser does not get stuck in a loop or misconsume tokens on erroneous input.

### 13.3 Testing Associativity

For subtraction:

~~~text
10 - 3 - 2
~~~

The left-associative result is 5:

~~~text
(10 - 3) - 2 = 5
~~~

If right-associative, the result is 9:

~~~text
10 - (3 - 2) = 9
~~~

This test catches AST folding bugs after converting a grammar to non-left-recursive form.

### 13.4 Equivalence Testing Before and After Transformation

If an old parser or reference parser exists, run the same input set and compare:

- Inputs accepted or rejected.
- Normalized AST.
- Evaluation results.
- Error locations and types in important cases.

Raw parse trees do not have to match identically because the grammar structure changed. Compare semantic ASTs or outcomes according to the DSL contract.

## 14. Process for Handling Left Recursion

A practical workflow:

1. **Identify the parser:** know whether it is LL, recursive descent, LR, PEG, or a tool with special support.
2. **Detect cycles:** check for direct recursion, indirect recursion, and recursion through nullable nonterminals.
3. **Determine the goal:** decide whether to keep left recursion or transform based on the parser.
4. **Record semantics:** capture current precedence, associativity, and semantic actions.
5. **Eliminate direct recursion:** apply the base-branch and extension formula when a top-down parser requires it.
6. **Eliminate indirect recursion:** order nonterminals, substitute productions, and eliminate resulting direct recursion.
7. **Handle nullable and special cycles:** inspect epsilons, non-progressing productions, and branches lacking base cases.
8. **Build the AST:** preserve associativity and domain structure.
9. **Test:** use valid, invalid, boundary inputs, and multi-operator expressions.
10. **Evaluate diagnostics:** confirm errors remain understandable after transformation.

Do not start by replacing every production whose name appears at the start of a right-hand side. Identify actual derivation cycles and the parser being used first.

## 15. Common Mistakes

### Assuming Left Recursion Is Always a Grammar Error

Left recursion is valid in many grammars and is handled naturally by LR parsers.

**Fix:** decide based on parsing strategy and tool requirements.

### Searching Only for Direct Left Recursion

Indirect recursion or recursion via nullable nonterminals can be missed.

**Fix:** check dependency cycles and epsilon derivability at the start of productions.

### Using Left Factoring to Solve Left Recursion

Left factoring addresses common prefixes, not left-recursive calls.

**Fix:** identify the right problem category before transforming the grammar.

### Losing Associativity After Transformation

The new grammar may produce a right-recursive tail parse tree, causing the AST to group incorrectly.

**Fix:** fold-left or fold-right according to the defined associativity.

### Failing to Check Precedence

Operators may end up grouped improperly after merging or splitting productions.

**Fix:** stratify the grammar or use Pratt/precedence climbing, then test mixed expressions.

### Applying Formulas Without a Base Branch

The grammar may fail to generate finite strings or have non-progressing cycles.

**Fix:** analyze empty productions, nullability, and generativity before transforming.

### Assuming All Parser Generators Support the Same Features

Each tool has its own limits on direct recursion, indirect recursion, and precedence.

**Fix:** verify documentation and test on the exact tool version.

## 16. Self-Check Questions

1. Define left recursion using derivation relations.
2. Distinguish direct and indirect left recursion.
3. Why can recursive descent loop infinitely on a left-recursive grammar?
4. Why do LR parsers usually handle left recursion naturally?
5. How can a nullable nonterminal create left recursion?
6. Rewrite A -> A "+" Number | Number to eliminate left recursion.
7. State the steps to handle indirect left recursion.
8. Distinguish left recursion from left associativity.
9. Why is fold-left needed when parsing subtraction after transforming a grammar?
10. Distinguish left-recursion elimination from left factoring.
11. How does a Pratt parser handle precedence without requiring a left-recursive expression grammar?
12. Which tests should be run after transforming a grammar?

When working with DSL grammars, treat left recursion as a characteristic to understand in relation to your parser. When converting a grammar to top-down form, transform carefully and preserve the AST, precedence, associativity, and error messages users need.
