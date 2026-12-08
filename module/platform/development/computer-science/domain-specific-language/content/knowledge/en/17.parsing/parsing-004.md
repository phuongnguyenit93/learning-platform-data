# Recursive Descent

**Recursive descent** is a technique for building a parser in a top-down manner. The parser starts from the grammar's start symbol and then analyzes substructures sequentially by calling functions corresponding to the grammar rules. A function may call itself, directly or indirectly, to handle nested structures; hence the technique is called recursive descent.

Recursive descent suits many DSLs because its implementation is relatively intuitive: each grammar rule usually corresponds to a function, and functions compose to recognize declarations, expressions, statements, and blocks. The parser can construct an Abstract Syntax Tree (AST) directly during parsing, report errors close to the mistake location, and be extended incrementally as language features grow.

To use this technique effectively, you need to understand how the grammar drives function calls, how branches are selected using lookahead, how left recursion is handled, and how operator precedence is expressed. An unsuitable grammar can cause the parser to loop infinitely, pick the wrong branch, or backtrack excessively.

## 1. What Is Recursive Descent?

Recursive descent is a parser in which each nonterminal in the grammar is implemented as a procedure or function. That function reads tokens belonging to the corresponding construct, calls other functions to parse subcomponents, and returns a result such as an AST node or a syntactic value.

For example, the simple grammar:

```text
Expression -> Number
Expression -> "(" Expression ")"
```

can be implemented by the function `parseExpression`. If the current token is a number, the function reads the number and returns a literal node. If the current token is an opening parenthesis, the function reads `(`, calls `parseExpression` recursively to parse the inner expression, and then expects `)`.

```text
parseExpression()
    ├── if NUMBER: read number, return NumberLiteral
    └── if "(": read "(", call parseExpression(), read ")", return group node
```

The defining trait is that the parser moves from larger structures down to smaller substructures. A `Program` can contain multiple `Statement`s; each `Statement` can contain an `Expression`; an `Expression` can in turn contain sub-expressions.

### 1.1. Why is it called top-down?

The parser starts from the start symbol such as `Program` and seeks to explain the token sequence as that construct. It descends through sub-rules until it matches input tokens.

Example:

```text
Program
  -> Statement
      -> VariableDeclaration
          -> "let" Identifier "=" Expression ";"
              -> NumberLiteral
```

Once parsing finishes, the parser has walked from the overall program concept down to individual elements like keywords, variable names, and literals.

### 1.2. Recursive descent and predictive parsers

Recursive descent is a way of structuring a parser. It can be implemented in a predictive style if the parser selects branches based on a bounded amount of lookahead without backtracking. Another recursive descent parser might try one branch, fail, and backtrack to try another branch.

Thus, the two terms are not strictly synonymous:

- **Recursive descent:** emphasizes the implementation structure using recursive functions corresponding to the grammar.
- **Predictive parsing:** emphasizes selecting rules via lookahead without needing backtracking.
- **LL(1):** a class of grammars that can be parsed left-to-right, producing a leftmost derivation, with a single lookahead token to choose rules.

A well-written recursive descent parser generally aims for the predictive style because it is easy to understand and has predictable performance.

## 2. The Lexer Supplies Tokens to the Parser

A recursive descent parser typically operates on a token stream rather than directly processing individual characters. The lexer (lexical analyzer) has already grouped characters into tokens such as keywords, identifiers, numbers, strings, operators, and delimiters.

DSL example:

```text
let total = price * quantity;
```

The lexer can produce the token sequence:

| Token kind | Lexeme |
|---|---|
| `LET` | `let` |
| `IDENTIFIER` | `total` |
| `EQUAL` | `=` |
| `IDENTIFIER` | `price` |
| `STAR` | `*` |
| `IDENTIFIER` | `quantity` |
| `SEMICOLON` | `;` |
| `EOF` | end of input |

The parser does not need to recognize digits itself or determine where an identifier ends. It only checks token kinds and retrieves values already decoded by the lexer.

Separating the lexer and parser gives each part clear responsibilities. The lexer handles encoding, comments, whitespace, and literals; the parser handles grammar structure, precedence order, and relationships between components.

## 3. Grammars and Mapping to Functions

To implement recursive descent, you first describe the grammar. Each rule typically has one nonterminal on the left-hand side and a sequence of terminals/nonterminals on the right-hand side.

Example grammar for part of a DSL:

```text
Program       -> Statement* EOF
Statement     -> VariableDecl | IfStatement | ExprStatement
VariableDecl  -> "let" IDENTIFIER "=" Expression ";"
IfStatement   -> "if" "(" Expression ")" Block
ExprStatement -> Expression ";"
Block         -> "{" Statement* "}"
```

The rules can be mapped to functions:

| Nonterminal | Parser function | Typical return result |
|---|---|---|
| `Program` | `parseProgram()` | `ProgramNode` |
| `Statement` | `parseStatement()` | A kind of `Statement` |
| `VariableDecl` | `parseVariableDecl()` | `VariableDeclaration` |
| `IfStatement` | `parseIfStatement()` | `IfStatement` |
| `ExprStatement` | `parseExprStatement()` | `ExpressionStatement` |
| `Block` | `parseBlock()` | `BlockStatement` |
| `Expression` | `parseExpression()` | An expression node |

Functions call each other according to the grammar structure. For instance, `parseProgram` calls `parseStatement`; `parseIfStatement` calls `parseExpression` and `parseBlock`; `parseBlock` in turn calls `parseStatement` multiple times.

## 4. Building the Parser Skeleton

A parser typically maintains the token list and the index of the current token. Basic helper functions keep token reading consistent.

### 4.1. The token cursor

Suppose the parser has:

```text
tokens: list of tokens terminated by EOF
current: index of the token currently being inspected
```

Common operations:

- `peek()`: inspect the current token without consuming it.
- `previous()`: get the most recently consumed token.
- `advance()`: consume the current token and move to the next token.
- `check(kind)`: check whether the current token has the desired kind.
- `match(kinds...)`: if the current token matches one of the kinds, consume it and return true.
- `consume(kind, message)`: require a token of a specific kind; otherwise report an error.
- `isAtEnd()`: check whether EOF has been reached.

Pseudocode example:

```text
peek():
    return tokens[current]

advance():
    if not isAtEnd():
        current = current + 1
    return previous()

check(kind):
    if isAtEnd():
        return kind == EOF
    return peek().kind == kind

match(kinds...):
    for kind in kinds:
        if check(kind):
            advance()
            return true
    return false

consume(kind, message):
    if check(kind):
        return advance()
    raise ParseError(message, peek().span)
```

This is an illustrative model. In a real implementation, handle the EOF token, source locations, and never advancing the cursor past the end of the list.

### 4.2. The `parseProgram` function

`Program` is usually the start symbol. The corresponding function loops over statements until EOF is reached:

```text
parseProgram():
    statements = []
    while not isAtEnd():
        statements.append(parseStatement())
    return ProgramNode(statements)
```

This loop assumes each successful `parseStatement` call consumes at least one token or reaches the end of input. If a parser branch fails to advance the cursor upon seeing an invalid token without raising an error, the loop can get stuck.

### 4.3. The `parseStatement` function

The parser chooses the statement type based on the first token:

```text
parseStatement():
    if match(LET):
        return finishVariableDecl()
    if match(IF):
        return finishIfStatement()
    return parseExprStatement()
```

Here, `LET` and `IF` are unambiguous opening tokens. If the grammar has multiple rules beginning with `IDENTIFIER`, the parser may need multi-token lookahead or grammar adjustments to select branches unambiguously.

## 5. Parser Example for Declarations and Blocks

Consider the grammar:

```text
VariableDecl -> "let" IDENTIFIER "=" Expression ";"
IfStatement  -> "if" "(" Expression ")" Block
Block        -> "{" Statement* "}"
```

It can be implemented as follows:

```text
parseVariableDecl():
    name = consume(IDENTIFIER, "Expected variable name")
    consume(EQUAL, "Expected = after variable name")
    initializer = parseExpression()
    consume(SEMICOLON, "Expected ; after declaration")
    return VariableDeclaration(name, initializer)

parseIfStatement():
    consume(LEFT_PAREN, "Expected ( after if")
    condition = parseExpression()
    consume(RIGHT_PAREN, "Expected ) after condition")
    thenBranch = parseBlock()
    return IfStatement(condition, thenBranch)

parseBlock():
    consume(LEFT_BRACE, "Expected {")
    statements = []
    while not check(RIGHT_BRACE) and not isAtEnd():
        statements.append(parseStatement())
    consume(RIGHT_BRACE, "Expected } after block")
    return BlockStatement(statements)
```

The functions do not need to know how to read individual characters. They coordinate through the token stream and return corresponding AST nodes.

### 5.1. Handling nested structures

When `parseBlock` calls `parseStatement`, and `parseIfStatement` inside it calls `parseBlock` again, the parser handles nested blocks naturally:

```text
if (order.isPaid) {
    if (order.total > 100) {
        approve(order);
    }
}
```

Each call to `parseBlock` manages its own block. Upon encountering `}`, the current function finishes and returns control to its caller.

## 6. Parsing Expressions and Operator Precedence

Expressions are usually the most complex part of a parser because of multiple operators, precedence levels, and associativity. A common recursive descent approach splits the grammar into precedence layers.

Example grammar:

```text
Expression  -> Equality
Equality    -> Comparison (("==" | "!=") Comparison)*
Comparison  -> Term ((">" | ">=" | "<" | "<=") Term)*
Term        -> Factor (("+" | "-") Factor)*
Factor      -> Unary (("*" | "/") Unary)*
Unary       -> ("!" | "-") Unary | Primary
Primary     -> NUMBER | STRING | IDENTIFIER | "(" Expression ")"
```

Each layer calls the layer with higher precedence. `Equality` is lower than `Comparison`; `Factor` has higher precedence than `Term`; `Primary` is the basic element.

### 6.1. Why split into precedence layers?

Consider the expression:

```text
2 + 3 * 4
```

If multiplication has higher precedence than addition, the AST must be:

```text
Add
├── Number(2)
└── Multiply
    ├── Number(3)
    └── Number(4)
```

The result is 14. If the parser grouped strictly left-to-right without considering precedence, it would build `Multiply(Add(2, 3), 4)` and yield 20. The grammar structure therefore directly determines how expressions are grouped.

### 6.2. Using loops for left-associative operators

A rule like:

```text
Term -> Factor (("+" | "-") Factor)*
```

can be implemented using a loop:

```text
parseTerm():
    expr = parseFactor()
    while match(PLUS, MINUS):
        operator = previous()
        right = parseFactor()
        expr = Binary(expr, operator, right)
    return expr
```

For `a - b - c`, the loop produces the AST:

```text
Subtract
├── Subtract
│   ├── a
│   └── b
└── c
```

This is left-associative: `(a - b) - c`. Constructing a new `Binary` node with the current expression on the left guarantees that tree shape.

### 6.3. Right-associative operators

Some operators can be right-associative, such as exponentiation in some languages or assignment. In that case, the parser typically recurses on the right side.

Example:

```text
Assignment -> IDENTIFIER "=" Assignment | Equality
```

For `a = b = c`, this parsing strategy can produce `a = (b = c)`. The parser must ensure the left side of an assignment is a valid assignment target, such as an identifier or writable member access.

### 6.4. Unary operators

The rule:

```text
Unary -> ("!" | "-") Unary | Primary
```

allows expressions like `!!enabled`, `-amount`, and `-(a + b)`. Calling `parseUnary` recursively handles consecutive unary operators.

## 7. Left Recursion and How to Handle It

Direct recursive descent does not handle left-recursive grammars well. Left recursion occurs when a nonterminal can appear at the start of the right-hand side of its own rule.

Example:

```text
Expression -> Expression "+" Term
Expression -> Term
```

When `parseExpression` calls `parseExpression` before consuming any token, the function calls itself forever and can overflow the stack.

### 7.1. Eliminating direct left recursion

With the general grammar:

```text
A -> A alpha | beta
```

it can be transformed into:

```text
A      -> beta A_tail
A_tail -> alpha A_tail | epsilon
```

where `epsilon` denotes the empty string. Applying this to addition expressions:

```text
Expression -> Term ExpressionTail
ExpressionTail -> "+" Term ExpressionTail | epsilon
```

When implementing recursive descent, a loop is usually a simpler way to write the tail part:

```text
parseExpression():
    expr = parseTerm()
    while match(PLUS):
        right = parseTerm()
        expr = Add(expr, right)
    return expr
```

The result still creates a left-associative AST for chained additions.

### 7.2. Indirect left recursion

Indirect left recursion occurs when a nonterminal calls through one or more other nonterminals and then returns to itself.

```text
A -> B alpha
B -> A beta | gamma
```

Here, `A` can start with `B`, and `B` can start with `A`. Eliminating indirect left recursion is more involved; the grammar must be transformed systematically while analyzing dependency relationships among nonterminals.

You should not rewrite just one rule without checking indirect call paths. A grammar with a nullable cycle can cause similar issues if the parser consumes no tokens before returning to the same rule.

### 7.3. Preserving operator associativity

When eliminating left recursion, ensure the AST still reflects the original associativity. The transformed grammar may use a right-recursive tail, yet the parser must build the AST left-iteratively if the original operator is left-associative.

## 8. Left Factoring and Branch Selection

Left factoring (extracting a common prefix) is a grammar transformation technique in which branches sharing an initial prefix are factored apart. It allows the parser to decide on a branch after reading enough tokens.

Example grammar:

```text
Statement -> IDENTIFIER "=" Expression ";"
Statement -> IDENTIFIER "(" Arguments ")" ";"
```

Both branches begin with `IDENTIFIER`. After reading the identifier, the parser must inspect the next token to know whether it is an assignment or a function call.

We can left-factor it:

```text
Statement -> IDENTIFIER StatementTail
StatementTail -> "=" Expression ";"
              | "(" Arguments ")" ";"
```

In code, the parser reads the identifier first and then picks a branch based on the next token. This reduces ambiguity and avoids backtracking.

### 8.1. When is more than one lookahead token needed?

Some grammars share a prefix longer than one token. For instance, two constructs both begin with `IDENTIFIER DOT IDENTIFIER` and only diverge afterward. The parser may need multi-token lookahead or grammar adjustments to make branch selection clearer.

Lookahead is the number of tokens the parser inspects ahead to pick a rule without consuming them. An LL(1) parser only needs one token; other parsers may use LL(k) for larger `k` or a different strategy.

### 8.2. Avoiding unnecessary backtracking

Backtracking occurs when the parser tries a branch, records its position, and upon failure rewinds to the saved position to try another branch. It can be helpful for flexible grammars, but it can make the parser unpredictable and incur high cost if multiple branches fail.

Left factoring and clear lookahead allow the parser to choose branches early. For configuration or rule DSLs, a clear grammar usually produces better diagnostics and reduces cases where the parser reads far into a branch before discovering it was the wrong one.

## 9. FIRST and FOLLOW in Predictive Parsers

FIRST and FOLLOW are sets used in predictive parsing, particularly with LL(1) grammars. They help determine which tokens can begin a construct and which tokens can appear immediately after that construct.

### 9.1. FIRST

`FIRST(X)` is the set of terminals that can appear first in a string derived from symbol X. If X can derive the empty string, FIRST also contains epsilon.

Example:

```text
Statement -> VariableDecl | IfStatement | ExprStatement
VariableDecl -> "let" IDENTIFIER "=" Expression ";"
IfStatement -> "if" "(" Expression ")" Block
ExprStatement -> Expression ";"
```

`FIRST(VariableDecl)` contains `LET`; `FIRST(IfStatement)` contains `IF`. If `FIRST(ExprStatement)` can begin with `IDENTIFIER`, `NUMBER`, `STRING`, `(`, or unary operators, the parser can use the current token to choose the branch.

### 9.2. FOLLOW

`FOLLOW(A)` is the set of terminals that can appear immediately after an occurrence of nonterminal A in a valid derivation. FOLLOW helps decide when a nullable construct or repetition list has ended.

For example, in:

```text
Block -> "{" Statement* "}"
```

the parser keeps reading `Statement`s until encountering `RIGHT_BRACE` or an unexpected EOF. `RIGHT_BRACE` is the token marking the end of the statement list in the block.

### 9.3. LL(1) branch selection condition

For alternatives `A -> alpha | beta`, an LL(1) parser must be able to distinguish branches using a single lookahead token. Intuitively, the FIRST sets of the branches must not conflict; if a branch can derive epsilon, FOLLOW of A also participates in the decision.

If the choice sets conflict, the grammar may require left factoring, left-recursion elimination, or more lookahead. Not every grammar can become LL(1) without changing its form or restricting its syntax.

## 10. Building the AST During Parsing

A recursive descent parser typically creates an AST node when a function finishes parsing a construct. This lets the parser simultaneously validate syntax and build the representation for semantic analysis steps.

Example expression nodes:

```text
Expr
├── NumberLiteral(value)
├── StringLiteral(value)
├── Identifier(name)
├── Unary(operator, operand)
├── Binary(left, operator, right)
└── Call(callee, arguments)
```

The addition parser can create `Binary` like this:

```text
parseTerm():
    expr = parseFactor()
    while match(PLUS, MINUS):
        op = previous()
        right = parseFactor()
        expr = Binary(expr, op, right)
    return expr
```

The AST stores necessary semantic structure; details such as whitespace may be omitted. If a formatter or IDE must preserve the original text, the parser can retain source spans or maintain a CST/token stream alongside it.

### 10.1. Attaching source locations

Each token usually carries a source span with file, offset, line, and column. When creating a node, the parser can combine the spans of the first and last tokens so the node knows which slice of source code it came from.

This information helps diagnostics point to the exact erroneous expression, helps IDEs highlight text ranges, and helps refactoring tools link nodes back to source code.

With Unicode, byte offsets, code units, and display columns can differ. Lexer, parser, and editor must agree on how positions are represented.

## 11. A More Complete Expression Parser Example

Suppose a DSL supports numbers, names, parentheses, unary operators, multiplication/division, and addition/subtraction. Grammar:

```text
Expression -> Term
Term       -> Factor (("+" | "-") Factor)*
Factor     -> Unary (("*" | "/") Unary)*
Unary      -> ("-" | "!") Unary | Primary
Primary    -> NUMBER | IDENTIFIER | "(" Expression ")"
```

Pseudocode:

```text
parseExpression():
    return parseTerm()

parseTerm():
    expr = parseFactor()
    while match(PLUS, MINUS):
        operator = previous()
        right = parseFactor()
        expr = Binary(expr, operator, right)
    return expr

parseFactor():
    expr = parseUnary()
    while match(STAR, SLASH):
        operator = previous()
        right = parseUnary()
        expr = Binary(expr, operator, right)
    return expr

parseUnary():
    if match(MINUS, BANG):
        operator = previous()
        operand = parseUnary()
        return Unary(operator, operand)
    return parsePrimary()

parsePrimary():
    if match(NUMBER):
        return NumberLiteral(previous().value)
    if match(IDENTIFIER):
        return Identifier(previous().text)
    if match(LEFT_PAREN):
        expr = parseExpression()
        consume(RIGHT_PAREN, "Expected )")
        return expr
    raise ParseError("Expected expression", peek().span)
```

For the expression `-2 + 3 * (4 - 1)`, the parser builds a tree with unary minus on the left branch of addition, multiplication on the right branch, and the parenthesized expression parsed independently. The tree accurately reflects the precedence specified by the grammar.

## 12. Recursion and Depth Limits

Recursive descent uses the call stack of the implementation language. Deeply nested structures can generate many recursive calls:

```text
((((((((value))))))))
```

Or long unary chains:

```text
!!!!!!!!!!!!!!!!enabled
```

With excessively deep inputs, the parser can overflow the stack. DSLs accepting untrusted source code should consider depth limits, converting certain recursive loops into regular loops, or using an explicit stack.

Not every nested structure requires recursion. Lists of statements, parameters, or left-associative operators can usually be handled iteratively. Recursion fits naturally with nested constructs like parentheses, blocks, or expression trees.

## 13. Syntax Error Handling and Recovery

The parser needs to detect errors and give clear enough messages for users to fix them. A parser that stops at the first error may suffice for a simple compiler, but IDEs usually need to continue parsing to display multiple errors in a single file pass.

### 13.1. Reporting errors at the expected point

DSL example:

```text
let total price * quantity;
```

The parser is waiting for `=` after the variable name but encounters `price`. A diagnostic can be:

```text
Expected "=" after variable name "total".
Found identifier "price" at line 1, column 11.
```

Messages should state the expected token, actual token, and position. Avoid generic errors like "invalid syntax" whenever context can be provided.

### 13.2. Panic-mode synchronization

A common recovery technique is skipping tokens until encountering a synchronization token such as a semicolon, block closer, or keyword starting the next declaration.

Example:

```text
synchronize():
    advance()
    while not isAtEnd():
        if previous().kind == SEMICOLON:
            return
        if peek().kind in {LET, IF, RULE, ENTITY} :
            return
        advance()
```

The idea is to skip the likely damaged portion until reaching a boundary where the parser can resume. The synchronization token set must match the DSL grammar; too broad a set can skip valid constructs, while too narrow a set can make the parser resume at the wrong position.

### 13.3. Error nodes

An IDE-oriented parser can create `ErrorExpression` or `ErrorStatement` nodes to preserve the remaining structure. Subsequent stages must know how to handle error nodes and avoid generating a cascade of noisy secondary errors.

### 13.4. Do not mask syntax errors with default values

Do not automatically invent a default value for a missing required token if doing so alters the program's meaning. For example, a missing expression after `=` should not silently become `0`. You can create an error node to continue parsing, while keeping the error state explicit.

## 14. Recursive Descent with Backtracking

In some grammars, the parser cannot decide on a branch immediately from the current token. One approach is saving the position, trying to parse a branch, and rewinding if it fails.

```text
tryAlternativeA():
    saved = current
    if parseAlternativeA succeeds:
        return result
    current = saved
    return parseAlternativeB()
```

Backtracking can help handle complex grammars, but note:

- The parser must fully restore state when a trial fails, not only the token position if symbol tables or diagnostics were also modified.
- Multiple branches sharing common prefixes can cause the same token segment to be parsed repeatedly.
- In the worst case, runtime can grow very rapidly.
- Diagnostics from failed trial branches must be managed so false errors are not reported when another branch succeeds.

For DSLs whose grammar is controlled by the design team, it is usually better to reduce backtracking via left factoring and clear lookahead rules.

### 14.1. Predictive recursive descent vs. backtracking parser

| Feature | Predictive recursive descent | Recursive descent with backtracking |
|---|---|---|
| Branch selection | Based on lookahead and prepared grammar | Tries branch and rewinds on failure |
| Grammar | Usually suitable LL(1) or LL(k) | Can handle some harder-to-predict grammars |
| Performance | Usually predictable, linear for suitable grammars | Can re-parse and increase cost |
| Implementation complexity | Requires normalizing grammar and clear selection tables | Requires managing state and errors during backtracking |
| Application | DSLs with intentionally designed syntax | Flexible or experimental grammars, with controlled backtracking |

## 15. Pratt Parsing and Precedence Climbing

When expressions have many operators, another way to implement a top-down parser is Pratt parsing or precedence climbing. They are often used alongside recursive descent style but organize expression parsing around operator precedence rather than creating a separate function for every precedence layer.

### 15.1. Precedence climbing idea

The parser takes a minimum precedence level. It parses the first operand, then keeps reading operators as long as the operator's precedence is high enough. The right operand is parsed with the corresponding precedence threshold to ensure proper grouping.

For example, with `2 + 3 * 4`, the parser handles `*` at higher precedence than `+`, so the tree remains `2 + (3 * 4)`.

### 15.2. Pratt parser

A Pratt parser uses handler functions for tokens in prefix and infix positions. For instance, `-` at the start of an expression can be a unary operator; `-` after an expression can be a binary subtraction operator.

| Position | Example | Role |
|---|---|---|
| Prefix | `-amount` | Parses unary operator |
| Infix | `a - b` | Parses binary subtraction |
| Call/postfix | `calculate(x)` | Calls function after callee expression |
| Member access | `order.total` | Accesses property after expression |

Pratt parsing is often concise when a DSL has many operators and postfix syntax. However, layered-precedence recursive descent remains an understandable and sufficient choice for many small or medium DSLs.

## 16. Parsing Lists and Delimiters

DSLs frequently have lists of parameters, properties, elements, or statements. Recursive descent processes them with a loop until encountering the closing delimiter.

Example grammar:

```text
Arguments -> Expression ("," Expression)* | epsilon
```

Parser:

```text
parseArguments():
    args = []
    if check(RIGHT_PAREN):
        return args
    args.append(parseExpression())
    while match(COMMA):
        args.append(parseExpression())
    return args
```

When parsing a function call, the parser can do:

```text
parseCall():
    consume(LEFT_PAREN, "Expected (")
    args = parseArguments()
    consume(RIGHT_PAREN, "Expected )")
    return Call(callee, args)
```

The grammar must decide whether trailing commas are permitted. If allowed, the parser needs to handle a comma right before `RIGHT_PAREN`; if not, that case must produce a diagnostic.

## 17. DSL-Specific Considerations When Building a Parser

### 17.1. Keywords and identifiers

The lexer typically classifies keywords like `entity`, `rule`, `when`, and `then` as distinct tokens. If the DSL allows using keywords as names in certain contexts, the grammar must state that explicitly or provide an identifier escaping mechanism.

### 17.2. Declaration syntax vs. expression syntax

A DSL may allow a name at the start of a statement to begin either a declaration or an expression. If both constructs share a prefix, the parser needs lookahead or grammar factoring to avoid choosing incorrectly.

### 17.3. Data types and generics

Types like `List<Order>` contain `<` and `>`, which are also used as comparison operators. The parser may need context or grammar rules to distinguish these tokens in type declarations versus expressions.

### 17.4. Context-specific constructs

Some DSLs have syntax valid only inside `rule`, `workflow`, or `entity`. The parser can recognize the syntactic construct first, while the semantic analyzer validates proper context usage. Avoid stuffing excessive domain rules into the parser if they belong to semantic validation.

### 17.5. Unicode and source locations

The lexer must decode text before the parser receives tokens. Token source spans should be preserved so the parser reports errors at the right positions, especially with multi-byte characters or characters outside the BMP. The parser should rely on token kinds rather than comparing raw byte sequences of the source file directly.

## 18. Complexity and Performance

With predictive recursive descent and a suitable grammar, each token is usually consumed a constant number of times. Parsing time is typically O(n) in the number of tokens. Memory depends on the constructed AST and recursive call depth.

Affecting factors:

- Number of input tokens.
- Depth of nested constructs.
- Amount of lookahead required.
- Backtracking and number of retried branches.
- Cost of creating AST nodes and maintaining source spans.
- Error handling and recovery approach.

With deeply nested input, stack depth can grow with syntactic depth. With backtracking, runtime can grow substantially in worst-case scenarios. If the DSL handles large files or untrusted input, limit size and depth, and avoid grammars with many ambiguous branches.

## 19. Workflow for Developing a Recursive Descent Parser

A practical workflow may include:

1. Identify the DSL constructs to support and write a grammar for them.
2. Distinguish terminals, nonterminals, tokens, and the start symbol.
3. Check the grammar for left recursion or common prefixes that hinder branch selection.
4. Eliminate left recursion and apply left factoring where needed.
5. Define precedence, associativity, and lookahead for expressions.
6. Write parser functions for each group of nonterminals.
7. Build AST nodes at points where constructs complete.
8. Preserve source spans for diagnostics and IDEs.
9. Define how errors are detected and synchronized to continue parsing.
10. Connect the parser to semantic analysis and type checking.

You do not have to force every grammar into LL(1) at all costs. The goal is to choose a grammar that is easy to understand, deterministic in behavior, and suited to the implementation. If the grammar calls for a parser generator or another technique, consider that rather than forcing recursive descent.

## 20. Conclusion

Recursive descent is a top-down technique in which parser functions correspond to grammar rules and call each other to analyze nested structures. It fits many DSLs because it is readable, easy to control, and can build ASTs directly during parsing.

For the parser to work correctly, the grammar must be properly designed: handle left recursion, factor common prefixes, and specify lookahead, precedence, and associativity. Helper functions like `peek`, `match`, and `consume` keep token management consistent; source spans and error recovery strategies make the parser friendlier for users.

For DSLs with moderate syntax, recursive descent is often a balanced choice between simplicity and extensibility. When expressions involve many operators, it can be combined with precedence climbing or Pratt parsing. What matters is that the grammar and semantics are clear so the same token sequence always produces the syntactic structure the author expects.
