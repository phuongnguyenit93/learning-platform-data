# Grammars, Terminals, and Nonterminals

A declarative language needs syntax clear enough for humans to write requests and for machines to parse those requests consistently. A grammar describes which strings count as valid statements and how the components of a statement combine. In a grammar, the two foundational symbol kinds are **terminals** and **nonterminals**.

Terminals are the units that appear directly in the input string after lexical analysis, such as the keyword SELECT, a comma, the operator >=, an integer, or an identifier name. Nonterminals are the names of syntactic structures defined by production rules, such as Query, Expression, Predicate, or SortList. Nonterminals allow describing nested structures without enumerating every possible character string.

This distinction appears in SQL, JPQL, configuration languages, DSLs, query languages, and many data formats. It is the foundation for a parser to turn statements into syntax trees, after which semantic analysis and execution engines continue processing. Understanding grammars helps design structured DSLs, catch invalid statements early, and separate syntax from business meaning.

## 1. What Is a Grammar?

A formal grammar describes how to generate valid strings in a language. A Context-Free Grammar (CFG) is commonly represented as a 4-tuple:

\[
G = (N, T, P, S)
\]

Where:

- \(N\): set of nonterminal symbols.
- \(T\): set of terminal symbols, typically disjoint from \(N\).
- \(P\): set of production rules.
- \(S\): start symbol, belonging to \(N\).

The start symbol is the top-level structure the parser needs to recognize. Production rules indicate what sequence of terminals and/or nonterminals can replace a nonterminal.

Example of a simple arithmetic grammar:

~~~text
Expression -> Number
Expression -> Expression "+" Number
Number     -> DIGIT
~~~

Expression and Number are nonterminals. + and DIGIT are terminals. The start symbol is Expression. This grammar generates expressions like 4, 4+2, 4+2+7.

A grammar can be written in BNF, EBNF, or an equivalent notation. The notation varies, but the core idea remains a set of rules describing valid structure.

## 2. Terminal Symbols

A terminal is the basic syntactic unit a parser receives from a lexical analyzer (lexer). In a grammar, terminals are usually represented by:

- Fixed keywords: SELECT, FROM, WHERE, AND.
- Delimiters: "(", ")", ",", ";", and ".".
- Operators: =, <>, >=, +, *.
- Token groups: IDENTIFIER, INTEGER_LITERAL, STRING_LITERAL.

A terminal can be a specific character, a fixed string of characters, or a token category recognized by the lexer. For instance, a grammar can use the terminal IDENTIFIER to represent any valid name such as customer, order_id, or createdAt.

### A Terminal Is Not Necessarily a Single Character

Consider the statement:

~~~sql
SELECT customer_id
FROM orders
WHERE amount >= 100
~~~

The lexer can turn the character string into a sequence of tokens:

~~~text
SELECT
IDENTIFIER("customer_id")
FROM
IDENTIFIER("orders")
WHERE
IDENTIFIER("amount")
GREATER_EQUAL
INTEGER_LITERAL(100)
~~~

In the grammar, IDENTIFIER and INTEGER_LITERAL are terminals by token type. The strings customer_id, orders, amount, and the value 100 are the lexemes or values attached to tokens. Separating token types from token contents keeps the grammar from having to redefine every table name, column name, or number.

### Keywords and Identifiers

The lexer must recognize keywords such as SELECT and distinguish them from identifiers. Specific rules depend on the language:

- Some languages are case-insensitive for keywords.
- Some languages allow using keywords as identifiers if quoted.
- Some languages reserve certain keywords while others are contextual keywords.

For example, SELECT can be a keyword token in SQL, whereas selectName is typically an identifier. The lexer must also handle whitespace, comments, escaped strings, and multi-character operator recognition rules.

### Lexing and Parsing Are Two Different Tasks

The lexer processes input characters and produces tokens. The parser processes the token stream according to the grammar to recognize structure. For instance, the lexer may recognize >= as one GREATER_EQUAL token; the parser decides whether that token is allowed at a comparison-operator position inside an expression.

If a string has an invalid character or an unclosed string literal, the error typically belongs to the lexing stage. If tokens are valid but appear in the wrong position, the error belongs to the parsing stage.

## 3. Nonterminal Symbols

A nonterminal represents a syntactic structure group. It does not appear verbatim as a token in the input; instead, the parser recognizes it by applying production rules.

Example:

~~~text
Query        -> SelectClause FromClause
SelectClause -> "SELECT" Projection
FromClause   -> "FROM" EntityName
Projection   -> "*" | Property
Property     -> IDENTIFIER
EntityName   -> IDENTIFIER
~~~

Query, SelectClause, FromClause, Projection, Property, and EntityName are nonterminals. The strings SELECT, FROM, and IDENTIFIER are terminals.

Nonterminals break a large structure into meaningful parts. Instead of writing one giant rule for every query, the grammar can separately define the SELECT clause, data source, conditions, and ordering.

### Nonterminals Can Nest

A query can contain expressions, and expressions can contain operators and parentheses:

~~~text
Query      -> "SELECT" Projection "FROM" Source
Projection -> "*" | Property | Projection "," Property
Source     -> IDENTIFIER
Property   -> IDENTIFIER | Property "." IDENTIFIER
~~~

With this grammar, customer.name can be parsed into Property, and id, customer.name is a Projection containing multiple properties. Nesting lets the parser build a syntax tree reflecting relationships among components.

## 4. Production Rules, Start Symbol, and Epsilon

A production has the form:

~~~text
Nonterminal -> sequence of symbols
~~~

Example:

~~~text
BooleanExpr -> Comparison
BooleanExpr -> BooleanExpr "AND" Comparison
Comparison  -> IDENTIFIER "=" Literal
Literal     -> INTEGER_LITERAL | STRING_LITERAL
~~~

The two rules for BooleanExpr mean a boolean expression can be a single comparison or an existing expression extended with AND and another comparison.

### Start Symbol

The start symbol specifies what kind of structure the grammar accepts at the top level. If Query is the start symbol, the parser expects the entire input to form one Query, typically accompanied by an end-of-input token (EOF) condition to ensure no unwanted trailing content remains.

### Epsilon: The Empty String

A production can allow generating no symbols at all. The empty string is commonly written as \(\varepsilon\):

~~~text
OptionalWhere -> "WHERE" Predicate
OptionalWhere -> ε
~~~

This expresses that the WHERE clause is optional. If WHERE is present, it must be followed by a Predicate; if not, this structure generates no tokens.

Do not confuse epsilon with an empty token in the input. Epsilon is a grammar choice to add no symbols to the generated string.

## 5. BNF and EBNF

BNF (Backus-Naur Form) describes structures using productions. EBNF (Extended BNF) adds convenient notation for optionality and repetition:

| EBNF Notation | Meaning |
|---|---|
| "SELECT" | Literal terminal |
| A B | A followed by B |
| A \| B | Choose A or B |
| [ A ] | A is optional |
| { A } | A repeats 0 or more times |
| ε | Empty string |

Exact notation can differ across documentation and grammar tools; read the conventions of the parser generator in use.

EBNF example for part of a query DSL:

~~~ebnf
Query       = "SELECT", Projection,
              "FROM", EntityRef,
              [ "WHERE", Predicate ],
              [ "ORDER", "BY", SortList ] ;

Projection  = "*" | Property, { ",", Property } ;
EntityRef   = Identifier, [ Identifier ] ;
Property    = Identifier, { ".", Identifier } ;
SortList    = SortItem, { ",", SortItem } ;
SortItem    = Property, [ "ASC" | "DESC" ] ;
~~~

The grammar permits statements such as:

~~~sql
SELECT *
FROM Customer
~~~

~~~sql
SELECT id, name
FROM Customer c
WHERE c.active = TRUE
ORDER BY c.name ASC, c.id DESC
~~~

Here:

- Query, Projection, EntityRef, Property, SortList, SortItem are nonterminals.
- SELECT, FROM, WHERE, ORDER, BY, ASC, DESC, *, commas, and dots are terminals.
- Identifier is a token type name supplied by the lexer.
- The WHERE and ORDER BY clauses are optional because they are inside square brackets.
- Property lists and sort keys can repeat thanks to { ... }.

This is only a sub-grammar for illustration. A complete query language also needs literals, operators, functions, aliases, joins, grouping, comments, quoting rules, and other semantic constraints.

## 6. From Input String to Syntax Tree

Parsers typically build a parse tree or abstract syntax tree (AST) from the token stream. A parse tree shows the productions that were applied; an AST omits certain syntactic details unnecessary for subsequent steps.

Example expression:

~~~text
amount >= 100
~~~

The lexer can produce:

~~~text
IDENTIFIER("amount")
GREATER_EQUAL
INTEGER_LITERAL(100)
~~~

A simplified parse tree:

~~~text
Comparison
├── Property
│   └── IDENTIFIER("amount")
├── GREATER_EQUAL
└── Literal
    └── INTEGER_LITERAL(100)
~~~

The AST can be represented more compactly:

~~~text
GreaterThanOrEqual
├── Property("amount")
└── Integer(100)
~~~

Subsequent stages can use the AST to check whether the amount property exists, whether its type is comparable to an integer, and convert the condition into an internal representation for the engine to process.

### Derivation

Derivation is the process of replacing a nonterminal with the right-hand side of a production. Example:

~~~text
Query
=> "SELECT" Projection "FROM" EntityRef
=> "SELECT" Property "FROM" EntityRef
=> "SELECT" IDENTIFIER "FROM" IDENTIFIER
~~~

Once all nonterminals have been replaced, we obtain a string of terminals. If the input token stream matches a string generated by the grammar, it is syntactically valid.

## 7. A Grammar Does Not Decide Business Meaning by Itself

A statement can be syntactically valid yet semantically wrong. For example:

~~~sql
SELECT unknownField
FROM Customer
~~~

If the grammar only requires SELECT followed by a Property and FROM followed by an EntityRef, this statement can be accepted by the parser. However, the semantic analysis step must verify:

- Is Customer a declared entity?
- Is unknownField a persistent attribute of Customer?
- Is the attribute accessible in this context?
- Does the attribute's type fit the subsequent expression?
- Does the caller have permission to query that data?

Grammars primarily describe syntactic structure. Checking whether names exist, data types, permissions, cross-variable relations, and business constraints generally belongs to semantic analysis, type checking, or validation.

### Distinguishing the Layers

| Layer | Question | Example Error |
|---|---|---|
| Lexing | Do characters form valid tokens? | Unclosed string literal |
| Parsing | Do tokens fit the grammar structure? | Missing FROM or unbalanced parentheses |
| Semantic analysis | Does the structure make sense in the model? | Nonexistent entity or property |
| Type checking | Do operations use compatible types? | Comparing a date with an incompatible type |
| Business validation | Does the request satisfy domain rules? | Start date greater than end date |
| Planning/execution | How does the engine fulfill the request? | Expensive plan or insufficient resources |

Separating layers makes error messages more accurate and avoids cramming every business rule into the grammar.

## 8. Grammar Ambiguity

A grammar is ambiguous if at least one input string produces multiple distinct parse trees or multiple derivations corresponding to different structures.

Example arithmetic grammar:

~~~text
Expr -> Expr "+" Expr
Expr -> Expr "*" Expr
Expr -> "(" Expr ")"
Expr -> NUMBER
~~~

With input:

~~~text
2 + 3 * 4
~~~

The grammar above can produce two interpretations:

~~~text
(2 + 3) * 4
~~~

or:

~~~text
2 + (3 * 4)
~~~

The two interpretations yield different results. The language must specify that multiplication has higher precedence than addition along with the associativity rule for each operator.

### Encoding Precedence with Separate Nonterminals

The grammar can be stratified:

~~~text
Expression -> Expression "+" Term | Term
Term       -> Term "*" Factor | Factor
Factor     -> "(" Expression ")" | NUMBER
~~~

Expression handles addition, Term handles multiplication, and Factor handles parentheses or numbers. Because Term sits inside Expression, multiplication is grouped before addition.

With this grammar, 2 + 3 * 4 is parsed as:

~~~text
2 + (3 * 4)
~~~

Left-associativity is expressed via the left-recursive form of Expression and Term. However, a simple recursive descent parser normally cannot handle left recursion directly. You can transform the grammar into a non-left-recursive form or use a parser generator supporting an appropriate mechanism.

## 9. Left Recursion, Left Factoring, and Parser Choice

### Left Recursion

The production:

~~~text
Expression -> Expression "+" Term | Term
~~~

is left-recursive because the nonterminal Expression appears at the start of its own right-hand side. A naive top-down parser may recurse infinitely when attempting to parse Expression.

A language-equivalent form can be transformed into:

~~~text
Expression -> Term ExpressionTail
ExpressionTail -> "+" Term ExpressionTail | ε
~~~

The new grammar avoids direct left recursion. When building the AST, the parser or a post-processing step must associate additions to the left to preserve the intended semantics. Do not infer associativity merely because the operand list is represented using right recursion.

### Left Factoring

If two productions share a common prefix:

~~~text
Statement -> "IF" Condition "THEN" Statement "ELSE" Statement
Statement -> "IF" Condition "THEN" Statement
~~~

a top-down parser may not know which production to choose after reading the common prefix. Left factoring extracts the common part:

~~~text
Statement -> "IF" Condition "THEN" Statement ElsePart
ElsePart  -> "ELSE" Statement | ε
~~~

In a real example, you must also resolve the rule binding ELSE to the nearest IF (dangling else). A grammar or precedence rule needs to express that choice clearly.

### LL and LR at a High Level

- LL parsers typically parse left-to-right, construct a leftmost derivation, and predict productions from lookahead tokens. The grammar generally needs to avoid left recursion and may need left factoring.
- LR parsers parse left-to-right, constructing a rightmost derivation in reverse; they can handle many expression grammars with left recursion and declared precedence/associativity.
- PEG parsers use ordered choice: branch selection order matters, differing from unordered alternation in traditional CFGs.

No single parser type fits every DSL. Consider grammar complexity, error reporting quality, performance, parser generator tooling, and maintainability.

## 10. Grammar for Condition Expressions in a Declarative DSL

A data-filtering DSL can use a dedicated grammar for boolean expressions. EBNF example:

~~~ebnf
Predicate   = OrExpr ;
OrExpr      = AndExpr, { "OR", AndExpr } ;
AndExpr     = NotExpr, { "AND", NotExpr } ;
NotExpr     = [ "NOT" ], PrimaryPredicate ;
PrimaryPredicate
            = Comparison | "(", Predicate, ")" ;
Comparison  = Property, Comparator, Literal ;
Comparator  = "=" | "<>" | "<" | "<=" | ">" | ">=" ;
Property    = Identifier, { ".", Identifier } ;
Literal     = StringLiteral | NumberLiteral | "TRUE" | "FALSE" | "NULL" ;
~~~

The layers OrExpr, AndExpr, and NotExpr express precedence order:

1. NOT has the highest precedence.
2. AND groups before OR.
3. Parentheses allow authors to override grouping explicitly.

Example:

~~~text
status = "PAID" OR amount >= 100 AND active = TRUE
~~~

is interpreted with the structure:

~~~text
status = "PAID"
OR
(amount >= 100 AND active = TRUE)
~~~

The grammar tells us the statement is structurally valid. Semantic analysis still needs to verify that status, amount, and active exist, that literal types are compatible, and under which semantics NULL is handled.

## 11. Designing Maintainable Terminals and Nonterminals

When designing a grammar for a DSL, name symbols by syntactic role:

- Query, Statement, Expression: top-level structures.
- Projection, Source, Predicate, SortList: statement components.
- Identifier, StringLiteral, IntegerLiteral: token types.
- Comparison, FunctionCall, PropertyPath: specific expression forms.

Several guidelines:

1. Use terminals for keywords, punctuation, operators, and lexer-recognized token kinds.
2. Use nonterminals for structures that can nest or have multiple valid forms.
3. Define a clear start symbol for each document type or entry point.
4. Group repetition and optional rules into readable structures; avoid overly long productions.
5. Specify operator precedence and associativity.
6. Separate syntax from checks for names, types, permissions, and business rules.
7. Document special tokens, escapes, comments, whitespace, and reserved keywords.

Do not create a nonterminal for every tiny character if it makes the grammar hard to read. Conversely, do not cram the entire statement into one production; that makes the grammar hard to extend and errors difficult to pinpoint.

## 12. Testing Grammars and Error Message Quality

A grammar is part of the language interface. Changing productions can break old statements or make previously unambiguous statements ambiguous. Therefore, test both valid and invalid inputs.

### Test Case Suite

| Kind | Example | What to Verify |
|---|---|---|
| Minimal statement | SELECT * FROM Customer | Parses successfully |
| Optional components | With or without WHERE/ORDER BY | Accepts variants accurately |
| Lists | Multiple comma-separated columns | Repeats the right number of elements |
| Nesting | Parenthesized expressions | Syntax tree has correct structure |
| Operator precedence | a OR b AND c | AND groups before OR |
| Invalid token | Unclosed string | Reports lexing error |
| Invalid structure | SELECT FROM Customer | Reports parsing error at right position |
| Valid structure, invalid semantics | Nonexistent property | Parser succeeds, semantic analysis fails |

### Testing Grammar Compatibility

For an already-used DSL, keep a collection of real statements as a regression corpus. When modifying the grammar:

- Re-parse saved valid statements.
- Confirm invalid statements are still rejected.
- Compare ASTs before and after for structures not intended to change.
- Verify precedence, associativity, and error locations.
- Evaluate breaking changes and plan versioning if needed.

### Helpful Error Messages

A parser should report the error location, the unexpected token encountered, and expected token groups if possible. Example:

~~~text
Error at line 3, column 12:
Expected a property name after dot,
but encountered keyword FROM.
~~~

Clear messages help DSL authors fix statements faster. For parsers with recovery, ensure a malformed AST is never passed into the execution engine as a valid query.

## 13. From Grammar to Declarative Engine

In a query system or declarative DSL, the pipeline typically looks like:

~~~text
Source string
   |
   v
Lexer: characters -> tokens
   |
   v
Parser: tokens + grammar -> parse tree / AST
   |
   v
Semantic analysis: names, types, relations, permissions
   |
   v
Logical representation / logical plan
   |
   v
Optimizer
   |
   v
Execution engine
~~~

The grammar determines whether a statement is structurally sound. It does not dictate which algorithm the engine must use to execute it. Two statements with different ASTs can normalize to the same logical plan; a single logical plan can be turned by the optimizer into many semantically equivalent physical plans.

For example, the statement:

~~~sql
SELECT name
FROM Customer
WHERE status = 'ACTIVE'
~~~

needs the lexer to recognize tokens, the parser to build the Query structure, the semantic analyzer to verify Customer and name/status exist, and only then does the engine devise a plan to read data. Valid syntax is merely the first condition for a query to run.

This is how grammars support the goal of declarative programming: users describe the desired result in a structured language; the system parses the description, validates meaning, and chooses how to execute it.

## Conclusion

Terminals are basic syntactic units supplied by the lexer; nonterminals are structures defined by productions; the start symbol indicates what kind of input the grammar must recognize. Production rules combine these symbols into a language, while the parser uses them to create a parse tree or AST. A grammar must clearly express structure, optionality, repetition, precedence, and associativity; semantic analysis proceeds to verify names, types, and business rules. By clearly separating lexing, parsing, semantics, and execution, a declarative DSL becomes easier to understand, extend, and keep consistent in behavior.
