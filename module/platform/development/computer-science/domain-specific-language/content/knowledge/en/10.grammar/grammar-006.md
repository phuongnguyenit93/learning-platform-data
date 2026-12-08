# Lookahead

In parsing a Domain-Specific Language (DSL), **lookahead** is the technique of inspecting one or more upcoming tokens to decide how the parser should handle the current construct. A parser often needs to know the upcoming token before choosing a grammar rule, yet inspecting it does not necessarily consume that token.

Lookahead helps a parser distinguish alternatives that share a common prefix, build predictive parsers, handle conditional syntax, and produce more accurate error messages. It is a key concept in LL parsers, LR parsers, recursive descent parsers, and some PEG systems.

For example, a DSL might allow both an assignment and an action call to start with an identifier:

~~~text
status = "PAID";
status("PAID");
~~~

After reading the token `status`, the parser cannot yet tell whether the statement is an assignment or a call. It needs to look at the next token: `=` indicates an assignment, whereas `(` indicates a call. The token inspected ahead is the lookahead.

## 1. What Is Lookahead?

Lookahead is information about tokens or characters ahead of the parser's current position. The parser uses that information to choose an action, such as:

- Selecting a production in the grammar.
- Choosing between two statement forms with a common prefix.
- Deciding whether to continue reading a construct or end the current construct.
- Determining whether the current token can mark the end of an expression.
- Detecting invalid syntax early.

Two operations must be distinguished:

- **Peek:** reading the type or value of an upcoming token without advancing the read position.
- **Consume/Advance:** taking that token as part of the construct being parsed and moving to the next token.

For example, the parser is positioned before the `=` token. It can call peek to check whether this token is an assignment operator. Only if true does the parser call match or expect to consume the token.

A simple token sequence:

~~~text
IDENTIFIER("status")  EQUALS  STRING("PAID")  SEMICOLON  EOF
          ^
     current position
~~~

After consuming IDENTIFIER, the parser can look ahead at the EQUALS token. The lookahead is EQUALS, yet the token remains in the input until the parser consumes it.

Lookahead is usually discussed at the token level after the lexer has converted text into tokens. However, a lexer can also use lookahead at the character level to determine token boundaries. The two cases are related but belong to different stages.

## 2. Why Do Parsers Need Lookahead?

A grammar often allows multiple choices at one position. If choices start with different tokens, the parser can decide immediately from the current token. But if they share a common prefix, the parser needs to look further ahead.

### 2.1. Distinguishing Statements with a Common Prefix

Consider a simple DSL with two statement types:

~~~text
Assignment  = Identifier, "=", Expression, ";" ;
ActionCall  = Identifier, "(", Arguments, ")", ";" ;
Statement   = Assignment | ActionCall ;
~~~

Both productions start with Identifier. When the parser encounters `status`, looking only at the current token is not enough to choose Assignment or ActionCall.

Two examples:

~~~text
status = "PAID";
status("PAID");
~~~

The parser needs to look at the next token:

| Token After Identifier | Interpretation |
| --- | --- |
| `=` | Starts an assignment |
| `(` | Starts an action call |
| `;` or another token | Does not match either statement form; can report an error |

Lookahead supplies the information needed to make the decision without speculatively executing both branches.

### 2.2. Determining Where a Construct Ends

Lookahead also helps the parser know when a list or expression has ended.

Example:

~~~text
createOrder(customerId, quantity, "VND");
~~~

When parsing the argument list, a comma indicates another argument follows; a closing parenthesis indicates the list has ended. The parser inspects the next token to decide whether to continue reading expressions or finish the list.

Similarly, in:

~~~text
where active == true and country == "VN";
~~~

The parser needs to recognize logical operators and the statement terminator to build the expression according to the grammar.

### 2.3. Selecting Constructs Without Misconsuming Tokens

Lookahead lets the parser inspect a token ahead while leaving that token intact for the next parsing step. This is critical at boundaries between productions.

For instance, after parsing an expression, the parser may see a `)` token indicating the expression has ended. The `)` belongs to the outer function call or grouped expression, so the expression parser should not consume it if the grammar specifies the outer caller is responsible for it.

## 3. Lookahead at the Lexer and Parser Levels

The term lookahead can be used at multiple layers. Distinguish them clearly to avoid confusion.

### 3.1. Lookahead in the Lexer

The lexer reads characters and decides which token to produce. When multiple tokens share a prefix, the lexer may inspect additional characters.

For example, a DSL supports the operators:

- `=`: assignment.
- `==`: equality comparison.
- `>`: greater than.
- `>=`: greater than or equal to.

When reading `=`, the lexer needs to inspect the next character:

| Current Character | Next Character | Token |
| --- | --- | --- |
| `=` | `=` | `==` |
| `=` | Other than `=` or end of input | `=` |
| `>` | `=` | `>=` |
| `>` | Other than `=` or end of input | `>` |

Lexers typically apply the maximal munch rule: select the longest valid token at the current position. Thus, `>=` must be recognized as a single token rather than `>` followed by `=`.

This is character-level lookahead. The lexer does not yet know statement structure; it only decides how to split character streams into tokens.

### 3.2. Lookahead in the Parser

The parser operates on the token stream produced by the lexer. It looks at upcoming tokens to select a production or decide the end of a construct.

For example, the lexer has produced:

~~~text
IDENTIFIER  LEFT_PAREN  STRING  RIGHT_PAREN  SEMICOLON
~~~

The parser can look at LEFT_PAREN after the identifier to identify this as a function or action call.

This is token-level lookahead. The parser uses the grammar to understand relationships among tokens and build the syntax tree.

### 3.3. Semantic Lookahead

Some DSLs have syntax that depends on previously declared information. In such cases, the parser or a post-parse step may need to consult a symbol table to determine the meaning of a name.

For example, in a data-type DSL:

~~~text
type Money
value: Money
~~~

If the syntax allows the same form of name to appear in multiple roles, distinguishing them may require knowing whether `Money` has been declared as a type.

This is usually a semantic check or semantic predicate, not pure syntactic lookahead. A parser can use symbol-table information to decide in certain designs, though doing so makes the grammar context-sensitive and must be designed explicitly.

## 4. Lookahead k and Parsing Strategies

The notation lookahead k (k-token lookahead) refers to a parser's ability to inspect up to k tokens ahead to make a decision. The value k indicates how much upcoming input is examined.

### 4.1. Lookahead 1 (LL(1))

LL(1) is a left-to-right predictive parser form:

- First L: reads input Left-to-right.
- Second L: builds a Leftmost derivation.
- Number 1: uses one token of lookahead to select a production.

With LL(1), the parser selects a production based on the current nonterminal and the next lookahead token. If the grammar is designed appropriately, the parser does not need to try multiple branches or backtrack.

Example:

~~~text
Statement = "print", Expression, ";"
          | "delete", Identifier, ";" ;
~~~

If the lookahead is `print`, the parser selects the first production. If the lookahead is `delete`, the parser selects the second production. Their leading token sets are disjoint, so a decision can be made with one token.

### 4.2. Lookahead k Greater Than 1

There are grammars where one token is insufficient to distinguish alternatives. The parser may need to look multiple tokens ahead.

Hypothetical example:

~~~text
Declaration = "type", Identifier, "{", ...
             | "type", Identifier, "=", TypeName, ";" ;
~~~

Both forms start with `type Identifier`. After the Identifier token, the parser must look further:

- `{` indicates a block-style declaration.
- `=` indicates a type alias declaration.

A parser can inspect multiple tokens to distinguish them. However, simply increasing k does not solve every problem. Some grammars cannot be parsed predictively with any finite k in the standard LL(k) model; in such cases, the grammar must be transformed or a different parsing technique used.

### 4.3. Lookahead Does Not Mean Reading the Whole Program Ahead

Lookahead k only bounds the number of tokens inspected to make a specific decision. The parser still processes input incrementally and can maintain a small token buffer.

In practice, the lexer usually produces tokens on demand when requested by the parser. The parser can request additional tokens to fill its lookahead buffer without loading the entire DSL file into memory if the architecture supports streaming.

## 5. FIRST and FOLLOW in LL(1) Parsers

FIRST and FOLLOW are two important sets used to determine whether an LL(1) parser can use one lookahead token to select a production.

### 5.1. The FIRST Set

FIRST(X) is the set of tokens that can appear first in any string derived from symbol X.

If X can derive the empty string (epsilon), then epsilon also belongs to FIRST(X).

Example:

~~~text
Expression = Number | Identifier ;
~~~

Then:

~~~text
FIRST(Expression) = { NUMBER, IDENTIFIER }
~~~

With:

~~~text
OptionalSign = "+" | "-" | ε ;
~~~

we have:

~~~text
FIRST(OptionalSign) = { PLUS, MINUS, ε }
~~~

If a production has the form `A -> X Y`, inspect FIRST(X); if X can derive epsilon, continue inspecting FIRST(Y), and so on until encountering a non-nullable symbol or reaching the end of the production.

### 5.2. The FOLLOW Set

FOLLOW(A) is the set of tokens that can appear immediately after nonterminal A in a valid derivation. The end-of-input symbol EOF is normally included in FOLLOW of the start symbol.

Example:

~~~text
Call = Identifier, "(", Arguments, ")" ;
Statement = Call, ";" ;
~~~

The `;` token can appear immediately after Call, so SEMICOLON belongs to FOLLOW(Call).

FOLLOW is especially useful when a nonterminal can derive epsilon. The parser needs to know which tokens allow skipping the optional part and continuing with the following construct.

### 5.3. Production Selection Rules

For a production:

~~~text
A -> α
~~~

An LL(1) parser can select the production based on these rules:

1. For each token in FIRST(α) except epsilon, place the production in the corresponding entry of A's parsing table.
2. If epsilon is in FIRST(α), place the production in the entries corresponding to each token in FOLLOW(A).
3. If two different productions need to be placed in the same cell, the grammar has an LL(1) conflict at that position.

In other words, alternatives for the same nonterminal must have disjoint prediction sets. Otherwise, one lookahead token is insufficient to uniquely select a production.

### 5.4. Predictive Table Example

Consider the grammar:

~~~text
Statement -> "print" Expression ";"
           | "delete" Identifier ";"
~~~

The FIRST sets:

~~~text
FIRST("print" Expression ";") = { PRINT }
FIRST("delete" Identifier ";") = { DELETE }
~~~

Simplified predictive table:

| Nonterminal | Lookahead PRINT | Lookahead DELETE |
| --- | --- | --- |
| Statement | Select print production | Select delete production |

Because PRINT and DELETE are distinct, the parser can decide with one token.

For a production with epsilon, the table also needs columns corresponding to FOLLOW of the nonterminal. If two productions conflict in the same cell, revisit the grammar or choose a stronger parser.

## 6. Using Lookahead to Handle Common Prefixes

A common issue is two productions sharing a prefix. **Left factoring** extracts the common prefix into a separate production so the parser defers the decision until sufficient lookahead is available.

### 6.1. Initial Grammar

Consider a DSL with assignments and action calls:

~~~text
Statement -> Identifier "=" Expression ";"
           | Identifier "(" Arguments? ")" ";"
~~~

Both productions start with Identifier. The LL(1) table will have a conflict because FIRST of both branches contains IDENTIFIER.

The parser cannot select a branch immediately upon seeing the first identifier.

### 6.2. Grammar After Left Factoring

Factor out the common part:

~~~text
Statement -> Identifier StatementTail ;

StatementTail -> "=" Expression
               | "(" Arguments? ")" ;
~~~

After consuming Identifier, the parser inspects the next token:

| Lookahead | Production Selected |
| --- | --- |
| `=` | Parse the right-hand side of an assignment |
| `(` | Parse the argument list of a call |
| Other token | Report syntax error |

The new grammar allows the parser to defer the decision until the point where the two alternatives diverge. If the distinguishing branches still share a prefix, further left factoring or more lookahead may be required.

### 6.3. Recursive Descent Parser Code Example

A simple parser can use a peek helper to inspect the current token:

~~~java
Statement parseStatement() {
    Token name = expect(IDENTIFIER);

    if (check(EQUALS)) {
        advance();
        Expression value = parseExpression();
        expect(SEMICOLON);
        return new Assignment(name, value);
    }

    if (check(LEFT_PAREN)) {
        advance();
        List<Expression> args = parseArguments();
        expect(RIGHT_PAREN);
        expect(SEMICOLON);
        return new ActionCall(name, args);
    }

    throw error(peek(), "Expected '=' or '(' after identifier");
}
~~~

In this example:

- `expect(IDENTIFIER)` consumes the leading identifier.
- `check(EQUALS)` inspects the current token without consuming it.
- If it is an assignment, `advance()` consumes the equals sign.
- If it is a call, the parser consumes the opening parenthesis and parses the arguments.
- If neither alternative matches, the parser reports an error at the currently inspected token.

This is an illustrative example of parser organization. A production parser needs to clearly define the behavior of check, advance, expect, source-location tracking, and error types.

## 7. Lookahead in Recursive Descent Parsers

A recursive descent parser is usually built from functions corresponding to nonterminals or syntactic constructs. Each function reads tokens and calls other functions to parse subcomponents.

Lookahead is typically implemented with a peek function:

~~~java
Token peek() {
    return tokens.get(position);
}

Token advance() {
    if (!isAtEnd()) {
        position++;
    }
    return previous();
}

boolean check(TokenType type) {
    return !isAtEnd() && peek().type() == type;
}

boolean match(TokenType... types) {
    for (TokenType type : types) {
        if (check(type)) {
            advance();
            return true;
        }
    }
    return false;
}
~~~

In this implementation:

- peek() returns the token at the current position.
- advance() consumes the current token and advances the position.
- check() only checks the token type without consuming.
- match() checks one or more token types and consumes if matched.

A parser can use match to select among statements:

~~~java
Statement parseStatement() {
    if (match(PRINT)) {
        return parsePrintStatement();
    }

    if (match(DELETE)) {
        return parseDeleteStatement();
    }

    if (check(IDENTIFIER)) {
        return parseIdentifierStatement();
    }

    throw error(peek(), "Expected a statement");
}
~~~

When two constructs both begin with IDENTIFIER, parseIdentifierStatement continues using lookahead to distinguish them. This keeps parser functions short and focused on individual constructs.

### 7.1. Multi-Token Lookahead

If looking multiple tokens ahead is needed, the parser can provide a peek(k) function:

~~~java
Token peek(int distance) {
    int index = position + distance;
    if (index >= tokens.size()) {
        return tokens.get(tokens.size() - 1); // EOF
    }
    return tokens.get(index);
}
~~~

Here, peek(0) is the current token and peek(1) is the next token. The parser can use multiple tokens to recognize a syntactic pattern.

However, limit the required lookahead and manage the EOF token cleanly. Do not let parser functions access the token array arbitrarily, as that easily leads to out-of-bounds bugs or inconsistent end-of-input handling.

## 8. Lookahead in LR Parsers

LL is not the only strategy that uses lookahead. LR parsers (Left-to-right, Rightmost derivation in reverse) also use lookahead, though in a different way.

An LR parser typically uses an ACTION/GOTO table and parser states to decide:

- **Shift:** push the current token onto the stack and read the next token.
- **Reduce:** apply a production to replace the right-hand side with the corresponding nonterminal.
- **Accept:** accept the input.
- **Error:** report an error.

In an LR(1) parser, an item can be written as:

~~~text
[A -> α ·, a]
~~~

Meaning:

- A -> α is a production.
- The dot marks how far the parser has recognized within the production.
- a is the next input token that, in this context, permits the parser to reduce using production A -> α.

When the parser has recognized the right-hand side of a production, lookahead helps decide whether reducing is allowed on the next token. This enables LR to handle many grammars that LL(1) parsers cannot handle directly, including many left-recursive grammars.

For example, the expression grammar:

~~~text
Expression -> Expression "+" Term
            | Term
~~~

has left recursion. A direct recursive descent parser might call Expression immediately while parsing Expression and enter infinite recursion. An LR parser can handle this form of left recursion with appropriate shift/reduce actions.

LR has several variants:

- **LR(0):** items do not carry lookahead tokens; in a state with a completed item, the reduce action is not restricted by a specific following token.
- **SLR(1):** uses FOLLOW to assist reduce decisions.
- **LALR(1):** merges certain LR states with matching cores to shrink table size.
- **Canonical LR(1):** retains finer-grained lookahead information per item.

These variants differ in power, table size, and implementation complexity. When building a DSL, it is usually best to use an appropriate parser generator rather than hand-coding LR tables if the grammar has significant complexity.

## 9. Lookahead in PEG and Conditional Predictive Syntax

Parsing Expression Grammars (PEG) use ordered choice. Unlike standard CFG alternation, branch order matters: the parser tries the first branch; if it fails, it can try the next branch under PEG rules.

PEG also provides lookahead operators:

- **Positive lookahead (`&e`):** checks whether expression e matches at the current position without consuming input.
- **Negative lookahead (`!e`):** checks whether expression e does not match, also without consuming input.

Illustrative example:

~~~text
Identifier <- !Keyword [A-Za-z_] [A-Za-z0-9_]*
Keyword    <- "entity" / "field" / "relation"
~~~

This rule checks that a name is not one of the listed keywords before recognizing it as an Identifier. This illustrates the idea; a practical grammar needs word-boundary handling so `entityName` is not treated as the keyword `entity` by prefix.

Another example of positive lookahead:

~~~text
Assignment <- Identifier &"=" "=" Expression ";"
~~~

Here, `&"="` checks for an upcoming equals sign without consuming it; the subsequent `"="` consumes the equals sign. Specific PEG syntax depends on the tool, and the example is meant to show the non-consuming nature of lookahead.

Lookahead in PEG is a grammar operator. It differs from how an LL parser uses the next token to select a production, even though both rely on inspecting upcoming input.

## 10. Lookahead and Backtracking

Lookahead and backtracking are related but not synonymous.

- **Lookahead:** inspecting upcoming tokens or characters to make a decision.
- **Backtracking:** trying a parsing branch; if that branch fails, rewinding to an earlier position to try another branch.

An LL(1) predictive parser usually uses lookahead to choose a branch without backtracking. Some PEG parsers or parser combinators try a branch and backtrack on failure. A parser can use both techniques.

For example, a parser tries to parse:

~~~text
Identifier "(" Arguments ")"
~~~

If the call branch fails after consuming some tokens, the parser can rewind to the starting point to try another branch if the framework supports backtracking. A well-designed predictive parser can use lookahead to know which branch to pick upfront, avoiding trial and rewind.

Backtracking can make grammars easier to write in some cases, yet if uncontrolled it can incur high cost as the parser re-parses the same input segment multiple times. Some parsers use memoization or packrat parsing to avoid repeated parsing.

## 11. Lookahead and Grammar Ambiguity

Lookahead can resolve branch selection when enough distinguishing information exists, but it does not automatically make an ambiguous grammar unambiguous.

For example, the expression:

~~~text
a + b * c
~~~

If the grammar does not specify operator precedence, the expression can be interpreted as:

- (a + b) * c
- a + (b * c)

The parser needs a grammar or semantic rule specifying that `*` has higher precedence than `+`. Simply looking at more tokens does not define meaning that the specification has left undefined.

A stratified grammar can be designed:

~~~text
Expression = Term, { ("+" | "-"), Term } ;
Term       = Factor, { ("*" | "/"), Factor } ;
Factor     = Number | Identifier | "(", Expression, ")" ;
~~~

This grammar places multiplication and division at the Term level, nested inside Expression. Therefore, they are parsed before addition and subtraction.

Lookahead helps the parser choose among productions at each level, while precedence is encoded in the grammar structure.

### 11.1. The Dangling Else Problem

A classic example of ambiguity is nested if statements:

~~~text
if conditionA
  if conditionB
    actionOne
  else
    actionTwo
~~~

Which if does `else` belong to? A common rule attaches else to the nearest unmatched if. This rule must be reflected in the grammar or parsing rules. Lookahead can assist the parser in recognizing `else`, but the attachment semantics must be specified.

If the DSL wants to avoid ambiguity, it can require explicit blocks:

~~~text
if conditionA {
  if conditionB {
    actionOne
  } else {
    actionTwo
  }
}
~~~

Braces or block-ending keywords help both the parser and readers recognize boundaries.

## 12. Lookahead in DSLs with Contextual Keywords

A DSL may allow a word to act as both an identifier and a keyword in a specific context.

For example, `where` could be a keyword introducing a query condition, yet also be a property name in another model. The parser needs to determine the context to interpret it properly.

This can be addressed in several ways:

1. **Reserved keywords:** forbid using the word as an ordinary identifier.
2. **Contextual keywords:** recognize it as a keyword only in suitable grammar positions.
3. **Escaped identifiers:** allow writing special names with quoting syntax.
4. **Semantic lookup:** use a symbol table to determine what kind of entity a declared name is.

Lookahead often helps distinguish syntactic positions, yet it does not replace scope and symbol-table management. If a keyword is meaningful only after `query`, the parser can use grammar state or preceding tokens to recognize it. If meaning depends on whether a name was declared as a type or a variable, semantic checks are required.

A good design prioritizes simple, predictable rules. Overusing contextual keywords and semantic predicates can make it hard for users to understand why the same word is parsed differently.

## 13. Error Handling and Recovery Using Lookahead

Lookahead is also useful when a parser detects an error and needs to find a point to resume parsing.

Suppose a DSL uses semicolons to terminate statements:

~~~text
set status = "PAID"
set total = 100
print status
~~~

The first statement is missing a `;`. The parser can report an error and then search for a synchronization token, such as a semicolon or a keyword starting the next statement.

A simple recovery strategy:

- On error, skip tokens until seeing `;`, `}`, or EOF.
- If a token that can start a new statement is seen, stop skipping so the parser can continue.
- Leave the synchronization token unconsumed if it belongs to an outer construct.

For example, statement-starting tokens might be `set`, `print`, `delete`, or `if`. The parser can peek at the current token to decide when to stop synchronizing.

Lookahead helps avoid skipping too much input, though recovery must be designed carefully. Stopping at a token that is not a true boundary can cause cascading errors. A good parser should report the first helpful error, preserve source locations, and minimize follow-on error messages caused by the initial mistake.

## 14. Costs and Limits of Lookahead

Lookahead makes parsers more flexible, yet large lookahead distances or context dependence can increase complexity.

### 14.1. Memory and Processing Cost

A parser looking k tokens ahead may need to maintain a token buffer. For small k, the cost is usually negligible. For large lookahead or streaming inputs, the parser must manage the buffer and read position carefully.

Some parsers read ahead by buffering tokens, while others use checkpoints and position restoration. When combined with backtracking, the same input slice may be parsed multiple times.

### 14.2. Hard-to-Understand Grammars

If designers rely on many lookahead tokens to distinguish branches, grammar readers may struggle to see why a production is selected. Left factoring, clear block structures, and distinct keywords usually make grammars easier to read.

### 14.3. Finite Lookahead Does Not Solve Every Grammar

Increasing k does not guarantee that every grammar becomes LL(k). Some constructs require a stronger parser, additional semantics, or a syntax redesign.

If a DSL frequently needs deep lookahead or many exceptions, consider:

- Rewriting the grammar to reduce common prefixes.
- Moving constructs to clearer syntax.
- Using an LR parser or suitable parser generator.
- Using PEG if ordered choice and lookahead predicates fit the requirements.
- Separating syntax from semantic checks.

## 15. Designing Grammars to Reduce Lookahead Needs

Lookahead is a useful tool, yet a well-designed grammar can often reduce how much needs to be inspected ahead.

Some principles:

- Use distinct leading keywords for different kinds of declarations.
- Avoid making multiple statements share a long common prefix unnecessarily.
- Use consistent separators and terminators.
- Left-factor productions that share a common prefix.
- Eliminate left recursion if using a recursive descent LL parser.
- Clearly specify operator precedence and associativity.
- Use delimiters or blocks to clarify scope.
- Limit contextual keywords if they create multiple interpretations.

For example, instead of starting two declaration forms with `define`, a DSL can use specific keywords:

~~~text
entity Customer { ... }
relation places { ... }
constraint ActiveCustomer { ... }
~~~

This helps the parser decide quickly and helps readers recognize constructs.

If syntax must stay concise and branches must share a prefix, you can keep the common prefix and use lookahead or left factoring. Decisions should balance readability, consistency, and parser complexity.

## 16. Process for Choosing Lookahead When Designing a DSL

When building a parser, proceed through these steps:

### Step 1: Identify Productions Sharing a Prefix

List statement and declaration types. Find productions with the same FIRST token or identical leading token sequences.

### Step 2: Identify the Earliest Distinguishing Token

Find the first position where branches have different tokens. If they differ at the very first token, lookahead 1 is usually sufficient. If they differ several tokens in, larger lookahead or left factoring is needed.

### Step 3: Compute FIRST and FOLLOW if Using LL

Compute FIRST for each right-hand side and FOLLOW for nonterminals. Check whether prediction sets overlap. If they do, the grammar is not LL(1)-ready at that spot.

### Step 4: Choose a Resolution

Options include:

- Left-factor the grammar.
- Use LL(k) if lookahead is small and clearly bounded.
- Use an LR parser if the grammar structure fits.
- Use PEG if ordered choice and predicates are appropriate.
- Separate semantic checks out of the parser.

### Step 5: Test Edge Cases

Create examples for each branch, common prefixes, terminating tokens, truncated inputs, invalid tokens, and nested constructs. Verify the parser does not misconsume lookahead tokens.

### Step 6: Evaluate Error Messages

When lookahead matches no choice, the parser should report the expected tokens in the current context. Avoid error messages that only cite the last token without indicating location and the construct being parsed.

## 17. Comprehensive Example: Parser for a Workflow DSL

Suppose a DSL has the statements:

~~~text
workflow processOrder {
  set status = "PENDING";
  call reserveInventory(orderId);
  if stockAvailable {
    call chargePayment(orderId);
  }
}
~~~

Simplified grammar:

~~~text
Workflow   -> "workflow" Identifier "{" Statement* "}" ;
Statement  -> Assignment
            | ActionCall
            | IfStatement ;

Assignment -> "set" Identifier "=" Expression ";" ;
ActionCall -> "call" Identifier "(" Arguments? ")" ";" ;
IfStatement -> "if" Expression "{" Statement* "}" ;
~~~

Statements are distinguished right from the first token:

| Lookahead | Construct |
| --- | --- |
| `set` | Assignment |
| `call` | ActionCall |
| `if` | IfStatement |
| `}` | Ends the Statement list in the block |
| EOF | Ends input at a valid position |

The parser can choose the Statement production with one token of lookahead. In ActionCall, `call` is followed by Identifier and then `(`; if the grammar allows multiple action forms sharing a prefix, the parser may need to look further.

When parsing a `{ ... }` block, the parser uses `}` as lookahead to know the Statement list has ended. The `}` token is left for the block-parsing function to consume, preventing the Statement parser from eating the closing brace.

This example shows that lookahead does more than select statements. It also helps manage boundaries between nested structures and ensures tokens are consumed in the right place.

## 18. Common Misconceptions

**“Lookahead means consuming the next token.”** Incorrect. Lookahead is inspecting an upcoming token. A token is consumed only when the parser performs an advance or equivalent operation.

**“Lookahead and backtracking are the same thing.”** Incorrect. Lookahead inspects ahead to decide; backtracking rewinds to an earlier position when a parsing branch fails. A parser may use either or both.

**“LL(1) means the grammar only has one token.”** Incorrect. The 1 means the parser uses one lookahead token to choose a production. Statements can still be arbitrarily long.

**“Increasing lookahead always resolves conflicts.”** Incorrect. Some grammars are not LL(k) for any finite k. The grammar must be transformed or a different parser used.

**“Lookahead resolves ambiguity by itself.”** Incorrect. Lookahead only provides input information. Semantics, precedence, and attachment rules must be specified.

**“Lexer and parser use lookahead in the exact same way.”** Not quite. The lexer looks at characters to form tokens; the parser looks at tokens to choose grammar constructs.

**“A parser only needs lookahead at the start of a statement.”** Incorrect. Lookahead is also used to detect the end of lists, expressions, blocks, arguments, and for error recovery.

## 19. Conclusion

Lookahead is the technique of inspecting upcoming tokens or characters so a parser can make decisions without immediately consuming input. At the lexer level, lookahead helps recognize tokens such as `==` and `>=`; at the parser level, it helps choose productions, distinguish statements with common prefixes, and detect construct boundaries.

In LL(1), the parser uses one lookahead token along with FIRST and FOLLOW sets to select productions. When branches share a prefix, left factoring can make the grammar better suited for predictive parsers. LR parsers use lookahead in shift/reduce decisions, while PEG provides non-consuming lookahead operators.

When designing a DSL, use lookahead deliberately, keep the grammar understandable, and clearly define token rules, precedence, construct boundaries, and error handling. If a parser needs to look too far ahead or rely on many exceptions, revisit the grammar or choose a more suitable parsing strategy. The goal is for every statement to have a clear interpretation and for the parser to handle it consistently.
