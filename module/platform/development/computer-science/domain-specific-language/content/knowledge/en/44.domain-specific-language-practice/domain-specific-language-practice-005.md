# Writing a Grammar

## 1. What is a grammar in a DSL?

In a Domain-Specific Language (DSL), a **grammar** is the set of rules describing how tokens combine into valid syntactic structures.

A grammar defines what form a program takes. It answers questions such as:

- What components can a DSL file contain?
- In what order is a declaration written?
- Which operators and operands make up an expression?
- What symbols start and end a block?
- What form do function calls, literals, and identifiers take?
- Which structures are valid and which must be rejected by the parser?

Example of a DSL describing policies:

~~~text
policy "Discount" {
  input order: Order;

  let eligible = order.total >= 1000000;

  if eligible {
    orders.applyDiscount(order.id, 0.05);
  }
}
~~~

The grammar describes that a policy has the policy keyword, a string name, and a block containing input declarations and statements; a statement can be a let declaration, if statement, assignment, or function call.

The grammar is part of the language specification. It is typically implemented using a parser generator like ANTLR, a hand-written parser, a PEG parser, or another parsing library.

## 2. Where does the grammar sit in the compiler pipeline?

A common pipeline:

~~~text
Source text
    |
    v
Lexer
    |
    v
Token stream
    |
    v
Parser + Grammar
    |
    v
Parse tree
    |
    v
AST
    |
    v
Semantic analysis
    |
    v
IR / Runtime / Generator
~~~

The lexer takes characters and produces tokens. The grammar dictates how the parser combines tokens into structures. The AST represents meaningful structure for subsequent phases.

The grammar does not determine complete business meaning on its own. For instance, the parser may accept an assignment to order.total, while the semantic analyzer determines whether that field exists, is writable, and has a compatible type.

### 2.1 Lexer and parser have distinct responsibilities

| Component | Input | Output | Example |
|---|---|---|---|
| Lexer | Characters | Tokens | let, identifier, number |
| Parser | Tokens | Parse tree or AST | LetDeclaration |
| Semantic analyzer | AST | Typed model / diagnostics | Type mismatch |

### 2.2 Grammar does not replace a type system

A grammar can recognize a function call syntactically:

~~~text
orders.approve(orderId);
~~~

Yet it does not necessarily know whether orders.approve is registered, accepts OrderId, or has permission to execute in the current tenant. Those checks belong to name resolution, type checking, and runtime authorization.

## 3. Starting with language requirements

Do not start writing a grammar from just one syntax example. First, identify what users need to express.

### 3.1 Identify domain concepts

List core concepts:

- Policies or workflows.
- Inputs and outputs.
- Declarations.
- Rules and conditions.
- Actions or commands.
- Expressions.
- Function calls.
- Types and values.
- Blocks and scopes.

Not every DSL needs all of these concepts. Only include a construct in the grammar when there is a real use case.

### 3.2 Collect valid examples

Write a set of sources demonstrating common use cases, from simple to complex. Examples should use consistent domain terminology and have expected outputs.

### 3.3 Collect invalid examples

Invalid examples help define grammar boundaries:

~~~text
policy "Discount" {
  let = 10;
}
~~~

~~~text
policy "Discount" {
  if order.total > {
    orders.approve(order.id);
  }
}
~~~

Specify where the parser should report errors and what additional errors it can recover to report.

### 3.4 Choose level of expressiveness

Decide whether the DSL is declarative (describing desired outcomes), imperative (describing step-by-step actions), expression-oriented (constructs mainly produce values), statement-oriented (programs are mainly sequences of statements), or hybrid.

This choice shapes grammar structure, scoping, and semantics.

## 4. Writing a syntax specification before choosing a parser

A syntax specification separates language decisions from implementation.

### 4.1 Start from a complete program

~~~text
policy "OrderApproval" {
  input order: Order;

  if order.total >= 5000000 {
    decision.requireReview("HIGH_VALUE");
  } else {
    decision.approve();
  }
}
~~~

From this example, identify:

- Program contains a policy declaration.
- Policy has a name and body.
- Body has input declarations and statements.
- If statement has a condition and block.
- There may be an else block.
- Function call has a qualified name and argument list.

### 4.2 Create a list of productions

Each production describes one structure. Example:

~~~text
program           = policyDeclaration ;
policyDeclaration = "policy" STRING "{" policyBody "}" ;
policyBody        = inputDeclaration* statement* ;
statement         = letDeclaration | ifStatement | callStatement ;
~~~

### 4.3 Define tokens separately

Separate keywords, identifiers, numbers, strings, punctuation, operators, whitespace, and comments.

### 4.4 Define precedence rules

Document which operators have higher precedence and how operators of equal precedence associate.

### 4.5 Specify optionality and repetition

Decide which parts may be omitted, appear once, or repeat multiple times. For example, a policy may have zero or more input declarations.

## 5. Basic EBNF notation

EBNF (Extended Backus–Naur Form) is a popular notation for describing grammars.

Common symbols:

| Symbol | Meaning | Example |
|---|---|---|
| **=** | Defines a production | expression = term |
| **;** | Ends a production | program = statement ; |
| **\|** | Alternation | "+" or "-" |
| **[ ... ]** | Optional, zero or one | [elseBlock] |
| **{ ... }** | Zero or more repetitions | {statement} |
| **( ... )** | Grouping | ("+" or "-") |
| terminal | Concrete token/symbol | "if" |
| nonterminal | Production name | expression |

Example:

~~~text
program           = policyDeclaration ;
policyDeclaration = "policy" STRING "{" { statement } "}" ;
statement         = letDeclaration | ifStatement | callStatement ;
letDeclaration    = "let" IDENTIFIER "=" expression ";" ;
callStatement     = functionCall ";" ;
~~~

### 5.1 Optional

~~~text
elseClause = [ "else" block ] ;
~~~

### 5.2 Repetition

~~~text
argumentList = expression { "," expression } ;
~~~

The production above requires at least one expression, followed by zero or more expressions separated by commas.

### 5.3 Zero-or-more and one-or-more

Some grammar notations use `*` for zero-or-more and `+` for one-or-more. State the chosen convention clearly because EBNF dialects can differ.

### 5.4 Terminals and nonterminals

A terminal is a token appearing in input. A nonterminal is a structure defined by another production.

### 5.5 Recursion

Grammars can use recursion to describe nested structures:

~~~text
block = "{" { statement } "}" ;
~~~

A statement can contain a block, creating multi-level nesting.

## 6. Building a grammar top-down

Top-down design starts from the largest structure and decomposes it into smaller components.

### 6.1 Program

~~~text
program = policyDeclaration EOF ;
~~~

EOF requires the parser to consume all input. Without EOF on the entry rule, the parser might accept a prefix and silently ignore remaining source.

### 6.2 Declaration

~~~text
policyDeclaration =
  "policy" STRING "{" policyBody "}" ;
~~~

### 6.3 Body

~~~text
policyBody =
  { inputDeclaration }
  { statement } ;
~~~

### 6.4 Statement

~~~text
statement =
    letDeclaration
  | ifStatement
  | assignment
  | expressionStatement ;
~~~

### 6.5 Expression

Expressions are decomposed by precedence. Do not write a single overly generic expression production if operator ordering must be controlled.

### 6.6 Check with examples

For each production, create at least one valid example and one near-valid invalid example. This reveals whether the grammar is too permissive or too restrictive.

## 7. Designing the lexical grammar

The lexer converts a character stream into a token stream.

### 7.1 Keywords

Example keywords:

~~~text
policy
input
let
if
else
true
false
null
~~~

Keywords are usually matched before identifiers, or the lexer applies an equivalent priority rule.

### 7.2 Identifiers

A simple rule:

~~~text
IDENTIFIER = LETTER { LETTER | DIGIT | "_" } ;
~~~

Specify clearly whether Unicode, special starting characters, or case sensitivity are allowed.

### 7.3 Number literals

Example:

~~~text
NUMBER = DIGIT { DIGIT } [ "." DIGIT { DIGIT } ] ;
~~~

If exponents, hex, or unit suffixes are supported, define them separately and avoid unintended overlaps.

### 7.4 String literals

Strings require rules for quotes, escape sequences, Unicode escapes, multiline strings, newline handling, and diagnostics for unterminated strings.

### 7.5 Operators and punctuation

Example:

~~~text
==  !=  <=  >=  &&  ||
+   -   *   /   %
=   <   >
(   )   {   }   ,   .   :   ;
~~~

### 7.6 Longest match

When tokens overlap, lexers usually pick the longest matching token. For example, `>=` must be recognized as a single token rather than `>` followed by `=`.

### 7.7 Comments and whitespace

Specify line comments, block comments, nested comments if any, and newline handling. Whitespace is usually skipped, though source positions must still be tracked.

### 7.8 Negative numbers

Usually tokenize the minus sign as a unary/binary operator and the digits as a number literal. The parser decides whether minus is unary or binary based on position in the expression.

## 8. Keywords and identifiers

Distinguishing keywords from identifiers must be consistent.

### 8.1 Reserved keywords

Reserved keywords cannot be used as variable or function names. This keeps the parser simple yet may constrain domain names.

### 8.2 Contextual keywords

Contextual keywords are treated as keywords only in specific syntactic positions. They are more flexible yet make the grammar and diagnostics more complex.

### 8.3 Case sensitivity

Decide whether policy and Policy are identical. Do not let the lexer, symbol resolver, and documentation apply different rules.

### 8.4 Unicode identifiers

If supporting Unicode, define character ranges, normalization, and source offset calculation. Never assume one displayed character always corresponds to one code unit.

### 8.5 Escaped identifiers

Some DSLs allow using keywords as identifiers via quoting. If supported, describe escaping and pretty-printing rules.

## 9. Building a grammar for expressions

Expressions are often the most complex part because of multiple operators and precedence levels.

### 9.1 Precedence example

A common order from highest to lowest:

1. Primary: literal, identifier, call, parenthesized expression.
2. Unary: `!`, unary `-`.
3. Multiplicative: `*`, `/`, `%`.
4. Additive: `+`, `-`.
5. Comparison: `<`, `<=`, `>`, `>=`.
6. Equality: `==`, `!=`.
7. Logical AND.
8. Logical OR.

This order is only an example. A DSL must pick precedence matching its own semantics.

### 9.2 Stratified grammar

~~~text
expression      = logicalOr ;
logicalOr       = logicalAnd { "or" logicalAnd } ;
logicalAnd      = equality { "and" equality } ;
equality        = comparison { ("==" | "!=") comparison } ;
comparison      = additive { ("<" | "<=" | ">" | ">=") additive } ;
additive        = multiplicative { ("+" | "-") multiplicative } ;
multiplicative  = unary { ("*" | "/" | "%") unary } ;
unary           = ("not" | "-") unary | primary ;
primary         = literal | functionCall | qualifiedName | "(" expression ")" ;
~~~

### 9.3 Associativity

For subtraction, left associativity is typically used:

~~~text
a - b - c
~~~

is interpreted as:

~~~text
(a - b) - c
~~~

For assignment, some languages use right associativity. The grammar must state this clearly.

### 9.4 Parentheses

Parentheses let users state grouping explicitly:

~~~text
(a + b) * c
~~~

The parser should create the corresponding expression node and preserve the source range.

### 9.5 Non-associative operators

Some comparison operators may disallow chaining:

~~~text
a < b < c
~~~

If unsupported, the grammar or semantic analyzer must report a clear error instead of interpreting it implicitly.

## 10. Left recursion and how to handle it

A grammar with direct left recursion:

~~~text
expression = expression "+" term | term ;
~~~

A standard recursive-descent parser can recurse infinitely when a production starts with itself.

### 10.1 Eliminating direct left recursion

It can be rewritten as:

~~~text
expression = term { "+" term } ;
~~~

The parser constructs an initial term, then loops over operator-term pairs.

### 10.2 Indirect left recursion

Indirect left recursion occurs when A invokes B, which leads back to A at the leading position. Analyze dependencies among productions.

### 10.3 Parser generators supporting left recursion

Some parser generators directly support certain forms of left recursion and rewrite the grammar automatically. Follow the specific tool's rules rather than assuming all generators behave identically.

### 10.4 Preserving associativity when rewriting

When eliminating left recursion, the AST builder must produce the right grouping. Do not just make the parser run while forgetting operator semantics.

## 11. Ambiguity and reducing ambiguity

A grammar is ambiguous when the same input has multiple valid parse trees under the grammar.

### 11.1 Dangling else

Example:

~~~text
if a
  if b
    action1()
  else
    action2()
~~~

Which `if` does `else` belong to? Many languages bind `else` to the nearest unmatched `if`, though the DSL must define this explicitly.

### 11.2 Common prefix

Two productions starting with the same tokens can make branch selection difficult for the parser:

~~~text
statement = identifier "=" expression
          | identifier "(" argumentList ")" ;
~~~

The parser must look ahead further or use sufficient lookahead.

### 11.3 Left factoring

The common prefix can be factored out:

~~~text
statement = identifier statementTail ;
statementTail = "=" expression
              | "(" argumentList ")" ;
~~~

### 11.4 Precedence and associativity

Expression grammars without clear precedence often cause ambiguity or unintended parse trees. Separating productions by level is a common technique.

### 11.5 Semantic disambiguation

Some languages use symbol/type information to decide how to parse. While sometimes necessary, this increases coupling between parser and semantic environment. Use only when the benefit is clear.

### 11.6 Ambiguity tests

For ambiguity-prone constructs, save example inputs and expected parse trees. Test both valid cases and cases that must be rejected.

## 12. Writing a grammar with ANTLR

ANTLR is a popular parser generator. A grammar can describe both parser rules and lexer rules in a single file.

Example condensed grammar for a policy DSL:

~~~antlr
grammar Policy;

program
    : policyDeclaration EOF
    ;

policyDeclaration
    : POLICY STRING LBRACE policyBody RBRACE
    ;

policyBody
    : inputDeclaration* statement*
    ;

inputDeclaration
    : INPUT identifier COLON typeName SEMI
    ;

statement
    : letDeclaration
    | ifStatement
    | assignment
    | expressionStatement
    ;

letDeclaration
    : LET identifier ASSIGN expression SEMI
    ;

ifStatement
    : IF expression block (ELSE block)?
    ;

block
    : LBRACE statement* RBRACE
    ;

assignment
    : qualifiedName ASSIGN expression SEMI
    ;

expressionStatement
    : expression SEMI
    ;

expression
    : logicalOr
    ;

logicalOr
    : logicalAnd (OR logicalAnd)*
    ;

logicalAnd
    : equality (AND equality)*
    ;

equality
    : comparison ((EQ | NEQ) comparison)*
    ;

comparison
    : additive ((LT | LTE | GT | GTE) additive)*
    ;

additive
    : multiplicative ((PLUS | MINUS) multiplicative)*
    ;

multiplicative
    : unary ((STAR | SLASH | PERCENT) unary)*
    ;

unary
    : (NOT | MINUS) unary
    | primary
    ;

primary
    : literal
    | functionCall
    | qualifiedName
    | LPAREN expression RPAREN
    ;

functionCall
    : qualifiedName LPAREN argumentList? RPAREN
    ;

argumentList
    : expression (COMMA expression)*
    ;

qualifiedName
    : identifier (DOT identifier)*
    ;

typeName
    : identifier
    ;

identifier
    : IDENTIFIER
    ;

literal
    : NUMBER
    | STRING
    | TRUE
    | FALSE
    | NULL
    ;

POLICY : 'policy';
INPUT  : 'input';
LET    : 'let';
IF     : 'if';
ELSE   : 'else';
TRUE   : 'true';
FALSE  : 'false';
NULL   : 'null';
AND    : 'and';
OR     : 'or';
NOT    : 'not';

ASSIGN : '=';
EQ     : '==';
NEQ    : '!=';
LTE    : '<=';
GTE    : '>=';
LT     : '<';
GT     : '>';
PLUS   : '+';
MINUS  : '-';
STAR   : '*';
SLASH  : '/';
PERCENT: '%';

LPAREN : '(';
RPAREN : ')';
LBRACE : '{';
RBRACE : '}';
COMMA  : ',';
DOT    : '.';
COLON  : ':';
SEMI   : ';';

NUMBER
    : DIGIT+ ('.' DIGIT+)?
    ;

STRING
    : '"' (ESCAPE | ~["\\\r\n])* '"'
    ;

IDENTIFIER
    : LETTER (LETTER | DIGIT | '_')*
    ;

LINE_COMMENT
    : '//' ~[\r\n]* -> skip
    ;

WS
    : [ \t\r\n]+ -> skip
    ;

fragment ESCAPE
    : '\\' ["\\nrt]
    ;

fragment LETTER
    : [a-zA-Z_]
    ;

fragment DIGIT
    : [0-9]
    ;
~~~

This is an educational example. A production-ready grammar must additionally decide on Unicode, escape sequences, comments, numeric formats, source mapping, error recovery, and real-world constructs.

### 12.1 Parser rules and lexer rules

In ANTLR, parser rules normally start with a lowercase letter; lexer token rules start with an uppercase letter. Fragment rules can only be used inside lexer rules.

### 12.2 Lexer rule ordering

Keywords are defined before IDENTIFIER so the tool applies priority rules on equal-length matches. Longest match and rule ordering must be understood per ANTLR's behavior.

### 12.3 Entry rule and EOF

Having EOF in the entry rule ensures the entire file is parsed. Otherwise, trailing tokens at the end may be silently ignored depending on how the parser is invoked.

### 12.4 Generated parser

ANTLR generates a lexer/parser and visitors/listeners from the grammar. Generated code is an artifact; normally edit the grammar source and regenerate, rather than editing the generated parser directly.

## 13. Choosing a parser generator vs. a hand-written parser

No single choice fits every DSL.

| Approach | Advantages | Limitations |
|---|---|---|
| ANTLR/LL parser generator | Clear grammar, good tooling and diagnostics | Must learn tool and grammar constraints |
| LALR parser generator | Fits well-structured grammars | Conflicts require handling and debugging |
| PEG parser | Ordered choice, expressive grammar | Ordered choice can shadow branches |
| Recursive descent | Direct control over logic and diagnostics | More manual code |
| Pratt parser | Concise for expressions and precedence | Declarations/statements built separately |

### 13.1 Parser generator

Fits when the grammar is a key artifact to read, review, and maintain as a specification. The tool can provide parse trees, listeners, visitors, and error strategies.

### 13.2 Recursive descent

Fits small grammars, tightly controlled syntax, or customized diagnostics. Each production typically corresponds to a parse method.

### 13.3 Pratt parser

Pratt parsing excels for expressions with many prefix/infix operators and precedences. The parser uses binding power to decide which operator to parse next.

### 13.4 Combining techniques

Recursive descent can handle declarations/statements while a Pratt parser handles expressions. What matters is clear boundaries and testability.

## 14. Building an AST from a parse tree

A parse tree mirrors grammar structure. An AST should reflect concepts needed by the compiler and tooling.

### 14.1 Parse tree and AST differ

A parse tree typically retains terminals and intermediate nodes for every production. An AST can drop parentheses, semicolons, and grammar nodes with no lasting meaning.

### 14.2 Example

Source:

~~~text
let total = price * quantity;
~~~

AST:

~~~text
LetDeclaration
  name: total
  initializer:
    BinaryExpression
      operator: MULTIPLY
      left: NameExpression(price)
      right: NameExpression(quantity)
~~~

### 14.3 Preserving source location

AST nodes typically need source spans for diagnostics, editor navigation, and code generation mapping.

### 14.4 Immutable AST

An immutable AST makes passes easier to reason about and prevents unintended state mutation. If annotations from semantic analysis are needed, create a typed model or side table.

### 14.5 Visitor

Visitors separate operations from node structures, such as AST printers, type checkers, evaluators, and generators.

### 14.6 Do not let the AST mirror every token

Creating an AST node for every punctuation token is unnecessary. Store trivia/comments separately if formatters or refactorings need them.

## 15. Error handling and parser recovery

The parser must handle both valid and invalid inputs.

### 15.1 Useful diagnostics

A diagnostic should include a stable error code, severity, clear message, source URI/range, expected token or construct when helpful, and related locations if applicable.

### 15.2 Panic-mode recovery

The parser can skip tokens until a synchronization point such as a semicolon or closing brace to continue finding errors.

### 15.3 Error nodes

The AST can contain ErrorExpression or InvalidStatement so downstream phases know that region is invalid.

### 15.4 Avoiding cascades

If an expression is already invalid, do not emit dozens of secondary diagnostics from the semantic analyzer assuming the node is complete.

### 15.5 Unterminated strings/comments

The lexer needs dedicated diagnostics and appropriate source ranges. Do not silently treat the remainder of the file as valid tokens.

### 15.6 Recovery is testable behavior

Test malformed source and expected diagnostics to ensure editors still give useful feedback while users are mid-edit.

## 16. Grammar and source positions

Source location is crucial for compilers, editors, and formatters.

### 16.1 Offset conventions

Specify zero-based or one-based offsets, end-exclusive or end-inclusive bounds, counting bytes/UTF-16 code units/Unicode code points, and zero-based or one-based lines/columns.

### 16.2 Newlines

Support LF, CRLF, or both per policy. Source mapping must be consistent across lexer, parser, and editor protocol.

### 16.3 Unicode

A displayed character can span multiple code points or code units. Do not increment columns by UTF-8 byte counts if the contract uses UTF-16.

### 16.4 Trivia

Comments and whitespace may not appear in a semantic AST, yet formatters or refactoring tools may need them stored in the token stream or concrete syntax tree.

## 17. Grammars for declarations, statements, and blocks

### 17.1 Declarations

Declarations introduce names or structures that can be referenced:

~~~text
let discountRate = 0.05;
~~~

The grammar must specify keywords, identifiers, assignment tokens, expressions, and terminators.

### 17.2 Statements

Statements express actions or control flow:

~~~text
if order.total > 1000 {
  orders.approve(order.id);
}
~~~

### 17.3 Blocks

~~~text
block = "{" { statement } "}" ;
~~~

Blocks group statements and may introduce scopes. The grammar defines structure; the semantic analyzer defines how declarations inside blocks are scoped.

### 17.4 Terminators

Choose mandatory semicolons, newline sensitivity, or automatic terminator insertion rules. Automatic semicolon insertion can make grammars harder to understand unless tightly specified.

### 17.5 Optional separators

If trailing commas are allowed in argument lists, reflect this clearly in the grammar and test both with and without commas.

## 18. Grammars for types and function calls

### 18.1 Type references

~~~text
typeReference = qualifiedName [ typeArguments ] ;
~~~

If generics exist, define delimiters and how to distinguish them from operators.

### 18.2 Function calls

~~~text
functionCall =
  qualifiedName "(" [ argumentList ] ")" ;
~~~

### 18.3 Named arguments

~~~text
argument = [ identifier ":" ] expression ;
~~~

If both positional and named arguments are supported, specify whether mixing them is permitted and what ordering is valid.

### 18.4 Qualified names

~~~text
qualifiedName = identifier { "." identifier } ;
~~~

The grammar recognizes the name path. The semantic resolver determines the actual symbol and permissions.

### 18.5 Type grammar is not type checking

A grammar can parse `List<Order>`, yet the type checker must confirm `Order` exists and `List` accepts that type.

## 19. Grammars for comments and formatting

Comments and whitespace affect user experience even though they usually do not affect semantics.

### 19.1 Line comments

~~~text
// Validate the order before payment
~~~

### 19.2 Block comments

~~~text
/*
  Multi-line explanation
*/
~~~

If nested block comments are allowed, specify how the lexer handles nesting.

### 19.3 Documentation comments

A special comment form can attach to declarations to generate API documentation. Define which node a comment binds to.

### 19.4 Whitespace-insensitive vs. newline-sensitive

A DSL can ignore newlines like Java or use newlines as separators like some scripting languages. Newline-sensitive grammars need clear rules for line continuations and multiline expressions.

### 19.5 Formatter

A formatter should operate on an AST or concrete syntax tree containing enough information. The grammar and formatter must agree on canonical layout.

## 20. Verifying the grammar with tests

Do not wait until the compiler is complete to test the grammar.

### 20.1 Positive tests

Each major production needs valid inputs, including nested structures, optional clauses, and boundaries.

### 20.2 Negative tests

Test missing tokens, misplaced tokens, unclosed delimiters, expressions missing operands, and invalid keywords.

### 20.3 Precedence tests

Use expressions with multiple operators and assert AST grouping.

### 20.4 Ambiguity tests

Create inputs with common prefixes or dangling elses to confirm the parser selects the defined interpretation.

### 20.5 Golden tests

Snapshot token streams, parse trees, AST dumps, and diagnostics to catch unintended changes.

### 20.6 Property tests

Useful properties:

- Parsing, pretty-printing, and re-parsing preserves semantics.
- The formatter is idempotent.
- Token ranges stay within source bounds.
- The parser does not crash on random inputs within resource limits.

### 20.7 Fuzz tests

Fuzz the lexer/parser with malformed inputs, Unicode, deep nesting, and escape sequences. Bound CPU/memory so tests do not exhaust resources.

## 21. Checking grammars and parser conflicts

Some parser generators emit warnings about ambiguities or conflicts.

### 21.1 FIRST and FOLLOW

FIRST(A) is the set of terminals that can begin strings derived from A. FOLLOW(A) is the set of terminals that can appear immediately after A in some derivation.

For LL parsers, FIRST/FOLLOW verify whether the parser can pick a production based on lookahead.

### 21.2 LL(1)

An LL(1) parser reads left to right, builds a leftmost derivation, and uses one lookahead token. LL(1) grammars are usually straightforward to implement via recursive descent, though not every language must be restricted to LL(1).

### 21.3 Shift/reduce conflicts

In an LR parser, a conflict indicates the parser does not know whether to shift the next token or reduce the current production.

### 21.4 Reduce/reduce conflicts

Multiple productions can be reduced at the same position. This usually signals the grammar needs re-analysis.

### 21.5 Conflict resolution

Some tools allow precedence declarations or rule priorities. Use them deliberately and document semantics; never suppress warnings merely to make a build pass.

## 22. Optimizing a grammar while preserving readability

A grammar is living language documentation. Optimizing for the parser should not make the grammar harder to read than necessary.

### 22.1 Left factoring

Factor out common prefixes so the parser chooses branches clearly.

### 22.2 Removing unused productions

Dead productions clutter the grammar and mislead readers about supported syntax.

### 22.3 Avoiding rule duplication

Create shared nonterminals when semantics match. Do not merge rules that merely look similar yet behave differently.

### 22.4 Meaningful naming

Names like policyDeclaration, functionCall, and comparisonExpression are clearer than rule1 or item2.

### 22.5 Modularizing the grammar

For large DSLs, split lexer, expression, declaration, and statement grammars or use grammar imports as the tool permits.

### 22.6 Commenting the grammar

Document the rationale behind precedence, ambiguity resolution, and legacy syntax. Do not repeat what a rule obviously states.

## 23. Versioning and grammar evolution

A grammar is a public language contract when users write source against it.

### 23.1 Adding syntax

Adding constructs is often compatible, yet may turn a word previously allowed as an identifier into a keyword. Check existing sources.

### 23.2 Changing keywords

Renaming a keyword can break parsing of old sources. Aliases may be kept across a migration window.

### 23.3 Changing precedence

Changing precedence can make the same source produce a different AST without any syntax error. This is a very sensitive semantic change.

### 23.4 Removing syntax

Mark syntax deprecated, provide diagnostics, and publish a migration guide before removal in a language version or major release.

### 23.5 Language versions

A compiler can support multiple grammar versions or choose the grammar based on the version declared in source/project configuration.

### 23.6 Persisted AST/IR

If ASTs or IRs are serialized, assign separate schema versions and compatibility policies. Never assume an internal parse tree is a stable storage format.

## 24. Security when writing a grammar

Grammars and parsers process potentially untrusted inputs.

### 24.1 Input size limits

Limit source size, token count, and literal length where appropriate.

### 24.2 Nesting limits

Deep nesting can cause stack overflow or excessive memory usage. The parser/runtime must cap depth and report errors cleanly.

### 24.3 Avoiding catastrophic backtracking

For regex lexers or backtracking parsers, inspect patterns that could trigger exponential processing time.

### 24.4 No execution during parsing

The parser should only build structure and diagnostics. Never make host API calls or perform side effects during parsing.

### 24.5 Safe error output

Do not dump source containing secrets or sensitive data into broad logs. Diagnostics should excerpt only what is necessary.

### 24.6 Resource budgets

Enforce timeouts, memory budgets, or cancellation for parsing large inputs if the environment requires it.

## 25. Workflow for writing a grammar from scratch

A practical workflow:

1. **Identify use cases:** what operations and concepts must the DSL express?
2. **Write examples:** create valid and invalid sources.
3. **Choose lexical policy:** identifiers, keywords, literals, comments, and operators.
4. **Define top-level:** program, module, or document structure.
5. **Define declarations:** policies, functions, variables, types, or imports.
6. **Define statements:** blocks, conditionals, loops, assignments, and commands.
7. **Define expressions:** primary, unary, binary, and precedence.
8. **Write EBNF:** separate productions and name them clearly.
9. **Choose parser approach:** parser generator, recursive descent, or Pratt.
10. **Implement lexer/parser:** retain source locations and EOF handling.
11. **Map parse tree to AST:** keep only meaningful structure.
12. **Define diagnostics:** codes, severities, ranges, and recovery.
13. **Write tests:** positive, negative, precedence, ambiguity, and golden.
14. **Check resources/security:** nesting, input size, and parser behavior.
15. **Document:** syntax reference, examples, and grammar version.
16. **Prepare evolution:** deprecation, compatibility, and migration.

## 26. Comprehensive example: writing a grammar for a policy DSL

Suppose a DSL is needed to describe order approval policies.

### 26.1 Requirements

The language needs named policies, typed inputs, local variables, Boolean conditions, if/else, function calls with arguments, arithmetic, and comparison expressions.

### 26.2 Source example

~~~text
policy "OrderApproval" {
  input order: Order;

  let highValue = order.total >= 5000000;

  if highValue {
    decision.requireReview("HIGH_VALUE");
  } else {
    decision.approve();
  }
}
~~~

### 26.3 Draft EBNF

~~~text
program = policyDeclaration EOF ;

policyDeclaration =
  "policy" STRING "{" policyBody "}" ;

policyBody =
  { inputDeclaration } { statement } ;

inputDeclaration =
  "input" IDENTIFIER ":" typeName ";" ;

statement =
    letDeclaration
  | ifStatement
  | assignment
  | expressionStatement ;

letDeclaration =
  "let" IDENTIFIER "=" expression ";" ;

ifStatement =
  "if" expression block [ "else" block ] ;

block =
  "{" { statement } "}" ;

assignment =
  qualifiedName "=" expression ";" ;

expressionStatement =
  expression ";" ;

expression =
  logicalOr ;

logicalOr =
  logicalAnd { "or" logicalAnd } ;

logicalAnd =
  equality { "and" equality } ;

equality =
  comparison { ("==" | "!=") comparison } ;

comparison =
  additive { ("<" | "<=" | ">" | ">=") additive } ;

additive =
  multiplicative { ("+" | "-") multiplicative } ;

multiplicative =
  unary { ("*" | "/" | "%") unary } ;

unary =
  ("not" | "-") unary | primary ;

primary =
    literal
  | functionCall
  | qualifiedName
  | "(" expression ")" ;

functionCall =
  qualifiedName "(" [ argumentList ] ")" ;

argumentList =
  expression { "," expression } ;

qualifiedName =
  IDENTIFIER { "." IDENTIFIER } ;
~~~

### 26.4 Expected AST

For the condition:

~~~text
order.total >= 5000000
~~~

The AST can be:

~~~text
BinaryExpression(GREATER_OR_EQUAL)
  left:
    MemberAccess
      target: NameExpression(order)
      member: total
  right:
    NumberLiteral(5000000)
~~~

### 26.5 Semantic checks

After parsing, the semantic analyzer verifies that order was declared in input, Order has a total field, total has a suitable numeric type, highValue is inferred as Boolean, decision.requireReview exists, arguments passed to functions match types, and the principal has capability to invoke decision commands.

### 26.6 Diagnostics

If written as:

~~~text
if order.total >= {
  decision.approve();
}
~~~

The parser should report a missing expression after the `>=` operator and point to the appropriate location. It can recover at the closing block brace to continue analyzing the rest.

### 26.7 Test plan

Create fixtures for valid policies, inputs missing types, ifs missing blocks, precedence, nested calls, string escapes, unknown tokens, and Unicode source ranges.

### 26.8 Outcome

The grammar creates a clear syntax contract. The parser checks form, the AST retains necessary structure, and the semantic analyzer verifies domain meaning before runtime.

## 27. Common mistakes when writing a grammar

### Writing the grammar from implementation instead of domain

The grammar mirrors internal host classes or methods.

**Remedy:** start from use cases and domain terminology.

### One overly general expression production

The parser struggles to control precedence and associativity.

**Remedy:** stratify expressions by level or use a Pratt parser.

### Not requiring EOF

The parser may accept a prefix of the source and ignore trailing tokens.

**Remedy:** use an entry rule that consumes the entire input.

### Not defining a keyword policy

Identifiers can suddenly become keywords when new syntax is added.

**Remedy:** reserved/contextual keyword policies and compatibility tests.

### Omitting source ranges

The parser runs yet editors and diagnostics cannot point to exact locations.

**Remedy:** store token spans and offset conventions from the start.

### Treating the parser as a type checker

The grammar accepts syntax yet the compiler fails to validate symbols/types.

**Remedy:** separate parsing from semantic analysis.

### Suppressing parser conflicts

The build succeeds yet the grammar remains ambiguous or selects the wrong branch.

**Remedy:** understand conflicts, add examples, and resolve deliberately through structure or precedence.

### Editing generated parsers directly

Edits are lost on regeneration and grammar source no longer reflects implementation.

**Remedy:** edit grammar source and regenerate artifacts.

### Not testing malformed inputs

The parser may crash or emit a diagnostic cascade while the user is mid-edit.

**Remedy:** negative, recovery, and fuzz tests.

### Not managing language versions

Changing precedence or keywords can silently alter the meaning of old source.

**Remedy:** language versions, deprecation, and migration policies.

## 28. Self-check questions

1. What does a grammar describe in a DSL?
2. How do the responsibilities of lexer, parser, and semantic analyzer differ?
3. Why should valid and invalid examples be collected before writing a grammar?
4. With what symbols does EBNF represent alternation, optionality, and repetition?
5. How do terminals and nonterminals differ?
6. Where does top-down grammar design begin?
7. How must the lexer handle keywords, identifiers, literals, and operators?
8. How does longest match disambiguate operators?
9. Why is the minus sign usually tokenized separately from number literals?
10. How do precedence and associativity determine the parse tree?
11. What issue can direct left recursion cause in a recursive-descent parser?
12. How does left factoring resolve common prefixes?
13. What is an ambiguous grammar? Give a dangling-else example.
14. How are ANTLR parser rules and lexer rules distinguished?
15. When should you choose a parser generator, recursive descent, or a Pratt parser?
16. How do a parse tree and an AST differ?
17. Why does an AST need source locations?
18. How do parser recovery synchronization points and error nodes work?
19. Which source offset conventions need to be defined?
20. How do FIRST, FOLLOW, and parser conflicts help analyze a grammar?
21. What tests are needed for a grammar?
22. Why should a grammar be versioned?
23. What security risks must be considered when parsing untrusted input?
24. What steps make up a workflow for writing a grammar from domain requirements to tests?

Writing a grammar is the step that turns domain requirements into a clear syntactic contract for a DSL. When lexical rules, productions, precedence, associativity, ambiguity, AST mapping, diagnostics, and tests are designed deliberately, the parser processes source consistently and provides a stable foundation for semantic analysis, tooling, and runtime.
