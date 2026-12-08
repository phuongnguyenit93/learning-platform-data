# PEG Parsers

## 1. What Is PEG?

PEG (Parsing Expression Grammar) is a grammatical formalism used to describe how to parse an input string. PEGs are commonly used to build parsers for programming languages, configuration languages, data formats, and Domain-Specific Languages (DSLs).

The defining characteristic of PEG is **ordered choice**. When an expression has multiple alternatives, the parser tries alternatives in the order written and selects the first alternative that succeeds. Thus, the order of choices is part of the grammar's meaning.

Example of a simple PEG grammar:

~~~text
Start <- Greeting EOF
Greeting <- "hello" / "hi"
EOF <- !.
~~~

`Greeting` accepts the string `hello` or `hi`. The `/` symbol represents ordered choice: the parser tries `hello` first; only if that alternative fails does the parser try `hi`. `EOF` confirms that the input has ended so the parser does not accept a valid prefix and silently ignore trailing characters.

PEG is well suited for DSLs because the grammar can directly describe both textual structure and lexical rules, while supporting lookahead to inspect context without consuming characters. Many PEG tools can generate parsers or provide APIs for writing grammars directly in source code.

## 2. How Do PEG and CFG Differ?

PEG and CFG (Context-Free Grammar) both describe language structure, but they interpret choice differently.

- In CFG, alternatives describe possibilities of the language. The order in which alternatives are written does not change the generated language.
- In PEG, `/` is ordered choice. The parser prioritizes the earlier alternative and only tries the next alternative if the earlier one fails inside the choice expression itself.

Example:

~~~text
Choice <- "a" / "ab"
~~~

In PEG, given the input `ab`, the `a` alternative succeeds first, so `Choice` consumes only `a`. If the grammar subsequently requires a `c` character afterward, the parser does not backtrack to choose `ab` just because the rest of the sequence failed.

This is an important point when designing grammars. PEG authors must place more specific alternatives before more general ones when they want the specific alternative to take precedence.

| Criterion | CFG | PEG |
|---|---|---|
| Choice operator | Unordered alternatives | Ordered choice; the first succeeding alternative is chosen |
| Ambiguity | A string can have multiple parse trees | Parsing behavior is determined by order and PEG rules |
| Lookahead | May require separate techniques or parser strategies | Has positive and negative predicates within PEG expressions |
| Left recursion | Naturally supported by many LR parsers | Many basic PEG parsers do not support it directly; can transform grammar or use extensions |
| Common implementations | LL, LR, LALR, GLR, and corresponding parser generators | Recursive descent with backtracking, packrat parsing, or PEG parser generators |
| Grammar design | Typically resolves conflicts via grammar analysis and parser strategy | Must pay special attention to choice ordering and input consumption behavior |

PEG should not be viewed as a strictly better version of every CFG. PEG is convenient for many languages with controlled syntax, but grammars with ordered choice and recursive rules must be designed carefully.

## 3. Basic Components of PEG Expressions

PEG builds grammars from small expressions. Exact notation can vary slightly between tools, but the following operators are common.

### 3.1. Literal

A literal requires matching a fixed character string:

~~~text
Keyword <- "pipeline"
OpenBrace <- "{"
~~~

If the input at the current position begins with the specified string, the expression succeeds and consumes those characters. Otherwise, the expression fails.

Some grammars use single quotes for literals:

~~~text
Keyword <- 'pipeline'
~~~

Quote conventions, escaping, and case sensitivity depend on the PEG tool. The DSL specification should state explicitly if keywords are case-insensitive.

### 3.2. Sequence

A sequence requires sub-expressions to succeed consecutively in order:

~~~text
Declaration <- "let" Spacing Identifier Spacing "=" Spacing Expression
~~~

The parser must match the `let` keyword, whitespace, identifier name, equals sign, and expression in exact order. If any component fails, the entire sequence fails.

### 3.3. Ordered choice

The `/` operator tries alternatives from left to right:

~~~text
Boolean <- "true" / "false"
AddOp <- "+" / "-"
CompareOp <- ">=" / "<=" / "==" / "!=" / ">" / "<"
~~~

For operators sharing a prefix, place longer forms before shorter forms. In `CompareOp`, `>=` must be tried before `>`; if `>` comes first, the parser could partially match and leave the longer alternative with no chance of being chosen.

### 3.4. Zero-or-more

The `*` suffix requires the preceding expression to match zero or more times:

~~~text
Digits <- [0-9]*
Arguments <- Expression ("," Expression)*
~~~

A repeated expression can match zero times. Thus `Digits` can also match an empty string; if at least one digit is needed, use `+`.

In PEG, repetition is greedy: it takes as many matches as possible according to the expression's rule. You should not expect the parser to automatically give back iterations to rescue a trailing part of a sequence.

### 3.5. One-or-more

The `+` suffix requires at least one match:

~~~text
IdentifierStart <- [A-Za-z_]
IdentifierContinue <- [A-Za-z0-9_]*
Identifier <- IdentifierStart IdentifierContinue
~~~

`+` is equivalent to one instance of the expression followed by `*`. It is useful for digits, identifier characters, or element lists requiring at least one item.

### 3.6. Optional

The `?` suffix allows an expression to appear zero or one time:

~~~text
ReturnStatement <- "return" Spacing Expression?
~~~

This example allows a `return` statement with or without an expression in the grammar. If the DSL does not allow an empty `return`, do not use `?` at that position.

### 3.7. Positive lookahead

`&e` is a positive predicate: it checks whether expression `e` matches at the current position, without consuming any characters.

~~~text
Number <- [0-9]+ &(!IdentifierContinue)
~~~

The example above requires that no identifier-continuation character follows the digit sequence. The predicate only checks the condition at the end position; the input remains at that position for subsequent rules to process.

### 3.8. Negative lookahead

`!e` is a negative predicate: it succeeds when `e` fails at the current position, and also consumes no characters.

~~~text
Identifier <- !ReservedWord [A-Za-z_] [A-Za-z0-9_]*
~~~

This rule accepts only names that are not reserved keywords. Negative predicates are commonly used to enforce token boundaries, exclude keywords, or detect end of input.

### 3.9. Any character and character classes

`.` typically represents any single character. Character classes represent sets of characters:

~~~text
Digit <- [0-9]
Letter <- [A-Za-z]
IdentifierStart <- [A-Za-z_]
~~~

How Unicode, newlines, and character ranges are represented depends on the tool. If the DSL allows Vietnamese names or Unicode characters, the grammar and implementation must agree on how characters are recognized.

### 3.10. Grouping

Parentheses group expressions to define the scope of operators:

~~~text
Unary <- ("not" / "-") Primary
~~~

Grouping clarifies where choices apply. When a grammar grows long, use named rules to improve readability rather than nesting complex groups.

## 4. How PEG Evaluates an Expression

A PEG parser typically operates at a position in the input string. Each expression either succeeds and returns a new position, or fails.

A parse outcome can be conceptualized as:

~~~text
ParseResult
    success: true | false
    nextPosition: position after the matched portion
    value: value or syntax node (if any)
    failureInfo: error information (if failed)
~~~

This is a conceptual model, not a mandatory data type of PEG. A practical parser may return an AST, tokens, positions, or other internal state.

### 4.1. Sequence

With the grammar:

~~~text
Pair <- "a" "b"
~~~

Input `ab` makes both literals succeed consecutively. Input `ac` makes the first literal succeed but the second literal fail; therefore the entire sequence fails.

### 4.2. Ordered choice

With the grammar:

~~~text
Value <- "true" / "false"
~~~

The parser tries `true` first. If the input does not match `true`, it tries `false`. If `true` matches, the choice completes with that alternative.

### 4.3. Not backtracking out of a succeeded choice

Consider:

~~~text
Start <- ("a" / "ab") "c"
~~~

Input `abc` is processed as follows:

1. Inside the choice group, the parser tries `a` and succeeds.
2. Because the first alternative succeeded, the choice group returns the result `a`.
3. The sequence next requires `c` at the following position, but the remaining character is `b`.
4. The sequence fails. The parser does not go back into the group to swap `a` for `ab`.

To accept both `ac` and `abc`, you can place the longer alternative first:

~~~text
Start <- ("ab" / "a") "c"
~~~

However, reordering alternatives is only right when it reflects the language's intent. Do not mechanically swap order if the branches carry different semantics.

### 4.4. Greedy repetition

Consider:

~~~text
Start <- "a"* "a"
~~~

With input `aaa`, `a*` consumes all three characters; the final `a` has no characters left to match, so the sequence fails. The parser does not release a character from the repetition to make the trailing part succeed.

If the goal is at least one `a` character, the grammar should be written:

~~~text
Start <- "a"+
~~~

This example shows why you must understand repetition semantics rather than relying on the backtracking intuition of some regex engines.

## 5. Designing Ordered Choice Properly

Alternative ordering is part of a PEG grammar. A common mistake is placing a general branch before a specific branch.

### 5.1. Place longer keywords before shorter prefixes

~~~text
CompareOp <- ">=" / ">" / "<=" / "<"
~~~

If `>` is placed before `>=`, the input `>=` can be matched as `>` first, leaving `=` unhandled.

### 5.2. Place keywords before general identifiers

Suppose a DSL has the keyword `if` and identifiers:

~~~text
KeywordIf <- "if"
Identifier <- [A-Za-z_] [A-Za-z0-9_]*
~~~

If the grammar tries `Identifier` first in a choice, the input `if` can be matched as an identifier name. The solution is to try keywords first and check boundaries:

~~~text
IfKeyword <- "if" !IdentifierContinue
Identifier <- !ReservedWord IdentifierStart IdentifierContinue*
~~~

The boundary prevents `ifx` from being misrecognized as the `if` keyword.

### 5.3. Avoid letting general branches swallow special branches

For example, a string could be a regular name or a special literal:

~~~text
Primary <- SpecialLiteral / Identifier
~~~

Place `SpecialLiteral` before `Identifier` so reserved literals are recognized properly. Otherwise, negative lookahead is needed to exclude reserved names from the `Identifier` branch.

### 5.4. Factoring common prefixes

Two alternatives may start with the same sequence:

~~~text
Declaration <- "let" Spacing Identifier
             / "let" Spacing "const" Spacing Identifier
~~~

This grammar may not work as intended if the first branch accepts the `let` prefix and the choice finishes before the second branch gets a chance. You can place the specific branch first:

~~~text
Declaration <- "let" Spacing "const" Spacing Identifier
             / "let" Spacing Identifier
~~~

Or factor the common prefix out once:

~~~text
Declaration <- "let" Spacing ("const" Spacing)? Identifier
~~~

Factoring common prefixes often shortens the grammar and reduces repetition.

## 6. Lookahead and Token Boundaries

Lookahead allows the grammar to inspect upcoming characters without consuming them. This is an important tool for distinguishing keywords, identifiers, and syntactic forms with shared prefixes.

### 6.1. Recognizing keywords

~~~text
IdentifierStart <- [A-Za-z_]
IdentifierContinue <- [A-Za-z0-9_]
Identifier <- IdentifierStart IdentifierContinue*

IfKeyword <- "if" !IdentifierContinue
~~~

`!IdentifierContinue` requires that the character following `if` is not an identifier continuation character. Thus `if` is a keyword, while `ifReady` is an identifier.

### 6.2. Excluding keywords from names

~~~text
ReservedWord <- "if" !IdentifierContinue
              / "else" !IdentifierContinue
              / "while" !IdentifierContinue

Identifier <- !ReservedWord IdentifierStart IdentifierContinue*
~~~

At the start of an identifier, the parser first confirms the input is not a reserved keyword before matching the identifier character sequence.

### 6.3. Checking end of input

PEG commonly represents EOF using negative lookahead with the symbol matching any single character:

~~~text
EOF <- !.
Start <- Expression EOF
~~~

If `Expression` matches only a prefix and leftover characters remain, `EOF` fails. This prevents the parser from silently accepting a partially parsed program.

### 6.4. Non-consuming predicates

Example:

~~~text
Number <- [0-9]+ &("," / ")" / EOF)
~~~

The positive predicate checks that a comma, closing parenthesis, or end of input follows the number. The delimiter character remains at the current position for the enclosing rule to process.

Lookahead should be kept to short, easily understood conditions. Complex predicates repeated across many rules can make a grammar hard to read and hard to diagnose.

## 7. Whitespace and Comments in PEG

PEG does not automatically skip whitespace unless the grammar or tool has a convention for it. Designers must define clearly how whitespace, newlines, and comments belong to the syntax.

### 7.1. Horizontal whitespace

A DSL can define:

~~~text
HSpace <- [ \t]*
HSpace1 <- [ \t]+
~~~

`HSpace` allows zero or more spaces/tabs; `HSpace1` requires at least one. Using `HSpace1` between a keyword and a name can prevent accepting adjacent forms like `source"orders.csv"` if the DSL does not wish to allow them.

### 7.2. General whitespace

If newlines have no structural meaning, you can use:

~~~text
Spacing <- [ \t\r\n]*
~~~

If newlines terminate statements or open/close blocks, do not bundle newlines into `Spacing` everywhere. Separate `HSpace` and `Newline` so the grammar explicitly controls line structure.

### 7.3. Single-line comments

Example for a DSL using `#`:

~~~text
Comment <- "#" (!Newline .)*
Newline <- "\r\n" / "\n" / "\r"
~~~

`Comment` consumes content from `#` up to before the newline. If newlines act as statement boundaries, comments should not consume the newline themselves unless the grammar explicitly intends that.

### 7.4. Multi-line comments

A form of multi-line comment can be described as:

~~~text
BlockComment <- "/*" (!"*/" .)* "*/"
~~~

This grammar illustrates non-nested comments. If the DSL allows nested comments, this simple rule is insufficient; parser state or a dedicated recursive grammar is required.

### 7.5. Reusable whitespace-skipping rules

Some grammars adopt the convention that every token consumes trailing whitespace:

~~~text
Token <- RawToken Spacing
~~~

This reduces repeating `Spacing` in the grammar, though it must be applied consistently. If certain tokens must preserve newlines or whitespace to determine structure, separate rules are needed for them.

## 8. Building a PEG Grammar for a Small DSL

Consider a pipeline DSL:

~~~text
pipeline "daily" {
    source "orders.csv"
    filter amount >= 100 and status == "PAID"
    output "result.csv"
}
~~~

The goal is to recognize the pipeline declaration, `source`/`filter`/`output` statements, and condition expressions.

### 8.1. High-level grammar

An illustrative grammar:

~~~text
Start <- HSpace Pipeline HSpace EOF

Pipeline <- "pipeline" !IdentifierContinue HSpace1 String
            HSpace "{" Newline BodyLine* HSpace "}"

BodyLine <- HSpace (Statement / Comment)? HSpace Newline
Statement <- Source / Filter / Output

Source <- "source" !IdentifierContinue HSpace1 String
Filter <- "filter" !IdentifierContinue HSpace1 Expression
Output <- "output" !IdentifierContinue HSpace1 String

Comment <- "#" (!Newline .)*

HSpace <- [ \t]*
HSpace1 <- [ \t]+
Newline <- "\r\n" / "\n" / "\r"
EOF <- !.
~~~

This is a simplified grammar. It assumes each statement lies on one line, the pipeline body uses curly braces, and strings use double quotes. If the DSL supports multi-line expressions, semicolons, or nested blocks, the grammar must be expanded.

### 8.2. Expression grammar

To handle operator precedence, expressions can be split into layers:

~~~text
Expression <- OrExpr
OrExpr <- AndExpr (HSpace "or" !IdentifierContinue HSpace AndExpr)*
AndExpr <- CompareExpr (HSpace "and" !IdentifierContinue HSpace CompareExpr)*
CompareExpr <- AddExpr (HSpace CompareOp HSpace AddExpr)?
AddExpr <- MulExpr (HSpace AddOp HSpace MulExpr)*
MulExpr <- UnaryExpr (HSpace MulOp HSpace UnaryExpr)*
UnaryExpr <- ("not" !IdentifierContinue HSpace UnaryExpr)
           / ("-" UnaryExpr)
           / Primary
Primary <- Number / String / Identifier
         / "(" HSpace Expression HSpace ")"

CompareOp <- ">=" / "<=" / "==" / "!=" / ">" / "<"
AddOp <- "+" / "-"
MulOp <- "*" / "/"
Number <- [0-9]+ ("." [0-9]+)?
Identifier <- !ReservedWord [A-Za-z_] [A-Za-z0-9_]*
~~~

The layers from `OrExpr` down to `Primary` express precedence order: multiplication before addition, addition before comparison, comparison before `and`, and `and` before `or`. Within each iterative layer, the parser can create a left-associative tree when building the AST.

The grammar above needs definitions for `String`, `HSpace`, `ReservedWord`, delimiters, and remaining rules before use in a real parser. This section focuses on illustrating how PEG organizes precedence.

### 8.3. Handling keywords and identifiers

Keywords `and`, `or`, and `not` need boundaries so they are not split off from longer identifiers. Negative lookahead after a keyword prevents `android` from being parsed as `and` plus leftover characters.

Similarly, if the DSL has a `source` keyword, the grammar must ensure `sourceFile` remains a valid identifier where identifiers are permitted.

## 9. Expression Precedence and Associativity

PEG does not automatically determine operator precedence for a DSL. The grammar must express it through layered rules or an equivalent structure.

### 9.1. Grammar layers for precedence

For the expression:

~~~text
a + b * c
~~~

If multiplication has higher precedence than addition, the tree should be equivalent to:

~~~text
Add
├── Name(a)
└── Multiply
    ├── Name(b)
    └── Name(c)
~~~

Rules of the form `AddExpr <- MulExpr (AddOp MulExpr)*` and `MulExpr <- Primary (MulOp Primary)*` help the parser recognize that structure.

### 9.2. Left associativity

Subtraction is typically left-associative:

~~~text
10 - 3 - 2
~~~

Interpreted as:

~~~text
(10 - 3) - 2
~~~

With the grammar:

~~~text
AddExpr <- MulExpr (HSpace AddOp HSpace MulExpr)*
~~~

the parser can collect the sequence of operands and operators and then left-fold them to construct the tree. Nesting recursion differently could accidentally produce right-associativity and change the result.

### 9.3. Right associativity

Some operations or assignment operators can be right-associative:

~~~text
a = b = c
~~~

If the DSL specifies right-associative assignment, the tree takes the form `Assign(a, Assign(b, c))`. The grammar can use right recursion at the appropriate place:

~~~text
Assignment <- LogicalExpr ("=" Assignment)?
~~~

Not all operators associate the same way. The DSL specification must state precedence and associativity clearly, especially when users can combine multiple operators in a single expression.

### 9.4. Do not use PEG ordering to replace all precedence

Ordered choice resolves selection among alternatives. It does not by itself replace a layered precedence model. Using one giant rule with many choices can make expressions hard to understand and extend. Separating into layers makes the grammar easier to read and easier to construct ASTs from.

## 10. Left Recursion and How to Handle It

Left recursion occurs when a rule invokes itself at the very first position:

~~~text
Expression <- Expression "+" Term / Term
~~~

Many basic PEG parsers do not handle this form directly. A recursive descent parser can recurse infinitely because each attempt to parse `Expression` returns immediately to `Expression` at the same input position.

### 10.1. Rewriting as iteration

This can be rewritten as:

~~~text
Expression <- Term (HSpace "+" HSpace Term)*
~~~

The new grammar matches one `Term` and then repeats subsequent operator-and-`Term` pairs. When building the AST, use a left fold to preserve left associativity:

~~~text
terms = [a, b, c]
operators = [+, +]

tree = Add(Add(a, b), c)
~~~

### 10.2. Right recursion

For right-associative constructs, recursion on the right side can be suitable:

~~~text
Assignment <- LogicalExpr ("=" Assignment)?
~~~

This differs from left recursion because the parser consumes part of the input before making the next recursive call.

### 10.3. Extensions supporting left recursion

Some modern PEG parsers support direct or indirect left recursion via extended algorithms. Exact support and limitations depend on the implementation. Do not assume every PEG tool accepts left recursion; check the chosen parser's documentation and test the grammar on that exact implementation version.

## 11. Packrat Parsing

PEG can be implemented using backtracking. If the parser retries the same rule at the same position multiple times, certain grammars can cause substantial redundant work.

**Packrat parsing** uses memoization to cache the parse result of a rule at an input position. When the same rule is requested at the same position again, the parser can reuse the cached result instead of re-parsing.

### 11.1. The memoization table

The cache table can be visualized as:

~~~text
Memo[(Rule, InputPosition)] = ParseResult
~~~

For example, if the `Expression` rule is parsed at position 120, the success or failure result is stored for the pair `(Expression, 120)`. A subsequent call at that exact position can reuse the result.

### 11.2. Complexity

For a fixed grammar and a suitable memoization scheme, packrat parsing typically achieves linear time in the length of the input. In exchange, the parser caches results for many rule/position pairs, so memory consumption can be proportional to the number of rules multiplied by input length.

This guarantee is tied to the packrat model and implementation assumptions; you should not infer that every PEG parser automatically runs in linear time or has identical memory usage.

### 11.3. Advantages

- Avoids repeatedly parsing the same rule at the same position.
- Makes performance more predictable for many grammars with backtracking.
- Supports writing natural PEG grammars without manually optimizing every branch.

### 11.4. Costs and limitations

- The memo table can become large for long input files.
- Storing ASTs or large values in each result can increase memory usage.
- Semantic actions with side effects are incompatible with reusing memoized results.
- Left recursion requires extensions or additional algorithms; basic memoization alone does not resolve every case.
- Incremental parsers for IDEs need dedicated cache and invalidation policies when text changes.

### 11.5. Packrat is not a mandatory requirement of PEG

PEG is a grammar specification formalism. Packrat is an implementation strategy for PEG parsers. There are parsers using backtracking without memoization, parsers using selective memoization, and parser generators emitting code in other ways. When choosing a tool, consider both PEG semantics and the implementation's performance characteristics.

## 12. Building ASTs from PEG

A parser does not merely validate input; DSLs usually need an AST for subsequent stages to process. Node-building actions can be attached to rules or performed by a separate AST builder.

### 12.1. ASTs for expressions

With the grammar:

~~~text
AddExpr <- MulExpr (HSpace AddOp HSpace MulExpr)*
~~~

An AST builder can:

1. Receive the first `MulExpr` node.
2. Read each subsequent `AddOp` and `MulExpr` pair.
3. Create a new `BinaryExpression` from the current tree and the next operand.
4. Repeat until the end of the sequence.

Example:

~~~text
amount + fee + tax
~~~

Produces the tree:

~~~text
Add
└── Add
    ├── Name(amount)
    └── Name(fee)
└── Name(tax)
~~~

The tree representation above means `Add(Add(amount, fee), tax)`, i.e., left-associative.

### 12.2. ASTs for DSL declarations

For the declaration:

~~~text
pipeline "daily" {
    source "orders.csv"
    output "daily.csv"
}
~~~

The AST can be:

~~~text
PipelineDeclaration
├── Name("daily")
├── SourceStatement
│   └── Path("orders.csv")
└── OutputStatement
    └── Path("daily.csv")
~~~

AST nodes should store data needed by semantic analysis and runtime, such as names, expressions, parameters, source locations, and statement lists. It is not necessary to retain every delimiter if subsequent steps do not need them.

### 12.3. Semantic actions and side effects

Some PEG tools allow attaching semantic actions directly to rules. Be cautious when actions have side effects, because the parser may try a branch and then fail, or memoize results.

Prefer pure actions: create a value or node from the matched portion without writing files, mutating global state, or calling services. Side effects should occur after parsing succeeds and through a dedicated execution phase.

### 12.4. Preserving source locations

When building the AST, retain the source span of the relevant node or tokens. Source locations support:

- Reporting semantic errors at the exact name or expression.
- Displaying analysis results in an IDE.
- Mapping runtime errors back to DSL lines.
- Refactoring and code formatting.

If only parsed values are kept and source positions are discarded, later stages struggle to pinpoint the offending text segment.

## 13. Error Reporting in PEG Parsers

A parser needs to explain why input is invalid, not just return `false`. Backtracking makes choosing error messages something that must be designed carefully.

### 13.1. Farthest failure position

A common strategy is tracking the farthest input position where the parser encountered an error and the set of tokens/rules expected at that position. If multiple branches fail, the parser can use the farthest position to produce a diagnostic.

Example:

~~~text
pipeline "daily" {
    source
}
~~~

After the `source` keyword, the grammar expects a path string. The parser can report:

~~~text
daily.dsl:2:11: expected a quoted source path
~~~

Such a message is more useful than "parse failed" because it points out the kind of missing element.

### 13.2. Rule-level error labels

You can assign names to what the parser expects:

~~~text
Source <- "source" HSpace1 String
~~~

If `String` fails, the implementation can display a label like `source path`. Some parser generators support error labels or expectation names; exact declaration syntax depends on the tool.

### 13.3. Backtracking and noisy error messages

A branch may fail at a farther position yet only be a non-selected alternative. If the parser reports expectations from every tried branch, users may receive a confusing list of errors.

Tools should distinguish exploratory branch failures from the final grammar failure. You can use rule labels, commit/cut points if the implementation supports them, or design the grammar so branches distinguish themselves earlier.

### 13.4. Syntax recovery

For editors or interactive tools, the parser can attempt to continue after an error so it still builds a partial tree. For instance, if an expression is missing after `filter`, the parser can emit an `ErrorExpression` and continue at the next `output` line.

Recovery must avoid generating excessive cascading errors. Choose synchronization points such as newlines, semicolons, or closing block delimiters depending on DSL structure. Error nodes must be clearly marked so semantic analysis and runtime do not treat them as valid expressions.

## 14. Scannerless PEG vs. Separate Lexer

PEG can describe both lexical syntax and structural syntax. A scannerless parser operates directly on source characters without needing an independent lexer to produce tokens beforehand.

### 14.1. Scannerless parsing

A grammar can define:

~~~text
Identifier <- [A-Za-z_] [A-Za-z0-9_]*
Number <- [0-9]+
String <- '"' (!'"' .)* '"'
Expression <- ...
~~~

Lexical and syntactic rules live together in one grammar. This is convenient when lookahead across tokens and structures is needed, though the grammar may accumulate many rules for whitespace, boundaries, and escapes.

### 14.2. Combining a lexer with a PEG parser

Another architecture uses a lexer to create tokens first, and then a PEG parser processes the token stream:

~~~text
Source text -> Lexer -> Token stream -> PEG parser -> AST
~~~

This approach is useful if the DSL has a complex token system, needs to reuse the lexer, or needs a clear separation between lexical errors and syntax errors. The PEG parser then operates on token types instead of raw characters.

### 14.3. Which approach to choose?

| Condition | Scannerless PEG | Lexer + PEG |
|---|---|---|
| Small grammar, simple tokens | Usually concise | May add an unnecessary layer |
| Need character-level lookahead | Direct | Requires lexer to preserve appropriate info |
| Many complex literal formats | Can make the grammar long | Lexer isolates this responsibility |
| Want to reuse tokens across multiple parsers | Less convenient | More convenient |
| Need separate lexical error reporting | Can be merged into parser | Clear lexer boundary |

There is no single right choice for every project. Base the decision on grammar size, input types, available tools, and diagnostic requirements.

## 15. Implementing a PEG Parser

There are three common approaches: writing a parser manually following PEG rules, using parser combinators, or using a parser generator.

### 15.1. Hand-written parser

A team can write functions corresponding to rules:

~~~text
parsePipeline()
parseStatement()
parseExpression()
parsePrimary()
~~~

Each function takes an input position, tries expressions in order, and returns a result. This allows tight control over error messages and AST construction, though the team must manually maintain backtracking, memoization if needed, and grammar rules.

### 15.2. Parser combinators

Parser combinators are small functions or objects representing parsers that can be composed into larger parsers:

~~~text
literal("if")
sequence(keyword, spacing, expression)
choice(ifStatement, whileStatement, assignment)
many(statement)
optional(elseClause)
lookAhead(identifierBoundary)
~~~

The function names above are illustrative, not an API of a specific library. Combinators keep the grammar close to its specification, make rules easy to reuse, and can be written directly in the host language.

### 15.3. Parser generators

A parser generator takes a PEG grammar and generates parser code or corresponding runtime structures. The workflow usually involves:

1. Writing the grammar in the format supported by the tool.
2. Running the generation step if required by the tool.
3. Integrating the generated code into the project.
4. Writing an AST builder or semantic actions.
5. Invoking the parser from the application and handling diagnostics.

The advantage is that the grammar can be managed separately from runtime logic. The drawback is that the team must learn the tool's specific syntax, manage generator versions, and understand implementation limitations.

### 15.4. Integrating into a DSL application

Applications typically do not call the parser directly from everywhere. A facade can be created:

~~~java
public final class DslCompiler {
    public CompilationResult compile(String source) {
        ParseResult parseResult = parser.parse(source);
        if (!parseResult.success()) {
            return CompilationResult.failure(parseResult.diagnostics());
        }

        Ast ast = astBuilder.build(parseResult);
        return semanticAnalyzer.analyze(ast);
    }
}
~~~

The types in this example are hypothetical. The idea is to separate parsing, AST construction, and semantic analysis, while returning structured diagnostics to the caller.

## 16. Designing Maintainable PEG Grammars

The grammar is an important part of the DSL's API. When a language is used across many files or workflows, changing rule order can alter how certain inputs are parsed.

### 16.1. Name rules by concept

Names like `PipelineDeclaration`, `FilterStatement`, `Identifier`, and `StringLiteral` make the grammar easier to read than meaningless abbreviations.

### 16.2. Separate syntactic layers

Separate:

- Program-level and declaration rules.
- Statement and block rules.
- Expression rules by precedence.
- Literal, identifier, and comment rules.
- Whitespace and delimiter rules.

Layer separation allows modifying one part of the grammar with minimal impact on other parts.

### 16.3. Keep choice ordering intentional

For every ordered choice, understand:

- Which alternatives share a common prefix?
- Which alternative is more specific?
- Which branch could match a prefix of another branch?
- Is lookahead or a boundary check needed?
- If the first branch succeeds but the remainder fails, what is the desired result?

Choice ordering should be treated as a design decision that can affect compatibility, not a formatting detail.

### 16.4. Avoid empty-matching loops

An expression used with `*` or `+` must consume input whenever it succeeds. If a rule can succeed without consuming characters, repetition can fail to make progress and the parser can loop infinitely or report a grammar error.

Unsafe example:

~~~text
Empty <- [ \t]*
Bad <- Empty*
~~~

`Empty` can succeed on an empty string. Using it inside another repetition makes no progress. Ensure every iteration consumes at least one character or token.

### 16.5. Avoid grammars dependent on side effects

If a semantic action mutates external state while the parser tries a branch, backtracking may cause side effects for a branch that is ultimately discarded. Keep actions pure or defer side effects until after parsing succeeds.

### 16.6. Separate syntax from domain rules

The grammar should answer whether the input has a valid shape. The semantic analyzer should check whether names exist, types are compatible, and domain rules are satisfied.

For example, `sum(status)` may be grammatically valid because it is a function call with an expression. That `status` is a string and cannot be summed is a semantic error, not necessarily a syntax error.

## 17. Testing PEG Parsers

Grammar testing should include valid inputs, invalid inputs, boundaries, and cases sensitive to ordered choice.

### 17.1. Testing individual rules

Each important rule should have examples:

| Rule | Valid inputs | Invalid inputs |
|---|---|---|
| Identifier | `customer_id`, `_total` | `9value`, empty string |
| Number | `0`, `125`, `3.14` | `.5` if unsupported by grammar |
| String | `"orders.csv"` | String missing closing quote |
| CompareOp | `>=`, `==`, `<` | `=>` |
| Pipeline | Complete declaration | Missing closing block delimiter |

### 17.2. Testing ordered choice

For branches with shared prefixes, test both short and long forms. For example, if operators support `>` and `>=`, verify both are recognized properly rather than letting `>=` split into `>` and `=`.

### 17.3. Testing EOF

Ensure the parser rejects trailing characters:

~~~text
pipeline "daily" { }
unexpected
~~~

If the grammar parses only a prefix without requiring EOF, the initial part may succeed and `unexpected` gets ignored. The `Start` rule should confirm the entire input is consumed.

### 17.4. Testing whitespace and comments

Test:

- Leading and trailing whitespace.
- Blank lines.
- Comments after statements.
- Comments containing characters resembling braces or delimiters.
- CRLF and LF if multiple operating systems are supported.
- Tabs and spaces inside blocks.

### 17.5. Performance testing

With large or deeply nested inputs, measure:

- Parse time.
- Memory consumption.
- Number of rule invocations if the implementation provides statistics.
- Behavior on near-valid inputs that ultimately fail.
- Recursion depth and ability to handle long chains.

Long invalid inputs can trigger many failing branches. Benchmark those cases too, not just valid programs.

### 17.6. Grammar regression tests

When modifying the grammar, maintain a suite of sample DSL files and expected AST outputs. A change in choice ordering can cause the same input to be parsed differently without triggering a parser error. Comparing ASTs helps catch unintended semantic changes.

## 18. Performance and Resource Limits

PEG can be readable and deterministic, yet performance still depends on the grammar and implementation.

### 18.1. Backtracking

Multiple branches testing a long prefix can cause the parser to perform duplicate work. Memoization or grammar factoring can reduce this cost.

### 18.2. Packrat memory

Packrat typically caches results for many rule/position pairs. With very large inputs, memory can become the primary bottleneck. Selective memoization can be considered if supported by the tool and if profiling shows specific rules causing significant repetition.

### 18.3. Recursion depth

Nested expression grammars or deeply nested blocks can create deep call stacks. Engines should impose reasonable limits or use implementation techniques that avoid stack overflow on untrusted input.

### 18.4. Input size limits

If the DSL is received from users or external services, constrain:

- Text size.
- Number of tokens or AST nodes.
- Nesting depth.
- Length of strings and literals.
- Parsing time.
- Memory allocated for memoization and ASTs.

PEG does not enforce resource-limit policies automatically. That is the responsibility of the parser implementation and integrating application.

## 19. PEG in DSLs: Pros and Cons

### 19.1. Advantages

- **Explicit ordered choice:** the grammar can directly specify priority among alternatives.
- **Built-in lookahead:** positive and negative predicates help handle token boundaries and context.
- **Can be scannerless:** lexer and parser can be described within a single grammar.
- **Grammar close to DSL structure:** rules can be named after domain declarations, statements, and expressions.
- **No multi-tree ambiguity:** ordered choice determines a single parse according to PEG semantics.
- **Supports packrat:** memoization helps control repeated parsing in many implementations.

### 19.2. Limitations

- Choice ordering can cause subtle bugs if a general branch precedes a specific branch.
- Grammars must be designed carefully to avoid prefix capture.
- Left recursion is not supported by every PEG parser.
- Packrat can consume significant memory.
- Error reporting may need extra design due to backtracking.
- A large grammar with many predicates can become hard to understand if rules are not structured well.
- Semantic actions with side effects can be unsafe when the parser tries branches or memoizes.

### 19.3. When is PEG a good fit?

PEG is worth considering when:

1. The DSL has a dedicated grammar of moderate size or one that splits cleanly into rule groups.
2. Lookahead is needed to distinguish keywords, identifiers, or constructs sharing prefixes.
3. You want explicit control over priority between alternatives.
4. The team can test ordered choice and understands the parser implementation's limitations.
5. You need a parser that integrates into an application and produces ASTs for later stages.

Consider LL/LR parsers or another parser generator if the grammar relies heavily on left recursion, requires a specific tooling ecosystem, or has performance and diagnostic needs better served by those choices.

## 20. Workflow for Developing a PEG Parser for a DSL

An implementation workflow may consist of:

1. **Collect DSL examples.** Gather valid, invalid, boundary, and nested cases.
2. **Define tokens and symbols.** Specify keywords, identifiers, literals, comments, whitespace, and delimiters.
3. **Specify high-level grammar.** Describe programs, modules, declarations, statements, and blocks.
4. **Design expression grammar.** Layer by operator precedence and associativity.
5. **Order choices.** Place specific branches before general ones and factor common prefixes.
6. **Add purposeful lookahead.** Use predicates to check boundaries, keywords, and EOF.
7. **Handle left recursion.** Rewrite as iteration or use tool-supported extensions.
8. **Choose implementation.** Hand-written parser, parser combinators, or parser generator; consider packrat.
9. **Build AST and preserve source spans.** Separate syntax from semantic checking and runtime.
10. **Design diagnostics.** Attach error labels, source positions, and expectation info.
11. **Test the grammar.** Cover ordered choice, whitespace, comments, EOF, errors, and performance.
12. **Manage grammar versions.** Determine which changes remain compatible with saved DSL files.

The grammar should evolve alongside real examples. When adding a new rule, check whether its prefix overlaps with older rules or alters choice ordering. A small change in a PEG grammar can alter parsing behavior without changing surface syntax.

## 21. Common Mistakes

### 21.1. Treating `/` like unordered OR

In PEG, the first alternative that succeeds takes priority. Changing branch order can change how input is parsed. Treat ordered choice as part of the specification.

### 21.2. Placing short branches before long branches

If two branches share a prefix, the short branch may consume part of the input and prevent the long branch from being tried. Place the specific branch first or factor the common prefix.

### 21.3. Forgetting keyword boundaries

An `if` rule without a boundary can match the prefix of `ifReady`. Use lookahead to confirm the next character is not an identifier continuation character.

### 21.4. Failing to check EOF

If `Start` does not require EOF, the parser can accept a valid prefix and ignore trailing content. Always specify explicitly whether the entire source must be consumed.

### 21.5. Writing left recursion in an unsupported parser

Rules like `Expression <- Expression "+" Term / Term` can cause infinite recursion in basic PEG parsers. Rewrite as iteration and build the AST with the desired associativity, or use a verified extension.

### 21.6. Repeating a rule that can match empty

A rule inside `*` or `+` must consume input when it succeeds. Otherwise, the parser may fail to make progress.

### 21.7. Mixing side-effecting semantic actions into the parser

Backtracking can cause actions from unchosen branches to have executed. Use pure actions to build data or defer side effects until after parsing succeeds.

### 21.8. Assuming packrat solves everything

Memoization reduces repeated parsing, but it does not fix wrong grammars, poor error messages, unsupported left recursion, or excessive memory usage.

### 21.9. Testing only valid inputs

A grammar can work on simple examples yet fail on prefixes, comments, newlines, escaped strings, or near-valid inputs. Test errors and edge cases as well.

## 22. Self-Check Questions

1. What is PEG and what role does ordered choice play?
2. Distinguish choice in PEG from alternatives in CFG.
3. Explain sequence, ordered choice, `*`, `+`, `?`, positive lookahead, and negative lookahead.
4. Why does PEG need `>=` placed before `>` when defining comparison operators?
5. With the grammar `Start <- ("a" / "ab") "c"`, why does input `abc` fail?
6. How does lookahead help distinguish keyword `if` from identifier `ifReady`?
7. Why should a parser require EOF in the `Start` rule?
8. Write an expression grammar where multiplication has higher precedence than addition.
9. What problem does left recursion cause in basic PEG parsers? How can the grammar be transformed?
10. How does packrat parsing use memoization? What cost comes with it?
11. Distinguish scannerless PEG from an architecture combining a lexer with a PEG parser.
12. Why are semantic actions with side effects unsuitable when a parser has backtracking?
13. Propose a PEG grammar for a DSL declaration consisting of a name, a property list, and a statement block.
14. Which test cases should be included in a regression test suite for a PEG grammar?
