# Testing Parser Rules

## Role of Testing Parser Rules

A parser receives a token stream produced by a lexer and determines how tokens combine into declarations, statements, expressions, or other DSL constructs. The parser typically builds an Abstract Syntax Tree (AST), Concrete Syntax Tree (CST), or intermediate structural representation for subsequent stages to perform semantic analysis and execution.

**Testing parser rules** verifies that every production in the grammar is recognized accurately, syntactic branches are chosen properly, tree structures are constructed correctly, and invalid inputs produce appropriate error reports. The focus is the contract between the token stream and syntactic structure.

For example, with a simplified grammar:

~~~ebnf
assignment = identifier, "=", expression ;
~~~

Input tokens `IDENTIFIER("discount")`, `ASSIGN`, `INTEGER_LITERAL(10)`, `EOF` should produce an `Assignment` node whose target is identifier `discount` and whose value is literal `10`. If the parser ignores the equals sign, attaches the literal to the wrong field, or accepts a sequence missing an expression, the parser rule has not been tested properly.

Parser testing differs from lexer testing. The lexer verifies characters are classified into tokens; the parser verifies tokens combine into constructs according to the grammar. Parser testing also differs from semantic checking: an assignment can be syntactically valid yet have mismatched types, reference an undeclared name, or violate domain rules. Those conditions belong to later stages unless the DSL intentionally integrates them into the parser.

A good parser testing strategy should cover:

- Every production and every alternative branch.
- Required, optional, and repeated parts.
- Boundaries between syntactic constructs.
- Operator precedence and associativity.
- Generated AST/CST trees.
- Invalid inputs and error locations.
- Error recovery capabilities if supported by the parser.
- Behavior with large, deeply nested inputs and incremental edits.

## Defining the Parser Contract Before Writing Tests

Before writing tests, clarify how the parser receives input and returns results. The parser might accept a pre-built token list, a lazy token stream, or invoke the lexer directly behind a facade. To test parser rules independently, provide a way to supply a controlled token stream.

A parser contract typically specifies:

| Component | Questions to answer |
|---|---|
| Input | Does the parser take a token stream or source text? |
| Start rule | Which production is the entry point for parsing? |
| Output | Does it return an AST, CST, parse tree, or a combination? |
| End of input | Must all tokens up to EOF be consumed? |
| Diagnostics | Do errors include code, span, expected token, and actual token? |
| Recovery | Does it stop at the first error or continue collecting errors? |
| Partial parse | Does it return an incomplete tree when errors occur? |
| Source mapping | How do nodes and errors retain source positions? |
| Ambiguity | Is the grammar allowed to produce multiple parses? |
| Limits | Are there depth, size, or time limits? |

If the parser only returns a success/failure boolean, tests can confirm whether inputs are accepted but struggle to catch wrong tree construction. For DSLs with an AST, test node kinds, fields, child relationships, and source spans.

### Separating parser tests from lexer tests

Unit parser tests should use mocked tokens or token fixtures to test the grammar without depending on how the lexer tokenizes characters. For instance, to test a comparison production, supply `IDENTIFIER`, `GREATER_EQUAL`, and `NUMBER` tokens directly.

Then integration tests run source text through the lexer and into the parser. This split helps isolate failures:

- If the token stream is wrong, inspect the lexer.
- If the token stream is right yet the parse tree is wrong, inspect the parser.
- If the AST is right yet types or names are invalid, inspect semantic analysis.

Not every project needs a dedicated token-fixture framework, yet responsibility boundaries must be clear. If all tests run end-to-end source-to-AST only, lexer bugs can be mistaken for parser bugs and vice versa.

## Designing a Parser Test Harness

A test harness can accept a token sequence, a start rule name, and an expected outcome. For generated parsers, the harness invokes the parser generator runtime. For recursive descent, the harness invokes the corresponding parse function.

A conceptual test:

~~~text
result = parse(tokens, startRule = expression)

assert result.success
assert result.ast == expectedAst
assert result.consumedAllInput
assert result.diagnostics.isEmpty()
~~~

For invalid input:

~~~text
result = parse(tokens, startRule = expression)

assert not result.success
assert result.diagnostics contains expectedDiagnostic
assert result.errorSpan == expectedSpan
~~~

Parse results should be checked at a stable structural level. Avoid asserting solely against debug string dumps of the AST if the debug format changes frequently.

### Useful assertions

- Parse success or failure.
- Start rule accepts the right input kind.
- All tokens are consumed.
- Exact root node kind.
- Child nodes appear in the right fields and order.
- Literal values are decoded accurately.
- Operators and operands are attached properly.
- Optional fields are present or absent as expected.
- Lists contain the right item count and order.
- Source spans point to the exact source tokens.
- Diagnostics carry the expected code, position, and expected tokens.

Not every test needs all assertions. Testing a simple production can check the node and main fields; testing precedence must check tree shape; testing recovery must check both the partial tree and the diagnostics list.

## Testing Every Production in the Grammar

Every production should have at least one representative test for each important branch. For productions with choices, test each alternative. For optional parts, test both presence and absence. For repetitions, test minimum count, multiple items, and separators.

Suppose the grammar is:

~~~ebnf
statement = assignment | functionCall | ruleDeclaration ;

assignment = identifier, "=", expression ;

functionCall = qualifiedName, "(", [ argumentList ], ")" ;

argumentList = expression, { ",", expression } ;
~~~

The test suite should include these cases:

| Production | Representative input | What to assert |
|---|---|---|
| `assignment` | `total = 10` | `AssignmentNode`, right target and value |
| `functionCall` | `send()` | Empty argument list |
| `functionCall` | `send(order)` | One argument |
| `argumentList` | `a, b, c` | Three elements in exact order |
| `statement` | `total = 10` | Picks `assignment` branch |
| `statement` | `send(order)` | Picks `functionCall` branch |

### Productions with alternatives

For the production:

~~~ebnf
literal = number | string | booleanLiteral ;
~~~

test every branch: number, string, `TRUE`, and `FALSE`. Do not merely assert that all inputs parse into `LiteralNode`. Verify the corresponding subtype or node value: `NumberLiteral`, `StringLiteral`, `BooleanLiteral`. If the AST uses a single shared `Literal` node, verify the `kind` and `value` fields.

If alternatives share a prefix, add branch-disambiguation tests. For instance, two declaration forms both start with `IDENTIFIER`, followed by `ASSIGN` or `LPAREN`. Tests must confirm the parser does not commit to a branch too early.

### Optional parts

For:

~~~ebnf
elseClause = [ "ELSE", action ] ;
~~~

test:

- Rule without `ELSE`.
- Rule with `ELSE` and a valid action.
- `ELSE` present but missing action.
- `ELSE` repeated twice if the grammar permits only one.
- `ELSE` appearing in an illegal position.

When `ELSE` is absent, the AST might represent the optional field as absent/null or a default node by design. Tests should verify the model's actual contract rather than assuming a representation.

### Repetition parts

For:

~~~ebnf
argumentList = expression, { ",", expression } ;
~~~

test minimum one item, two items, and a longer list. If a production permits an empty list by wrapping the list in an optional construct, test zero-argument calls.

Invalid cases should include leading commas, trailing commas, consecutive commas, and missing expressions after a separator:

~~~text
f(a)
f(a, b)
f()
f(, a)
f(a,)
f(a,,b)
~~~

The parser must distinguish valid and invalid cases according to the grammar and report errors at the right locations.

## Testing AST and CST Structure

Parse success alone is not enough. The parser must build the right structure so semantic analysis and backend stages understand the intent correctly.

### Checking node types and fields

For the assignment:

~~~text
discount.rate = 10
~~~

the expected AST might be:

~~~text
Assignment
  target:
    PropertyAccess
      receiver: Identifier("discount")
      property: Identifier("rate")
  value:
    NumberLiteral(10)
~~~

Tests should confirm the root node is `Assignment`, `target` is `PropertyAccess`, `receiver` is `discount`, `property` is `rate`, `value` is `NumberLiteral` with value `10`, and no extra or missing nodes exist.

If the AST stores qualified names as a single string instead of chained nodes, assertions must match that design. The goal is verifying the public structure that subsequent stages depend on.

### Checking node order in lists

For a block with multiple actions, order usually carries meaning:

~~~text
THEN
  validateOrder()
  reserveStock()
  capturePayment()
~~~

The AST must preserve the exact order: `validateOrder`, `reserveStock`, `capturePayment`. If the parser uses an unordered collection or appends nodes incorrectly, the program may execute actions out of order.

### AST and CST serve different purposes

An AST usually drops syntactic details unnecessary for semantics, such as parentheses or non-semantic delimiters. A CST stays closer to source text and may retain comments, whitespace, parentheses, and concrete tokens.

AST tests focus on structural meaning. CST tests must check concrete syntactic details as well, especially when the DSL supports formatters, refactoring, or lossless source round-tripping.

For example, two inputs:

~~~text
(a + b)
~~~

~~~text
a + b
~~~

may produce equivalent ASTs yet different CSTs because one has explicit parentheses. If the DSL has a rule preserving parentheses for editing tools, do not test only the AST.

### Checking empty nodes and synthetic nodes

Some grammars allow empty blocks, empty lists, or default expressions. Tests should establish how the parser represents them: a dedicated empty node, an empty list, an unset optional field, or a synthetic node created during parsing.

The same syntactic construct should not produce different AST shapes depending on the parser code path without an explicitly defined reason.

## Testing Operator Precedence

Precedence determines which operator groups first regardless of appearance order. This area requires AST structure tests, not merely parse-success tests.

Suppose a DSL has the grammar:

~~~ebnf
expression = orExpression ;
orExpression = andExpression, { "OR", andExpression } ;
andExpression = comparison, { "AND", comparison } ;
comparison = additiveExpression,
             [ comparisonOperator, additiveExpression ] ;
additiveExpression = multiplicativeExpression,
                     { ( "+" | "-" ), multiplicativeExpression } ;
multiplicativeExpression = primary,
                           { ( "*" | "/" ), primary } ;
primary = identifier | number | "(", expression, ")" ;
~~~

The grammar expresses precedence from highest to lowest: `primary`, multiply/divide, add/subtract, comparison, `AND`, `OR`.

### Arithmetic precedence example

Source:

~~~text
a + b * c
~~~

Expected AST:

~~~text
Add
  left: Identifier(a)
  right:
    Multiply
      left: Identifier(b)
      right: Identifier(c)
~~~

Source:

~~~text
a * b + c
~~~

Expected AST:

~~~text
Add
  left:
    Multiply
      left: Identifier(a)
      right: Identifier(b)
  right: Identifier(c)
~~~

If the parser places `Add` at the root for the first expression yet attaches `b` and `c` wrongly, AST assertions catch bugs that parse-success tests miss.

### Logical precedence example

Source:

~~~text
a OR b AND c
~~~

If `AND` has higher precedence than `OR`, the AST must correspond to:

~~~text
Or
  left: a
  right:
    And
      left: b
      right: c
~~~

Input `a AND b OR c` must place `And` on the left branch of `Or`. Test both orders to ensure the parser does not only get one order right.

### Parentheses overriding grouping

Source:

~~~text
(a + b) * c
~~~

must put `Multiply` at the root, with `Add` as its left operand. Source:

~~~text
a + (b * c)
~~~

may yield an AST identical to `a + b * c` if parentheses are omitted from the AST. If testing a CST, confirm parentheses are retained in the corresponding positions.

### Testing every pair of operators

With `n` precedence levels, include tests for adjacent operator pairs and pairs separated by multiple levels. A test matrix helps verify precedence order:

| Expression | What to assert |
|---|---|
| `a + b * c` | Multiplication before addition |
| `a * b + c` | Multiplication on left branch |
| `a OR b AND c` | `AND` before `OR` |
| `a AND b OR c` | `AND` grouped first |
| `a < b AND c` | Comparison before `AND` |
| `a + b < c * d` | Arithmetic before comparison |
| `(a + b) * c` | Parentheses override grouping |
| `a * (b + c)` | Parentheses override grouping |

You do not necessarily need a test for every permutation once representative pairs are covered, yet every precedence level and key interaction point must be tested.

## Testing Operator Associativity

Associativity determines how operators at the same precedence level group when parentheses are absent.

With left-associative subtraction:

~~~text
a - b - c
~~~

the AST must be `Subtract(Subtract(a, b), c)`, not `Subtract(a, Subtract(b, c))`.

With right-associative exponentiation in some languages:

~~~text
a ^ b ^ c
~~~

the expected AST is `a ^ (b ^ c)`. Add dedicated tests for each operator or group of operators with distinct associativity rules.

### Unary operators and binary operators

The minus sign can appear in both unary and binary positions:

~~~text
-a
a - b
a * -b
-(a + b)
~~~

The parser must distinguish them by syntactic context. Tests should confirm `-a` builds `UnaryMinus`; `a - b` builds `Subtract`; `a * -b` builds `Multiply` whose right operand is `UnaryMinus`; `-(a + b)` places `UnaryMinus` outside the parenthesized expression; and `--a` is accepted or rejected per the grammar.

If unary minus differs in precedence from exponentiation or multiplication, include tests verifying that interaction.

## Testing Nested Structures and Recursion

DSL grammars commonly contain recursive constructs: parenthesized expressions, nested blocks, conditionals inside conditionals, or function calls passed as arguments to other calls.

Example:

~~~text
calculate(round(applyTax(order.total), 2))
~~~

The parser must construct a tree nested accurately according to parentheses and argument lists.

### Nested parentheses

Test multiple depths:

~~~text
a
(a)
((a))
(((a + b)))
~~~

Verify the parser handles the base case, one pair of parentheses, multiple nested pairs, and inner expressions. If a nesting depth limit exists, test right at the limit and above the limit.

### Nested blocks

Example:

~~~text
RULE "outer"
WHEN customer.active
THEN
  IF order.total > 1000 THEN
    applyDiscount()
  ELSE
    applyStandardPrice()
~~~

The parser must bind `IF` and the `ELSE` branch to the proper block or action list. If indentation is syntactic, tests must verify `INDENT`/`DEDENT` tokens; if braces delimit blocks, tests must verify open/close pairs.

### Left recursion and parser strategy

A grammar may use left recursion or repetition to express operator chains. Recursive descent parsers usually require grammars with direct left recursion eliminated, whereas LR parsers can handle certain left-recursive forms.

Tests must fit the parser strategy. Do not conclude a grammar is wrong solely because a particular parser fails to support a specific recursion form; check the grammar specification and the chosen parser family.

## Testing Lists and Separators

Lists appear in arguments, imports, declarations, properties, or actions. Parsers must handle separators and edge cases properly.

With:

~~~ebnf
argumentList = expression, { ",", expression } ;
~~~

cases to test:

| Input | Outcome per grammar |
|---|---|
| `f(a)` | Valid |
| `f(a, b)` | Valid |
| `f(a, b, c)` | Valid |
| `f()` | Valid only if `argumentList` is optional |
| `f(, a)` | Invalid |
| `f(a,)` | Invalid unless trailing commas are supported |
| `f(a,,b)` | Invalid |
| `f(a b)` | Invalid when separator is missing |

If the DSL permits trailing commas, the grammar should state it explicitly and tests must verify:

~~~text
f(a, b,)
~~~

The parser should not accidentally accept trailing commas just because the implementation ignores a final comma token. Behavior must come from the specification.

### Multi-line lists

If lists can span lines:

~~~text
f(
  a,
  b,
  c
)
~~~

test newlines, comments between items, commas before newlines, and commas after newlines. If newlines are syntactic tokens, the grammar must specify continuation rules.

## Testing Declaration Constructs

DSLs typically have declarations for modules, types, functions, rules, constants, or resources. Each declaration kind needs tests for required fields, component ordering, and optional extensions.

Example:

~~~ebnf
functionDeclaration = "FUNCTION", identifier,
                      "(", [ parameterList ], ")",
                      block ;

parameterList = parameter, { ",", parameter } ;

parameter = identifier, [ ":", typeName ] ;
~~~

Cases:

- Function with an empty parameter list.
- Function with one parameter.
- Function with multiple parameters.
- Parameters with and without type annotations.
- Missing function name.
- Missing opening parenthesis.
- Missing closing parenthesis.
- Missing block.
- Trailing comma if disallowed.

The parser only validates structure. Checking whether function names collide, `typeName` exists, or parameters have valid types generally belongs to semantic analysis.

### Nested declarations and syntactic scope

If declarations can appear inside modules or blocks, test valid placement. A `FunctionDeclaration` may be valid at module level yet disallowed inside an action. Parser tests should confirm the grammar accepts and rejects at the right scopes rather than relying on the semantic analyzer when it is a syntactic constraint.

## Testing Ambiguity and Branch Selection

A grammar is ambiguous when the same token sequence can produce multiple distinct parse trees. A parser may resolve ambiguity via precedence, associativity, lookahead, or parser-generator priority rules, yet tests must lock down the expected behavior.

### Dangling ELSE

With nested `IF` constructs:

~~~text
IF a THEN
  IF b THEN x
ELSE y
~~~

you must define which `IF` the `ELSE` binds to. A common convention is binding to the nearest `IF` without an `ELSE`. Tests must verify the AST expresses that rule.

If the DSL uses explicit block delimiters, ambiguity can be eliminated with braces or block-closing keywords. Tests should still include nested constructs to ensure branches never attach to the wrong parent.

### Alternatives with common prefixes

Example:

~~~ebnf
statement = identifier, "=", expression
          | identifier, "(", [ argumentList ], ")" ;
~~~

Both branches begin with `identifier`. The parser needs to inspect the next token to distinguish assignment from a function call. Tests should cover both branches and incomplete prefixes:

~~~text
value = 10
send(order)
value
send(
~~~

Incomplete cases may be syntax errors or partial parse results depending on parser mode.

### Precedence in parser generators

Some parser generators allow declaring precedence and associativity via directives. In that case, tests must verify the runtime actually builds the specified tree, not merely that the grammar compiles without conflict warnings.

If the tool warns about shift/reduce or reduce/reduce conflicts, do not ignore them without understanding why. Add tests for the affected sequences to lock in the chosen behavior.

## Testing Invalid Inputs

A parser test suite needs plenty of intentionally malformed inputs. The goal is not only that the parser rejects the input, but also that it reports errors at helpful positions and does not produce malformed structures treated as valid.

Error categories:

- Missing required token.
- Wrong token kind at a position.
- Extra token after a complete construct.
- Unbalanced parentheses or delimiters.
- Wrong or missing separator.
- Keyword in the wrong position.
- Disallowed nested construct.
- Expression missing an operand.
- Block missing a terminator.
- EOF encountered while the parser still awaits a token.

### Expected vs. actual token

Example source:

~~~text
discount.rate 10
~~~

The parser may expect `ASSIGN` after a qualified name yet encounter `INTEGER_LITERAL`. The diagnostic should indicate the position and expected token type:

~~~text
Expected '=' after assignment target, found INTEGER_LITERAL.
~~~

Tests should assert the error code, the offending token span, and the expected token list if exposed by the parser. Avoid brittle assertions tied to exact full message wording unless wording is part of the stable API.

### Trailing tokens after a successful parse

A common bug occurs when the parser parses a valid prefix and ignores leftover tokens. For instance, an `expression` start rule might parse `a + b` in `a + b c` without catching trailing `c`.

Tests must verify complete-parse mode requires EOF after the root construct. In IDE mode, partial parses may be permitted, yet the API must clearly distinguish prefix parsing from complete-input parsing.

### EOF mid-construct

Test truncated source at multiple positions:

~~~text
f(
f(a,
IF condition THEN
RULE "x"
WHEN a >
~~~

The parser must report missing tokens or the corresponding incomplete status. In editor mode, it can return a partial tree and adjust diagnostics so they are not overly noisy while typing.

## Testing Diagnostics and Source Spans

Diagnostics are a core part of the DSL user experience. A parser may reject bad input accurately yet remain frustrating if it reports the wrong line, wrong column, or overly vague messages.

A parser diagnostic should include:

- A stable error code.
- Source ID or file path.
- Span of the relevant token or syntactic region.
- Actual token and expected token where applicable.
- Short description, optionally with a fix hint.
- Location of the opening construct when the error is a missing closer.

Example:

~~~text
rules.dsl:8:17: error PARSE-EXPECTED-EXPRESSION
Expected an expression after '>='.
Found NEWLINE.
~~~

For an unclosed parenthesis, the opening position is often more helpful than EOF alone:

~~~text
rules.dsl:3:9: error PARSE-UNCLOSED-PAREN
Expected ')' to close '(' opened at line 3, column 9.
~~~

### Checking node spans

AST nodes can store source spans for IDE navigation, highlighting, and refactoring. Tests should confirm:

- Parent nodes span the exact construct range.
- Child node spans fall within parent spans.
- Start and end tokens are accounted for properly.
- Literal spans do not swallow surrounding whitespace unless specified.
- Synthetic nodes have consistently defined spans.
- Includes or macro expansions preserve origin info.

In a CST, spans typically align tightly with tokens. In an AST, some nodes lack a direct token of their own; specify how spans are synthesized from child nodes.

## Testing Error Recovery

Error-recovering parsers aim to continue parsing the rest of the input to report multiple errors in one pass or support IDEs. Recovery is not just catching exceptions; it needs synchronization strategies so the parser resumes at sensible positions.

### Panic-mode recovery

A common strategy skips tokens until reaching a synchronization token such as a semicolon, `NEWLINE`, block closer, or keyword opening a new declaration.

Example:

~~~text
RULE "A"
WHEN order.total >
THEN applyA()

RULE "B"
WHEN customer.active
THEN applyB()
~~~

If Rule A's expression fails, the parser can synchronize at the next declaration boundary to continue parsing Rule B. Tests must verify the first error is reported and Rule B still appears in the resulting tree.

### Phrase-level recovery

Some parsers insert or delete speculative tokens to keep going. For example, if `)` is missing before EOF, the parser can insert a synthetic closer to finish the node and emit a diagnostic.

Tests must confirm the inserted/deleted token makes sense, the resulting tree is intact, diagnostics indicate the speculative repair, the parser avoids excessive cascading errors, and recovery does not lose subsequent valid declarations.

### Synchronization and loop prevention

After an error, the parser must advance its token index or terminate. If recovery returns to the same position without changing state, the parser can loop infinitely.

Tests can use timeouts or instrumentation to verify the parser always makes forward progress. Test consecutive errors, nested delimiters, and unexpected EOF.

### Distinguishing root errors from cascading errors

One missing token can trigger multiple downstream errors. For example, a missing closing parenthesis can cause every subsequent token to be misinterpreted. Good recovery limits duplicate diagnostics stemming from the same root cause.

Tests do not necessarily require exactly one diagnostic per input, yet must verify the primary error is reported and subsequent errors stay helpful without overwhelming noise.

## Testing Parsers by Algorithm Family

Detailed test focus can vary by parser strategy.

### Recursive descent

Recursive descent usually has one function per nonterminal. Tests can call individual parse functions directly or call the common start rule.

Checkpoints:

- Parse functions consume the right tokens.
- Lookahead selects the right alternative.
- Optionals and repetitions terminate at the right time.
- Nested recursion does not cause stack overflow within supported limits.
- Errors never leave the parser stalled.
- Precedence is implemented accurately across function layers.

For parsers with backtracking, test that failed branches cleanly restore token position before trying the next branch.

### LL and predictive parsers

LL parsers rely on lookahead to select productions. If a grammar is not LL(k) for the chosen `k`, the parser can hit conflicts or need grammar refactoring.

Tests should cover alternatives with shared prefixes up to the maximum lookahead token. If the parser uses one-token lookahead, verify branches are actually distinguishable by one token at the relevant points.

### LR and shift/reduce parsers

LR parsers can handle certain left-recursive grammars and expressions via parse tables. Tests must confirm conflicts resolve to the intended precedence and associativity. Inspect both grammar build warnings and the runtime AST, because successful parser generation does not guarantee every sequence is interpreted right.

### PEG parsers

PEG uses ordered choice: alternatives are tried in order and the first match can decide the parse. This differs from standard CFG/EBNF alternatives.

If the DSL uses PEG, alternative order affects semantics. Tests should swap or vary prefixes to verify the intended branch wins and ensure a broad branch does not swallow input belonging to a narrower branch.

## Testing Incremental Parsers for IDEs

IDEs regularly parse while the user is typing, when source text is incomplete. An incremental parser updates the tree after small edits instead of re-parsing the whole file.

Operations to test:

- Inserting a token between two expressions.
- Deleting a parenthesis or block closer.
- Renaming an identifier.
- Adding or removing an `ELSE` branch.
- Inserting a new declaration at the top or middle of a file.
- Editing inside a deeply nested block.
- Changing a token that flips a production alternative.
- Fixing source ahead of an unrecovered error region.

A reliable verification method compares incremental parse output against a full parse on the same final text. Both must produce equivalent structures and diagnostics per the contract. If node identity is preserved for editor support, tests can also verify unaffected nodes are reused, while ensuring identity optimizations never alter semantics.

Incremental parsers must handle pre-existing error states. When the user removes an opening quote or adds a closing brace, the error region can shift far beyond the edit site. Tests must confirm dependent regions are recomputed properly.

## Property-Based Testing for Parsers

Property-based testing generates many token streams or programs satisfying defined properties. It can uncover rare grammar edge cases missed by manual tests.

Useful properties:

- Every program generated from the grammar is accepted by the parser.
- Every token stream outside the grammar is rejected or returns a partial status per policy.
- Expression parse trees preserve precedence.
- Lists preserve element order.
- Wrapping an expression in parentheses preserves AST semantics if the AST drops parentheses.
- Parsing, pretty-printing, and re-parsing produces an equivalent AST.
- Every node span lies within source bounds.
- The parser always advances the token index or terminates.
- Large inputs within limits never hang or crash the parser.

### Generating inputs from the grammar

You can build a recursive generator driven by productions. For example, an expression generator picks among literals, identifiers, binary expressions, or parenthesized expressions, bounded by depth to prevent infinite trees.

To avoid generating only trivial programs, vary choices across basic constructs, nested structures, long lists, present and absent optional branches, operators at different precedence levels, boundary identifiers and literals, and combinations near depth limits.

### Mutation-based testing

Start from valid programs and mutate one token:

- Delete a closing parenthesis.
- Replace `ASSIGN` with `COMMA`.
- Turn a keyword into an identifier.
- Insert an extra separator.
- Swap two tokens.
- Truncate source at an arbitrary point.
- Inject an invalid token between two elements.

The parser must react in a controlled way. A mutation might accidentally still form a valid program; tests should evaluate against the actual grammar rather than assuming every mutation must fail.

## Fuzz Testing Parsers

Fuzzing feeds unusual token streams or source texts to uncover crashes, hangs, stack overflows, excessive resource usage, and memory bugs.

Fuzzing can operate at two layers:

- Token-level fuzzing: generate token sequences directly to target the parser.
- Source-level fuzzing: generate text to exercise both lexer and parser.

Token-level fuzzing helps isolate parser bugs from the lexer. Source-level fuzzing mirrors real usage closer, though pinpointing the failing layer takes extra triage.

Corpus cases to include:

- Random token sequences.
- Repeated open/close delimiters.
- Lists with consecutive separators.
- Repeated keywords.
- Deeply nested expressions.
- Unexpected tokens at EOF.
- Declarations repeated thousands of times.
- Near-valid token streams wrong at just one spot.

The parser must enforce depth limits or appropriate safeguards. If the grammar allows deep nesting, recursive descent can consume substantial stack; the parser must bound depth clearly or use suitable processing structures.

## Round-Trip and Pretty-Printer Testing

If the DSL includes a formatter or pretty printer, test the parse-print-parse round trip.

Workflow:

1. Parse source into an AST.
2. Pretty-print the AST into canonical source.
3. Re-parse the printed source.
4. Compare both ASTs under the published structural and semantic rules.

Example:

~~~text
Source A:
a+b*c

Pretty output:
a + b * c
~~~

Both sources should yield equivalent ASTs. However, if the DSL must preserve comments or parentheses, a pure AST may be insufficient; a CST or trivia is needed to verify lossless round-tripping.

Properties:

- Pretty-printing never produces invalid syntax.
- Re-parsing the printed output succeeds.
- Before and after ASTs are equivalent.
- Running the formatter a second time produces no further changes (idempotency).
- Comments and source metadata are preserved per policy.
- Necessary parentheses are printed to preserve precedence.

Round-trip tests catch precedence, associativity, and separator bugs that simple parse-success tests overlook.

## Performance and Resource Limits

Parsers often handle inputs of varying sizes, from a one-line rule to large DSL files. Performance testing should reflect realistic workloads and resource-intensive edge cases.

Scenarios:

- Files with many top-level declarations.
- Expressions with long operator chains.
- Deeply nested blocks.
- Very long item lists.
- Multiple consecutive syntax errors.
- Grammars with heavy alternatives and lookahead.
- Parsers with backtracking or ordered choice.
- Token streams terminating abruptly after many open constructs.

Measure parse time, memory, created node count, backtrack counts, and diagnostic counts if applicable. Do not set thresholds solely from a single developer machine; define latency targets for compiler, build, and IDE scenarios.

Limits can cover source size, token count, nesting depth, AST node count, maximum errors, and parse timeout. When limits are exceeded, the parser should fail cleanly without crashing or hanging.

## Organizing a Parser Test Suite

A maintainable test suite should be organized by production or grammatical group:

~~~text
parser-tests/
  program/
  declarations/
  statements/
  expressions/
  precedence/
  associativity/
  lists-and-separators/
  nested-structures/
  ambiguity/
  invalid-input/
  diagnostics/
  recovery/
  source-spans/
  incremental/
  round-trip/
  fuzz-regressions/
~~~

Test names should describe behavior:

- `parses-empty-argument-list`
- `rejects-trailing-comma-when-disabled`
- `multiplication-binds-tighter-than-addition`
- `subtraction-is-left-associative`
- `parses-nested-parentheses`
- `binds-else-to-nearest-if`
- `reports-missing-expression-after-operator`
- `recovers-at-next-rule-declaration`
- `consumes-entire-input`
- `incremental-result-matches-full-parse`

For large grammars, link tests to production names in documentation. When a production changes, maintainers can quickly locate which tests need updating.

### Source fixtures vs. token fixtures

Source fixtures suit integration tests. Token fixtures suit unit parser tests. Keep the two separated so readers immediately see which layer a test exercises.

A fixture can hold input source or token sequence, start rule, expected AST/CST, expected diagnostics, and edge-case notes if needed.

Avoid storing expected outputs solely as unstructured strings when direct AST comparison is possible. If using snapshots, keep formatting stable and review diffs carefully.

## Example Test Suite for a Rules DSL

Suppose a DSL has the syntax:

~~~text
RULE "VIP discount"
WHEN order.total >= 1000 AND customer.segment IS "VIP"
THEN discount.rate = 10
ELSE discount.rate = 0
~~~

Simplified grammar:

~~~ebnf
ruleDeclaration = "RULE", string,
                  "WHEN", expression,
                  "THEN", action,
                  [ "ELSE", action ] ;

expression = orExpression ;
orExpression = andExpression, { "OR", andExpression } ;
andExpression = comparison, { "AND", comparison } ;
comparison = primary, [ comparisonOperator, primary ] ;
comparisonOperator = "==" | "!=" | ">" | ">=" | "<" | "<=" | "IS" ;
primary = identifier | number | string | "(", expression, ")" ;
action = assignment ;
assignment = qualifiedName, "=", expression ;
~~~

Key tests:

| Test case | Expected result |
|---|---|
| Rule with `WHEN` and `THEN` | Parse succeeds |
| Rule with `ELSE` | Parse succeeds, `elseAction` has node |
| Rule without `ELSE` | Parse succeeds, `elseAction` absent |
| Missing rule name | Parse fails |
| Missing expression after `WHEN` | Parse fails |
| Missing action after `THEN` | Parse fails |
| `ELSE` without action | Parse fails |
| `ELSE` repeated twice | Parse fails if grammar permits only one |
| `AND` combined in expression | Builds `AndExpression` |
| Comparison `>=` | Builds `GreaterEqualExpression` |
| Missing token after operator | Diagnostic at missing operand position |
| Extra token after rule | Detected if start rule requires EOF |

Beyond table cases, add AST assertions for the expression:

~~~text
order.total >= 1000 AND customer.segment IS "VIP"
~~~

The expected AST has `AndExpression` at the root and two `ComparisonExpression` children. If the parser creates a single `ComparisonExpression` or groups them in the wrong order, the AST test catches it.

## Common Mistakes When Testing Parsers

### Testing only parse success

A parser can accept input yet construct a broken AST. Assert node kinds, fields, ordering, and precedence.

### Testing AST without verifying full input consumption

A parser can parse a prefix and ignore trailing tokens. Complete start-rule tests should verify EOF is consumed.

### Skipping optional branch tests

An `ELSE` clause or type annotation might work when present yet crash when absent, or vice versa. Test both forms.

### Overlooking list trailing separators

A parser might accidentally accept a trailing comma even when disallowed by the grammar, or reject it when the specification permits it. Test explicitly.

### Failing to lock down precedence and associativity

A parser may accept every expression yet group trees differently than intended. Add AST tests for each precedence pair and left/right-associative operators.

### Ignoring source spans

A right tree with wrong spans breaks IDE highlighting and diagnostics. Test offsets, line/column info, and origins in nested constructs.

### Testing only the first error

If the parser supports recovery, test continuation and suppression of cascading errors. If it does not support recovery, test that it stops cleanly.

### Ignoring grammar conflicts

A parser generator may emit a parser alongside conflict warnings. Understand conflicts and add tests locking down the chosen resolution rather than ignoring warnings.

### Skipping incomplete-input tests

IDEs parse while users type. Parsers must handle mid-construct EOF and return partial results or diagnostics fitting the usage mode.

## Workflow for Building Parser Rule Tests

A practical workflow can follow this order:

1. **List productions:** identify the start rule and all major nonterminals.
2. **Create tests per alternative:** each branch needs at least one representative input.
3. **Test optionals and repetitions:** test absence, minimum, multiple elements, and separator boundaries.
4. **Verify AST/CST:** check node kinds, fields, order, and spans.
5. **Test precedence and associativity:** use expressions combining operators and parentheses.
6. **Test nesting and recursion:** test nested expressions, blocks, and nested calls.
7. **Test ambiguity:** exercise shared prefixes, dangling `ELSE`, and parser-generator conflicts.
8. **Test errors:** missing/extra tokens, bad delimiters, EOF, and misplaced constructs.
9. **Test recovery:** verify forward progress and resumption at synchronization points if supported.
10. **Add property-based and fuzz tests:** explore token combinations beyond hand-written cases.
11. **Test integration:** run source through lexer and parser to verify the two-layer contract.
12. **Maintain a regression corpus:** every fixed parser bug gets a reproducing test.

This workflow does not require every DSL to employ every test tool or parser type. Pick test layers matching the grammar, parser strategy, and how the DSL is used.

## Conclusion

Testing parser rules verifies that a token stream combines into the exact syntactic structures defined by the DSL grammar. A strong test suite covers every production and alternative, optional and repeated parts, AST/CST shape, precedence, associativity, nesting, ambiguity, syntax errors, source spans, and recovery.

Combine unit tests using token fixtures, source integration tests, boundary tests, golden tests, property-based testing, fuzzing, round-trip tests, and regression tests. Verifying both tree structure and diagnostics catches bugs that pass/fail parse checks alone miss. Whenever the grammar evolves, update tests alongside the specification so the parser continues delivering a stable, predictable interpretation of DSL programs.
