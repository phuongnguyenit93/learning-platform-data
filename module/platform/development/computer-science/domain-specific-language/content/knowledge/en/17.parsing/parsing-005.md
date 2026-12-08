# Parser Combinators

**Parser combinators** are a technique for building a *parser* by composing smaller parsers via reusable functions or operators. Instead of describing an entire grammar in a specification file and generating a parser, developers write parsers for tokens or simple constructs, then combine them into parsers for expressions, statements, and complete programs.

This technique frequently appears in functional programming languages, though it can be applied in many other languages as well. It fits DSLs (*Domain-Specific Languages*) well because the grammar can be expressed close to the application's own data structures and domain rules.

For example, a service declaration DSL might have the syntax:

```text
service "catalog" {
    replicas = 3
    region = "asia-southeast1"
}
```

You can build separate parsers for strings, numbers, braces, properties, and service declarations. A higher-level parser combines those parsers to recognize the entire file and build an AST (*Abstract Syntax Tree*).

Parser combinators turn a grammar into structured code that can be shared and unit-tested piece by piece. However, designers still have to pay attention to operator precedence, left recursion, backtracking, syntax errors, and performance.

## 1. Core Idea

A parser takes input and attempts to recognize a syntactic construct. If it succeeds, it returns the parsed value together with the remaining input. If it fails, it returns error information.

A general parser can be conceptualized as a function:

```text
Parser<A> : Input -> ParseResult<A>
```

Where:

- `Input` is the input state, usually consisting of text or a token list along with the current position.
- `A` is the type of value produced by the parser, such as `Integer`, `Expression`, `Property`, or `Program`.
- `ParseResult<A>` describes success or failure, while carrying the remaining position and diagnostic information.

For example, an integer parser can read `123` from input `123 + 4`, return the value `123`, and leave ` + 4` for the next parser.

### 1.1. A parser does not merely return a Boolean

A string-validation function only returns true/false. A parser typically does much more:

- Determine what portion of input has been consumed.
- Create a value or AST node.
- Preserve source locations for error reporting.
- Record expected tokens or constructs.
- Indicate whether the parser consumed input before failing.

Consumption status is crucial when combining choice parsers and backtracking.

### 1.2. What is a combinator?

A combinator is a function that takes other parsers as inputs and creates a new parser. For example:

- `map(p, f)`: run parser `p`, then transform its success value with function `f`.
- `sequence(p, q)`: run `p`, then run `q` on the remaining input.
- `choice(p, q)`: try one of two parsers according to the library's choice policy.
- `many(p)`: repeat parser `p` zero or more times.
- `optional(p)`: allow parser `p` to appear or be absent.

With these combinators, complex parsers are built from simple parsers without rewriting control logic for each construct.

## 2. Parse Result Model

A conceptual model of a parser result might be:

```text
ParseResult<A> =
    Success(value: A, nextInput: Input, consumed: Boolean)
  | Failure(error: ParseError, consumed: Boolean)
```

`consumed` indicates whether the parser advanced across part of the input before the result was returned. Some libraries represent this via separate state, some use start/end positions, and some use distinct error types.

Illustrative data structures in hypothetical Java:

```java
record ParseSuccess<A>(
    A value,
    int nextOffset,
    boolean consumed
) {}

record ParseFailure(
    int errorOffset,
    Set<String> expected,
    boolean consumed
) {}
```

This is an illustrative model, not the standard API of every parser combinator library.

### 2.1. Simple character parser

A parser that matches a specific character can be described as:

```text
char('=')
```

Given input `= 3`, the parser succeeds, returns `=`, and advances the read position past the equals sign.

Given input `: 3`, the parser fails at the start position because the expected character is `=`.

### 2.2. Fixed string parser

A string parser can recognize a keyword or delimiter:

```text
string("service")
```

This parser checks whether the input begins with `service`. A complete keyword parser usually also checks word boundaries so it does not parse `services` as keyword `service` followed by leftover `s`.

### 2.3. Token parser

If a lexer has already produced tokens, parser combinators can operate on a token list rather than characters. For example:

```text
token(IDENTIFIER)
token(LEFT_BRACE)
token(NUMBER)
```

Separating lexer and parser lets each component focus on one task: the lexer recognizes tokens, and the parser organizes tokens into structure. Other parser combinator libraries operate directly on characters and integrate lexical recognition into the parser.

## 3. Primitive Parsers

*Primitive parsers* are small parsers usually not built by combining peer parsers. They form the foundation for combinators.

Common primitive parsers:

| Parser | Responsibility |
|---|---|
| `char(c)` | Match a specific character |
| `string(s)` | Match a fixed string |
| `digit` | Match a digit |
| `letter` | Match a letter |
| `satisfy(predicate)` | Match a character satisfying a condition |
| `eof` | Confirm end of input has been reached |
| `anyChar` | Match any character if input remains |
| `token(type)` | Match a token of a specific kind |

Example digit parser:

```text
digit = satisfy(ch -> '0' <= ch && ch <= '9')
```

An integer parser can be built from one or more digits:

```text
integerText = many1(digit)
integer = map(integerText, digits -> parseInt(digits))
```

`many1` requires at least one match. If `many` were used, the empty string could also match, which is usually wrong for integer literals.

## 4. Combining Parsers in Sequence

*Sequencing* combinators combine parsers to run one after another. The subsequent parser receives the input remaining after the preceding parser succeeds.

Suppose a DSL has the declaration:

```text
name = "catalog"
```

We can describe the structure:

```text
identifier, equals, stringLiteral
```

A sequence parser can be written in the form:

```text
propertyParser = sequence(
    identifierParser,
    sequence(equalsParser, stringLiteralParser)
)
```

The raw result may contain tuples or nested structures. Use `map` to convert the result into a `Property` node.

### 4.1. `map`

`map` transforms the value produced by a parser without changing the input consumed by that parser.

Example:

```text
integerParser = map(
    many1(digit),
    digits -> Integer.parse(digits)
)
```

The inner parser recognizes the digit sequence; the mapping function converts the sequence into an integer.

In functional style, the notation often looks like:

```text
parser.map(transform)
```

### 4.2. `then` and `skip`

Two handy combinators help discard unneeded values:

- `then(p, q)` runs `p`, then runs `q`, and usually keeps the result of `q`.
- `skip(p, q)` runs `p`, then runs `q`, and usually keeps the result of `p`.

For example, when parsing parentheses:

```text
between(leftParen, expressionParser, rightParen)
```

The parser keeps the expression's AST, while the two parentheses serve only as delimiters.

Exact names and argument order for `then`, `skip`, `precededBy`, or `followedBy` vary across libraries. Read the specific API carefully.

### 4.3. `flatMap` or `bind`

`flatMap` allows the next parser to be chosen based on the value the previous parser just read.

For example, a DSL has syntax that depends on the declaration kind:

```text
kind = identifier
body = parserForKind(kind)
```

The parser reads `kind`, then selects the corresponding body parser. This is *dependent sequencing*.

`flatMap` is more powerful than `map`: `map` only transforms values, whereas `flatMap` can construct a new parser based on that value.

## 5. Choosing Between Parsers

*Choice* (or alternative) combinators try one of multiple parsing approaches.

Suppose a DSL value can be a number or a string:

```text
value = 42
value = "hello"
```

The parser can be described as:

```text
valueParser = choice(integerParser, stringParser)
```

If the number parser succeeds, it returns a number. If the number parser fails in a way permitted by the library's policy, the string parser can be tried.

### 5.1. Ordered choice

Many libraries use *ordered choice*: try the left parser first, then try the right parser if failure conditions allow.

```text
choice(p, q)
```

does not necessarily mean the two parsers are tried in parallel. Order can affect the outcome, especially when a parser consumes part of the input before failing.

### 5.2. Failing before vs. after consuming input

Some libraries distinguish:

- **Unconsumed failure:** the parser failed immediately at the initial position; the alternative parser can be tried.
- **Consumed failure:** the parser already read part of the input before failing; the library may treat this as a committed error and not try other branches.

Example:

```text
choice(string("service"), string("setting"))
```

With input `setting`, the `service` parser might read `s` and then fail on the next character. If the library treats having consumed `s` as a commitment, the `setting` parser might not be tried unless the first branch is allowed to backtrack.

### 5.3. Backtracking

Backtracking is rewinding to a prior position to try another parsing approach after the current branch fails.

For example, if two productions share a prefix:

```text
declaration = "service" serviceBody
             | "setting" settingBody
```

The parser may need to read far enough to distinguish the two keywords. Some libraries backtrack automatically when an alternative fails; others backtrack only when using combinators like `try`, `attempt`, or `backtrack`.

Backtracking makes parsers flexible, but can increase runtime if multiple branches repeatedly parse the same input slice.

### 5.4. `try` or `attempt`

A `try(p)` combinator typically allows parser `p` to fail without keeping its input consumption, so an alternative branch can be tried.

Conceptual example:

```text
declarationParser = choice(
    try(serviceDeclarationParser),
    settingDeclarationParser
)
```

The exact name and behavior of `try` depend on the library. Some libraries only rewind the read position; others also adjust error merging. Avoid wrapping every parser in `try` mechanically, as doing so can make final error messages less accurate and increase backtracking cost.

## 6. Repetition and Optional Elements

DSLs often feature property lists, multiple statements, or syntactic parts that may appear zero or more times. Parser combinators provide reusable repetition helpers.

### 6.1. `many`

`many(p)` recognizes parser `p` zero or more times and returns a list of results.

Example:

```text
propertiesParser = many(propertyParser)
```

It fits blocks with an arbitrary number of properties.

### 6.2. `many1`

`many1(p)` requires at least one match:

```text
argumentsParser = many1(argumentParser)
```

If an argument list must contain at least one element, `many1` expresses that requirement directly.

### 6.3. `optional`

`optional(p)` allows parser `p` to appear or be absent:

```text
visibilityParser = optional(publicOrPrivateParser)
```

The result can be represented using `Option<A>`, `Maybe<A>`, or an equivalent type.

### 6.4. `sepBy` and `sepBy1`

`sepBy(item, separator)` matches a list of items separated by a separator; the list may be empty.

`sepBy1(item, separator)` requires at least one item.

Example field list:

```text
fieldList = sepBy(identifierParser, commaParser)
```

With input:

```text
name, age, email
```

the parser returns three identifiers. If the DSL permits a *trailing comma*, a separate parser or a combinator supporting trailing separators is needed.

### 6.5. `between`

`between(open, p, close)` matches an opening construct, content, and closing construct, typically returning only the result of `p`.

Example:

```text
blockParser = between(
    leftBrace,
    many(statementParser),
    rightBrace
)
```

This parser describes a `{ ... }` block containing multiple statements.

### 6.6. Termination condition for repetition

A parser repeated by `many` must advance the input whenever it succeeds. If `p` succeeds without consuming any characters or tokens, `many(p)` can loop infinitely.

Conceptually unsafe example:

```text
many(optional(char('x')))
```

`optional` can succeed with an empty value without consuming input. When repeated, it can keep succeeding at the exact same position.

A good library often detects non-progressing loops or documents this requirement. Parser authors must ensure every successful iteration consumes input.

## 7. Building Expressions with Parser Combinators

Expressions are often the most complex part of a DSL grammar because of operators, precedence, associativity, parentheses, and function calls.

Suppose the DSL supports:

```text
1 + 2 * 3
(price + tax) * quantity
```

We can split the grammar into layers:

```ebnf
Expression     = Additive ;
Additive       = Multiplicative, { ("+" | "-"), Multiplicative } ;
Multiplicative = Primary, { ("*" | "/"), Primary } ;
Primary        = Number | Identifier | "(", Expression, ")" ;
```

Parser combinators can mirror each layer with a dedicated parser.

### 7.1. Expression AST

A simple AST model:

```text
Expression =
    NumberLiteral(value)
  | Name(identifier)
  | Binary(operator, left, right)
  | Group(expression)
```

The literal parser creates `NumberLiteral`; the name parser creates `Name`; the operator parser combines two expressions into `Binary`.

### 7.2. Number and name parsers

```text
numberParser = map(integerParser, n -> NumberLiteral(n))

nameParser = map(identifierParser, name -> Name(name))
```

Both parsers have the same result type `Expression`, so they can be combined with `choice`:

```text
atomParser = choice(numberParser, nameParser)
```

### 7.3. Parenthesized expression parser

```text
parenthesizedParser = between(
    symbol("("),
    expressionParser,
    symbol(")")
)
```

This parser references `expressionParser` recursively. In many libraries, this recursive relationship must be declared via a lazy mechanism or a late-initialized parser reference.

### 7.4. Multiplication and division parser

```text
multiplicativeParser = chainLeft1(
    atomParser,
    choice(multiplyOperator, divideOperator)
)
```

`chainLeft1` is a common combinator for matching one or more operands joined by left-associative binary operators. It turns:

```text
a * b / c
```

into:

```text
Divide(Multiply(a, b), c)
```

Not every library provides `chainLeft1`; you can build it yourself using `many` and a left-to-right fold.

### 7.5. Addition and subtraction parser

```text
additiveParser = chainLeft1(
    multiplicativeParser,
    choice(plusOperator, minusOperator)
)
```

Because the operands of the addition layer are the multiplication parser, multiplication binds tighter than addition. `chainLeft1` ensures addition and subtraction at the same level group to the left.

### 7.6. Combining into the expression parser

```text
expressionParser = additiveParser
```

This parser recognizes expressions with precedence and associativity matching the designed grammar.

## 8. Left Associativity and Right Associativity

Operator-chain combinators typically need to construct the AST according to the specified associativity.

### 8.1. Left associativity with `chainLeft1`

With:

```text
a - b - c
```

a left-associative parser creates:

```text
Subtract(Subtract(a, b), c)
```

Pseudocode:

```text
chainLeft1(term, operator):
    first = term
    rest = many(pair(operator, term))
    return foldLeft(first, rest)
```

where `foldLeft` updates the result sequentially from left to right.

### 8.2. Right associativity with `chainRight1`

With:

```text
a ^ b ^ c
```

a right-associative parser creates:

```text
Power(a, Power(b, c))
```

Pseudocode:

```text
chainRight1(term, operator):
    left = term
    if operator is present:
        right = chainRight1(term, operator)
        return combine(left, operator, right)
    return left
```

For long chains, direct recursion can overflow the stack. An iterative structure with a right-to-left fold can control stack depth.

### 8.3. Non-associative operators

If the DSL forbids chained comparisons:

```text
a < b < c
```

the parser can accept one operand, optionally one pair of operator and second operand, and then require no further comparison operator at that level.

```text
comparisonParser = pair(
    additiveParser,
    optional(pair(compareOperator, additiveParser))
)
```

If another comparison operator follows, the parser reports an error. If the DSL intends to support chained comparisons, build a dedicated AST and semantics rather than accidentally using `chainLeft1`.

## 9. Recursion in Parser Combinators

DSL grammars often have recursive constructs. An expression can contain a parenthesized expression; a conditional statement can contain a block of statements; that block can in turn contain another conditional.

Example:

```text
if condition {
    if nestedCondition {
        run()
    }
}
```

The `if` parser can invoke the block parser; the block parser invokes the statement parser; the statement parser can invoke the `if` parser again.

### 9.1. Recursive parser references

A parser may need to reference itself before it is completely initialized. Many libraries provide `defer`, `lazy`, `suspend`, `forwardRef`, or a similar mechanism.

Hypothetical example:

```text
expressionParser = defer(() -> choice(
    numberParser,
    parenthesizedExpressionParser
))
```

`defer` delays resolving the parser until it actually runs, allowing recursive relationships to be constructed without accessing uninitialized variables.

### 9.2. Left recursion

A grammar has left recursion if a nonterminal can start with itself:

```ebnf
Expression = Expression, "+", Term | Term ;
```

A standard recursive descent parser or parser combinator can call itself infinitely at the same position, causing stack overflow or a non-terminating loop.

### 9.3. Transforming left recursion

The grammar above can be rewritten as:

```ebnf
Expression = Term, { "+", Term } ;
```

Then use `chainLeft1` or `foldLeft` to construct a left-associative AST. This is the common way to build expression parsers with traditional parser combinators.

### 9.4. Parsers supporting left recursion

Some modern parsing frameworks have mechanisms for handling left recursion via memoization, seed growing, or specialized parsing algorithms. However, this capability is not present in every parser combinator library. Check the framework's characteristics rather than assuming left-recursive grammars can be written directly.

## 10. Handling Whitespace and Comments

DSLs usually allow whitespace between tokens. You can build shared combinators to skip whitespace before or after a parser.

Example:

```text
spaces = many(satisfy(isWhitespace))
lexeme(p) = p.skip(spaces)
symbol(s) = lexeme(string(s))
```

Then brace or equals-sign parsers can use `symbol` to skip whitespace automatically by convention.

```text
equals = symbol("=")
leftBrace = symbol("{")
rightBrace = symbol("}")
```

### 10.1. Distinguishing whitespace from significant whitespace

Not every DSL ignores all whitespace. An indentation-sensitive DSL may use newlines and indentation levels to create structure. In that case, the lexer or parser must preserve layout tokens instead of discarding them.

### 10.2. Comments

Comments can be handled in the lexer or with a dedicated parser combinator. If comments have no semantic meaning, the parser can skip them alongside whitespace. If tools need to retain comments for a formatter or documentation, store them as trivia or metadata.

### 10.3. Avoiding duplicated whitespace logic

A `lexeme` or `token` combinator ensures sub-parsers apply the same whitespace policy. If every parser handles spaces on its own, the grammar easily becomes inconsistent: one place allows spaces while another rejects the same style.

## 11. Error Reporting and Parser Labels

Parser combinators can produce quite detailed errors if they retain failure positions and expected elements.

DSL example:

```text
service "catalog" {
    replicas =
}
```

The property parser recognized the name and equals sign, but the value parser failed at `}`. A helpful message might be:

```text
config.dsl:2:15: expected a number or string value before '}'
```

### 11.1. Merging expectations

If a choice parser fails on multiple branches at the same position, the library can merge expectations:

```text
expected one of: identifier, number, string
```

This information is better than a generic "parse failed" error.

### 11.2. `label` or `<?>`

Some libraries provide a combinator to label a parser:

```text
integerParser = digit.many1().label("integer")
```

If the parser fails, the message can say "expected integer" instead of listing confusing low-level details.

Labels should be placed at useful conceptual boundaries. Placing too many broad labels can obscure exact token or position details.

### 11.3. Farthest error position

When multiple branches are tried, the parser often tracks the farthest position at which a branch failed. This can be the most helpful position to report because the parser already recognized substantial structure up to that point.

However, the farthest position does not always produce the best message. If an unsuitable branch read far ahead before failing, it can mask the real error of the right branch. Backtracking and error labels must be designed to avoid this situation.

## 12. Error Recovery

A simple parser can stop at the first error. For an IDE or configuration checker, continuing to parse so multiple errors are detected in one run can be valuable.

Parser combinators can be paired with recovery strategies:

- Synchronize at `;`, `}`, or newline.
- Skip tokens until encountering a keyword opening the next declaration.
- Create an *error node* to preserve a partial AST structure.
- Record a diagnostic and resume parsing at a safe boundary.

For example, if a property has an error inside a service block, the parser can skip to the end of the line or the next delimiter and continue reading subsequent properties.

Recovery must avoid generating excessive cascading errors. One initial syntax error can cause the parser to misinterpret the rest; thus synchronization points must fit the grammar.

## 13. Building a Parser for the Service DSL

Consider the DSL:

```text
service "catalog" {
    replicas = 3
    region = "asia-southeast1"
}
```

We can break it down into small parsers.

### 13.1. AST model

```text
Program
└── ServiceDeclaration
    ├── name: String
    └── properties: List<Property>

Property
├── name: Identifier
└── value: Value

Value = Number | String | Boolean
```

### 13.2. Literal parsers

```text
numberValue = map(integerParser, NumberValue)
stringValue = map(stringLiteralParser, StringValue)
booleanValue = map(
    choice(string("true"), string("false")),
    parseBoolean
)

valueParser = choice(
    numberValue,
    stringValue,
    booleanValue
)
```

Branch parsers must have an appropriate choice policy. If a parser consumes input and fails, whether the next branch is tried depends on the combinator and library.

### 13.3. Property parser

```text
propertyParser = map(
    sequence(
        identifierParser,
        sequence(symbol("="), valueParser)
    ),
    result -> Property(result.name, result.value)
)
```

In real code, prefer records or named data types over deeply nested tuples for readability.

### 13.4. Block parser

```text
propertiesParser = sepBy(propertyParser, newline)

blockParser = between(
    symbol("{"),
    propertiesParser,
    symbol("}")
)
```

If the DSL allows commas or semicolons to separate properties, the separator parser must use that token. If newlines are purely whitespace, a different parser is needed to delimit declarations.

### 13.5. Service declaration parser

```text
serviceParser = map(
    sequence(
        keyword("service"),
        sequence(stringLiteralParser, blockParser)
    ),
    result -> ServiceDeclaration(result.name, result.properties)
)
```

### 13.6. Program parser and EOF

```text
programParser = spaces.then(
    many(serviceParser).skip(spaces).skip(eof)
)
```

`eof` is critical: without requiring end-of-input, the parser could accept a partial program and silently ignore trailing content unbeknownst to the user.

Example:

```text
service "catalog" { replicas = 3 }
garbage
```

If the parser does not check EOF, it might report success after the first service declaration and ignore `garbage`. For a complete program parser, usually verify that the entire input has been consumed.

## 14. Parser Combinators vs. Parser Generators

Both parser combinators and parser generators help build parsers, but they are organized differently.

| Criterion | Parser combinators | Parser generator |
|---|---|---|
| Specification style | Write grammar by composing parsers in code | Write grammar in a specification language and generate code |
| Host language integration | Direct, usually using host language types and functions | Requires code generation step or runtime integration |
| Reusability | Combinators are reusable like library functions | Productions or grammar modules may be reusable depending on the tool |
| Control | Flexible in handling individual parsers | Depends on the generator's capabilities and configuration |
| Backtracking | Can be a core feature of the library | Depends on the algorithm and generated parser type |
| Errors | Customizable via combinators and error types | Depends on the generator, may require customization |
| Performance | Depends on design, backtracking, and memoization | Can be very good with LL/LR or specialized generated parsers |
| Best suited for | Small/medium grammars, tight host-code integration, dynamic logic | Large grammars, separate specifications, or standardized parsers |

There is no single best choice for every project. A small DSL embedded in a Kotlin or Scala application can leverage parser combinators. A large language with a public grammar, multiple tools, and high parser throughput requirements may suit a parser generator.

## 15. Advantages of Parser Combinators

### 15.1. Grammar stays close to program code

Parsers are written in the host language itself, so they can use existing data types, functions, modules, and abstractions.

### 15.2. Reusable small parsers

Parsers for identifiers, strings, numbers, separators, or blocks can be reused across many productions.

### 15.3. Easy integration with ASTs and data types

Parsers can directly construct application data types. `map` and `flatMap` bridge syntax directly to domain structures.

### 15.4. Dynamic grammars are possible

Because parsers are first-class values in the program, you can choose parsers based on configuration or previously read data. This is useful for DSLs whose syntax depends on schemas or plugins.

### 15.5. Component-level testing

Number parsers, name parsers, expression parsers, and declaration parsers can be tested independently. When a construct fails, the search space for the root cause is usually smaller.

## 16. Limitations and Risks

### 16.1. Expensive backtracking

If multiple branches share a prefix and the parser repeatedly rewinds, the same input slice can be parsed multiple times. In the worst case, runtime can increase sharply.

### 16.2. Grammar can be hard to see as a whole

The grammar is distributed across functions and modules. Readers may find it harder to see the entire language structure at a glance compared to reading a single EBNF file.

### 16.3. Left recursion

Traditional parser combinators do not handle left recursion directly. The grammar must be rewritten or use a framework with dedicated support.

### 16.4. Error messages can be hard to control

Many alternative branches and backtracking can produce large error sets or off-target messages. Use labels, `cut`/`commit`, or sensible synchronization points if supported by the library.

### 16.5. Performance depends on parser structure

A concisely written grammar does not guarantee a fast parser. Branches with common prefixes, non-progressing loops, or deep backtracking can cause issues.

## 17. Performance and Optimization Strategies

When a parser runs inside an IDE or processes large files, performance can become an important requirement.

### 17.1. Reduce unnecessary backtracking

If branches can be distinguished early by a token or keyword, check that first or organize the grammar to avoid trying multiple long branches.

Example:

```text
statement = choice(
    keyword("if").then(ifStatementBody),
    keyword("service").then(serviceBody),
    assignmentParser
)
```

Clear distinguishing prefixes prevent the parser from trying unrelated branches. If the library supports `cut` or `commit`, use it after definitively recognizing a keyword so errors are reported inside the production rather than falling back to another branch.

### 17.2. Memoization

Memoization caches a parser's result at a position so that when called again with the same state, the tool can reuse the result. This is a technique of certain parsers and frameworks, not a mandatory feature of all parser combinators.

Packrat parsing is a strategy using memoization to avoid repeated parsing by position and nonterminal, often achieving linear time under certain grammar and implementation conditions, in exchange for extra memory.

### 17.3. Avoid non-progressing loops

In `many(p)`, each success of `p` must consume input. Otherwise, the parser can loop infinitely. A library may detect and report a configuration error, but the author still must understand this requirement.

### 17.4. Separate a lexer when appropriate

If the DSL has many complex tokens, use a dedicated lexer first and let parser combinators process tokens. This reduces parser responsibility and lets the compiler, formatter, and IDE reuse the lexer.

## 18. Testing Parser Combinators

Parser combinators allow testing at multiple levels.

### 18.1. Testing primitive parsers

Verify:

- `digit` accepts digits and rejects letters.
- `string("service")` accepts the exact string.
- `eof` succeeds only when no input remains.
- `identifier` obeys the DSL's character rules.

### 18.2. Testing combinators

Verify:

- `sequence` consumes input in exact order.
- `choice` tries alternative branches per the backtracking policy.
- `many` and `many1` handle element counts correctly.
- `optional` consumes no input when the element is absent.
- `sepBy` handles empty, single-element, and multi-element lists.
- `between` requires both opening and closing delimiters.

### 18.3. Testing the AST

Checking that the parser succeeds is not enough. Verify the AST structure to ensure precedence and associativity are right.

For example:

```text
1 + 2 * 3
```

must produce a tree equivalent to:

```text
Add(
    Number(1),
    Multiply(Number(2), Number(3))
)
```

### 18.4. Testing invalid inputs

Cases to include:

- Missing closing parenthesis or closing block brace.
- Missing value after `=`.
- Invalid token.
- Unclosed string.
- List with an extra separator if disallowed.
- Trailing content after a complete program.
- Deeply recursive expressions or large inputs.

### 18.5. Testing errors and source positions

Verify errors point to the right location and state expected elements. If the parser backtracks, the final error position should reflect the most relevant branch rather than merely the error from a discarded branch.

## 19. Common Mistakes

**Confusing parser combinators with a type of grammar.** It is a technique for building a parser by combining small parsers; a grammar still describes the language structure the parser must recognize.

**Using `many` with a parser that can succeed without consuming input.** This can create an infinite loop.

**Assuming every `choice` backtracks completely.** Many libraries distinguish failures before vs. after consuming input; understand the semantics of alternatives and `try`.

**Wrapping everything in `try`.** Overly broad backtracking degrades performance and makes error messages less accurate.

**Writing direct left-recursive grammars.** Typical recursive descent parser combinators can recurse infinitely; transform the grammar or use a supporting mechanism.

**Forgetting to check EOF.** The parser may accept a valid prefix and ignore the remainder of the input.

**Not checking the AST.** Parser success is insufficient; verify the tree structure matches the DSL's precedence and associativity.

**Letting the grammar become scattered and hard to follow.** Organize parsers by production, name them after domain concepts, and structure modules so readers can trace the structure.

## 20. Summary

- Parser combinators build larger parsers by combining smaller parsers through functions or operators.
- A parser typically takes input and returns a value, the next position, or error information.
- Primitive parsers recognize characters, strings, tokens, or basic conditions.
- `map`, `flatMap`, sequencing, and choice are foundational building blocks.
- `many`, `many1`, `optional`, `sepBy`, and `between` describe repetition, optionals, lists, and blocks.
- Backtracking allows trying other branches but can add cost; the semantics of `try` and alternatives depend on the library.
- `chainLeft1` and `chainRight1` help build expressions with the corresponding associativity.
- Left recursion usually needs to be transformed or handled by a framework with dedicated support.
- Parsers should preserve source locations, provide useful error messages, and check EOF for complete programs.
- Parser combinators fit well when tightly integrating a parser with host-language data types and logic, though performance and grammar clarity must be managed.

## 21. Self-Check Questions

1. What are parser combinators, and how do they differ from using a parser generator?
2. What inputs does a parser typically receive, and what information does it return?
3. How does `map` differ from `flatMap` when building a parser?
4. What two needs do `sequence` and `choice` address?
5. Why do some libraries distinguish failure before vs. after consuming input?
6. What is backtracking? What are `try` or `attempt` typically used for?
7. Distinguish `many`, `many1`, `optional`, `sepBy`, and `sepBy1`.
8. Why must a parser placed inside `many` consume input when it succeeds?
9. How does `chainLeft1` build an AST for `a - b - c`?
10. Why can left recursion cause infinite loops in traditional parser combinators?
11. What kind of error does `eof` help detect?
12. Sketch the parsers that need to be combined to parse `service "catalog" { replicas = 3 }`.
13. When should a separate lexer be placed before parser combinators?
14. What factors can slow down parser combinators, and how can backtracking costs be reduced?
