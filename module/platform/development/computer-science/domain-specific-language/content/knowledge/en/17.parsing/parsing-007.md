# Handling Lookahead

## 1. What Is Lookahead?

In parsing a Domain-Specific Language (DSL), **lookahead** is the technique of inspecting one or more upcoming tokens to decide which production, processing branch, or action the parser should apply.

Parsers typically read tokens from left to right. When encountering a point with multiple possible parses, the parser needs additional information to pick the right direction. Instead of consuming tokens immediately, the parser observes upcoming tokens and then makes a decision.

For example, a DSL has two statements:

~~~text
let customer = load_customer(10)
print(customer.name)
~~~

The parser can recognize a statement beginning with the keyword `let` as a variable declaration, and a statement beginning with `print` as an action call. However, if the grammar permits an identifier to be either a variable name or a rule/function name, the parser may need to inspect the next token to tell them apart.

Example:

~~~text
customer = load_customer(10)
customer(name)
~~~

After reading the identifier `customer`:

- If the next token is an equals sign, the parser may be reading an assignment.
- If the next token is an opening parenthesis, the parser may be reading a function call.

The next token serves as lookahead, helping the parser choose a branch without arbitrary guessing.

Lookahead does not necessarily mean just one token. A parser may look ahead by one token (LL(1)), two tokens (LL(2)), `k` tokens (LL(k)), or use another strategy such as backtracking, semantic predicates, or precedence-based expression parsing.

## 2. Lookahead in the Lexer and Parser

Lookahead can occur at two distinct layers.

### 2.1 Lookahead in the lexer

The lexer reads input characters and groups them into tokens. It may need to inspect upcoming characters to decide which token is being formed.

Example:

~~~text
>
>=
>>
>>=
~~~

Upon encountering `>`, the lexer cannot immediately conclude whether the token is `GREATER`, `GREATER_EQUAL`, `SHIFT_RIGHT`, or `SHIFT_RIGHT_ASSIGN`. It must inspect the following characters.

Another example:

~~~text
/
//
/*
~~~

The `/` character can start a division operator, a single-line comment, or a multi-line comment. The lexer needs lookahead to distinguish them.

### 2.2 Lookahead in the parser

The parser receives tokens already produced by the lexer. It inspects upcoming tokens to choose a production.

Example:

~~~text
statement
    : variableDeclaration
    | expressionStatement
    ;
~~~

If both productions can begin with an identifier, the parser needs to inspect more tokens or use a different grammar rule to distinguish them.

### 2.3 The two layers do not replace each other

Lexer lookahead answers the question: which token does this sequence of characters form?

Parser lookahead answers the question: which syntactic construct does this sequence of tokens belong to?

If the lexer produces wrong tokens, the parser may never recover the original intent. Conversely, the lexer may produce completely accurate tokens while the parser still needs lookahead to choose a production.

## 3. Token Streams and Lookahead Operations

To support lookahead, a parser typically reads tokens via a token stream capable of:

- Viewing the current token or the *k*-th upcoming token.
- Consuming the current token and advancing to the next token.
- Checking whether a token has an expected kind.
- Retaining already-read tokens so they can be inspected ahead without losing data.
- Recognizing EOF when input is exhausted.

A conceptual interface:

~~~java
interface TokenStream {
    Token lookahead(int k);
    Token consume();
    boolean match(TokenType type);
    Token expect(TokenType type);
}
~~~

A common convention is that `lookahead(1)` returns the current unconsumed token, `lookahead(2)` returns the next token, and so on. Document clearly whether indexing is 1-based or 0-based to avoid off-by-one bugs.

### 3.1 Lookahead does not consume tokens

Suppose the token stream is:

~~~text
IDENTIFIER  LPAREN  NUMBER  RPAREN  EOF
~~~

If the parser is positioned at `IDENTIFIER`:

| Call | Result | Read position |
|---|---|---|
| `lookahead(1)` | `IDENTIFIER` | Unchanged |
| `lookahead(2)` | `LPAREN` | Unchanged |
| `lookahead(3)` | `NUMBER` | Unchanged |
| `consume()` | `IDENTIFIER` | Advances to `LPAREN` |

Lookahead only observes. Only `consume` advances the read position.

### 3.2 EOF is also a token

The parser needs to know when the input ends. EOF helps distinguish:

- A complete construct ending cleanly.
- A construct missing tokens.
- An extra token appearing after the main construct.

For example, after parsing a top-level expression, the parser typically requires EOF to ensure the entire source was consumed:

~~~text
program -> expression EOF
~~~

Without checking EOF, the parser could accept a valid prefix and ignore trailing text.

## 4. Lookahead and LL(k) Notation

The notation LL(k) describes a class of parsers:

- First L: reads input Left-to-right.
- Second L: constructs a Leftmost derivation.
- `k`: maximum number of lookahead tokens needed to select a production.

Examples:

- LL(1) only needs to inspect one upcoming token.
- LL(2) may need to inspect two tokens.
- LL(k) uses a finite amount `k` of lookahead.

An LL(1) grammar allows the parser to choose a production based on the first lookahead token without backtracking.

### 4.1 Why is LL(1) popular?

LL(1) fits recursive descent and predictive parsers well because:

- Production decisions are simple.
- The parser can run in linear time with respect to token count.
- No need to try multiple branches and backtrack.
- Error messages can tie directly to the expected token set.
- Parser code is usually readable and easy to control.

However, not every grammar is LL(1). Some grammars require left factoring, left-recursion elimination, or larger lookahead.

### 4.2 LL(1) does not mean the parser has only one function

LL(1) is a property of the grammar and parsing strategy, not the number of parser functions. An LL(1) parser can still have many functions for different nonterminals. The key condition is that every production decision can be made using a single lookahead token.

## 5. FIRST and FOLLOW Support Lookahead Decisions

To know whether a token can begin a production, we use the FIRST set. To know which tokens can appear after a nonterminal, we use the FOLLOW set.

### 5.1 The FIRST set

`FIRST(α)` is the set of terminals that can appear first in a string derived from `α`. If `α` can derive the empty string, `FIRST(α)` also contains epsilon.

Example:

~~~text
number -> NUMBER

primary -> NUMBER
         | IDENTIFIER
         | "(" expression ")"
~~~

We have:

~~~text
FIRST(number) = { NUMBER }
FIRST(primary) = { NUMBER, IDENTIFIER, LPAREN }
~~~

If a production starts with a terminal, that terminal belongs to the production's FIRST set. If it starts with a nonterminal, examine that nonterminal's FIRST set and continue if the nonterminal can derive epsilon.

### 5.2 Computing FIRST of a sequence

For a sequence `X1 X2 ... Xn`:

1. Add `FIRST(X1)` excluding epsilon.
2. If `X1` is nullable, continue inspecting `X2`.
3. Repeat until encountering a non-nullable symbol.
4. If all symbols are nullable, add epsilon.

Example:

~~~text
A -> B C D
B -> "b" | epsilon
C -> "c"
D -> "d"
~~~

Because `B` can be empty, `FIRST(A)` includes `"b"` and `FIRST(C)`, which is `"c"`. `C` is not nullable so `D` does not need to be inspected.

~~~text
FIRST(A) = { "b", "c" }
~~~

### 5.3 The FOLLOW set

`FOLLOW(A)` is the set of terminals that can appear immediately after nonterminal `A` in a valid sentential form. EOF usually belongs to FOLLOW of the start symbol.

Example:

~~~text
statement -> "print" expression ";"
program   -> statement*
~~~

In this case, a semicolon appears after `expression`, so `SEMICOLON` belongs to `FOLLOW(expression)`.

FOLLOW is vital when a nonterminal can derive epsilon. If the parser picks the epsilon branch, it needs to know whether the current token is valid immediately after the nonterminal.

### 5.4 Nullable

A nonterminal `A` is nullable if:

\[
A \Rightarrow^* \epsilon
\]

The nullable set can be computed by iterating over productions:

- If a production has an empty right-hand side, the left-hand nonterminal is nullable.
- If every symbol on a right-hand side is nullable, the left-hand nonterminal is also nullable.
- Repeat until no changes occur.

FIRST, FOLLOW, and nullable form the foundation for building an LL(1) predictive parsing table.

## 6. Conditions for an LL(1) Grammar

Consider a nonterminal `A` with two productions:

~~~text
A -> alpha
   | beta
~~~

For the parser to choose a branch using one lookahead token, the prediction sets of the two branches must be disjoint.

If neither branch is nullable, the basic condition is:

\[
FIRST(\alpha) \cap FIRST(\beta) = \varnothing
\]

If a branch can derive epsilon, `FOLLOW(A)` must also be considered. The prediction set of a production `A → α` is:

- `FIRST(α)` excluding epsilon.
- If `α` is nullable, add `FOLLOW(A)`.

Two productions of the same nonterminal must have pairwise disjoint prediction sets.

### 6.1 Example of an LL(1) grammar

~~~text
statement
    -> "let" IDENTIFIER "=" expression ";"
    | "print" expression ";"
~~~

The two branches have distinct initial tokens:

~~~text
FIRST(let-branch) = { LET }
FIRST(print-branch) = { PRINT }
~~~

The intersection of the two sets is empty, so the parser can choose a branch with just one token.

### 6.2 Example that is not LL(1)

~~~text
statement
    -> IDENTIFIER "=" expression ";"
    | IDENTIFIER "(" arguments? ")" ";"
~~~

Both branches begin with `IDENTIFIER`:

~~~text
FIRST(branch1) = { IDENTIFIER }
FIRST(branch2) = { IDENTIFIER }
~~~

With one lookahead token, the parser does not yet know whether the identifier will be followed by an equals sign or an opening parenthesis. This grammar is not LL(1) at that decision point.

You can use LL(2), left factoring, or a different grammar design.

## 7. LL(1) Predictive Parsing Tables

A predictive parsing table maps a `(nonterminal, lookahead token)` pair to the production to apply.

Example grammar:

~~~text
S -> "a" A
A -> "b" | epsilon
~~~

The sets:

~~~text
FIRST(S) = { "a" }
FIRST(A) = { "b", epsilon }
FOLLOW(A) = { EOF }
~~~

Table:

| Nonterminal | Lookahead `a` | Lookahead `b` | Lookahead `EOF` |
|---|---|---|---|
| `S` | `S → a A` | error | error |
| `A` | error | `A → b` | `A → epsilon` |

When the parser is processing `A`:

- If lookahead is `b`, choose `A → b`.
- If lookahead is `EOF`, choose `A → epsilon`.
- For any other token, report an error.

### 7.1 Table cell with multiple productions

If an LL(1) table cell receives multiple productions, the grammar has a predictive parsing conflict. That indicates one lookahead token is insufficient to decide under the current grammar.

Possible causes:

- Branches have intersecting FIRST sets.
- One branch is nullable and a token in FOLLOW also belongs to another branch's FIRST set.
- The grammar has a structure needing left factoring.
- The grammar is unsuitable for LL(1) and needs a different parser.

Do not automatically pick the first production in the list when a conflict arises. That turns an ambiguous or non-LL(1) grammar into behavior dependent on declaration order.

## 8. Lookahead in Recursive Descent

Recursive descent typically uses one function per nonterminal. Functions inspect the current token and pick a branch.

Example:

~~~text
statement
    -> "let" IDENTIFIER "=" expression ";"
    | "print" expression ";"
~~~

Java:

~~~java
Statement parseStatement() {
    if (check(TokenType.LET)) {
        return parseVariableDeclaration();
    }

    if (check(TokenType.PRINT)) {
        return parsePrintStatement();
    }

    throw error("Expected let or print");
}
~~~

Here, `check` only inspects the current token without consuming it. Each branch parse function consumes tokens using `expect` or `consume`.

### 8.1 One-token lookahead

Example distinguishing assignment from call:

~~~text
statement
    -> IDENTIFIER "=" expression ";"
    | IDENTIFIER "(" arguments? ")" ";"
~~~

The parser can inspect two tokens:

~~~java
Statement parseIdentifierStatement() {
    Token name = expect(TokenType.IDENTIFIER);

    if (match(TokenType.EQUAL)) {
        Expression value = parseExpression();
        expect(TokenType.SEMICOLON);
        return new Assignment(name, value);
    }

    if (match(TokenType.LPAREN)) {
        List<Expression> args = parseArgumentsAfterOpenParen();
        expect(TokenType.SEMICOLON);
        return new CallStatement(name, args);
    }

    throw error("Expected '=' or '(' after identifier");
}
~~~

In this example, the parser consumed the identifier first and then checked the next token. Essentially, the token after the identifier acts as lookahead at the decision point.

If you want to decide before consuming the identifier, you can use `lookahead(2)`:

~~~java
if (peek(1).type() == IDENTIFIER
        && peek(2).type() == EQUAL) {
    return parseAssignment();
}
~~~

Both approaches can be valid. Which to choose depends on parser design and how failures are recovered when a branch fails.

## 9. Implementing a Lookahead Token Stream in Java

A simple token stream can wrap a token list produced by the lexer:

~~~java
final class ListTokenStream {
    private final List<Token> tokens;
    private int position;

    ListTokenStream(List<Token> tokens) {
        this.tokens = List.copyOf(tokens);
    }

    Token lookahead(int k) {
        if (k < 1) {
            throw new IllegalArgumentException("k must be >= 1");
        }

        int index = position + k - 1;
        if (index >= tokens.size()) {
            return tokens.get(tokens.size() - 1);
        }
        return tokens.get(index);
    }

    Token current() {
        return lookahead(1);
    }

    Token consume() {
        Token token = current();
        if (token.type() != TokenType.EOF) {
            position++;
        }
        return token;
    }

    boolean match(TokenType type) {
        if (current().type() != type) {
            return false;
        }
        consume();
        return true;
    }

    Token expect(TokenType type) {
        Token token = current();
        if (token.type() != type) {
            throw new ParseException(
                "Expected " + type + " but found " + token.type(),
                token.span()
            );
        }
        return consume();
    }
}
~~~

The example assumes the lexer always appends an `EOF` token at the end of the list. Therefore, lookahead past the end of the stream still returns `EOF`. Not consuming `EOF` prevents the parser from stepping past the list.

In a real parser, ensure:

- The token list is non-empty.
- `EOF` is always present.
- Source spans are preserved for error reporting.
- The token stream is not shared concurrently by multiple parsers.
- Lookahead indices are validated.

### 9.1 Buffering instead of storing all tokens

For large files or streaming inputs, you do not have to keep every token in memory at once. You can use a ring buffer or queue:

1. If the buffer already holds at least `k` tokens, return the `k`-th token.
2. If not, request more tokens from the lexer.
3. Keep unconsumed tokens in the buffer.
4. On `consume`, drop the leading token and adjust positions.

If the parser needs to backtrack, the buffer must retain enough tokens until every branch that might need them has been decided.

## 10. *k*-Token Lookahead

One token is sometimes insufficient to distinguish two productions. LL(k) permits looking ahead up to `k` tokens.

Example:

~~~text
statement
    -> IDENTIFIER "." IDENTIFIER "=" expression ";"
    | IDENTIFIER "(" arguments? ")" ";"
~~~

After `IDENTIFIER`, the next token can be a dot or an opening parenthesis, so LL(2) suffices to separate the two branches.

Another example:

~~~text
declaration
    -> "type" IDENTIFIER "=" typeExpression ";"
    | "type" IDENTIFIER "{" fieldList "}"
~~~

After the `type` and identifier tokens:

- If the third token is an equals sign, this is a type alias.
- If the third token is an opening curly brace, this is a record declaration.

The parser can use `lookahead(3)` when positioned at the first token.

### 10.1 Finite lookahead and the bound *k*

LL(k) assumes there exists a finite `k` sufficient to distinguish productions at every decision point. Some grammars need `k` greater than 1; other grammars do not belong to any LL(k) class for any fixed `k`.

Increasing `k` does not always solve the problem. If two branches can start with an arbitrarily long identical token sequence before diverging, you must change the grammar or adopt another parser strategy.

### 10.2 Cost of large lookahead

Large lookahead can:

- Increase the number of tokens that must be buffered.
- Make decision code harder to read.
- Couple the parser tightly to grammar details.
- Make diagnostics struggle to locate where a construct started.
- Increase cost when scanning many tokens ahead before parsing.

Use the smallest amount of lookahead sufficient for the grammar to have clear decisions.

## 11. Left Factoring to Reduce Lookahead Demand

When multiple productions share a common prefix, you can factor the shared part out front and defer the decision until later.

Original grammar:

~~~text
statement
    -> IDENTIFIER "=" expression ";"
    | IDENTIFIER "(" arguments? ")" ";"
~~~

Both branches have prefix `IDENTIFIER`. Left factoring:

~~~text
statement
    -> IDENTIFIER statementTail

statementTail
    -> "=" expression ";"
    | "(" arguments? ")" ";"
~~~

After parsing the identifier, the parser only needs to inspect the next token:

- `EQUAL`: parse assignment tail.
- `LPAREN`: parse call tail.

Left factoring does not change the generated language when transformed correctly, though it changes the parse tree structure. The AST builder must be adjusted for the new grammar.

### 11.1 Example with statements sharing a keyword prefix

Grammar:

~~~text
statement
    -> "if" expression "then" statement
    | "if" expression "then" statement "else" statement
~~~

Both branches share a long common prefix. It can be factored:

~~~text
statement
    -> "if" expression "then" statement optionalElse

optionalElse
    -> "else" statement
    | epsilon
~~~

However, this case also involves the dangling else issue. You must specify whether `else` binds to the nearest `if` or follows another rule. Left factoring alone does not resolve every semantic or ambiguity issue.

## 12. Lookahead and Choosing Nullable Branches

When a production can derive epsilon, the parser must use FOLLOW to know when to choose the empty branch.

Example:

~~~text
arguments
    -> expression argumentsTail
    | epsilon

argumentsTail
    -> "," expression argumentsTail
    | epsilon
~~~

In the call:

~~~text
notify()
~~~

After the opening parenthesis, the next token is a closing parenthesis. If `RPAREN` belongs to `FOLLOW(arguments)`, the parser can pick `arguments → epsilon`.

In the call:

~~~text
notify("hello", 10)
~~~

The first token is a string literal, which belongs to `FIRST(expression)`, so the parser picks the branch with `expression`.

If the current token belongs to both `FIRST` of the non-empty branch and `FOLLOW` of the nullable nonterminal, the grammar can have an LL(1) conflict.

## 13. Backtracking: Trying a Branch and Rewinding

Another way to resolve branch selection is backtracking:

1. Save the current token position.
2. Try parsing the first branch.
3. If it succeeds, keep the result.
4. If it fails in a recoverable way, rewind to the saved position.
5. Try the next branch.

Conceptual example:

~~~java
Statement parseStatement() {
    int mark = tokens.mark();
    try {
        return parseVariableDeclaration();
    } catch (NoMatchException ex) {
        tokens.reset(mark);
    }

    return parseExpressionStatement();
}
~~~

This is pseudocode illustrating the backtracking mechanism. A real parser must distinguish "this branch does not match" from a serious syntax error after the branch has already been committed. If every error is caught and rewound, the parser can mask real errors and emit confusing messages.

### 13.1 Advantages

- Can keep the grammar close to its original specification.
- Useful when branches are hard to distinguish with small lookahead.
- Easy to implement for small grammars or experimental parsers.

### 13.2 Limitations

- Can re-parse the same slice multiple times.
- Some grammars cause runtime to grow sharply.
- Requires saving and restoring parser state.
- Diagnostics may reflect the last branch tried rather than the most meaningful error.
- Side effects in semantic actions may execute repeatedly.

If using backtracking, defer semantic actions until the branch is committed or ensure they can be rolled back.

## 14. PEG and Ordered Choice

Parsing Expression Grammar (PEG) uses ordered choice. Given two alternatives:

~~~text
A <- B / C
~~~

the parser tries `B` first. If `B` succeeds, `C` is never tried, even if `C` could also match. Branch order is part of the grammar's semantics.

This differs from standard CFG, where two productions are not implicitly prioritized by declaration order.

### 14.1 Example

~~~text
keyword <- "if" / identifier
~~~

If `identifier` can match the string `if`, placing the keyword `"if"` first ensures the keyword is recognized. If the order is reversed:

~~~text
keyword <- identifier / "if"
~~~

the `identifier` branch can match `if` first, making the keyword branch unreachable.

### 14.2 Positive and negative lookahead

PEGs typically include predicates:

- Positive lookahead: confirms an expression can match without consuming input.
- Negative lookahead: confirms an expression cannot match.

Illustrative example:

~~~text
identifier <- !reservedWord [a-zA-Z_] [a-zA-Z0-9_]*
~~~

The parser checks that the current text is not a reserved word before accepting it as an identifier. Exact syntax depends on the PEG implementation.

### 14.3 Packrat parsing

A packrat parser memoizes the parse result of a rule at an input position to avoid recomputing the same rule/position pair. With full memoization, many PEG parsers can run in linear time in input size, in exchange for potentially large memory overhead.

Packrat does not mean every form of lookahead is free. Rule count, input positions, semantic predicates, and implementation details significantly affect memory and performance.

## 15. Semantic Predicates and Context-Dependent Lookahead

Sometimes token lookahead alone is insufficient because the decision also depends on a symbol table, known types, or semantic state.

For instance, an identifier could be either a type name or a variable name:

~~~text
TypeName value
~~~

The parser may need to know whether `TypeName` has already been declared as a type. That is a semantically driven decision, not just inspecting the next token.

A semantic predicate is a Boolean condition used to enable or select a parse branch based on context.

Conceptual example:

~~~text
if isKnownType(lookaheadIdentifier):
    parseVariableDeclaration()
else:
    parseExpressionStatement()
~~~

Predicates must be designed carefully:

- Results must stay stable during parsing.
- They should not mutate program state as a side effect.
- It must be clear up to which stage the symbol table has been populated.
- If the parser backtracks, predicates must not corrupt state.
- Diagnostics must clearly indicate unresolved names or invalid branches.

A grammar that depends too heavily on semantic state can be hard to analyze independently and hard to use in editors. Prefer clear syntax whenever possible.

## 16. Lookahead in ANTLR

ANTLR generates parsers from grammars and manages token streams and lookahead decisions itself. ANTLR 4 uses adaptive prediction for many decisions rather than requiring authors to compute a fixed `k` for every point.

Example grammar:

~~~text
statement
    : LET IDENTIFIER EQUAL expression SEMI
    | PRINT expression SEMI
    ;
~~~

With two branches starting with distinct tokens, the parser can decide quickly from the current token.

Example with a common prefix:

~~~text
statement
    : IDENTIFIER EQUAL expression SEMI
    | IDENTIFIER LPAREN arguments? RPAREN SEMI
    ;
~~~

ANTLR can analyze the required lookahead based on the grammar. Still, the grammar must be designed so decisions are meaningful and not unexpectedly ambiguous.

### 16.1 Adaptive prediction

ANTLR 4 uses ATNs and DFAs for branch prediction. The parser can utilize dynamic lookahead information and cache prediction results for reuse when appropriate.

That does not mean the parser always reads the entire file before deciding. It inspects as much information as needed at the decision point and can apply different strategies depending on the situation.

### 16.2 Explicit lookahead and semantic predicates

In some grammars, authors can add predicates to constrain branches:

~~~text
{isTypeName(_input.LT(1).getText())}? IDENTIFIER
~~~

This is a conceptual example in ANTLR syntax; exact predicate syntax depends on the target language and grammar location. Do not use predicates to paper over an unclear grammar if it can be fixed by splitting rules or left factoring.

### 16.3 Debugging prediction

When the parser picks an unexpected branch:

- Inspect the token stream at the decision point.
- Identify which alternatives can match.
- Check FIRST/FOLLOW or common prefixes.
- See whether predicates are eliminating branches.
- Use the parser generator's diagnostic tools.
- Create a minimal input reproducing the decision.

Do not simply reorder alternatives and conclude the bug is fixed. Understand what the grammar is allowing.

## 17. Lookahead and Expression Precedence

Expression parsers often need to decide which layer an operator belongs to and where an operand ends.

Layered grammar:

~~~text
expression
    : term (("+" | "-") term)*
    ;

term
    : factor (("*" | "/") factor)*
    ;

factor
    : NUMBER
    | "(" expression ")"
    ;
~~~

Lookahead indicates whether the current token is an operator belonging to the layer being processed:

- In `expression`, `PLUS` or `MINUS` continues the loop.
- In `term`, `STAR` or `SLASH` continues the loop.
- Upon seeing `RPAREN`, `SEMI`, or `EOF` depending on context, the current layer finishes.

The parser does not need to look ahead by many tokens if the grammar is cleanly layered and terminating tokens are well defined.

### 17.1 Pratt parser

A Pratt parser uses binding power to decide whether the next operator should be absorbed into the current expression. It usually uses one token of lookahead on the current token to see if it is an infix or postfix operator.

This technique is useful when a DSL has many operators, precedence levels, and associativity rules. Instead of writing a grammar layer per precedence level, the parser consults a binding-power table.

### 17.2 Lookahead does not replace precedence

Knowing the next token is a multiplication sign does not automatically guarantee multiplication has higher precedence than addition. Precedence must be expressed in the grammar or the expression-parsing algorithm.

Lookahead helps pick the next step; precedence governs how expressions group.

## 18. Dangling Else and Lookahead

A famous case involving parser decisions is the dangling else:

~~~text
if a then
  if b then
    action1
  else
    action2
~~~

Which `if` does `else` belong to? Many languages bind `else` to the nearest `if` that does not yet have an `else`. This is a grammatical/precedence rule that must be specified clearly.

It can be resolved by:

- A grammar distinguishing matched and unmatched statements.
- Precedence rules of a parser generator.
- Block structures with explicit closing delimiters.

Inspecting the `ELSE` token alone is not enough if the grammar allows multiple bindings. Lookahead must work alongside grammar structure and priority rules.

## 19. Lookahead in Distinguishing Declarations and Expressions

A DSL may allow identifiers to begin both declarations and expressions.

Example:

~~~text
Customer customer
customer = load_customer(10)
~~~

If type names are not keywords, the parser needs to know whether `Customer` has already been registered as a type name, or check whether the upcoming token sequence has the shape of a declaration.

Strategies:

1. Use dedicated keywords like `let` or `type` to keep the grammar easily predictable.
2. Use multi-token lookahead if prefixes are sufficiently distinct.
3. Use a symbol table and semantic predicate if the decision genuinely depends on name kind.
4. Separate declarations and expressions into distinct syntactic regions.
5. Use a parser supporting backtracking if the grammar requires it.

Designing syntax with explicit keywords generally makes things easier to understand for the parser, IDE, and human readers alike.

## 20. Error Handling and Expected Tokens

Lookahead does not only help select branches; it also helps generate quality error messages.

When a parser is at a position, it can know the set of valid next tokens:

~~~text
After LET:
  expected IDENTIFIER

After IDENTIFIER in assignment:
  expected EQUAL

After expression:
  expected SEMICOLON
~~~

A message like:

~~~text
Expected ';' after expression, but found '}'
~~~

is typically far more helpful than:

~~~text
Syntax error
~~~

### 20.1 Expected set

In a predictive parser, the valid token set can be derived from FIRST and FOLLOW. If a production can derive epsilon, FOLLOW helps determine which tokens may terminate the nonterminal.

The parser can display a few user-friendly tokens instead of every internal token:

~~~text
Expected one of: identifier, number, '('
~~~

### 20.2 Error recovery

When encountering an error, the parser can:

- Stop immediately (fail-fast).
- Skip tokens up to a synchronization token.
- Insert missing tokens if they can be inferred safely.
- Skip extra tokens.
- Continue parsing subsequent sections to report multiple errors.

Synchronization tokens commonly include semicolons, closing block delimiters, or keywords starting new statements. Lookahead helps recognize points where the parser can resume.

### 20.3 Avoid overly broad recovery

If the parser skips too many tokens, the original error can trigger numerous false errors downstream. Choose synchronization sets based on grammar structure and preserve the source span of the first error.

## 21. Lookahead and Performance

Lookahead is usually cheap when the token stream is buffered, though actual cost depends on the implementation.

Factors:

- Number of tokens inspected ahead.
- Whether tokens are produced lazily or lexed upfront.
- Whether the buffer must retain tokens for backtracking.
- Whether semantic predicates invoke symbol tables or services.
- Whether the same input region is re-parsed.
- Whether memoization or caching is used.

### 21.1 Avoid unbounded lookahead

If the parser must scan to the end of an arbitrarily long structure before making a decision, reconsider the grammar. You can:

- Separate syntax with keywords or delimiters.
- Left factor branches.
- Choose a suitable parser strategy.
- Defer decisions to a semantic phase after parsing rather than deciding too early.

### 21.2 Token buffering

For an LL(k) parser, the buffer generally needs to hold at least `k` unconsumed tokens. With backtracking, the buffer may need to hold more because the parser must rewind to a marked position.

For streaming parsers, consider buffer limits and how to handle lookahead requesting data that has not arrived yet.

### 21.3 Measuring performance

Do not optimize by arbitrarily shrinking `k` if doing so breaks the grammar. Measure on representative DSL files and inspect:

- Lexing time.
- Parsing time.
- Number of tokens looked ahead.
- Number of backtracks.
- Number of predicate evaluations.
- Memory used by the token buffer and memoization.

## 22. Common Design Mistakes

### Looking at only one token when the grammar needs more

Two branches starting with the same token cannot be separated by LL(1) alone.

**Fix:** use appropriate lookahead, left factoring, or adjust the grammar.

### Increasing lookahead without understanding the conflict

Increasing `k` may merely hide a confusing grammar and make the parser depend on long prefixes.

**Fix:** compute FIRST/FOLLOW, identify common prefixes, and consider clearer syntax structure.

### Consuming tokens when intending only to inspect

If a check function accidentally consumes a token, subsequent parse functions will start at the wrong position.

**Fix:** keep `peek`/`lookahead` separate from `consume`; name APIs to reflect their effect.

### Backtracking without rolling back state

The parser rewinds tokens, yet the symbol table, AST builder, or semantic actions keep mutations from the failed branch.

**Fix:** defer side effects, use transactional parser state, or design pure predicates.

### Treating alternative order as unintended priority

In standard CFG, production order does not imply priority by default. In PEG, ordered choice has explicit semantics.

**Fix:** understand the parser model and declare precedence/priority explicitly.

### Omitting EOF checks

The parser may accept a valid prefix and ignore the rest of the input.

**Fix:** require EOF in the entry rule when parsing a complete document.

### Replacing grammar structure with semantic predicates

Complex predicates can couple the parser to symbol tables and hard-to-reproduce state.

**Fix:** use predicates only when decisions genuinely depend on semantics; prefer clear syntax and multi-phase analysis.

## 23. Workflow for Designing and Handling Lookahead

When a point in the grammar requires branch selection, you can follow these steps:

1. **List alternatives:** explicitly list the productions the parser can choose from.
2. **Identify common prefixes:** compare leading tokens of each branch.
3. **Compute FIRST:** find tokens that can begin each production.
4. **Compute nullable and FOLLOW:** handle epsilon branches properly.
5. **Check for conflicts:** see whether prediction sets intersect.
6. **Choose strategy:** LL(1), LL(k), left factoring, predicate, backtracking, or another parser.
7. **Separate peek and consume:** ensure inspecting tokens does not mutate position.
8. **Define EOF and synchronization points:** support termination and error recovery.
9. **Write decision tests:** use representative inputs for every branch and shared prefix.
10. **Measure when needed:** check buffers, backtracking, and predicates on large inputs.

A good grammar makes lookahead decisions easy to explain. If the parser author must add many special-case checks to guess intent, the grammar likely needs reorganization.

## 24. Comprehensive Example: DSL Statement Parser

Suppose a DSL has:

~~~text
let total = 100
print(total)
total = total + 10
~~~

Grammar:

~~~text
statement
    -> variableDeclaration
    | printStatement
    | assignment

variableDeclaration
    -> LET IDENTIFIER EQUAL expression SEMICOLON

printStatement
    -> PRINT LPAREN expression RPAREN SEMICOLON

assignment
    -> IDENTIFIER EQUAL expression SEMICOLON
~~~

### 24.1 Decision by leading token

| Lookahead(1) | Branch |
|---|---|
| `LET` | `variableDeclaration` |
| `PRINT` | `printStatement` |
| `IDENTIFIER` | inspect further |
| other token | syntax error |

### 24.2 Decision when the first token is an identifier

Inspect `lookahead(2)`:

| Lookahead(2) | Branch |
|---|---|
| `EQUAL` | `assignment` |
| `LPAREN` | could be expression/call statement if supported by grammar |
| other token | error under current grammar |

### 24.3 Illustrative parser

~~~java
Statement parseStatement() {
    return switch (tokens.current().type()) {
        case LET -> parseVariableDeclaration();
        case PRINT -> parsePrintStatement();
        case IDENTIFIER -> parseIdentifierStatement();
        default -> throw error("Expected a statement");
    };
}

Statement parseIdentifierStatement() {
    Token name = expect(TokenType.IDENTIFIER);

    if (match(TokenType.EQUAL)) {
        Expression value = parseExpression();
        expect(TokenType.SEMICOLON);
        return new Assignment(name, value);
    }

    if (match(TokenType.LPAREN)) {
        List<Expression> args = parseArgumentsAfterOpenParen();
        expect(TokenType.SEMICOLON);
        return new CallStatement(name, args);
    }

    throw error("Expected '=' or '(' after identifier");
}
~~~

In the grammar above, the assignment branch is explicitly specified. If the DSL does not have call statements, the parser should not silently accept `LPAREN` just because that token appears. Valid tokens must reflect the published grammar.

## 25. Self-Check Questions

1. What is lookahead and how does it differ from `consume`?
2. Distinguish lookahead in the lexer from lookahead in the parser.
3. What characteristics does LL(k) notation express?
4. How are FIRST, FOLLOW, and nullable used to construct predictive decisions?
5. What is the basic condition for two productions to be selectable by LL(1)?
6. When a branch is nullable, why must FOLLOW be examined?
7. How does left factoring reduce lookahead conflicts?
8. What are the advantages and costs of backtracking?
9. How does PEG ordered choice differ from CFG alternatives?
10. When are semantic predicates useful?
11. Why should a parser require EOF in the entry rule?
12. How does lookahead support error recovery and expected-token diagnostics?
13. When should you use LL(k), and when should you change the grammar?
14. Why can precedence not be determined solely by inspecting the next token?

Lookahead is the mechanism that enables a parser to make informed decisions at points in the grammar with multiple choices. When combined with a clear token stream, FIRST/FOLLOW, a well-suited grammar, and a consistent error-handling strategy, a DSL parser can be both accurately predictive and easy to maintain.
