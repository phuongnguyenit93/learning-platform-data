# Building a Parser and AST

A Domain-Specific Language (DSL) needs a way to transform source text into a structure that can be checked, transformed, and executed. The parser is responsible for reading tokens according to the grammar; the Abstract Syntax Tree (AST) represents the meaningful structure of a program after discarding unnecessary syntactic details. This forms the foundation for type checking, name resolution, formatters, compilers, interpreters, diagnostics, and IDE tooling.

**Building a parser and AST** is a hands-on project that walks from a small grammar to a complete front end: reading source, tokenizing, parsing declarations/expressions, constructing an AST, preserving source locations, emitting structured errors, and testing valid and invalid cases. The project should begin with a DSL small enough to understand every phase clearly, yet rich enough to feature representative constructs such as declarations, expressions, operator precedence, blocks, function calls, and rules.

We will build an illustrative DSL named MiniRule. It supports variable declarations, rules with conditions and actions, arithmetic/logical expressions, function calls, member access, and block statements.

Example source:

~~~text
let minimumAge = 18;

rule ApproveAdult {
    when customer.age >= minimumAge
         and customer.isActive
         and not customer.isBlocked;

    then approve(customer.id);
}
~~~

The parser converts source into a token stream, then constructs an AST. The AST is not merely a copy of text; it explicitly represents a variable declaration, a rule declaration, a binary expression, and a function call.

~~~mermaid
flowchart TD
    A[Source text] --> B[Lexer]
    B --> C[Token stream]
    C --> D[Parser]
    D --> E[AST]
    E --> F[Name resolution]
    F --> G[Type checking]
    G --> H[Interpreter or compiler]
~~~

Within the scope of this project, the focus is on the lexer, parser, and AST. Name resolution, type checking, and execution can be extended after the front end operates reliably.

## 1. Project goals and scope

Upon completion, a Java program can:

- Accept source text from a String or file.
- Convert characters into tokens with types and source positions.
- Parse a program consisting of multiple declarations.
- Construct an AST for variables, rules, statements, and expressions.
- Handle operator precedence and associativity.
- Detect syntax errors and return diagnostics with locations.
- Continue parsing after certain errors to collect multiple diagnostics.
- Print the AST as a tree or formatted source.
- Test the lexer/parser with examples and property-based tests.

### Not needed immediately

To keep the project focused, the following can be deferred:
- Generic type system.
- Macros and compile-time metaprogramming.
- Grammar plugins.
- Module imports.
- Incremental parsing.
- Full semantic analysis.
- Code generation to JVM bytecode.

Once the parser and AST have clear contracts, these features can be added gradually.

### Choosing a Java version

Examples use Java 17 or higher to take advantage of records and sealed interfaces. If a project uses an older Java version, records can be replaced with immutable classes and sealed interfaces with regular interfaces/abstract classes.

## 2. Project structure

A simple directory layout:

~~~text
mini-rule/
  src/
    main/
      java/
        example/minirule/
          Main.java
          source/
            SourceText.java
            SourceSpan.java
          lexer/
            TokenType.java
            Token.java
            Lexer.java
          ast/
            Expr.java
            Stmt.java
            Declaration.java
            AstPrinter.java
          parser/
            Parser.java
            ParseResult.java
            Diagnostic.java
            DiagnosticCode.java
    test/
      java/
        example/minirule/
          LexerTest.java
          ParserTest.java
          AstPrinterTest.java
          ParserPropertyTest.java
  examples/
    basic.mr
    invalid.mr
~~~

### Separating packages by responsibility

- source: manages source buffers and positions.
- lexer: recognizes tokens.
- ast: syntactic model.
- parser: turns tokens into AST and diagnostics.
- test: verifies each phase.
- examples: DSL programs to run and test.

### Dependency flow

The lexer only needs the source model and token model. The AST does not depend on the lexer. The parser uses lexer output and the AST model. This keeps each component independently testable.

### Entry point

Main only orchestrates: reading source, creating the lexer, parsing, and printing diagnostics or the AST. Do not put lexer/parser logic into Main.

## 3. Designing the grammar before writing code

The grammar is the syntactic contract of the language. Writing the grammar first helps determine tokens, AST nodes, and parser methods.

MiniRule grammar:

~~~text
program         -> declaration* EOF ;

declaration     -> variableDecl
                 | ruleDecl
                 | statement ;

variableDecl    -> "let" IDENTIFIER "=" expression ";" ;

ruleDecl        -> "rule" IDENTIFIER "{"
                     "when" expression ";"
                     "then" statement
                   "}" ;

statement       -> block
                 | printStmt
                 | expressionStmt ;

block           -> "{" declaration* "}" ;
printStmt       -> "print" expression ";" ;
expressionStmt -> expression ";" ;

expression      -> assignment ;
assignment      -> logicOr ;
logicOr         -> logicAnd ( "or" logicAnd )* ;
logicAnd        -> equality ( "and" equality )* ;
equality        -> comparison ( ( "==" | "!=" ) comparison )* ;
comparison      -> term ( ( ">" | ">=" | "<" | "<=" ) term )* ;
term            -> factor ( ( "+" | "-" ) factor )* ;
factor          -> unary ( ( "*" | "/" ) unary )* ;
unary           -> ( "!" | "-" ) unary
                 | call ;
call            -> primary ( "(" arguments? ")" | "." IDENTIFIER )* ;
arguments       -> expression ( "," expression )* ;
primary         -> NUMBER
                 | STRING
                 | "true"
                 | "false"
                 | "null"
                 | IDENTIFIER
                 | "(" expression ")" ;
~~~

### Grammar notation

- Terminals are concrete tokens like let, identifiers, or parentheses.
- Nonterminals are productions like expression or declaration.
- `*` means zero or more repetitions.
- `?` means optional.
- `|` represents alternation.
- Parentheses group part of a production.

### Why use a stratified grammar?

Expressions are split into logicOr, logicAnd, equality, comparison, term, factor, and unary. This structure encodes precedence: multiplication/division bind tighter than addition/subtraction; addition/subtraction bind tighter than comparisons; AND binds tighter than OR.

### Grammar and semantics differ

The grammar only describes valid structure. It does not determine whether customer exists, whether age is an Integer, or whether approve is allowed inside a rule. Those belong to name resolution/type/semantic analysis.

### Avoiding ambiguous grammars

Each valid input should have a parse determined by semantics. If a grammar allows multiple expression groupings, precedence/associativity must be defined or a parser algorithm handling intentional ambiguity must be used.

## 4. Defining the token set

The lexer needs to distinguish tokens. Before writing the scanner, list the token types.

~~~java
public enum TokenType {
    // Single-character punctuation
    LEFT_PAREN, RIGHT_PAREN,
    LEFT_BRACE, RIGHT_BRACE,
    COMMA, DOT, SEMICOLON,

    // Operators
    PLUS, MINUS, STAR, SLASH,
    BANG, BANG_EQUAL,
    EQUAL, EQUAL_EQUAL,
    GREATER, GREATER_EQUAL,
    LESS, LESS_EQUAL,

    // Literals and names
    IDENTIFIER, STRING, NUMBER,

    // Keywords
    LET, RULE, WHEN, THEN,
    PRINT, TRUE, FALSE, NULL,
    AND, OR, NOT,

    EOF
}
~~~

### Token type and lexeme

Token type identifies syntactic role. Lexeme is the slice of source text producing that token. For instance, token GREATER_EQUAL has lexeme `>=`.

### Keywords and identifiers

The lexer typically scans an identifier first, then checks a keyword table. Thus customer is IDENTIFIER, whereas rule is RULE.

### Literal values

A NUMBER token can keep both the raw lexeme and numeric value. In a small project, storing both is convenient; for DSLs with complex precision rules, defer conversion to the AST literal builder.

### EOF

EOF is a special token telling the parser the source has ended. It does not correspond to an actual character.

## 5. Source text and source spans

Good diagnostics must know where an error lies. Storing only message text is insufficient.

A source span represents a slice of source:

~~~java
public record SourceSpan(
    int startOffset,
    int endOffset,
    int startLine,
    int startColumn,
    int endLine,
    int endColumn
) {}
~~~

### Offsets

Java Strings use UTF-16 code units. Offsets in this example are measured as String indices. If an IDE protocol uses code points or UTF-8 byte offsets, define clear mappings.

### Line and column

The lexer maintains line/column while consuming characters. Lines usually start at 1; columns may start at 1 or 0, yet must remain consistent.

### SourceSpan on tokens

Tokens should store spans. The parser uses spans of the first and last tokens to assign spans to AST nodes.

### Synthetic tokens/nodes

When the parser recovers by assuming a missing token, that token is synthetic and carries a zero-width span or separate metadata. Never pretend it appeared in the source.

### SourceText

An immutable wrapper can be created:

~~~java
public final class SourceText {
    private final String name;
    private final String text;

    public SourceText(String name, String text) {
        this.name = name;
        this.text = text;
    }

    public String name() {
        return name;
    }

    public String text() {
        return text;
    }

    public int length() {
        return text.length();
    }
}
~~~

In a full implementation, a line-start index can be added to convert offsets to line/column efficiently.

## 6. Building the Token model

A Token holds type, lexeme, literal, and span.

~~~java
public record Token(
    TokenType type,
    String lexeme,
    Object literal,
    SourceSpan span
) {
    @Override
    public String toString() {
        return type + " " + lexeme + " " + literal;
    }
}
~~~

### Why store literal?

Lexeme 123 is a String; literal can be Integer/Long/BigDecimal. AST literal nodes should retain parsed values matching semantics.

### Why retain lexeme?

The lexeme helps diagnostics, formatters, source reconstruction, and debugging. Keeping only the literal cannot distinguish whether the user wrote `1.0` or `1.00`.

### Immutable tokens

Records make tokens immutable, easy to share, and easy to test. The lexer creates tokens; the parser only reads them.

## 7. Building a single-pass scanner lexer

The lexer typically uses a cursor index and scans source left to right.

Core state:
- start: beginning of token.
- current: current reading position.
- line/column: current position.
- tokens: token list.
- diagnostics: lexical errors.

~~~java
public final class Lexer {
    private final SourceText source;
    private final String text;
    private final List<Token> tokens = new ArrayList<>();
    private final List<Diagnostic> diagnostics = new ArrayList<>();

    private int start;
    private int current;
    private int line = 1;
    private int column = 1;
    private int startLine = 1;
    private int startColumn = 1;

    public Lexer(SourceText source) {
        this.source = source;
        this.text = source.text();
    }

    public LexResult scan() {
        while (!isAtEnd()) {
            start = current;
            startLine = line;
            startColumn = column;
            scanToken();
        }

        tokens.add(new Token(
            TokenType.EOF,
            "",
            null,
            new SourceSpan(current, current, line, column, line, column)
        ));

        return new LexResult(tokens, diagnostics);
    }

    private boolean isAtEnd() {
        return current >= text.length();
    }

    private char advance() {
        char c = text.charAt(current++);
        if (c == '\n') {
            line++;
            column = 1;
        } else {
            column++;
        }
        return c;
    }

    private char peek() {
        return isAtEnd() ? '\0' : text.charAt(current);
    }

    private char peekNext() {
        return current + 1 >= text.length()
            ? '\0'
            : text.charAt(current + 1);
    }

    private boolean match(char expected) {
        if (isAtEnd() || text.charAt(current) != expected) {
            return false;
        }
        advance();
        return true;
    }

    private String lexeme() {
        return text.substring(start, current);
    }

    private SourceSpan span() {
        return new SourceSpan(
            start, current,
            startLine, startColumn,
            line, column
        );
    }
}
~~~

This is a skeleton; methods such as scanToken, string, number, identifier, and comment will be added.

### Single-pass

The cursor moves only forward in the lexer. Avoid re-scanning source repeatedly or allocating intermediate substrings per character.

### Whitespace

Whitespace is usually skipped yet still updates line/column. Tabs need a column policy: count one code unit or visual tab stops. For basic diagnostics, counting one column and letting the editor compute visual positions works well.

### Comments

Line comments starting with `//` and block comments starting with `/*` and ending with `*/` can be supported. An unclosed block comment must emit a diagnostic.

### Longest match

Two-character operators like `==`, `!=`, `>=`, `<=` must be recognized before single-character operators. The lexer uses one-character lookahead to match the longest token.

## 8. Lexer for punctuation and operators

A scanner can use a switch:

~~~java
private void scanToken() {
    char c = advance();

    switch (c) {
        case '(' -> addToken(TokenType.LEFT_PAREN);
        case ')' -> addToken(TokenType.RIGHT_PAREN);
        case '{' -> addToken(TokenType.LEFT_BRACE);
        case '}' -> addToken(TokenType.RIGHT_BRACE);
        case ',' -> addToken(TokenType.COMMA);
        case '.' -> addToken(TokenType.DOT);
        case ';' -> addToken(TokenType.SEMICOLON);
        case '+' -> addToken(TokenType.PLUS);
        case '-' -> addToken(TokenType.MINUS);
        case '*' -> addToken(TokenType.STAR);
        case '/' -> scanSlashOrComment();
        case '!' -> addToken(
            match('=') ? TokenType.BANG_EQUAL : TokenType.BANG
        );
        case '=' -> addToken(
            match('=') ? TokenType.EQUAL_EQUAL : TokenType.EQUAL
        );
        case '>' -> addToken(
            match('=') ? TokenType.GREATER_EQUAL : TokenType.GREATER
        );
        case '<' -> addToken(
            match('=') ? TokenType.LESS_EQUAL : TokenType.LESS
        );
        case ' ', '\r', '\t', '\n' -> { }
        case '"' -> scanString();
        default -> {
            if (isDigit(c)) {
                scanNumber();
            } else if (isIdentifierStart(c)) {
                scanIdentifier();
            } else {
                reportUnexpectedCharacter(c);
            }
        }
    }
}
~~~

### addToken

~~~java
private void addToken(TokenType type) {
    tokens.add(new Token(type, lexeme(), null, span()));
}
~~~

### Slash and comments

If the next character is `/`, scan until newline. If `*`, scan until `*/`. Otherwise, emit token SLASH.

### Unexpected characters

Never silently skip unknown characters. Emit a diagnostic with a code like LEX_UNEXPECTED_CHARACTER and an accurate span.

### Lexical progress

Each iteration of scanToken must consume at least one character or terminate. This prevents infinite loops on invalid input.

## 9. Lexer for identifiers and keywords

Identifiers can start with a letter or underscore, followed by letters, digits, and underscores.

~~~java
private boolean isIdentifierStart(char c) {
    return Character.isLetter(c) || c == '_';
}

private boolean isIdentifierPart(char c) {
    return Character.isLetterOrDigit(c) || c == '_';
}

private void scanIdentifier() {
    while (isIdentifierPart(peek())) {
        advance();
    }

    String text = lexeme();
    TokenType type = KEYWORDS.getOrDefault(
        text,
        TokenType.IDENTIFIER
    );

    addToken(type);
}
~~~

Keyword table:

~~~java
private static final Map<String, TokenType> KEYWORDS = Map.of(
    "let", TokenType.LET,
    "rule", TokenType.RULE,
    "when", TokenType.WHEN,
    "then", TokenType.THEN,
    "print", TokenType.PRINT,
    "true", TokenType.TRUE,
    "false", TokenType.FALSE,
    "null", TokenType.NULL,
    "and", TokenType.AND,
    "or", TokenType.OR,
    "not", TokenType.NOT
);
~~~

### Keyword boundaries

An identifier like customerRule must not split into keyword customer and identifier Rule. Scan the full identifier first, then look up the keyword.

### Unicode identifiers

If the language supports full Unicode identifiers, use code point APIs rather than single chars so surrogate pairs are not split. The grammar must state the normalization policy.

### Case sensitivity

Choose a case-sensitive or case-insensitive language. Do not lowercase arbitrarily if identifiers have case-sensitive semantics.

## 10. Lexer for number and string literals

### Number literals

Suppose the DSL supports integers and decimals:

~~~text
42
3.1415
0
-10
~~~

The minus sign is usually a unary operator, not part of the number token. This lets the parser handle precedence uniformly.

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

    String raw = lexeme();
    Object value = raw.contains(".")
        ? new BigDecimal(raw)
        : Long.parseLong(raw);

    addLiteralToken(TokenType.NUMBER, value);
}
~~~

A production implementation needs to catch NumberFormatException and emit a diagnostic instead of letting an exception escape. It must also define exponents, radices, separators, and numeric suffixes if supported by the grammar.

### String literals

Examples:

~~~text
"hello"
"customer\napproved"
"quote: \""
~~~

The lexer must handle escapes like newline, tab, quote, and backslash. If a string is unclosed before EOF, emit diagnostic LEX_UNTERMINATED_STRING.

### Raw lexeme and decoded value

The raw lexeme preserves the original source; the literal value stores the escape-decoded string. Keeping both aids the formatter and diagnostics.

### String newlines

If multiline strings are allowed, line/column must update accurately. Otherwise, a newline before the closing quote is an error.

### Literal size limits

If source is untrusted, cap string/number literal size to prevent memory exhaustion.

## 11. LexResult and Diagnostic model

The lexer may encounter multiple errors in one source. Do not merely throw on the first error.

~~~java
public enum DiagnosticSeverity {
    ERROR, WARNING, INFO
}

public record Diagnostic(
    String code,
    DiagnosticSeverity severity,
    String message,
    SourceSpan span
) {}

public record LexResult(
    List<Token> tokens,
    List<Diagnostic> diagnostics
) {}
~~~

### Stable codes

Codes like LEX_UNTERMINATED_STRING are more stable than message text. IDEs and CI can rely on codes for handling.

### Diagnostic spans

The span pinpoints the offending source slice. For EOF errors, use a zero-width span at the end of source.

### Lexer recovery

After an invalid character, the lexer can skip that character and continue. For an unterminated string, typically terminate the token/error at EOF.

### Do not use exceptions for common syntax errors

Syntax/lexical errors are expected outcomes of parsing user source. Return diagnostics; reserve exceptions for internal bugs or resource failures.

## 12. Designing the AST

The AST represents meaningful syntactic structure without preserving all formatting details.

Example source:

~~~text
let minimumAge = 18;
~~~

Corresponding AST:

~~~text
VariableDeclaration
  name: minimumAge
  initializer:
    NumberLiteral(18)
~~~

### AST and parse tree/CST

| Structure | Purpose | Contents |
|---|---|---|
| Token stream | Lexical units | Tokens, lexemes, source spans. |
| Parse tree/CST | Complete grammar structure | Rule nodes, punctuation, trivia if retained. |
| AST | Meaningful structure | Declarations, statements, expressions. |
| IR | Model for analysis/execution | Typed/resolved/normalized representation. |

### When is a CST needed?

IDE formatters/refactorings needing preserved comments, whitespace, and parentheses may require a CST or trivia. Simple compilers typically only need an AST.

### Node identity

Every node should carry a source span. A stable node ID can be added if an editor needs incremental updates or diagnostic references.

### Immutability

An immutable AST makes visitors, caching, and concurrent analysis predictable. The parser constructs nodes; semantic analysis stores results in side tables instead of mutating shared nodes.

## 13. AST model with Java records and sealed interfaces

Separate expressions and statements into distinct hierarchies.

~~~java
public sealed interface Expr
    permits LiteralExpr, NameExpr, UnaryExpr,
            BinaryExpr, CallExpr, MemberExpr, GroupExpr {
    SourceSpan span();
}

public record LiteralExpr(
    Object value,
    Token token,
    SourceSpan span
) implements Expr {}

public record NameExpr(
    Token name,
    SourceSpan span
) implements Expr {}

public record UnaryExpr(
    Token operator,
    Expr operand,
    SourceSpan span
) implements Expr {}

public record BinaryExpr(
    Expr left,
    Token operator,
    Expr right,
    SourceSpan span
) implements Expr {}

public record CallExpr(
    Expr callee,
    List<Expr> arguments,
    SourceSpan span
) implements Expr {}

public record MemberExpr(
    Expr object,
    Token member,
    SourceSpan span
) implements Expr {}

public record GroupExpr(
    Expr expression,
    SourceSpan span
) implements Expr {}
~~~

### LiteralExpr

Holds the decoded literal value and original token. NumberLiteral/StringLiteral can be split out if the type system requires it.

### NameExpr

Represents an identifier used as an expression. The resolver will look up the symbol later.

### UnaryExpr

Represents unary operators like `!` or `-`.

### BinaryExpr

Represents binary operators like `+`, `>=`, or `and`.

### CallExpr

Represents function calls. Callee can be NameExpr or MemberExpr.

### MemberExpr

Represents member access like `customer.age`. Do not collapse every member access into a string path directly in the parser; the AST preserves structure for the resolver to distinguish.

### GroupExpr

A group node can be kept if a CST/formatter needs parentheses. If the AST serves only semantics, group nodes can be omitted after the parser has used them for precedence.

## 14. AST for declarations and statements

~~~java
public sealed interface Declaration
    permits VariableDeclaration, RuleDeclaration, Statement {
    SourceSpan span();
}

public sealed interface Statement extends Declaration
    permits BlockStatement, PrintStatement, ExpressionStatement {}

public record VariableDeclaration(
    Token name,
    Expr initializer,
    SourceSpan span
) implements Declaration {}

public record RuleDeclaration(
    Token name,
    Expr condition,
    Statement action,
    SourceSpan span
) implements Declaration {}

public record BlockStatement(
    List<Declaration> declarations,
    SourceSpan span
) implements Statement {}

public record PrintStatement(
    Expr expression,
    SourceSpan span
) implements Statement {}

public record ExpressionStatement(
    Expr expression,
    SourceSpan span
) implements Statement {}
~~~

This is a minimal model. If the Java version or sealed hierarchy does not fit, regular interfaces and immutable classes can be used.

### Program root

~~~java
public record Program(
    List<Declaration> declarations,
    SourceSpan span
) {}
~~~

A root node ensures the parser always returns a consistent object even on empty source.

### RuleDeclaration

A rule contains name, condition, and action. Metadata such as priority, tags, description, and source version can be added later.

### BlockStatement

A block holds declarations/statements within a scope. Name resolution can create a dedicated scope when traversing a block.

### Source spans for the AST

A parent's span typically starts at its leading keyword and ends after its closing token. For nested nodes, child spans normally lie inside the parent's span.

## 15. Parser architecture: recursive descent

For grammars with clear declarations and statements, recursive descent is easy to implement and debug. Each nonterminal usually has one method.

The parser maintains:
- Token list.
- Current token index.
- Diagnostics.
- Helpers peek/advance/match/consume.
- Methods to parse declarations/statements/expressions.

~~~java
public final class Parser {
    private final List<Token> tokens;
    private final List<Diagnostic> diagnostics = new ArrayList<>();
    private int current;

    public Parser(List<Token> tokens) {
        this.tokens = tokens;
    }

    public ParseResult parse() {
        List<Declaration> declarations = new ArrayList<>();

        while (!check(TokenType.EOF)) {
            int before = current;
            try {
                declarations.add(declaration());
            } catch (ParseFailure failure) {
                synchronize();
            }

            if (current == before && !check(TokenType.EOF)) {
                advance();
            }
        }

        return new ParseResult(
            new Program(declarations, programSpan()),
            diagnostics
        );
    }
}
~~~

### Parser cursor

Current is the index of the next token to be read. The parser moves the cursor strictly forward in basic recursive descent.

### check

check(type) inspects the current token without consuming it.

### advance

advance consumes the current token and returns the token just consumed.

### match

matches one of the token types; if matched, consumes and returns true.

### consume

consumes the token if it matches the expected type; otherwise emits ParseFailure/diagnostic.

### EOF safety

Helpers must handle EOF safely so indexing never runs past the token list.

## 16. Parser helper methods

~~~java
private boolean check(TokenType type) {
    if (isAtEnd()) return type == TokenType.EOF;
    return peek().type() == type;
}

private Token peek() {
    return tokens.get(current);
}

private Token previous() {
    return tokens.get(current - 1);
}

private boolean isAtEnd() {
    return peek().type() == TokenType.EOF;
}

private Token advance() {
    if (!isAtEnd()) current++;
    return previous();
}

private boolean match(TokenType... types) {
    for (TokenType type : types) {
        if (check(type)) {
            advance();
            return true;
        }
    }
    return false;
}

private Token consume(TokenType type, String message) {
    if (check(type)) return advance();
    throw error(peek(), message);
}
~~~

### ParseFailure

An internal lightweight exception without heavy stack traces can be used to unwind out of the current production. The parser catches it at declaration boundaries and runs synchronization.

### Error reporting

error(token, message) records a diagnostic and returns ParseFailure. Never let ordinary syntax errors turn into NullPointerException or IndexOutOfBoundsException.

### Parser progress

After recovery, the cursor must advance or the parse loop must terminate. This prevents the parser from spinning infinitely on the same erroneous token.

## 17. Parsing declarations

Declaration is the entry point for top-level or block-level structures.

~~~java
private Declaration declaration() {
    if (match(TokenType.LET)) {
        return variableDeclaration();
    }

    if (match(TokenType.RULE)) {
        return ruleDeclaration();
    }

    return statement();
}
~~~

### Variable declaration

~~~java
private VariableDeclaration variableDeclaration() {
    Token name = consume(
        TokenType.IDENTIFIER,
        "Expected variable name"
    );

    consume(TokenType.EQUAL, "Expected '=' after variable name");
    Expr initializer = expression();
    Token end = consume(
        TokenType.SEMICOLON,
        "Expected ';' after variable declaration"
    );

    return new VariableDeclaration(
        name,
        initializer,
        span(previousStart(name), end.span())
    );
}
~~~

The span helper here illustrates the idea; an implementation should take the start from the LET keyword and the end from the semicolon.

### Rule declaration

~~~java
private RuleDeclaration ruleDeclaration() {
    Token name = consume(
        TokenType.IDENTIFIER,
        "Expected rule name"
    );

    consume(TokenType.LEFT_BRACE, "Expected '{' after rule name");
    consume(TokenType.WHEN, "Expected 'when' in rule");

    Expr condition = expression();
    consume(TokenType.SEMICOLON, "Expected ';' after condition");

    consume(TokenType.THEN, "Expected 'then' in rule");
    Statement action = statement();

    Token end = consume(TokenType.RIGHT_BRACE, "Expected '}' after rule");

    return new RuleDeclaration(
        name,
        condition,
        action,
        combineSpan(name.span(), end.span())
    );
}
~~~

This example uses the span starting from name; it can be extended to begin at the RULE keyword.

### Declaration order

The grammar allows multiple sequential declarations. The parser does not need to know whether a symbol was declared earlier or later; name resolution handles scope/order policies in the next phase.

## 18. Parsing statements

~~~java
private Statement statement() {
    if (match(TokenType.LEFT_BRACE)) {
        return blockStatement();
    }

    if (match(TokenType.PRINT)) {
        return printStatement();
    }

    return expressionStatement();
}
~~~

### Block

~~~java
private BlockStatement blockStatement() {
    List<Declaration> declarations = new ArrayList<>();

    while (!check(TokenType.RIGHT_BRACE) && !isAtEnd()) {
        declarations.add(declaration());
    }

    Token end = consume(
        TokenType.RIGHT_BRACE,
        "Expected '}' after block"
    );

    return new BlockStatement(declarations, blockSpan(end));
}
~~~

### Print

~~~java
private PrintStatement printStatement() {
    Expr value = expression();
    Token end = consume(
        TokenType.SEMICOLON,
        "Expected ';' after print expression"
    );

    return new PrintStatement(value, statementSpan(end));
}
~~~

### Expression statement

~~~java
private ExpressionStatement expressionStatement() {
    Expr value = expression();
    Token end = consume(
        TokenType.SEMICOLON,
        "Expected ';' after expression"
    );

    return new ExpressionStatement(value, statementSpan(end));
}
~~~

### Semicolon policy

If the DSL uses newlines as statement terminators, the lexer/parser must handle newline tokens or semicolon insertion. The initial project uses explicit semicolons to minimize ambiguity.

## 19. Parsing expressions by precedence levels

A common recursive-descent approach is one method per precedence level.

~~~java
private Expr expression() {
    return logicOr();
}

private Expr logicOr() {
    Expr expr = logicAnd();

    while (match(TokenType.OR)) {
        Token operator = previous();
        Expr right = logicAnd();
        expr = new BinaryExpr(
            expr, operator, right,
            combineSpan(expr.span(), right.span())
        );
    }

    return expr;
}

private Expr logicAnd() {
    Expr expr = equality();

    while (match(TokenType.AND)) {
        Token operator = previous();
        Expr right = equality();
        expr = new BinaryExpr(
            expr, operator, right,
            combineSpan(expr.span(), right.span())
        );
    }

    return expr;
}
~~~

The equality, comparison, term, and factor methods follow the same pattern.

### Left associativity

The loop constructs the AST from left to right. For `a - b - c`, the tree is `(a - b) - c`.

### Precedence

logicOr calls logicAnd; logicAnd calls equality; equality calls comparison; comparison calls term; term calls factor. Thus factor binds tighter than term, and term binds tighter than comparison.

### Why not parse every expression in a single method?

A single parseExpression method with many nested ifs easily introduces precedence bugs and becomes hard to extend.

### When to use a Pratt parser?

A Pratt parser is helpful when there are many prefix/infix/postfix operators, custom operators, or a frequently expanding expression grammar. A recursive-descent precedence ladder is easy to understand for small DSLs; Pratt is more flexible for expression-rich DSLs.

## 20. Pratt parser for expressions

A Pratt parser relies on binding power. The parser reads a prefix first, then keeps consuming operators with sufficiently high binding power.

~~~java
private Expr parseExpression(int minBindingPower) {
    Token first = advance();
    Expr left = parsePrefix(first);

    while (hasInfixOperator()) {
        Token operator = peek();
        BindingPower bp = bindingPower(operator.type());

        if (bp.left() < minBindingPower) {
            break;
        }

        advance();
        Expr right = parseExpression(bp.right());

        left = new BinaryExpr(
            left,
            operator,
            right,
            combineSpan(left.span(), right.span())
        );
    }

    return left;
}
~~~

### Prefix parser

~~~java
private Expr parsePrefix(Token token) {
    return switch (token.type()) {
        case NUMBER, STRING, TRUE, FALSE, NULL ->
            literalExpression(token);

        case IDENTIFIER ->
            new NameExpr(token, token.span());

        case MINUS, BANG, NOT -> {
            Expr operand = parseExpression(PREFIX_BINDING_POWER);
            yield new UnaryExpr(
                token,
                operand,
                combineSpan(token.span(), operand.span())
            );
        }

        case LEFT_PAREN -> {
            Expr inner = parseExpression(0);
            Token close = consume(
                TokenType.RIGHT_PAREN,
                "Expected ')' after expression"
            );
            yield new GroupExpr(
                inner,
                combineSpan(token.span(), close.span())
            );
        }

        default -> throw error(token, "Expected expression");
    };
}
~~~

### Binding power table

| Operator | Left binding power | Right binding power |
|---|---:|---:|
| OR | 10 | 11 |
| AND | 20 | 21 |
| ==, != | 30 | 31 |
| <, <=, >, >= | 40 | 41 |
| +, - | 50 | 51 |
| *, / | 60 | 61 |
| Prefix !, - | 70 | — |
| Call/member access | 80 | 81 |

These numbers are only examples. For left-associative operators, right binding power is typically higher than left under this convention; right-associative operators use a matching pair to group right to left.

### Postfix operators

Function calls and member access usually bind tightly. They can be handled inside the parsePrefix loop or as infix/postfix parselets.

### Do not mix two strategies arbitrarily

Recursive descent can handle declarations/statements while Pratt handles expressions. This is a common pairing. However, never implement the same expression grammar using two different parser paths without clear justification.

## 21. Parsing function calls and member access

Grammar:

~~~text
call -> primary ( "(" arguments? ")" | "." IDENTIFIER )* ;
~~~

Examples:

~~~text
approve(customer.id)
money.round(invoice.total, 2)
customer.address.city
~~~

### Call nodes

The callee can be a NameExpr or MemberExpr. Arguments are a list of Expr.

### Member nodes

`customer.address` creates `MemberExpr(object = customer, member = address)`. A subsequent `.city` creates a `MemberExpr` wrapping the previous node.

### Call chaining

`customer.getAddress().city` can parse into `MemberExpr(CallExpr(MemberExpr(...)), city)`.

### Argument parsing

Arguments are separated by commas; the parser must handle empty lists, trailing commas per grammar policy, and missing closing parentheses.

### Arity and types

The parser only checks structure. Whether a function exists and whether the argument count is right belong to the resolver/type checker.

## 22. Error recovery and synchronization

A useful parser does not merely stop at the first error. It can synchronize at the start of the next declaration.

Example faulty source:

~~~text
let minimumAge = 18

rule ApproveAdult {
    when customer.age >= minimumAge;
    then approve(customer.id);
}

let retryLimit = 3;
~~~

A semicolon is missing after the first declaration. The parser can report the error and then synchronize at the next rule or let keyword.

~~~java
private void synchronize() {
    if (!isAtEnd()) advance();

    while (!isAtEnd()) {
        if (previous().type() == TokenType.SEMICOLON) {
            return;
        }

        switch (peek().type()) {
            case LET, RULE, PRINT, WHEN, THEN, RIGHT_BRACE -> {
                return;
            }
            default -> advance();
        }
    }
}
~~~

### Synchronization tokens

Choose tokens that typically appear at declaration/statement boundaries. Depending on the grammar, semicolons, closing braces, let, or rule can serve as synchronization points.

### Recovery must not loop infinitely

If the parser is already on a synchronization token, failing to advance can make the outer loop repeat on the same token. The parse loop must ensure cursor progress.

### Error nodes

For an IDE, ErrorDeclaration/ErrorExpression can be added to the AST to preserve surrounding structure around errors. For a simple batch compiler, faulty nodes can be skipped while returning diagnostics.

### Error cascades

One missing delimiter can produce many spurious diagnostics. Recovery should prioritize the root error and avoid emitting excessive cascading errors.

### EOF errors

If a closing brace is missing at EOF, the diagnostic span can be zero-width at the end of source.

## 23. ParseResult and error model

The parser should return both the AST and diagnostics.

~~~java
public record ParseResult(
    Program program,
    List<Diagnostic> diagnostics
) {
    public boolean hasErrors() {
        return diagnostics.stream()
            .anyMatch(d -> d.severity() == DiagnosticSeverity.ERROR);
    }
}
~~~

### Partial AST

If the parser recovers, Program can contain declarations successfully parsed before/after errors. Consumers must check whether the AST has errors before compiling/executing.

### Parse success

Success can be defined as having no ERROR diagnostics. WARNINGs do not cause parsing to fail.

### Internal exceptions

The parser can use an internal ParseFailure to unwind out of productions. Do not expose that exception as a public result for expected syntax errors.

### Diagnostic codes

Use stable codes like PARSE_EXPECTED_SEMICOLON or PARSE_EXPECTED_EXPRESSION. Messages may be translated or reworded.

### Expected token sets

Diagnostics can include expected token types, the actual token, and source span so the IDE can offer suggestions.

## 24. AstPrinter for inspecting structure

Before having an interpreter, a tool to print the AST is needed to verify the parser produces the right tree.

Example output:

~~~text
Program
  VariableDeclaration(minimumAge)
    Literal(18)
  RuleDeclaration(ApproveAdult)
    Condition
      Binary(AND)
        Binary(GREATER_EQUAL)
          Member(customer, age)
          Name(minimumAge)
        Member(customer, isActive)
    Action
      Call(approve)
        Member(customer, id)
~~~

### Prefix notation

AstPrinter can print in prefix form to show grouping clearly:

~~~text
(and (>= (. customer age) minimumAge)
     (. customer isActive))
~~~

### Why is an AST printer helpful?

Two different source snippets can yield the same AST. An AST printer verifies precedence, associativity, and nesting without formatting noise.

### Stable output

Tests can compare AstPrinter output against an expected tree string. Keep the format stable so tests remain easy to read.

### Visitor pattern

For large ASTs, visitors allow implementing printers, evaluators, and analyzers without placing logic inside each node. Pattern matching/switches can be used if the Java version supports them.

## 25. AstVisitor and traversal

A visitor interface can define a method per node:

~~~java
public interface ExprVisitor<R> {
    R visitLiteral(LiteralExpr expr);
    R visitName(NameExpr expr);
    R visitUnary(UnaryExpr expr);
    R visitBinary(BinaryExpr expr);
    R visitCall(CallExpr expr);
    R visitMember(MemberExpr expr);
    R visitGroup(GroupExpr expr);
}
~~~

Expr can expose an accept method:

~~~java
public sealed interface Expr
    permits LiteralExpr, NameExpr, UnaryExpr,
            BinaryExpr, CallExpr, MemberExpr, GroupExpr {
    SourceSpan span();
    <R> R accept(ExprVisitor<R> visitor);
}
~~~

### Printer

AstPrinter implements `ExprVisitor<String>` and produces a string for each node.

### Evaluator

Evaluator implements `ExprVisitor<Value>` and executes expressions. This is a post-parser phase, yet serves to check whether the AST captures sufficient structure.

### Semantic analyzer

The analyzer can use visitors to resolve names, check types, and collect diagnostics.

### Visitor trade-offs

Visitors make adding new operations easy, whereas adding new nodes requires updating the visitor. For a stable AST with many operations, this is usually a good choice.

## 26. Testing the lexer

Lexer tests should verify token types, lexemes, literals, and source spans.

Example input:

~~~text
let age = 18 >= 18;
~~~

Expected token sequence:

| Index | Type | Lexeme |
|---:|---|---|
| 0 | LET | let |
| 1 | IDENTIFIER | age |
| 2 | EQUAL | = |
| 3 | NUMBER | 18 |
| 4 | GREATER_EQUAL | >= |
| 5 | NUMBER | 18 |
| 6 | SEMICOLON | ; |
| 7 | EOF | empty |

### Test token groups

- Single-character punctuation.
- Single/two-character operators.
- Keywords and identifiers.
- Integer/decimal literals.
- String escapes.
- Comments and whitespace.
- Unicode.
- Unexpected characters.
- Unterminated strings/comments.
- Empty source and EOF.

### Test source spans

Check offsets, lines, and columns at the start of the file, after newlines, and inside multiline strings/comments.

### Test keyword boundaries

For example, `rule` and `ruleName` must tokenize differently.

### Test malformed input

The lexer must emit diagnostics without crashing or looping infinitely.

## 27. Testing the parser

Parser tests should compare AST structure rather than merely asserting no exceptions were thrown.

### Variable declarations

Input:

~~~text
let count = 3;
~~~

Check that root has one VariableDeclaration named `count` with initializer `LiteralExpr(3)`.

### Rule declarations

Check name, condition tree, and action statement.

### Operator precedence

Input:

~~~text
1 + 2 * 3
~~~

The AST must be:

~~~text
(+ 1 (* 2 3))
~~~

### Associativity

Input:

~~~text
10 - 3 - 2
~~~

The AST must be:

~~~text
(- (- 10 3) 2)
~~~

### Parentheses

Input:

~~~text
(1 + 2) * 3
~~~

The AST must group addition before multiplication.

### Function calls/member access

Verify `approve(customer.id)` produces a CallExpr with a MemberExpr argument.

### Nested blocks

Verify nested declarations and statements match the scope structure.

### Error tests

Test missing semicolons, unmatched braces, missing expressions, wrong tokens, and EOF.

## 28. Sample JUnit test

~~~java
class ParserTest {
    @Test
    void multiplicationBindsMoreTightlyThanAddition() {
        SourceText source = new SourceText(
            "test.mr",
            "let result = 1 + 2 * 3;"
        );

        LexResult lexed = new Lexer(source).scan();
        ParseResult parsed = new Parser(lexed.tokens()).parse();

        assertFalse(parsed.hasErrors());

        VariableDeclaration declaration =
            assertInstanceOf(
                VariableDeclaration.class,
                parsed.program().declarations().get(0)
            );

        BinaryExpr plus =
            assertInstanceOf(BinaryExpr.class, declaration.initializer());

        assertEquals(TokenType.PLUS, plus.operator().type());

        BinaryExpr multiply =
            assertInstanceOf(BinaryExpr.class, plus.right());

        assertEquals(TokenType.STAR, multiply.operator().type());
    }
}
~~~

The example above checks concrete AST structure. Test helpers can reduce boilerplate yet must not obscure the assertion being verified.

### Golden AST tests

For larger programs, save AstPrinter output as a golden file. When the grammar changes, diffs show where the tree changed.

### Testing diagnostics

Do not check only diagnostic counts. Check error codes and source spans to ensure messages attach to the right tokens.

## 29. Property-based tests for the parser

Property-based testing can generate valid ASTs, format them back to source, and re-parse them.

Property:

~~~text
canonicalize(parse(format(ast))) == canonicalize(ast)
~~~

### AST generator

Generate literal, name, unary, binary, call, and member nodes with bounded depth.

### Source formatter

The formatter must insert necessary parentheses according to precedence so source parses back to the same tree.

### Shrinking

If round-trip fails, the shrinker reduces AST subtrees, argument counts, nesting, and literals to produce a minimal counterexample.

### Whitespace metamorphic property

Adding valid whitespace/comments must not change the canonical AST.

### Invalid source property

Generate arbitrary source within bounds and verify the parser does not crash, diagnostic spans are valid, and parsing always terminates.

### Differential parser

If a reference parser or a second grammar-generated parser exists, compare canonical ASTs across the supported corpus.

## 30. Fuzzing and resource limits

The parser is an input boundary, so adversarial inputs must be tested.

### Deep nesting

Generate thousands of nested parentheses or blocks to catch StackOverflowError. Enforce a max nesting depth or switch to an iterative parser when needed.

### Long tokens

Generate extremely long identifiers/strings to check memory/time. Cap source size and literal length.

### Backtracking

If the parser uses backtracking, craft inputs triggering many trial branches. Set a parse budget or use a grammar/algorithm with bounded worst-case complexity.

### Invalid encoding

If the API accepts bytes, test malformed UTF-8 input and decoding policy.

### Cancellation

Parsers running inside servers/editors may need a cancellation token. Verify cancellation never leaves shared state half-updated.

### Fuzz corpus

Save every crash/hang/minimized counterexample as a regression input.

## 31. Optimizing after establishing a correctness baseline

Do not optimize the parser before having a reliable grammar, AST, and tests.

### Measure phases

Measure lexing, parsing, and AST construction separately. Do not lump the entire compiler pipeline together as parser time.

### Avoid substring allocation

Tokens can store source offsets instead of copying lexemes for every token if the source buffer lives long enough.

### Compact AST

Use immutable records/nodes and avoid unnecessary duplicate metadata. If memory becomes a bottleneck, consider flat node arrays/arenas.

### Avoid repeated list copies

Use mutable builders internally and freeze into immutable lists.

### Parser reuse

Grammar metadata can be shared; cursor/token buffer/diagnostic lists must be per-invocation if mutable.

### Caching

Cache ASTs keyed by source hash, language version, and parser version. Caches must have memory bounds and invalidation.

### Parallel file parsing

Use bounded executors for independent files. Resolution/semantic phases require a dependency graph and deterministic aggregation.

### Profile before micro-optimization

Use CPU/allocation profilers to locate hotspots. Do not introduce object pools or custom data structures purely on speculation.

## 32. Extending the parser after the first version

Once the core is stable, additions can include:

### Type syntax

~~~text
let amount: Decimal = 12.50;
let tags: List<String> = ["new", "priority"];
~~~

Requires adding a type AST and parser productions.

### If/else

~~~text
if customer.isBlocked {
    print "rejected";
} else {
    approve(customer.id);
}
~~~

Requires statement nodes and grammar branches.

### Function declarations

~~~text
function isAdult(customer: Customer): Boolean {
    return customer.age >= 18;
}
~~~

Requires parameter lists, return types, and scoping.

### Imports/modules

~~~text
import commerce.customer as customer;
~~~

Requires a module resolver and dependency graph.

### Error-tolerant editor mode

Preserve partial ASTs and error nodes so the IDE can show outlines/completions while source is incomplete.

### Incremental parsing

Once source spans and stable node identities exist, subtrees unaffected by edits can be reused.

### Language versions

As the grammar evolves, sources/projects should pin a language version so parsing stays reproducible.

## 33. Project execution workflow

A practical roadmap:

1. **Lock language scope:** select declarations, statements, literals, operators, and function calls to support.
2. **Write the grammar:** specify productions, precedence, and associativity.
3. **Design source/token model:** offsets, line/column, token types, and literals.
4. **Write the lexer:** punctuation, operators, keywords, identifiers, numbers, strings, comments, and diagnostics.
5. **Write the AST:** expressions, statements, declarations, program, and source spans.
6. **Write parser skeleton:** cursor helpers, EOF handling, and parse loop.
7. **Parse declarations/statements:** variables, rules, blocks, print, and expression statements.
8. **Parse expressions:** precedence ladder or Pratt parser.
9. **Add error recovery:** synchronization and diagnostic model.
10. **Write AstPrinter:** inspect trees and precedence.
11. **Write tests:** lexer, parser, AST spans, error cases, and golden examples.
12. **Add property tests:** round-trip, whitespace invariance, and no-crash fuzz properties.
13. **Profile:** measure phases and allocations on a representative corpus.
14. **Extend:** types, functions, imports, semantic analysis, and editor support.

## 34. Definition of done for the parser/AST project

The first version of the project can be considered done when:

- The lexer recognizes all tokens in the published grammar.
- Keyword/identifier boundaries work accurately.
- Literals are decoded and validated according to policy.
- Tokens and AST nodes carry source spans.
- The parser handles all declarations/statements/expressions in scope.
- Operator precedence and associativity are tested.
- The parser produces deterministic ASTs for identical source.
- Syntax errors return diagnostics with codes and spans.
- Error recovery never loops infinitely.
- AstPrinter displays structures cleanly for inspection.
- Unit tests cover valid/invalid inputs.
- Property tests verify at least one round-trip/invariant.
- Input size/nesting have appropriate bounds.
- Main can parse example files and print AST/diagnostics.

## 35. Common mistakes when building a parser and AST

**Writing the parser before the grammar.** Methods grow ad hoc and precedence becomes inconsistent. Write the grammar and test cases first.

**Folding the lexer into the parser.** Tokenization, source positions, and comments become hard to test. Separate phases for clear contracts.

**Not storing source spans.** Diagnostics cannot pinpoint locations and refactoring becomes difficult. Attach spans to tokens and AST nodes from the start.

**Using Strings for all literals.** Type/precision information is lost and conversions repeat. Store typed literal values matching semantics.

**Parsing expressions ad hoc.** Precedence/associativity break. Use a precedence ladder or Pratt parser.

**Making the AST mirror every token.** The compiler must deal with excessive punctuation/trivia. Distinguish CST and AST.

**Dropping too much information from the AST.** Formatters/refactorings cannot preserve comments or source form. Assess tooling needs before discarding trivia.

**Throwing exceptions for every user error.** Multiple diagnostics cannot be collected and IDE experience suffers. Return ParseResult with diagnostics.

**Non-advancing error recovery.** The parser loops infinitely on faulty tokens. Guarantee cursor advance or loop termination.

**Running the resolver inside the parser.** Parsing becomes coupled to symbol tables/I/O and hard to reuse. Separate name resolution and semantic analysis.

**Sharing mutable parser state across threads.** Cursors and diagnostics suffer races. Instantiate fresh parser state per invocation.

**Tests checking only that the parser does not crash.** The AST may be wrong while tests still pass. Verify tree structures and semantic relationships.

**Unbounded nesting/input.** Can cause StackOverflow or resource exhaustion. Enforce budgets and test adversarial inputs.

## 36. Parser and AST review checklist

Upon completing the project, verify:

- Is the grammar documented with no unhandled ambiguities?
- Does the token set cover all terminals in the grammar?
- Does the lexer enforce longest-match, keyword boundaries, and a Unicode policy?
- Are source spans accurate across newlines, comments, and EOF?
- Does the AST distinguish expressions, statements, and declarations?
- Are AST nodes immutable with source spans?
- Does the parser have EOF-safe helpers and cursor progress guarantees?
- Are precedence/associativity clearly tested?
- Do calls/member accesses parse chains properly?
- Does error recovery have suitable synchronization tokens?
- Do diagnostics have codes, severities, messages, and spans?
- Does AstPrinter make tree inspection easy?
- Do unit tests cover valid, invalid, boundary, and nested inputs?
- Do property tests cover round-trip or invariants?
- Do fuzz/resource tests cover deep nesting and malformed inputs?
- Does parser state have a clear thread-safety contract?
- Are source/AST/cache lifetimes managed?

## 37. Expected deliverables after building the parser and AST

A complete first-project DSL front end typically includes:

- **Grammar specification:** declarations, statements, expressions, precedence, and associativity.
- **Source model:** source identity, offsets, line/column, and source spans.
- **Lexer:** token types, keyword table, literal scanner, comment handling, and lexical diagnostics.
- **AST model:** program, declarations, statements, expressions, and immutable node hierarchy.
- **Parser:** recursive descent for declarations/statements and precedence parser/Pratt for expressions.
- **Error handling:** parse result, diagnostic codes, synchronization, and partial AST policy.
- **AST tooling:** printer/visitor for debugging and downstream phases.
- **Test suite:** lexer tests, parser tests, AST structure, source spans, and error recovery.
- **Property/fuzz suite:** round-trip, metamorphic whitespace, malformed inputs, and resource limits.
- **Extension path:** name resolution, type checking, formatter, interpreter, compiler, and IDE integration.

Building a parser and AST is the first step in turning a set of DSL rules into a language that can be processed systematically. Start with a small grammar, a clear token model, and consistent source spans; then separate lexer, parser, and AST so each phase can be tested independently. Recursive descent fits well-structured declarations/statements, while a Pratt parser or precedence ladder handles expressions. An immutable AST lets subsequent phases such as name resolution, type checking, formatters, and interpreters operate safely. With good diagnostics, error recovery, unit/property tests, and resource limits, the parser not only processes valid programs but also reliably helps developers understand and fix erroneous source.
