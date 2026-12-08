# Parser Combinator Frameworks for DSLs

## Learning Objectives

After this lesson, learners will be able to:

- Explain parser combinators and how to build parsers from small composable components.
- Distinguish parser combinators from grammar-generator parsers and handwritten parsers.
- Understand the parser model as a transformation over input, results, and read state.
- Use primitive parsers and combinators such as sequence, choice, map, bind, many, optional, and separated lists.
- Design parsers for expressions, statements, blocks, and nested DSL structures.
- Handle precedence, associativity, left recursion, and backtracking.
- Build typed ASTs with source spans and helpful diagnostics.
- Organize a parser framework into reusable modules within a workbench.
- Test parsers with valid inputs, invalid inputs, boundary cases, and randomized data.

## 1. What Is a Parser Combinator?

A parser combinator is a technique for building parsers by combining smaller parsers into larger ones. Each parser takes a slice of input, attempts to recognize a construct, and returns a result along with the next read position. Combination functions (combinators) let you sequence parsers, choose between parsers, repeat parsers, or transform results.

Instead of describing an entire grammar in a separate specification file and running a parser generator tool, programmers can write the grammar directly in the host programming language. An integer parser can be combined with a plus-sign parser and an expression parser to form an arithmetic parser.

DSL example:

~~~text
let total = quantity * unitPrice + shippingFee
~~~

A parser can be built in layers:

- A parser recognizing the `let` keyword.
- A parser recognizing a variable name.
- A parser recognizing the assignment operator.
- A parser recognizing an expression.
- A parser combining those parts into a variable declaration.

Each component can be tested independently and reused across multiple rules.

Parser combinators are particularly useful when a DSL requires a configurable grammar, context-dependent grammar, plugin-extensible syntax, or a workbench that supplies parsers for multiple document types. They also suit small and medium-sized DSLs whose grammars can be expressed clearly in code.

## 2. Core Idea: A Parser Is a Composable Value

A parser can be modeled as a function that takes input and returns one of two outcomes:

- Success: the parsed value and the continuation position.
- Failure: error information and the position where the error occurred.

Simplified model:

~~~text
Parser<T> : Input -> ParseResult<T>

ParseResult<T> =
    Success(value: T, nextPosition)
  | Failure(error, position)
~~~

In practice, a parser may also carry lexer state, source spans, backtracking information, how much input was consumed, and a list of diagnostics.

For example, an integer parser receives the input:

~~~text
"123 + 4"
~~~

It returns the value `123` and the position immediately after the character `'3'`. The next parser may start at the space or the plus sign depending on how the lexer or parser handles whitespace.

### 2.1. A Parser Need Not Build an AST Immediately

A parser can return literal values, tokens, AST nodes, intermediate data structures, or syntax validation results. In a DSL compiler, the result is typically a typed AST. In an editor, the parser may produce a syntax tree preserving tokens and source trivia. In a configuration parser, it may return configuration objects directly.

### 2.2. Combinators Are Functions Taking Parsers and Returning Parsers

Conceptual examples:

~~~text
map(parser, transform)
sequence(parserA, parserB)
choice(parserA, parserB)
many(parser)
optional(parser)
~~~

These combinators construct new parsers. Because a new parser shares the same interface, it can be combined further with other parsers.

### 2.3. Compositionality

An expression parser does not need to know how the variable-name parser works internally. It simply invokes the existing variable-name parser. This creates a clean separation between lexical, syntactic, and semantic rules.

## 3. Parser Combinators vs. Other Parsing Approaches

There are several ways to implement parsers. No single approach is best for every DSL.

| Approach | How Grammar Is Described | Strengths | Common Limitations |
|---|---|---|---|
| Parser combinators | Functions and combinators in code | Small components, reusable, easy to configure | Can become hard to read for large, deeply nested grammars |
| Parser generator | Declarative grammar, code generation tool | Centralized grammar, strong static analysis | Requires a code-gen step and toolchain management |
| Handwritten recursive descent | Functions per rule | Easy to control and debug | Can duplicate code without abstraction |
| Pratt parser | Functions handling expressions via binding power | Very well suited for expression grammars | Must organize the rest of the grammar separately |
| PEG parser | Prioritized choice grammar | Supports ordered choice and lookahead | Backtracking and rule ordering must be well understood |
| GLR/Earley/LR | General parsing algorithms | Handles complex grammars | Configuration and runtime can be more complex |

Parser combinators typically produce recursive-descent or PEG-style parsers. Exact behavior depends on the library: some libraries backtrack automatically, some require marking backtrack points, and some support incremental parsing.

### 3.1. When to Use Parser Combinators

Suitable when the grammar is built from reusable parts, syntax is extended via plugins or configuration, you want to unit-test small parsers, you need direct integration with the host language's type system, or the DSL has nested syntax with a relatively clear structure.

### 3.2. When to Consider Other Approaches

If the grammar is very large, has many conflicts, requires strong static conflict analysis, or needs a standardized toolchain, a parser generator may be more appropriate. If the DSL consists mostly of expressions with custom operators, a Pratt parser can be simpler than using general combinators for every precedence level.

## 4. Primitive Parsers

Primitive parsers are the most basic parsers, typically provided out of the box by the framework. Larger parsers are built from them.

### 4.1. Recognizing a Single Character

A parser can match a single character satisfying a predicate:

~~~text
char('+')
satisfy(isDigit)
anyCharacter
~~~

For example, `satisfy(isDigit)` matches a digit at the current position. If the next character is not a digit, the parser fails.

### 4.2. Recognizing a Fixed String

A literal parser matches an exact string:

~~~text
string("rule")
string("when")
string("then")
~~~

Keyword boundaries must be checked. If `string("if")` accepts the beginning of the identifier `"ifdef"`, the lexer or parser must inspect the following character to confirm it is a standalone keyword.

### 4.3. End of Input

An EOF parser confirms no unprocessed input remains:

~~~text
document = sequence(program, eof)
~~~

Without an EOF check, the parser might accept a valid program at the start of a file and silently ignore trailing garbage at the end.

### 4.4. Informative Parser Failures

A good primitive parser should report failures with the expected position, actual character or token, the failing parser kind, how much input was consumed, and context information if available. This lets higher-level combinators synthesize better diagnostics.

## 5. Sequence: Combining Parsers in Order

Sequence runs multiple parsers consecutively. All components must succeed in order.

Variable declaration grammar example:

~~~text
variableDeclaration =
    sequence(
        keyword("let"),
        identifier,
        symbol("="),
        expression
    )
~~~

The parser above matches:

~~~text
let total = quantity * price
~~~

If any child parser fails, `sequence` fails and reports the error location.

### 5.1. Keeping Results of Each Part

A sequence may return a tuple:

~~~text
(keywordToken, name, equalsToken, value)
~~~

However, ASTs usually do not need to retain `keywordToken` and `equalsToken` as semantic values. Use `map` to construct the node:

~~~text
map(
    sequence(keyword("let"), identifier, symbol("="), expression),
    (_, name, _, value) => VariableDeclaration(name, value)
)
~~~

### 5.2. Sequences with Multiple Elements

A block can be described as:

~~~text
block =
    sequence(
        symbol("{"),
        many(statement),
        symbol("}")
    )
~~~

Whitespace and comments can be handled at the token layer or via a lexeme combinator wrapping terminal parsers.

### 5.3. Sequence Does Not Imply Adjacent Characters

If the grammar permits whitespace between tokens, the parser must handle whitespace explicitly or use token parsers that skip trivia. Do not assume `sequence` skips whitespace automatically unless the framework specifies so.

## 6. Choice: Selecting One of Several Parsers

Choice tries alternative parsers. A succeeding parser produces the result; if the first parser fails, the framework may try the next parser depending on its backtracking policy.

For example, a statement can be a declaration, an assignment, or an expression statement:

~~~text
statement =
    choice(
        variableDeclaration,
        assignment,
        expressionStatement
    )
~~~

### 6.1. Choice Ordering

With ordered choice, parser order matters. An earlier parser can consume input before a later parser runs. If the first parser matches an overly broad prefix, subsequent branches may never be tried.

For example, if an identifier parser runs before a keyword parser without keyword classification, keywords can be misread as identifiers.

### 6.2. Backtracking

Suppose parser A reads part of the input and fails. Depending on framework semantics, it might not try parser B if A already consumed input, might rewind to the start position and try B, might backtrack only when A is wrapped in `try`/`attempt`, or might use lookahead to select a branch before consuming input.

The policy must be explicit because it affects both correctness and performance.

### 6.3. Distinguishing Consumed Failures from Empty Failures

Many frameworks distinguish:

- Empty failure: the parser failed without consuming input.
- Consumed failure: the parser consumed some input before failing.

Choice typically tries the next branch after an empty failure. A consumed failure may be treated as a committed error because the parser entered a specific branch and progressed into its structure.

### 6.4. Avoiding Ambiguous Choices

If multiple branches share a common prefix, design lookahead or factor leading tokens. Otherwise, the parser may backtrack repeatedly and emit confusing diagnostics.

## 7. Mapping and Transforming Parser Results

Parsers often return intermediate data. The `map` combinator transforms that value into the desired node or data type.

Example:

~~~text
integer =
    map(digits, parseInteger)

identifier =
    map(identifierCharacters, makeIdentifier)

variableDeclaration =
    map(
        sequence(keyword("let"), identifier, symbol("="), expression),
        (_, name, _, value) => VariableDeclaration(name, value)
    )
~~~

### 7.1. Map Does Not Change How Input Is Read

`map` only transforms the value after the inner parser succeeds. It should not consume extra input or alter the read position.

### 7.2. Bind or flatMap

Some parsers need to choose the next parser based on the value just parsed. `bind`/`flatMap` supports this case.

For example, a literal type may determine how the value portion is parsed:

~~~text
typedValue =
    bind(typeName, type =>
        parserForType(type)
    )
~~~

This is useful for syntax dependent on declared types or directives. However, data-dependent parsing can make the grammar harder to analyze statically.

### 7.3. Applicative vs. Monadic Style

`sequence` and `map` usually suffice to express most grammars. `bind`/`flatMap` is more powerful because later parsers depend on earlier results. Restricting `bind` to cases that truly need it keeps the grammar easier to read and analyze structurally.

## 8. Repetition: `many`, `many1`, and `optional`

Repetition combinators describe lists and optional elements.

### 8.1. `many`

`many(parser)` matches zero or more occurrences:

~~~text
arguments = many(expression)
~~~

The parser can return an empty list if zero elements match.

### 8.2. `many1`

`many1(parser)` requires at least one element:

~~~text
nonEmptyArguments = many1(expression)
~~~

If the input has no matching element, the parser fails.

### 8.3. `optional`

`optional(parser)` accepts zero or one occurrence:

~~~text
returnStatement =
    sequence(
        keyword("return"),
        optional(expression)
    )
~~~

The result can be `Some(expression)` or `None`.

### 8.4. Repetition Must Guarantee Progress

A classic pitfall is passing a parser to `many(parser)` that can succeed without consuming input. In that case, the loop can run forever.

For instance, `optional(identifier)` always succeeds with `None` without advancing the cursor. Placing it directly inside `many` can cause an infinite loop if the framework does not detect it.

The framework should check the cursor position before and after each iteration, report an error if the parser succeeds without making progress, and enforce depth or iteration limits where resource protection is needed.

### 8.5. Separated Lists

Argument lists are commonly comma-separated:

~~~text
arguments = separatedBy(expression, symbol(","))
~~~

There are typically two variants: `sepBy` allows an empty list; `sepBy1` requires at least one item. Specify explicitly whether trailing commas are permitted.

### 8.6. Lists with Trailing Separators

A grammar might allow:

~~~text
permissions = [Read, Write, Approve,]
~~~

A combinator can be built from a separated list plus an optional trailing separator. Avoid letting the parser consume a comma and then fail on the next element without backtracking properly.

## 9. Whitespace, Comments, and Lexemes

A DSL parser must handle whitespace and comments consistently. Two architectures are common.

### 9.1. Direct Character-Level Parsing

Each rule parser handles whitespace directly. This is flexible, but repetitive and prone to forgetting whitespace handling in some rule.

### 9.2. Token-Level Parsing

A lexer produces tokens and discards unnecessary whitespace/comments. Parser combinators then run over the token stream. This keeps the grammar cleaner, especially when the DSL has string literals, escape sequences, Unicode identifiers, multi-line comments, and lexer modes.

### 9.3. Lexeme Combinator

A `lexeme` combinator runs a token parser and then skips trailing trivia:

~~~text
lexeme(parser) =
    sequence(parser, whitespaceAndComments)
    |> keepFirst
~~~

Keywords, identifiers, and symbols can then all be defined via `lexeme`.

### 9.4. Space Consumer

A space consumer accepts permitted whitespace and comments. Specify whether it handles spaces, tabs, LF and CRLF, single-line comments, multi-line comments, and nested comments if supported by the DSL.

### 9.5. Context-Sensitive Whitespace

An indentation-sensitive DSL cannot strip all whitespace prior to parsing. In such cases, the lexer must emit `INDENT` and `DEDENT` tokens, or the parser must track leading column positions.

## 10. Building Expression Grammars

Expressions are often the trickiest part of a DSL because of multiple precedence levels and associativity rules.

Example:

~~~text
total = base + quantity * unitPrice
~~~

Multiplication must bind tighter than addition.

### 10.1. Precedence-Layered Grammars

A common approach defines each precedence level as its own parser:

~~~text
expression = comparison

comparison =
    chainLeft(addition, comparisonOperator)

addition =
    chainLeft(multiplication, addOperator)

multiplication =
    chainLeft(unary, multiplyOperator)

unary =
    choice(
        prefixOperatorAndUnary,
        primary
    )

primary =
    choice(
        numberLiteral,
        stringLiteral,
        functionCall,
        propertyAccess,
        identifier,
        parenthesizedExpression
    )
~~~

Here `chainLeft` is a combinator or helper that parses a sequence of operands with left-associative operators.

### 10.2. Associativity

For subtraction, the expression:

~~~text
10 - 3 - 2
~~~

is typically interpreted as:

~~~text
(10 - 3) - 2
~~~

This is left associativity. Exponentiation may be right-associative:

~~~text
2 ^ 3 ^ 2
~~~

becoming:

~~~text
2 ^ (3 ^ 2)
~~~

The parser must encode the exact rule for each operator.

### 10.3. Chain Combinators

`chainLeft(parser, operator)` parses the first operand, then parses pairs of operator and operand, folding results left-to-right until no operator remains.

Pseudocode:

~~~text
function chainLeft(term, operator):
    return sequence(term, many(sequence(operator, term)))
        |> foldLeft
~~~

### 10.4. Prefix and Postfix Operators

Prefix operators precede operands, such as logical negation or unary minus. Postfix operators follow operands, such as null checks or DSL-defined postfix operators. If supported, define their precedence relative to calls and property access.

### 10.5. Function Calls and Property Access

Constructs like:

~~~text
customer.address.city
calculate(order.total)
~~~

typically have high precedence. You can build a postfix parser that chains property accesses and calls onto a primary expression.

## 11. Left Recursion and How to Handle It

A grammar exhibits left recursion if a rule invokes itself in the first position without consuming input.

Example:

~~~text
Expression = Expression "+" Term | Term
~~~

If implemented directly via recursive descent, the parser can recurse infinitely on itself before reading a single character.

### 11.1. Eliminating Left Recursion

The grammar can be rewritten into a non-left-recursive form:

~~~text
Expression = Term ("+" Term)*
~~~

Then fold the list of operators and operands into a left-associative AST.

### 11.2. Using Chain Combinators

`chainLeft` is a natural way to express left-associative operator chains without left recursion.

### 11.3. Pratt Parsers

For expression grammars with many operators, a Pratt parser uses binding power to determine precedence. It can be integrated as a component inside a parser combinator framework.

### 11.4. Packrat or Memoization

Some parser frameworks support memoization to avoid re-evaluating parsers at the same position. Memoization can support certain recursive grammars, though it does not automatically solve all forms of left recursion. Know exactly which grammar classes your library supports.

## 12. Lookahead, `try`, and Backtracking

Backtracking allows the parser to try one parse path and rewind if it fails.

### 12.1. Positive Lookahead

Lookahead checks whether a parser can succeed without consuming input:

~~~text
lookAhead(keyword("rule"))
~~~

It is useful for choosing branches or checking prefixes.

### 12.2. Negative Lookahead

Negative lookahead succeeds when the inner parser fails. For instance, an identifier can consume characters until encountering a non-identifier delimiter.

### 12.3. `try` or `attempt`

A `try` combinator allows backtracking even when the inner parser already consumed part of the input. It helps with branches sharing prefixes, though overusing it can push errors back to the start position and force repeated re-parsing.

### 12.4. Backtracking Has a Cost

If multiple branches repeatedly re-parse a long input segment, parse time can spike sharply. On ambiguous grammars, certain inputs can exhibit severe computational complexity.

Use lookahead to distinguish branches early, place specific branches before general ones, avoid unbounded backtracking, use memoization where appropriate, and keep grammars minimally ambiguous.

### 12.5. `cut` or `commit`

Some frameworks provide a `commit`/`cut` combinator indicating that once a sufficiently distinctive prefix is recognized, no other branches should be tried. This avoids backtracking and improves diagnostics.

For example, after reading the `rule` keyword and the opening quote of the rule name, the parser can commit to the rule declaration branch.

## 13. Parsers for DSL Constructs

Parser combinators build larger rules from small parsers.

### 13.1. Identifiers

~~~text
identifier =
    map(
        sequence(
            satisfy(isIdentifierStart),
            many(satisfy(isIdentifierContinue))
        ),
        joinCharacters
    )
~~~

Start and continuation character rules must match the DSL specification. If Unicode is allowed, use Unicode categories and a documented normalization policy.

### 13.2. Literals

A literal parser can choose between numbers, strings, booleans, and null:

~~~text
literal =
    choice(
        numberLiteral,
        stringLiteral,
        booleanLiteral,
        nullLiteral
    )
~~~

Ordering and keyword recognition must prevent `trueValue` from parsing as boolean `true` followed by leftover `Value`.

### 13.3. Property Access

~~~text
propertyAccess =
    sequence(
        identifier,
        many(sequence(symbol("."), identifier))
    )
~~~

The result can be a list of names or a nested access tree.

### 13.4. Function Calls

~~~text
functionCall =
    sequence(
        identifier,
        symbol("("),
        separatedBy(expression, symbol(",")),
        symbol(")")
    )
~~~

If the DSL supports named arguments, the parser must distinguish positional arguments from named arguments.

### 13.5. Blocks

~~~text
block =
    between(
        symbol("{"),
        many(statement),
        symbol("}")
    )
~~~

If a block may be empty, `many(statement)` fits. If at least one statement is required, use `many1`.

### 13.6. Rule Declarations

~~~text
ruleDeclaration =
    sequence(
        keyword("rule"),
        stringLiteral,
        symbol("{"),
        optional(conditionClause),
        actionClause,
        symbol("}")
    )
    |> buildRule
~~~

A production parser must also handle comments, source spans, and diagnostics for each component.

## 14. Building ASTs and Preserving Source Spans

Parsers usually produce ASTs so subsequent phases can check types, optimize, and generate code.

Example:

~~~text
BinaryExpression {
    operator: Add
    left: Identifier("subtotal")
    right: BinaryExpression {
        operator: Multiply
        left: Identifier("quantity")
        right: Identifier("unitPrice")
    }
}
~~~

### 14.1. Typed ASTs

Every node should have an explicit type. This keeps semantic analysis from guessing what data a node holds.

Examples:
- `LiteralExpression`.
- `IdentifierExpression`.
- `BinaryExpression`.
- `FunctionCallExpression`.
- `VariableDeclaration`.
- `ConditionalStatement`.
- `RuleDeclaration`.

### 14.2. Source Spans

Each node can record its start offset, end offset, line and column if needed, and source file or document ID. Source spans let diagnostics highlight the exact code region.

### 14.3. Token Spans vs. Node Spans

A token span records the location of a single token. A node span covers the entire syntactic construct. For example, the span of a `FunctionCall` can start at the function name and end after the closing parenthesis.

### 14.4. Preserving Comments and Trivia

An AST may discard comments for conciseness. If the workbench requires a formatter, documentation extractor, or refactoring tools, use a CST or attach trivia to tokens/nodes.

### 14.5. Synthetic Nodes

Some nodes are produced by the parser or a desugaring pass and do not map directly to source tokens. Mark synthetic nodes or maintain origin mappings so tools can explain where they came from.

## 15. Error Handling and Diagnostics

A parser needs to do more than just report pass or fail. A practical framework must generate clear error messages.

### 15.1. Expected Tokens

If the parser expects a closing parenthesis but hits EOF, the diagnostic should report the error location, expected character or token, actual token or EOF, and the enclosing parsing context.

Example:

~~~text
rules.dsl:12:18: Expected ')' to close function call, found end of file.
~~~

### 15.2. Aggregating Errors Across Choices

When multiple branches fail, the framework can select the error at the farthest position reached by the parser and merge the sets of expected tokens at that position. This is usually much more helpful than reporting only the error from the final branch.

### 15.3. Context Labels

A parser can be tagged with a descriptive label:

~~~text
label("function argument", expression)
~~~

When it fails, the diagnostic can say "in function argument" instead of listing dozens of low-level tokens.

### 15.4. Error Severity

Severities can include Error, Warning, Hint, and Information. Parsers usually emit errors; linters or semantic analyzers may emit the other levels.

### 15.5. Avoiding Duplicate Diagnostics

Backtracking can generate many speculative failures that are not the true error. The framework should keep the best error by position and input consumption rather than surfacing every internal failure.

## 16. Error Recovery

In an editor, users routinely type incomplete code. The parser must recover so it can still provide structure for the rest of the document.

### 16.1. Panic-Mode Recovery

The parser skips tokens until reaching a synchronization point such as a semicolon, closing brace, or keyword starting the next statement. For example, when a statement has a syntax error, the parser can skip to a newline or closing brace to resume parsing.

### 16.2. Insertion Recovery

The parser assumes a token is missing and inserts a synthetic token to continue. For instance, a missing closing parenthesis before a newline. Synthetic tokens must be flagged so formatters or editors do not treat them as real source tokens.

### 16.3. Deletion Recovery

The parser may skip an unexpected token if the subsequent token lets parsing continue safely. Do not delete tokens indiscriminately, as that can distort meaning.

### 16.4. Error Nodes

The AST can include `ErrorExpression` or `ErrorStatement` nodes. Downstream phases know which regions are invalid and avoid crashing when traversing those nodes.

### 16.5. Structural Recovery

If the parser knows it is inside a function call, it can synchronize at commas or closing parentheses. If inside a block, it can synchronize at the closing brace or the start of the next statement.

### 16.6. Recovery Limits

Overly aggressive recovery can generate cascades of spurious nodes and secondary diagnostics. Cap the error count, prevent non-advancing loops, and preserve unrecognized source spans intact.

## 17. Lexer Integration: Character-Level vs. Token-Level Parsing

Parser combinators can operate directly on characters or on tokens produced by a lexer.

### 17.1. Character-Level Parsers

Advantages include needing no separate lexer, ease of building parsers for small formats, and seamless mixing of lexical and syntactic rules.

Limitations include repetitive whitespace handling across rules, trickier source positions and comments, and careful management of multi-character tokens and string modes.

### 17.2. Token-Level Parsers

A lexer turns input into tokens:

~~~text
LET IDENTIFIER(total) EQUAL IDENTIFIER(quantity)
STAR IDENTIFIER(unitPrice) PLUS IDENTIFIER(shippingFee)
~~~

The parser operates on tokens rather than raw characters. This fits DSLs with keywords, literals, comments, strings, and multiple modes.

### 17.3. Tokens Carrying Source Spans

Each token should carry its lexeme or semantic value and source span. When the parser constructs an AST node, its span can merge the spans of the first and last tokens.

### 17.4. Trivia Channels

Whitespace and comments can stay on a trivia channel for formatters and editors while the parser consumes only primary tokens.

### 17.5. Sharing the Lexer Across the Workbench

If the formatter, syntax highlighter, and parser all require lexical structure, the workbench should reuse a shared lexer or token model so components do not disagree on token boundaries.

## 18. Extensible Grammars and Plugins

A parser combinator framework can support dynamically composed grammars, fitting workbenches that allow extensions.

### 18.1. Parser Registry

The workbench can register parsers for Expressions, Statements, Type declarations, Annotations, or Embedded language blocks. A plugin can contribute new syntax by registering a parser at a defined extension point.

### 18.2. Plugin Priority Ordering

If multiple plugins register parsers for the same grammar slot, the framework must specify trial order, priority declarations, whether overriding core parsers is allowed, conflict detection, and error reporting when two extensions are incompatible.

Parse results must never depend on nondeterministic plugin load order.

### 18.3. Grammar Versioning

The parser needs to know which DSL version or language profile is active. Syntax introduced in a newer version should not accidentally be accepted under an older profile.

### 18.4. Feature Flags

Certain syntactic constructs can be toggled via project configuration. The parser can accept a `ParserConfig` or `LanguageProfile` to decide which parsers are enabled.

### 18.5. Plugin Isolation

Parser plugins execute code inside the workbench process. If plugins are untrusted, restrict permissions or run them in isolation. Never allow a parser arbitrary access to files, networks, or sensitive data merely because it registered into the grammar.

## 19. Organizing a Parser Combinator Framework

A framework should separate the core parser engine from a specific DSL's grammar.

An illustrative module layout:

~~~text
parser-framework/
    core/
        Parser
        ParseResult
        InputCursor
        SourceSpan
        Diagnostic
    combinators/
        sequence
        choice
        map
        bind
        many
        optional
        separatedBy
        lookAhead
        attempt
    token/
        Token
        TokenStream
        Lexeme
        Trivia
    grammar/
        ExpressionParser
        StatementParser
        DeclarationParser
    ast/
        Expression
        Statement
        Declaration
    recovery/
        Synchronization
        ErrorNode
        RecoveryStrategy
    integration/
        LanguageServerAdapter
        FormatterAdapter
~~~

### 19.1. Core API

Core should define the parser interface, input cursor, parse result, and diagnostics. Combinators should not depend on any specific grammar.

### 19.2. Combinator Library

Combinators should share consistent semantics for backtracking, input consumption, errors, and source positions. Function names should accurately reflect behavior.

### 19.3. Grammar Module

The DSL grammar uses combinators to define expressions, statements, declarations, and documents. This module should not contain file I/O or editor UI details.

### 19.4. AST Module

The AST should remain decoupled from how the parser is implemented whenever possible. This allows swapping parsers or adding another frontend without rewriting the entire semantic analyzer.

### 19.5. Workbench Adapter

The workbench adapter translates parse results, diagnostics, and source spans into editor or language server protocols. Parser core should not depend directly on a specific editor's API.

## 20. Example: Building a Parser Combinator from Scratch

Suppose a DSL supports addition, multiplication, integers, and parentheses.

### 20.1. Minimal Parser Model

~~~text
Parser<T> {
    parse(input, position) -> Result<T>
}

Result<T> =
    Success(value, nextPosition)
  | Failure(error, errorPosition, consumed)
~~~

### 20.2. Digit Primitive

~~~text
digit =
    satisfy(character => character is between '0' and '9')
~~~

### 20.3. Integer Parser

~~~text
integer =
    map(many1(digit), digits => parseNumber(digits))
~~~

### 20.4. Symbol Parser

~~~text
symbol(text) =
    lexeme(string(text))
~~~

### 20.5. Primary Expression

~~~text
primary =
    choice(
        integerLiteral,
        between(symbol("("), expression, symbol(")"))
    )
~~~

### 20.6. Multiplication

~~~text
multiplication =
    chainLeft(
        primary,
        map(symbol("*"), _ => Multiply)
    )
~~~

### 20.7. Addition

~~~text
addition =
    chainLeft(
        multiplication,
        map(symbol("+"), _ => Add)
    )
~~~

### 20.8. Expression and Document

~~~text
expression = addition
document = sequence(expression, eof)
~~~

Given the input:

~~~text
2 + 3 * (4 + 1)
~~~

The AST can be:

~~~text
Add(
    Integer(2),
    Multiply(
        Integer(3),
        Add(Integer(4), Integer(1))
    )
)
~~~

The AST shows multiplication grouped tighter than addition. An evaluator can then compute the result or a compiler can emit code.

## 21. Parser Combinators and Semantic Analysis

A parser determines syntactic structure. It does not necessarily know whether a variable name is declared or whether types are compatible.

Example:

~~~text
let total = customer.name + 10
~~~

The parser can build a valid AST even though adding a string and a number is unsupported by the DSL.

The semantic analyzer builds the symbol table, resolves `customer` and `name`, determines the types of both operands, checks whether `+` supports that pair of types, and emits a diagnostic if invalid.

### 21.1. Do Not Put Business Logic in the Parser

If a parser directly queries database schemas or invokes services to resolve names, it becomes hard to test and ceases to be a pure parser. Keep syntax parsing separate, then run semantic analysis with the appropriate context.

### 21.2. Context-Dependent Parsing in Select DSLs

Some syntax genuinely depends on prior declarations, such as generic types or grammar-extending directives. In those cases, the parser can accept an immutable parse context or symbol snapshot. Distinguish this grammar context from full semantic validation.

### 21.3. Parse Results vs. Semantic Results

Distinct result types can be used:

~~~text
ParseResult<AST>
SemanticResult<TypedAST>
CompileResult<IR>
~~~

Separating stages gives diagnostics clear origins and responsibilities.

## 22. Incremental Parsing in a Workbench

Editors re-analyze documents repeatedly while users type. Re-parsing an entire file after every keystroke can become slow.

### 22.1. Incremental Parsing

An incremental parser reuses syntax tree subtrees unaffected by edits. It identifies the edited region and updates only affected nodes.

### 22.2. Do Parser Combinators Support Incremental Parsing?

Not every parser combinator library is incremental. Support can be added using versioned input cursors, memoization keyed by parser ID and position, dependency tracking, region-based reparsing, and syntax nodes with stable identities.

This machinery is more complex than one-shot parsing and must be designed upfront if the workbench requires instant feedback on large documents.

### 22.3. Memoization

Memoization caches a parser's result at a given position. When the parser is invoked again with the same input version and position, the framework can reuse the cached result.

Cache keys must include every factor affecting the outcome, such as grammar version or parse context. Keying solely by position after input changes produces stale results.

### 22.4. Invalidation

When text changes, cached parse results depending on the edited region must be invalidated. Changing a declaration can affect context-dependent parses elsewhere, so the dependency model must be well defined.

### 22.5. Cancellation

Editor parsers should support cancellation to abort obsolete work when the user keeps typing. Parse results from an older document version must never overwrite newer diagnostics or syntax trees.

## 23. Performance and Resource Limits

Parser combinators offer convenient abstractions, yet careless design can cause heavy allocations and backtracking.

### 23.1. Excessive Backtracking

Many `choice` and `attempt` calls can make the parser re-scan the same input repeatedly. Clear grammar design with well-placed lookahead and commits reduces cost.

### 23.2. Deep Recursion

Deeply nested expressions can overflow the call stack. Frameworks should limit nesting depth, use stack-safe parsing techniques, or implement iterative loops for repetitive structures.

### 23.3. Allocations

Every combinator can allocate closures, tuples, or result objects. For parsers invoked frequently in an editor, heavy allocation creates GC pressure. Optimize hot paths after profiling.

### 23.4. Packrat Memoization

Packrat parsing uses memoization to achieve linear-time parsing for certain PEG grammars, at the cost of memory proportional to parser count and input length. Evaluate document sizes and set cache bounds.

### 23.5. Large or Malicious Inputs

A workbench may open huge documents or machine-generated inputs. Enforce limits on input size, nesting depth, token counts, accumulated diagnostics, parse time, and backtracking counts or memoized states.

### 23.6. Benchmark Realistic Grammars

Do not benchmark solely on integer-addition parsers. Measure real DSL files containing comments, strings, nested blocks, long expressions, syntax errors, and extensible constructs.

## 24. Testing Parser Combinators

A parser framework needs tests for both core combinators and DSL grammars.

### 24.1. Primitive Unit Tests

Verify `char` matches the exact character, `string` matches the literal, `EOF` succeeds only at the end of input, `satisfy` rejects non-matching characters, and source positions update accurately.

### 24.2. Combinator Unit Tests

Verify `sequence` preserves ordering and results, `choice` tries branches per defined semantics, `many` and `many1` enforce element counts, `optional` distinguishes present vs. absent values, `separatedBy` handles delimiters and trailing commas, `lookAhead` consumes no input, `attempt` backtracks properly, and `many` catches non-advancing parsers.

### 24.3. Grammar Golden Tests

Each source example has an expected AST or canonical serialization. This detects unintended grammar shifts when updating the framework.

### 24.4. Error Tests

Test errors at EOF, unexpected tokens, missing delimiters, wrong keywords, lists with extra commas, deeply nested expressions, and ambiguous choice branches. Confirm diagnostics report the right positions and expected tokens.

### 24.5. Recovery Tests

Provide documents with multiple errors and verify the parser still produces AST nodes for valid constructs after synchronization points. Ensure no infinite loops occur and error counts remain bounded.

### 24.6. Property-Based Tests

Generate inputs conforming to or near the grammar; verify the parser never crashes or hangs and that ASTs uphold invariants. For valid programs, parse, canonically serialize, and re-parse.

### 24.7. Round-Trip Tests

If a pretty printer exists:
1. Parse the source.
2. Print the AST into canonical source.
3. Re-parse.
4. Compare structure or semantics.

### 24.8. Fuzz Tests

Fuzzing uncovers edge cases in strings, comments, Unicode, delimiters, backtracking, and recovery. Record failing seeds and inputs for reproduction.

### 24.9. Performance Tests

Track parse latency, allocations, peak memory, backtrack counts, and incremental update times. Measure both valid inputs and near-valid inputs containing multiple errors.

## 25. Common Design Mistakes

### 25.1. Uncontrolled Use of `choice`

Overlapping branches can backtrack excessively or match the wrong prefix. Analyze FIRST sets, use lookahead, and commit once a branch is identified.

### 25.2. Forgetting EOF

The parser accepts a valid prefix and silently ignores trailing content. Document-level parsers must assert EOF.

### 25.3. `many` with Non-Consuming Parsers

This can cause infinite loops. Frameworks must check cursor progress.

### 25.4. Ignoring Consumed Failures

If the framework always tries the next branch after any failure, diagnostics get masked and wasted work spikes. Define clear semantics for consumption and backtracking.

### 25.5. Mixing Semantic Validation into the Parser

The parser becomes coupled to databases, schemas, or services. Keep syntax parsing separate from semantic analysis unless context is truly part of the grammar.

### 25.6. Dropping Source Spans

Errors pointing only to the end of input or lacking line/column numbers hinder editor tooling. Tokens and AST nodes should preserve source spans.

### 25.7. Repeating Whitespace Logic Across Rules

Handling whitespace independently in each rule yields inconsistent behavior. Use token parsers or shared `lexeme`/space consumers.

### 25.8. Unhandled Left Recursion

Direct recursive descent on left-recursive grammars overflows the stack. Use non-left-recursive forms, chain combinators, or parsers with explicit support.

### 25.9. Recovery Altering Meaning

Inserting or deleting tokens without marking them synthetic causes downstream phases to treat fabricated code as real. Error nodes and origin metadata prevent confusion.

### 25.10. Unversioned Grammars and Plugins

Parse outcomes can vary with plugin load order or profiles. Manage grammar versions and extension priorities explicitly.

## 26. Workflow for Building a DSL Parser Combinator

An implementation workflow may include:

1. Define the DSL grammar and token vocabulary.
2. Decide whether the parser operates on characters or tokens.
3. Define `Parser`, `ParseResult`, `InputCursor`, `SourceSpan`, and `Diagnostic`.
4. Implement primitive parsers such as `char`, `string`, `satisfy`, and `eof`.
5. Implement core combinators: `sequence`, `choice`, `map`, `bind`, `many`, `optional`, and `separatedBy`.
6. Specify semantics for consumption, backtracking, lookahead, and commit.
7. Build parsers for literals, identifiers, and expressions.
8. Build parsers for statements, blocks, declarations, and full documents.
9. Construct typed ASTs with source spans.
10. Add error recovery and editor-ready diagnostics.
11. Integrate the parser with the semantic analyzer, formatter, and workbench.
12. Write unit, golden, recovery, property-based, and performance tests.
13. Measure performance and resource limits on representative documents.
14. Manage grammar versions and plugin extensions if the workbench supports extensibility.

## 27. End-to-End Example: Parser for a Rule DSL

Source:

~~~text
rule "bulk_discount" {
    when order.quantity >= 10
    then:
        set order.discount = 5%
        notify(order.owner, "Discount applied")
}
~~~

Conceptual grammar:

~~~text
document =
    sequence(many(ruleDeclaration), eof)

ruleDeclaration =
    sequence(
        keyword("rule"),
        stringLiteral,
        block
    )
    |> buildRule

block =
    between(
        symbol("{"),
        many(statement),
        symbol("}")
    )

statement =
    choice(
        conditionClause,
        assignment,
        functionCallStatement
    )

conditionClause =
    sequence(
        keyword("when"),
        expression
    )

assignment =
    sequence(
        keyword("set"),
        propertyAccess,
        symbol("="),
        expression
    )

expression =
    comparison

comparison =
    chainLeft(addition, comparisonOperator)

addition =
    chainLeft(multiplication, addOperator)

multiplication =
    chainLeft(primary, multiplyOperator)

primary =
    choice(
        literal,
        functionCall,
        propertyAccess,
        parenthesizedExpression
    )
~~~

### 27.1. Illustrative AST Output

~~~text
Rule(
  name = "bulk_discount",
  body = [
    Condition(
      GreaterOrEqual(
        Property(order, quantity),
        Integer(10)
      )
    ),
    Assignment(
      Property(order, discount),
      Percentage(5)
    ),
    FunctionCall(
      notify,
      [
        Property(order, owner),
        String("Discount applied")
      ]
    )
  ]
)
~~~

### 27.2. Semantic Analysis

After parsing, the compiler checks whether `order` is in scope, `quantity` is numeric, `discount` accepts a percentage type, `notify` is an authorized callable function, and argument types and counts match.

### 27.3. Workbench Usage of Parse Results

The workbench can use the AST and source spans for syntax highlighting, highlighting errors at exact spans, offering completion after `when`, formatting blocks, navigating to symbol declarations, and generating previews or execution plans.

A parser combinator is just one piece of the system; its value grows when parse results are shared across tooling.

## 28. Self-Check Exercises

### Exercise 1: Primitive Parsers

Define a parser for an alphabetic character and a parser for a keyword string. How should you prevent the keyword `if` from mistakenly matching the prefix of identifier `ifdef`?

### Exercise 2: Sequence and Choice

A statement can be a variable declaration, an assignment, or a function call. Write the combinator structure and explain the choice order.

### Exercise 3: Repetition

Build a parser for a comma-separated list of identifiers. The DSL allows empty lists and trailing commas. Describe how to prevent `many` from looping infinitely.

### Exercise 4: Precedence

Given addition, subtraction, multiplication, division, and exponentiation operators, define the precedence levels and associativity. Write the parser using `chainLeft` or `chainRight` as appropriate.

### Exercise 5: Left Recursion

What problem does `Expression = Expression + Term | Term` cause for recursive descent? Rewrite it into a non-left-recursive form and describe how to build the AST.

### Exercise 6: Backtracking

Two grammar branches both begin with the `use` keyword. Propose lookahead or prefix factoring to reduce backtracking.

### Exercise 7: Diagnostics

Input ends immediately after the opening parenthesis of a function call. Design a diagnostic including position, expected token, and context.

### Exercise 8: Error Recovery

A block has three statements, and the second statement has a syntax error. Choose synchronization points and explain how the parser still constructs an AST for the third statement.

### Exercise 9: Workbench Integration

A plugin adds a parser for annotations. Describe how to register it, determine priority, manage grammar versions, and detect conflicts.

### Exercise 10: Testing

Design a test suite for a parser framework covering primitives, combinators, precedence, source spans, EOF, recovery, property-based tests, and performance. Identify at least one case capable of causing an infinite loop or excessive backtracking.

## Conclusion

Parser combinators build parsers by composing small parsers into larger grammars using `sequence`, `choice`, `map`, repetition, `optional`, lookahead, and related combinators. This technique yields modular, reusable parsers suited to workbenches needing extensible grammars. A sound framework must clearly define input consumption, backtracking, left recursion handling, source spans, diagnostics, and error recovery. Parsers should emit typed ASTs, collaborate with lexers and semantic analyzers, and supply useful results for formatters, syntax highlighters, and language servers. Testing individual combinators, checking EOF, enforcing parser progress, and benchmarking on real grammars keep the framework reliable as the DSL grows.
