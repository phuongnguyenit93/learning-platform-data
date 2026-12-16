# Tokens, Parsers, and Abstract Syntax Trees (AST)

A DSL (Domain-Specific Language) allows users to describe a query, rule, or desired state using concise syntax tailored to the business domain. For a machine to understand a DSL statement, the system must transform a character string into a meaningful structure. This work typically goes through three steps: the lexer recognizes tokens, the parser checks how tokens combine according to a grammar, and then an Abstract Syntax Tree (AST) is built.

For example, a user might write:

~~~text
total >= 100000 and (status == "READY" or priority >= 4)
~~~

The string above contains field names, numbers, string literals, operators, and keywords. The lexer recognizes each of those units. The parser determines how `AND` combines the expressions, which part the parentheses group, and which two sides the comparison operators apply to. The AST stores the parsed logical structure so that the next step can type-check, evaluate conditions, generate SQL, or compile to another representation.

This article focuses on the foundations of DSL implementation: designing tokens and source spans, writing a grammar, choosing recursive descent or a Pratt parser, building an AST, handling errors with source positions, and testing syntactic cases. We use a small order-filtering language as a running example to clearly see the boundary between text, syntax, and the structure that the engine can process.

## 1. Pipeline from Source to AST

A DSL typically starts from source text and is transformed into intermediate representations:

~~~mermaid
flowchart LR
    A["Source text"] --> B["Lexer / tokenizer"]
    B --> C["Token stream"]
    C --> D["Parser"]
    D --> E["AST"]
    E --> F["Semantic validation"]
    F --> G["Evaluation / compilation"]
~~~

Each stage has its own responsibility:

| Stage | Input | Output | Responsibility |
|---|---|---|---|
| Lexer | Character string | List of tokens | Recognize keywords, names, literals, operators |
| Parser | Token stream | AST or syntax error | Check grammar and expression structure |
| Semantic validation | AST | Checked AST or semantic error | Check field names, types, and permissions |
| Evaluator/compiler | Valid AST | Result or executable program | Evaluate or translate to a backend |

Separating stages helps pinpoint where an error lies. A character that does not belong to the language is a lexical error. A missing closing parenthesis is a syntax error. Comparing a number with an object that does not support comparison is a semantic error.

### 1.1. The Lexer Does Not Understand Full-Statement Meaning

The lexer only needs to know which token a slice of characters forms. It does not need to understand whether `total >= 100000` is a valid business condition.

### 1.2. The Parser Does Not Need to Query the Database

The parser determines the structure of the DSL statement. It should not access the database to check whether `customer` exists. Tasks that depend on runtime data belong to the validation or execution step.

### 1.3. An AST Is Not an Execution Result

An AST represents the parsed intent. It can be validated, optimized, explained, serialized, or translated into SQL before any order data is read.

## 2. Choosing a Small DSL as an Example

We build a DSL for order-filtering conditions. The first version supports:

- identifiers: `total`, `status`, `priority`;
- numeric, string, Boolean, and `null` literals;
- comparison operators `==`, `!=`, `>`, `>=`, `<`, `<=`;
- logical operators `and`, `or`, `not`;
- parentheses.

Examples:

~~~text
total >= 100000 and status == "READY"
not (status == "CANCELLED" or priority < 2)
~~~

This DSL does not yet allow function calls, nested object access, assignment, or loops. Limiting the syntactic scope keeps the lexer/parser small, easy to test, and easy to guarantee safety.

### 2.1. Writing Examples Before Writing the Parser

Before implementing, define valid and invalid statements:

| DSL Statement | Expectation |
|---|---|
| `total > 0` | Valid |
| `status == "READY"` | Valid |
| `not priority < 2` | Valid |
| `(total > 0) and (priority >= 3)` | Valid |
| `total >=` | Error: missing right-hand expression |
| `and total > 0` | Error: missing left-hand expression |
| `total > 0 and` | Error: missing expression after `and` |
| `(total > 0` | Error: missing closing parenthesis |
| `total < 1 < 2` | Error if the grammar does not support chained comparisons |

These examples become the basis for defining the grammar and testing the parser.

## 3. What Is a Token?

A token is the smallest syntactic unit that the parser needs to recognize. A token typically has:

- a token type;
- a lexeme: the original character slice that produced the token;
- a converted literal value if the token carries a value;
- start and end positions in the source.

For the expression:

~~~text
total >= 100000 and status == "READY"
~~~

The token stream can be represented as follows:

| Order | Token type | Lexeme | Literal |
|---:|---|---|---|
| 1 | IDENTIFIER | total | total |
| 2 | GREATER_EQUAL | >= | — |
| 3 | NUMBER | 100000 | BigDecimal(100000) |
| 4 | AND | and | — |
| 5 | IDENTIFIER | status | status |
| 6 | EQUAL_EQUAL | == | — |
| 7 | STRING | "READY" | READY |
| 8 | EOF | — | — |

`EOF` (end of file) is the terminating token. It helps the parser report clear errors when input ends before an expression is complete.

### 3.1. Token Type and Lexeme Are Different

The two tokens `total` and `status` both have type `IDENTIFIER`, but different lexemes. The two number tokens `100` and `200` have the same type `NUMBER`, but different literal values.

Do not use the lexeme as the token type. The token type determines the syntactic role; the lexeme holds the specific content.

### 3.2. Tokens Can Store Parsed Literals

The lexer can convert `"READY"` into the string `READY` and `100.25` into `BigDecimal`. The parser does not need to strip quotes or re-parse numbers itself.

However, if you need to preserve the original spelling for a formatter or diagnostic, store both the original lexeme and the literal value.

## 4. Source Spans and Error Positions

A good compiler or DSL must point out exactly where an error is located. Therefore, tokens should store a source span:

~~~java
record SourcePosition(int offset, int line, int column) {
}

record SourceSpan(SourcePosition start, SourcePosition end) {
}

record Token(
        TokenType type,
        String lexeme,
        Object literal,
        SourceSpan span) {
}
~~~

`start` typically includes the first character of the token; `end` is typically the position immediately after the last character. The half-open convention `[start, end)` makes computing lengths and slicing source text easier.

### 4.1. Why Are Offset, Line, and Column All Needed?

- Offset is used to slice the source snippet or highlight the error region.
- Line helps display the line number to the user.
- Column helps place a caret under the erroneous character.

Example:

~~~text
total >= and status == "READY"
         ^
         expected expression
~~~

### 4.2. Unicode and Columns

In Java, `String` indices are measured in UTF-16 code units. A Unicode character outside the Basic Multilingual Plane can occupy two code units. If the DSL allows Unicode in identifiers or strings, you must standardize whether column counts UTF-16 units, Unicode code points, or grapheme clusters. Diagnostics displayed in an editor must use the same convention or convert accurately.

### 4.3. Spans on AST Nodes

Not only tokens need spans. Every AST node should retain the source span of the entire expression it represents. When semantic validation detects `status > 10`, the system can highlight the exact comparison expression rather than only reporting an error at the end of the statement.

## 5. Designing the Token Set

For the example DSL, we can define:

~~~java
enum TokenType {
    IDENTIFIER,
    NUMBER,
    STRING,
    TRUE,
    FALSE,
    NULL,
    AND,
    OR,
    NOT,
    EQUAL_EQUAL,
    BANG_EQUAL,
    GREATER,
    GREATER_EQUAL,
    LESS,
    LESS_EQUAL,
    LEFT_PAREN,
    RIGHT_PAREN,
    EOF
}
~~~

The token set must reflect the actual grammar. If the DSL has no assignment, do not add a `=` token and leave the parser or evaluator to guess its meaning.

### 5.1. Keywords and Identifiers

`and`, `or`, `not`, `true`, `false`, `null` are reserved keywords. `total`, `status`, `priority` are identifiers.

The lexer typically scans an identifier-shaped character sequence and then looks it up in a keyword table:

~~~java
private static final Map<String, TokenType> KEYWORDS = Map.of(
        "and", TokenType.AND,
        "or", TokenType.OR,
        "not", TokenType.NOT,
        "true", TokenType.TRUE,
        "false", TokenType.FALSE,
        "null", TokenType.NULL
);
~~~

If the scanned word is not in the table, the lexer emits an `IDENTIFIER` token.

### 5.2. Distinguishing Keywords from Field Names

If you want a field named `and`, you must define an escape syntax or namespace mechanism. The simplest approach is to reserve keywords and forbid using them as identifiers. This rule must be documented in the DSL documentation so users are not surprised.

### 5.3. Matching Longer Operators Before Shorter Ones

When the lexer encounters `>`, it needs to check whether the next character is `=` to distinguish `>` from `>=`. This is the maximal munch principle: choose the longest valid token at the current position.

Examples:

~~~text
>=  -> GREATER_EQUAL
>   -> GREATER
==  -> EQUAL_EQUAL
=   -> error if the DSL does not support assignment
~~~

## 6. How Does a Lexer Work?

The lexer scans the source from left to right. At each position, it:

1. skips whitespace and comments;
2. records the token start position;
3. reads the first character;
4. selects the token-recognition branch;
5. reads additional characters if the token requires multiple characters;
6. creates the token with lexeme, literal, and span;
7. continues until the end of the source;
8. appends `EOF`.

~~~mermaid
flowchart TD
    A["Start at current offset"] --> B["Skip whitespace/comments"]
    B --> C{"End of source?"}
    C -->|"Yes"| D["Emit EOF"]
    C -->|"No"| E["Read next character"]
    E --> F{"Character class"}
    F -->|"Letter / underscore"| G["Scan identifier or keyword"]
    F -->|"Digit"| H["Scan number"]
    F -->|"Quote"| I["Scan string"]
    F -->|"Operator / delimiter"| J["Scan punctuation"]
    F -->|"Other"| K["Lexical error"]
    G --> B
    H --> B
    I --> B
    J --> B
~~~

### 6.1. A Lexer Should Have Minimal State

A simple lexer typically holds:

~~~java
final class Lexer {
    private final String source;
    private final List<Token> tokens = new ArrayList<>();
    private int start;
    private int current;
    private int line = 1;
    private int column = 1;
    private int startLine;
    private int startColumn;
}
~~~

- `start` is the starting offset of the current token.
- `current` is the next offset to read.
- `line` and `column` are the current position.
- `startLine` and `startColumn` store the position where the token starts.

Helpers such as `advance`, `peek`, `peekNext`, `match`, and `isAtEnd` make token-scanning code easier to read.

### 6.2. Reading a Character

~~~java
private char advance() {
    char c = source.charAt(current++);
    if (c == '\n') {
        line++;
        column = 1;
    } else {
        column++;
    }
    return c;
}
~~~

When reading a character, the lexer updates the position. For applications that need to support CRLF or Unicode code-point columns, extend the position update logic to match the chosen convention.

### 6.3. Looking Ahead Without Consuming

~~~java
private char peek() {
    return isAtEnd() ? '\0' : source.charAt(current);
}

private char peekNext() {
    return current + 1 >= source.length()
            ? '\0'
            : source.charAt(current + 1);
}
~~~

`peek` helps decide whether a character begins a decimal number or a two-character operator without advancing the read position.

## 7. Recognizing Identifiers and Keywords

A simple identifier grammar:

~~~text
IDENTIFIER := (LETTER | "_") (LETTER | DIGIT | "_")*
~~~

Examples:

~~~text
total
customer_id
priority2
_internalCode
~~~

The lexer reads continuously while the character still belongs to an identifier:

~~~java
private void scanIdentifier() {
    while (isAlphaNumeric(peek())) {
        advance();
    }

    String text = source.substring(start, current);
    TokenType type = KEYWORDS.getOrDefault(
            text,
            TokenType.IDENTIFIER
    );
    addToken(type, text);
}
~~~

If the DSL is case-sensitive, `AND` and `and` are two distinct lexemes. If it is case-insensitive, normalize keywords using a stable locale such as `Locale.ROOT`, independent of the host machine's locale.

## 8. Recognizing Numbers and Strings

### 8.1. Number Literals

A simple number grammar:

~~~text
NUMBER := DIGIT+ ("." DIGIT+)?
~~~

It accepts `10`, `100000`, `12.50`; it rejects `.5`, `5.`, or exponents. The DSL can extend the grammar once numeric semantics are defined.

For currency data or exact decimals, use `BigDecimal` instead of `double`:

~~~java
private void scanNumber() {
    while (isDigit(peek())) {
        advance();
    }

    if (peek() == '.' && isDigit(peekNext())) {
        advance();
        while (isDigit(peek())) {
            advance();
        }
    }

    String lexeme = source.substring(start, current);
    BigDecimal value = new BigDecimal(lexeme);
    addToken(TokenType.NUMBER, value);
}
~~~

Specify decimal separators and grouping separators explicitly. Do not allow commas to act sometimes as a decimal separator and sometimes as a delimiter depending on locale.

### 8.2. String Literals

A string can use double quotes and support escapes:

~~~text
STRING := '"' CHARACTER* '"'
Escape sequences:
\"  double quote inside a string
\\  backslash character
\n  newline
\t  tab
~~~

Examples:

~~~text
status == "READY"
message == "line 1\nline 2"
~~~

The lexer must detect unterminated strings and invalid escape sequences. Do not automatically strip backslashes before arbitrary characters, as that can alter data.

### 8.3. Boolean and Null Literals

The words `true`, `false`, and `null` are recognized as distinct tokens. The lexer does not decide whether `null` may be compared against every field; that is the job of the semantic validator.

## 9. Multi-Character Operators and Maximal Munch

Some operators share a prefix:

| Characters | Token |
|---|---|
| `>` | `GREATER` |
| `>=` | `GREATER_EQUAL` |
| `<` | `LESS` |
| `<=` | `LESS_EQUAL` |
| `==` | `EQUAL_EQUAL` |
| `!=` | `BANG_EQUAL` |

The lexer should check the longer form first:

~~~java
case '>' -> addToken(match('=')
        ? TokenType.GREATER_EQUAL
        : TokenType.GREATER);
case '<' -> addToken(match('=')
        ? TokenType.LESS_EQUAL
        : TokenType.LESS);
case '=' -> {
    if (match('=')) {
        addToken(TokenType.EQUAL_EQUAL);
    } else {
        throw error("Expected '=='");
    }
}
case '!' -> {
    if (match('=')) {
        addToken(TokenType.BANG_EQUAL);
    } else {
        throw error("Expected '!='");
    }
}
~~~

This snippet illustrates the scanner branches. The `match` method must consume the next character and update the column just like `advance`.

## 10. Grammar Describes Valid Syntax

The grammar tells the parser which tokens can appear where and how expressions combine.

A simple EBNF:

~~~text
expression  = orExpression ;
orExpression = andExpression, { OR, andExpression } ;
andExpression = unaryExpression, { AND, unaryExpression } ;
unaryExpression = NOT, unaryExpression | comparison ;
comparison = primary, [ comparisonOperator, primary ] ;
primary = IDENTIFIER
        | NUMBER
        | STRING
        | TRUE
        | FALSE
        | NULL
        | LEFT_PAREN, expression, RIGHT_PAREN ;
comparisonOperator = EQUAL_EQUAL
                   | BANG_EQUAL
                   | GREATER
                   | GREATER_EQUAL
                   | LESS
                   | LESS_EQUAL ;
~~~

This grammar specifies:

- `not` has higher precedence than `and`;
- `and` has higher precedence than `or`;
- comparison operators bind tightly to two primaries;
- each comparison has at most one operator, so `a < b < c` is invalid;
- parentheses allow changing evaluation grouping.

### 10.1. Precedence and Associativity

Precedence determines which operator binds more tightly. Associativity determines how operators of the same precedence are grouped.

With the grammar above:

~~~text
a or b and c
~~~

is interpreted as:

~~~text
a or (b and c)
~~~

And:

~~~text
a and b and c
~~~

is left-grouped:

~~~text
(a and b) and c
~~~

With pure Boolean AND/OR, the associative law makes left and right grouping equivalent in value. The parser still needs a single convention to produce a stable AST.

### 10.2. The Grammar Is the Parser's Contract

Do not just write examples and then implement the parser with ad-hoc conditions. A grammar helps review syntax, detect ambiguity, and derive test cases. When the grammar changes, the parser, documentation, and tests must be updated together.

## 11. How Do a Parse Tree and an AST Differ?

A parse tree (concrete syntax tree) reflects the grammar structure closely matching the source. An AST keeps the components meaningful for subsequent processing and usually omits auxiliary syntactic details.

For:

~~~text
total >= 100000 and (status == "READY" or priority >= 4)
~~~

A parse tree might retain grammar nodes such as `orExpression`, `andExpression`, `primary`, parentheses, and intermediate tokens. An AST can simplify to:

~~~text
Logical(AND)
├── Compare(GREATER_EQUAL)
│   ├── Identifier(total)
│   └── Number(100000)
└── Group
    └── Logical(OR)
        ├── Compare(EQUAL_EQUAL)
        │   ├── Identifier(status)
        │   └── String("READY")
        └── Compare(GREATER_EQUAL)
            ├── Identifier(priority)
            └── Number(4)
~~~

An AST does not necessarily retain every comma, space, or parenthesis. However, source spans and information needed for a formatter/debugger can be retained in nodes or metadata.

### 11.1. Why Not Use the Token Stream as the Execution Representation?

A token stream is still a sequential list. To know which two expressions `and` connects, the evaluator would have to reconstruct the structure every time. An AST represents parent-child relationships directly, so semantic checkers and evaluators can traverse the structure easily.

### 11.2. Why Not Keep the Raw Parse Tree?

A parse tree often has many nodes that only serve the grammar. An AST simplifies the representation so downstream steps work with concepts like comparison, logical expression, and literal rather than how the grammar was factored.

## 12. Designing AST Nodes

With Java 17 or later, sealed interfaces and records can model the AST:

~~~java
sealed interface Expr
        permits IdentifierExpr, LiteralExpr, NotExpr,
                LogicalExpr, ComparisonExpr, GroupExpr {
    SourceSpan span();
}

record IdentifierExpr(String name, SourceSpan span)
        implements Expr {
}

record LiteralExpr(Object value, LiteralType type, SourceSpan span)
        implements Expr {
}

record NotExpr(Expr operand, SourceSpan span)
        implements Expr {
}

record LogicalExpr(
        Expr left,
        LogicalOperator operator,
        Expr right,
        SourceSpan span) implements Expr {
}

record ComparisonExpr(
        Expr left,
        ComparisonOperator operator,
        Expr right,
        SourceSpan span) implements Expr {
}

record GroupExpr(Expr inner, SourceSpan span)
        implements Expr {
}
~~~

Accompanying enums:

~~~java
enum LiteralType {
    NUMBER, STRING, BOOLEAN, NULL
}

enum LogicalOperator {
    AND, OR
}

enum ComparisonOperator {
    EQUAL, NOT_EQUAL, GREATER,
    GREATER_EQUAL, LESS, LESS_EQUAL
}
~~~

### 12.1. The AST Should Express Semantics, Not Textual Syntax

The `ComparisonExpr` node stores a classified operator. The evaluator does not need to re-read the lexeme `>=` to know it must perform a greater-than-or-equal comparison.

### 12.2. Keeping Source Spans in the AST

When a node is constructed from two child nodes, the parent node's span starts at the left node's start span and ends at the right node's end span. For `GroupExpr`, the span can include both parentheses.

### 12.3. Should Lexemes Be Stored in the AST?

If the DSL needs a formatter, refactoring, or source round-tripping, you can store original tokens, trivia, or a separate concrete syntax tree. If only evaluation is needed, a compact AST with parsed literals is usually sufficient.

## 13. Recursive Descent Parser

Recursive descent is a technique of writing one function for each nonterminal of the grammar. This approach suits small DSLs where the grammar is readable and precedence is expressed as layers.

A parser may hold:

~~~java
final class Parser {
    private final List<Token> tokens;
    private int current = 0;
}
~~~

Common helpers:

- `peek()`: current token;
- `previous()`: most recently consumed token;
- `advance()`: consume the token and return it;
- `check(type)`: inspect the current token;
- `match(types...)`: consume if it matches;
- `consume(type, message)`: require a specific token or report an error.

### 13.1. Parse Entry Point

~~~java
Expr parse() {
    Expr expression = parseOr();
    consume(TokenType.EOF, "Unexpected token after expression");
    return expression;
}
~~~

Requiring `EOF` ensures the parser does not silently ignore unparsed trailing tokens.

### 13.2. Parse OR

~~~java
Expr parseOr() {
    Expr expression = parseAnd();

    while (match(TokenType.OR)) {
        Expr right = parseAnd();
        expression = logical(expression, LogicalOperator.OR, right);
    }

    return expression;
}
~~~

The loop produces left grouping. The `logical` helper creates a node with a span from the start of the left expression to the end of the right expression.

### 13.3. Parse AND

~~~java
Expr parseAnd() {
    Expr expression = parseUnary();

    while (match(TokenType.AND)) {
        Expr right = parseUnary();
        expression = logical(expression, LogicalOperator.AND, right);
    }

    return expression;
}
~~~

Because `parseOr` calls `parseAnd`, `AND` has higher precedence than `OR`.

### 13.4. Parse NOT

~~~java
Expr parseUnary() {
    if (match(TokenType.NOT)) {
        Token operator = previous();
        Expr operand = parseUnary();
        return new NotExpr(
                operand,
                span(operator.span().start(), operand.span().end())
        );
    }

    return parseComparison();
}
~~~

Recursively calling `parseUnary` allows `not not total > 0`. If the DSL does not want to support consecutive `NOT`s, restrict it in the grammar and report a clear error.

### 13.5. Parse Comparison

~~~java
Expr parseComparison() {
    Expr left = parsePrimary();

    if (match(
            TokenType.EQUAL_EQUAL,
            TokenType.BANG_EQUAL,
            TokenType.GREATER,
            TokenType.GREATER_EQUAL,
            TokenType.LESS,
            TokenType.LESS_EQUAL)) {
        Token operator = previous();
        Expr right = parsePrimary();

        if (isComparisonOperator(peek().type())) {
            throw error(peek(), "Chained comparisons are not supported");
        }

        return comparison(left, operator, right);
    }

    return left;
}
~~~

The grammar allows only one comparison operator. Thus `total < priority < 10` is rejected instead of creating an ambiguous AST. If you want to support chained comparisons as in mathematics, define explicit semantics, such as `a < b and b < c`.

### 13.6. Parse Primary

~~~java
Expr parsePrimary() {
    if (match(TokenType.IDENTIFIER)) {
        return identifier(previous());
    }
    if (match(TokenType.NUMBER, TokenType.STRING)) {
        return literal(previous());
    }
    if (match(TokenType.TRUE, TokenType.FALSE, TokenType.NULL)) {
        return literal(previous());
    }
    if (match(TokenType.LEFT_PAREN)) {
        Token open = previous();
        Expr inner = parseOr();
        Token close = consume(
                TokenType.RIGHT_PAREN,
                "Expected ')' after expression"
        );
        return new GroupExpr(
                inner,
                span(open.span().start(), close.span().end())
        );
    }

    throw error(peek(), "Expected expression");
}
~~~

This is the parser skeleton; `identifier`, `literal`, `comparison`, `logical`, `span`, and `error` are helpers that construct nodes or diagnostics.

## 14. Pratt Parsers and Precedence Tables

Recursive descent is very clear for small grammars. When a DSL has many operators, a precedence table and a Pratt parser can reduce the number of function layers.

A Pratt parser is based on binding power:

| Operator | Left binding power | Right binding power | Associativity |
|---|---:|---:|---|
| OR | 10 | 11 | Left |
| AND | 20 | 21 | Left |
| Comparison | 30 | 31 | Non-associative; parser rejects chained comparisons |
| Prefix NOT | — | 25 | Prefix |

The idea:

1. Parse a prefix expression (literal, identifier, parentheses, or unary).
2. Peek at the next token.
3. If the token is an infix operator with sufficiently high binding power, consume it.
4. Parse the right-hand side according to its right binding power.
5. Create a new node and continue.

### 14.1. When to Choose Recursive Descent?

- Small grammar with few precedence levels.
- You want parser code to mirror the EBNF directly.
- The team values readability and ease of debugging.

### 14.2. When to Choose Pratt?

- The DSL has many operators.
- You want to add new operators via a precedence table.
- There are diverse prefix, infix, or postfix operators.
- Clear control over associativity is required.

Neither technique is universally better. Choose the technique your team can test and maintain.

## 15. AST of the Complete Example

Given the source:

~~~text
total >= 100000 and (status == "READY" or priority >= 4)
~~~

The parser applies precedence:

1. `total >= 100000` creates a `ComparisonExpr`.
2. `status == "READY"` creates a `ComparisonExpr`.
3. `priority >= 4` creates a `ComparisonExpr`.
4. The latter two comparisons are joined by `OR`.
5. The `OR` group is wrapped in `GroupExpr`.
6. The first comparison and the `GroupExpr` are joined by `AND`.

Final AST:

~~~text
LogicalExpr(AND)
  left:
    ComparisonExpr(GREATER_EQUAL)
      IdentifierExpr("total")
      LiteralExpr(NUMBER, 100000)
  right:
    GroupExpr
      LogicalExpr(OR)
        left:
          ComparisonExpr(EQUAL)
            IdentifierExpr("status")
            LiteralExpr(STRING, "READY")
        right:
          ComparisonExpr(GREATER_EQUAL)
            IdentifierExpr("priority")
            LiteralExpr(NUMBER, 4)
~~~

This AST can be consumed by multiple backends. An evaluator can inspect Java objects; another compiler can generate SQL `WHERE`; another tool can render the tree in an editor.

## 16. Syntax Errors and Semantic Errors

Two error categories should be distinguished:

| Category | Example | Detection stage |
|---|---|---|
| Lexical error | Unsupported character, unterminated string | Lexer |
| Syntax error | Missing operand, unbalanced parentheses | Parser |
| Name error | Field `statuz` does not exist | Semantic validation |
| Type error | Comparing `status > 10` | Semantic validation |
| Policy error | Sensitive field is not permitted to query | Semantic validation/policy |
| Runtime error | Runtime data lacks a required value | Evaluator |

The parser should not try to guess a field's type by its name. It only knows an identifier is a node. The semantic validation step consults the symbol table to determine whether the field exists and what type it has.

### 16.1. Structured Diagnostics

Instead of only throwing a string exception, you can define:

~~~java
record Diagnostic(
        String code,
        String message,
        SourceSpan span,
        Severity severity) {
}

enum Severity {
    ERROR, WARNING, INFO
}
~~~

Stable codes can be used by tests and clients; messages are for human readers; spans help editors highlight the source.

### 16.2. Lexer Error

Example:

~~~text
status == "READY
          ^ string literal is not terminated
~~~

### 16.3. Parser Error

Example:

~~~text
total >= and status == "READY"
         ^ expected expression after comparison operator
~~~

### 16.4. Semantic Error

Example:

~~~text
status > 10
       ^ operator '>' is not supported for STRING and NUMBER
~~~

The semantic validator needs to know that `status` has type `STRING` and the literal `10` is `NUMBER`.

## 17. Error Recovery

The parser can stop at the first error (fail-fast) or attempt recovery to report multiple errors in a single pass.

### 17.1. Fail-Fast

Advantages:

- simple code;
- avoids producing an untrustworthy AST;
- suitable for small DSLs used in configuration or requests.

The drawback is that users fix one error at a time and must re-run multiple times.

### 17.2. Panic-Mode Recovery

In an editor or lint tool, the parser can skip tokens until a synchronization point such as:

- `and` or `or` at an appropriate position;
- a closing parenthesis;
- a semicolon ending a statement;
- `EOF`.

Then the parser resumes to find further errors. Synchronization points must be chosen according to the grammar; skipping arbitrarily can produce cascading false diagnostics.

### 17.3. Do Not Mask Errors with a Fake AST

If you need to create an error node so the editor can keep rendering, mark that node as invalid and prevent the evaluator from running an invalid AST. Recovery serves the authoring experience; it does not turn broken source into a safe program to execute.

## 18. Semantic Validation After AST Construction

A syntactically valid AST can still be meaningless for the domain. We need a symbol table or registry describing the fields the DSL allows.

Example:

~~~java
enum ValueType {
    NUMBER, STRING, BOOLEAN, NULL
}

record FieldDescriptor(
        String name,
        ValueType type,
        boolean nullable,
        boolean queryable) {
}
~~~

Registry:

~~~java
Map<String, FieldDescriptor> fields = Map.of(
        "total", new FieldDescriptor(
                "total", ValueType.NUMBER, false, true),
        "status", new FieldDescriptor(
                "status", ValueType.STRING, false, true),
        "priority", new FieldDescriptor(
                "priority", ValueType.NUMBER, false, true)
);
~~~

The validator traverses the AST to:

- check that identifiers exist in the registry;
- check that fields are allowed to be queried;
- check that operators are compatible with the types of both sides;
- determine nullability;
- confirm `AND`/`OR` receive Booleans;
- reject literals or expressions exceeding limits.

### 18.1. Type Checking

Valid examples:

~~~text
total >= 100000
status == "READY"
~~~

Invalid examples:

~~~text
status > 10
total and priority
~~~

The expression `total and priority` is invalid if `AND` requires two Boolean operands.

### 18.2. Typed AST

After semantic validation, you can produce a typed AST where every node knows its result type. For example:

- `total >= 100000` has type `BOOLEAN`;
- `status == "READY"` has type `BOOLEAN`;
- `not (...)` has type `BOOLEAN`.

A typed AST spares the evaluator from re-checking basic type errors at runtime.

### 18.3. Distinguishing Null Semantics

The DSL must decide whether comparisons with `null` are allowed and what they return. You can use two-valued Booleans with explicit null rules, or three-valued logic `TRUE`/`FALSE`/`UNKNOWN`. Do not let semantics accidentally depend on how Java handles `null` or how SQL handles `NULL`.

## 19. From AST to Evaluator

The evaluator traverses the AST and computes a value for each node. It needs a context holding runtime data:

~~~java
interface EvaluationContext {
    Object readField(String name);
}
~~~

The switch pattern matching example below requires Java 21 or later. With Java 17, you can use a visitor or a chain of `instanceof` pattern matching:

~~~java
boolean evaluateBoolean(Expr expression, EvaluationContext context) {
    return switch (expression) {
        case LiteralExpr literal ->
                requireBoolean(literal.value());
        case IdentifierExpr identifier ->
                requireBoolean(context.readField(identifier.name()));
        case GroupExpr group ->
                evaluateBoolean(group.inner(), context);
        case NotExpr not ->
                !evaluateBoolean(not.operand(), context);
        case LogicalExpr logical ->
                evaluateLogical(logical, context);
        case ComparisonExpr comparison ->
                evaluateComparison(comparison, context);
    };
}
~~~

This is an illustrative skeleton. In production code, use a typed result type to avoid returning arbitrary `Object` values and handle diagnostics and runtime errors thoroughly.

### 19.1. Short-Circuiting in the Evaluator

For `AND`:

~~~java
boolean left = evaluateBoolean(node.left(), context);
if (!left) {
    return false;
}
return evaluateBoolean(node.right(), context);
~~~

For `OR`, if the left-hand side is `true`, there is no need to evaluate the right-hand side. These semantics must be specified in the DSL; they affect how the evaluator runs.

### 19.2. Do Not Execute Source with `eval`

Do not concatenate DSL strings into JavaScript, SQL, or a host language and call a general `eval` function. Parse into an AST and support only permitted nodes, fields, operators, and functions. This keeps data access under control and prevents injection.

## 20. From AST to SQL or Other Backends

A major benefit of an AST is sharing the same syntax across multiple backends.

For example:

~~~text
total >= 100000 and status == "READY"
~~~

can be translated to SQL:

~~~sql
total >= ? AND status = ?
~~~

The values `100000` and `READY` are passed via parameter binding, not concatenated directly into the SQL string.

### 20.1. Field Mapping

The identifier `status` in the DSL can map to the column `order_status`. The registry should define this mapping; never interpolate user-entered field names into SQL identifiers without validation.

### 20.2. Operator Mapping

An AST `ComparisonOperator` can map to the corresponding SQL operator. You must verify that the backend supports that operator and that `NULL` semantics match.

### 20.3. Not Every AST Can Translate to Every Backend

If the DSL adds a function only supported by the Java evaluator, the SQL backend might have no equivalent. The compiler must reject cleanly or use a controlled fallback strategy; never silently translate into an expression with different semantics.

## 21. Parser Limits and Resource Protection

DSLs are often submitted by users or other services. The parser needs resource limits to prevent intentional or accidental inputs from overloading the system.

Limits to consider:

- maximum source length;
- maximum token count;
- maximum identifier/string length;
- maximum parenthesis and AST depth;
- AST node count;
- parse time;
- diagnostic count;
- number of operations the evaluator is permitted to perform.

Recursive descent uses the call stack. Input with tens of thousands of nested parentheses can cause a stack overflow if depth is unbounded. For large grammars or untrusted input, set explicit limits and report errors cleanly.

## 22. Testing the Lexer and Parser

Do not test only a single sample expression. Each layer needs unit tests and integration tests.

### 22.1. Lexer Tests

Verify:

- identifiers and keywords;
- integers and decimals;
- strings and escapes;
- single-character and multi-character operators;
- whitespace and comments;
- `EOF`;
- source spans;
- invalid characters;
- unterminated strings.

### 22.2. Parser Tests

Verify:

- `AND`/`OR`/`NOT` precedence;
- associativity;
- parentheses;
- nested expressions;
- chained comparisons are rejected;
- trailing tokens after an expression;
- missing operands;
- unbalanced parentheses.

### 22.3. AST Shape Tests

Given the input:

~~~text
a or b and c
~~~

The AST must have `OR` at the root, with `AND` on the right branch. This directly tests precedence.

### 22.4. Snapshot or Golden Tests

You can serialize the AST to a stable text form and compare it against a golden file. This is useful when the grammar evolves, though snapshots must be reviewed so you do not blindly update expected outputs while overlooking semantic changes.

### 22.5. Fuzz and Property Tests

Generate random strings to verify that the parser:

- does not hang;
- does not exceed resource limits;
- does not throw unexpected exceptions;
- produces an AST for every valid input;
- allows every generated AST to be pretty-printed and re-parsed if a formatter supports round-tripping.

## 23. End-to-End Implementation Walkthrough

Given the source:

~~~text
total >= 100000 and (status == "READY" or priority >= 4)
~~~

### Step 1: Lexer

The lexer produces the token stream:

~~~text
IDENTIFIER(total)
GREATER_EQUAL
NUMBER(100000)
AND
LEFT_PAREN
IDENTIFIER(status)
EQUAL_EQUAL
STRING("READY")
OR
IDENTIFIER(priority)
GREATER_EQUAL
NUMBER(4)
RIGHT_PAREN
EOF
~~~

### Step 2: Parser

The parser applies the grammar:

~~~text
expression
  -> orExpression
  -> andExpression
  -> comparison
  -> ...
~~~

It builds an AST with `AND` at the root and `OR` inside the parenthesized group.

### Step 3: Semantic Validation

The registry confirms:

- `total` is `NUMBER`;
- `status` is `STRING`;
- `priority` is `NUMBER`;
- all fields are queryable;
- comparison operators are type-compatible;
- both sides of `AND`/`OR` are `BOOLEAN`.

### Step 4: Execution

The evaluator receives an order context and computes:

- whether `total` is greater than or equal to `100000`;
- whether `status` equals `READY`;
- whether `priority` is greater than or equal to `4`;
- combining the results according to `AND`/`OR`.

### Step 5: Diagnostic on Error

If a user writes:

~~~text
total >= 100000 and statuz == "READY"
~~~

The parser can still build an AST because `statuz` is a syntactically valid identifier. The semantic validator reports that the field does not exist and highlights the source span of `statuz`. This is why name resolution should not be mixed into the lexer.

## 24. Common Implementation Pitfalls

- **Lexer doing too much:** attempting to access a schema or database while scanning tokens.
- **Parser depending on raw strings:** searching substrings directly instead of consuming the token stream.
- **No defined grammar:** precedence and associativity become accidental behavior.
- **No `EOF` token:** the parser may silently ignore trailing tokens.
- **Not storing source spans:** diagnostics cannot point to exact positions.
- **Using `double` for decimals:** values can drift due to binary floating point.
- **Not handling escapes:** string literals get truncated or misinterpreted.
- **Not applying maximal munch:** `>=` gets split into two tokens.
- **Allowing keywords to collide with identifiers:** syntax becomes unpredictable and hard to extend.
- **AST reflecting every character:** nodes contain too many syntactic details, making processing difficult.
- **Executing an unvalidated AST:** invalid fields or mismatched operators slip into runtime.
- **Using general-purpose `eval`:** expands execution capabilities beyond the intended DSL.
- **Not limiting depth:** deeply nested input can overflow the stack.
- **Not testing errors:** users receive only generic exceptions.
- **Not preserving semantics across backends:** Java evaluator and SQL may handle `NULL` differently.

## 25. Workflow for Building a Lexer, Parser, and AST

1. Finalize valid and invalid DSL examples.
2. Write the lexical grammar for identifiers, literals, keywords, and operators.
3. Define token types, literal values, and source spans.
4. Write EBNF with clear precedence and associativity.
5. Choose a recursive descent or Pratt parser.
6. Design AST nodes around business concepts and operators.
7. Parse the full source and require `EOF`.
8. Produce diagnostics with codes, messages, and spans.
9. Run semantic validation against a symbol table and type registry.
10. Pass only typed/validated ASTs to the evaluator or compiler.
11. Test the lexer, parser, AST, semantic rules, and resource limits.

~~~mermaid
flowchart TD
    A["Examples and language scope"] --> B["Lexical grammar"]
    B --> C["Token types and spans"]
    C --> D["Parser grammar / precedence"]
    D --> E["Parser implementation"]
    E --> F["AST node model"]
    F --> G["Semantic and type validation"]
    G --> H["Evaluator or compiler"]
    H --> I["Tests and diagnostics"]
~~~

## 26. Self-Check Exercises

### Exercise 1: Tokenization

Given the expression `not (status == "READY" or priority >= 4)`, list the tokens in order, including `EOF`, and note the literal values of the `STRING` and `NUMBER` tokens.

### Exercise 2: Grammar

Write EBNF for expressions with `AND`, `OR`, `NOT`, comparisons, and parentheses. Explain the precedence of each group.

### Exercise 3: AST

Draw the AST for `a or b and not c`. Which node is at the root? Why?

### Exercise 4: Recursive Descent

Write pseudocode for `parseOr` and `parseAnd`. Explain why `parseOr` calls `parseAnd` to enforce precedence.

### Exercise 5: Source Spans

For multiline input with Unicode strings, design how to store offsets, lines, and columns. Describe the UTF-16 issue in Java.

### Exercise 6: Syntax vs. Semantics

Explain why `unknownField > 10` can parse into an AST yet still be invalid. Which stage should detect the error?

### Exercise 7: Error Recovery

An editor needs to report multiple errors within the same expression. Choose synchronization tokens and explain why the evaluator should not run an AST containing error nodes.

### Exercise 8: Backend

Map the AST for `total >= 100000 and status == "READY"` to a parameterized SQL query. Where are field mapping and value binding managed?

## 27. Key Takeaways

The lexer converts source text into tokens with types, lexemes, literal values, and source spans. The parser uses a grammar to check how tokens combine, along with precedence and associativity, and builds an AST representing meaningful structure. The AST decouples DSL logic from textual notation, allowing a semantic validator, evaluator, or compiler to share it.

Keep clear boundaries: the lexer recognizes characters, the parser handles syntax, semantic validation checks names and types, and the evaluator/compiler executes or translates. A clear grammar, complete source spans, structured diagnostics, and tests for both valid and invalid inputs form the foundation for a DSL that is easy to extend while maintaining deterministic behavior.
