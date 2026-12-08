# Syntax Errors

## 1. What is a syntax error in a DSL?

A syntax error occurs when a program's token sequence does not follow the structure permitted by the language's grammar. The lexer may have recognized the tokens, yet the parser cannot assemble them into a valid construct according to the grammar.

For example, suppose a DSL declares a rule using curly braces:

~~~text
rule discount {
    when order.total > 1000000
    then applyDiscount(10);
}
~~~

If the opening brace is missing:

~~~text
rule discount
    when order.total > 1000000
    then applyDiscount(10);
}
~~~

The parser may report an error because it encountered the keyword `when` where the grammar requires a block-opening brace. The problem lies in statement structure, not in the business meaning of the condition.

Another example:

~~~text
let total = price + ;
~~~

After the addition operator, the parser expects an expression but encounters a semicolon. The token sequence cannot form a valid assignment expression.

Syntax errors must be distinguished from:

- **Lexical error:** a character or lexeme does not match any valid token, e.g., the `@` character is unsupported by the DSL.
- **Syntax error:** valid tokens appear in the wrong order or are missing components according to the grammar.
- **Static semantic error:** the structure is valid, but a name, type, or constraint is invalid, e.g., using an undeclared variable.
- **Runtime error:** the program passed parsing and checking, yet fails during execution, e.g., an external service does not respond.

Proper classification helps the compiler emit appropriate messages and lets the author know whether to fix tokens, structure, or business rules.

## 2. Role of grammar and parser

The grammar describes which token sequences are considered valid programs. The parser reads tokens emitted by the lexer and checks them against those rules.

A simplified grammar for a rule DSL might be written as:

~~~ebnf
program     = { ruleDeclaration } ;
ruleDeclaration
            = "rule", identifier, "{",
              "when", expression,
              "then", action,
              "}" ;
action      = identifier, "(", [ argumentList ], ")", ";" ;
argumentList
            = expression, { ",", expression } ;
~~~

The grammar specifies that a rule consists of the keyword `rule`, a name, a block, a `when` condition, a `then` action, and a closing brace. If a user writes `then` before `when`, the parser can detect the incorrect order.

The syntax error detection process typically proceeds as follows:

~~~mermaid
flowchart TD
    A["DSL Source Code"] --> B["Lexer"]
    B --> C["Token Stream"]
    C --> D["Parser"]
    D --> E{"Matches grammar?"}
    E -->|Yes| F["AST"]
    E -->|No| G["Syntax diagnostic"]
    G --> H["Recovery if supported"]
    H --> D
~~~

Parsers may use strategies such as recursive descent, LL, LR, LALR, PEG, or a parser generator. Implementations vary, but the common goal is to validate structure and point out where input fails to conform.

A parser usually detects an error at the first token that cannot continue from its current state. That position is not always where the user originally made the mistake. For example, a semicolon might be the token where the parser realizes an error occurred, while the actual root cause is that the author omitted an expression earlier.

## 3. Common causes of syntax errors

Syntax errors typically fall into several categories:

| Error category | Example | Issue |
|---|---|---|
| Missing required token | Missing closing parenthesis or brace | Unclosed construct |
| Extra token | Extra comma or semicolon | Token not allowed at that position |
| Wrong order | Writing `then` before `when` | Components violate grammar order |
| Wrong delimiter | Using a colon instead of an equals sign | Token kind does not match grammar requirement |
| Incomplete expression | `price + ;` | Missing operand |
| Mismatched block nesting | Closing outer block before inner block | Unbalanced nested structure |
| Malformed list | Two consecutive commas | Missing element between delimiters |
| Incomplete declaration | `function total(` | Missing closing parameter list or body |
| Malformed literal syntax | Unclosed string quote | Incomplete literal token or structure |

Example of a missing closing brace:

~~~text
rule approval {
    when order.total > 5000000
    then approve();
~~~

Upon reaching end of file, the parser is still waiting for the block-closing brace. The diagnostic should state clearly that a closing brace is missing and where the block was opened.

Example of a malformed list:

~~~text
callService(order,, customer);
~~~

After the first comma, the grammar expects an argument expression. The second comma appears immediately, so the parser reports a missing argument or an unexpected token.

## 4. Distinguishing syntax errors from lexical and semantic errors

The first three phases of language processing have distinct responsibilities:

| Phase | Input example | Error kind |
|---|---|---|
| Lexer | `let value = 12@;` when `@` is invalid | Lexical error |
| Parser | `let value = price + ;` | Syntax error |
| Static checker | `let value: Integer = "hello";` | Type error |

An unterminated string literal may be reported by the lexer as a lexical error because the lexer cannot produce a complete `STRING_LITERAL`. In another design, the lexer may emit an error token and the parser reports an incomplete construct. Tooling should avoid emitting duplicate diagnostics for the same cause.

Example of valid syntax but invalid semantics:

~~~text
let total = unknownPrice + tax;
~~~

If the grammar permits addition expressions, the parser builds an AST successfully. Only the static checker detects that `unknownPrice` is undeclared.

Example of valid syntax and static semantics that can still fail at runtime:

~~~text
let average = total / itemCount;
~~~

If `itemCount` has a valid numeric type, division passes type checking. When `itemCount` is zero at runtime, the system still needs to handle division by zero according to dynamic semantics.

## 5. Where does the parser report errors?

A parser typically detects an error when the current token is not in the set of tokens allowed next in the active parse state. That set is commonly called the expected set.

Example:

~~~text
let amount = calculateTax(order;
~~~

After reading `order`, the parser is inside an argument list and expects a closing parenthesis or a comma. Instead it encounters a semicolon. The diagnostic might be:

~~~text
Syntax error: unexpected ';'.
Expected ')' or ',' after argument expression.
~~~

A good message should provide:

- The offending token or source snippet.
- The error location in the file.
- A few expected tokens or constructs.
- Syntactic context, such as a parameter list or expression.
- A fix suggestion if determinable with high confidence.

Do not list every valid grammar token if the list is overly long. Select the options most helpful to the author.

## 6. Source location and source span

A diagnostic must point to a meaningful position in source code. A single position typically includes:

- File name or document identifier.
- Line number.
- Column number.
- Start and end offsets in the text.

A source span represents a source slice from start position to end position. For a missing-token error, there is no erroneous lexeme to underline; the compiler can point to the expected insertion point or the following token.

Example:

~~~text
ERROR SYN-004: Expected ')' after function arguments.
  at rules/payment.dsl:8:31
  authorizePayment(order, amount;
                                ^
  Hint: Add ')' before ';'.
~~~

Here the semicolon is where the parser recognizes that the argument list was not closed. Suggesting adding a closing parenthesis before the semicolon can be helpful if the remaining structure is clear.

### 6.1. Column units and Unicode

The compiler and editor must agree on column calculation: bytes, Unicode code points, UTF-16 code units, or display columns. A Unicode character may occupy multiple code units or consist of multiple code points. If the lexer and editor use different units without converting, location markers can drift.

For DSLs supporting tabs, it must be decided whether a tab counts as one column or expands to a tab stop. For newlines, LF and CRLF must be handled consistently.

### 6.2. Errors at end of file

When the parser expects a token but input has ended, the diagnostic should clearly state which token is missing:

~~~text
ERROR SYN-002: Unexpected end of file.
Expected '}' to close rule 'discount' opened at line 3.
~~~

This message is more useful than "Unexpected EOF" because it links the error to the unclosed block.

## 7. Designing understandable error messages

An error message should be concise, specific, and actionable. A useful structure:

1. Stable error code.
2. Description of what the parser encountered.
3. Location in source.
4. Expected token or construct.
5. Fix hint, if justified.

Example:

~~~text
SYN-011: Missing expression after '+'.
  at pricing.dsl:14:24
  discount = subtotal + ;
                         ^
  Expected a value, identifier, function call or parenthesized expression.
  Hint: Add the discount amount or remove the '+' operator.
~~~

Messages should NOT:

- Simply state "Syntax error" without a location.
- Expose internal parser jargon that DSL authors do not understand.
- State a single fix confidently when multiple valid fixes exist.
- Emit dozens of cascading errors caused by a single missing brace.
- Print the entire file in every diagnostic.

If the DSL is used by business analysts, messages can use domain concepts. For example, "Missing condition expression after `when`" is clearer than "No viable alternative at input".

## 8. Error codes and diagnostic structure

A compiler should use stable error codes so IDEs, CI, and other tools can classify issues. Message wording can be improved or translated without changing the error code.

Example model:

~~~java
public enum DiagnosticSeverity {
    ERROR,
    WARNING,
    INFO
}

public record SourcePosition(
        String file,
        int line,
        int column,
        int offset) {
}

public record SourceSpan(
        SourcePosition start,
        SourcePosition end) {
}

public record Diagnostic(
        String code,
        DiagnosticSeverity severity,
        String message,
        SourceSpan span,
        List<String> hints) {
}
~~~

This is an illustrative model. A real compiler may add related locations, expected tokens, structured data for quick fixes, and documentation links.

These concepts should be distinguished:

- **Diagnostic code:** stable identifier like `SYN-011`.
- **Severity:** error, warning, or info.
- **Message:** human-readable explanation.
- **Primary span:** primary location of the issue.
- **Related span:** related position, such as an unclosed opening brace.
- **Hint or fix:** suggestion or automatic edit that can be applied.

An error code should not depend on line numbers or specific positions in a grammar version. It is part of the tool's interface.

## 9. Expected tokens and contextual information

When a parser reports what token it expects, that information is only useful when presented in context. For example, after `function calculate(`, the author may need a parameter name or a closing parenthesis, depending on whether the grammar allows empty parameter lists.

A diagnostic may describe:

~~~text
SYN-021: Expected a parameter declaration or ')'.
  at functions.dsl:5:28
  function calculate(
                           ^
  A parameter has the form: name: Type
~~~

The parser can derive expected-token information from its current state. In LL parsers, this relates to the FIRST set of the remaining alternatives. In LR parsers, the parser knows valid terminals from the current state's action table.

Do not expose raw parser internals directly in user messages. Translate expected tokens into conceptual groups such as parameter name, expression, closing brace, or type name.

## 10. Syntax error recovery

In a simple compiler, the parser can stop immediately at the first error. However, IDEs, editors, and validation tools typically need to continue parsing to display multiple errors in one pass. This technique is called error recovery.

Goals of recovery:

- Avoid halting the entire parse because of a small error.
- Preserve the structure of valid parts of the program.
- Limit cascading diagnostics.
- Return the parser to a state where processing can resume.

Recovery does not mean an erroneous program is treated as valid. The AST produced after recovery may contain error nodes or unresolved parts and must not be executed as a complete program.

## 11. Panic-mode recovery

Panic-mode recovery is a common technique: upon hitting an error, the parser skips tokens until reaching a synchronization token from which parsing can safely resume.

For instance, if each top-level declaration ends with a semicolon, the parser can discard tokens until the next semicolon:

~~~text
let first = 10;
let broken = + * / ;
let second = 20;
~~~

After detecting that `broken`'s expression is invalid, the parser skips the remainder up to the semicolon, then resumes at the `second` declaration.

Common synchronization tokens:

- Statement-terminating semicolon.
- Block closing brace.
- Keywords starting a new declaration such as `rule`, `function`, or `import`.
- Top-level list separators.

Choosing synchronization tokens depends on the DSL structure. If a parser synchronizes on a closing brace while inside a nested block, it may skip too much or close the wrong block. The parser needs to track nesting depth or select appropriate recovery points.

### 11.1. Recovery example in a declarative DSL

~~~text
rule first {
    when order.total > 1000
    then approve();
}

rule broken {
    when order.total >
    then reject();
}

rule third {
    when order.status == "PAID"
    then archive();
}
~~~

The parser can report a missing expression after the greater-than operator in `rule broken`, synchronize at the closing brace of that rule, and continue parsing `rule third`. Thus the author sees the error in `rule broken` while still receiving the structure of what follows.

## 12. Phrase-level recovery and error productions

### 12.1. Phrase-level recovery

Phrase-level recovery attempts a local repair of the token stream so the parser can continue. Common operations:

- Inserting a missing token.
- Deleting an extra token.
- Replacing the current token with another token.
- Skipping one token and retrying.

Example:

~~~text
let total = calculateTax(order;
~~~

The parser can assume the author forgot the closing parenthesis and insert it before the semicolon in the parse stream. It must still emit a diagnostic so the user knows the source has an error.

Automatic token insertion or deletion should only be performed when the repair has high confidence. If multiple repairs are plausible, the parser should report the error and let the user decide.

### 12.2. Error productions

The grammar can define certain common malformed patterns so the parser recognizes them and delivers tailored messages. For example, if a DSL requires `when expression then action`, the grammar could include an alternative matching a missing expression after `when`.

~~~ebnf
ruleBody = "when", expression, "then", action
         | "when", "then", action ;
~~~

The second branch does not represent a valid program; it lets the parser recognize the specific error "missing condition after `when`". After emitting the diagnostic, the AST can store an error node so tooling can continue analysis.

Error productions are helpful for common errors with clear explanations. Do not add too many error branches to the grammar, as they can complicate the grammar or introduce conflicts with valid syntax.

## 13. Avoiding cascading errors

One syntax error can cause the parser to misinterpret the rest of the file. For example, a missing closing brace near the top can cause all subsequent declarations to be treated as belonging inside the unclosed block.

To reduce cascading errors:

1. Choose the nearest recovery point that still provides reliable structure.
2. Prefer synchronizing at statement or declaration boundaries.
3. Use error nodes to mark unparseable regions.
4. Do not run deep semantic passes on broken AST subtrees if doing so creates spurious errors.
5. Deduplicate or suppress diagnostics stemming from the same root cause.
6. Preserve the original error location so later passes do not report errors at shifted positions.

For example, if the parser could not understand a declaration, the type checker should not proceed to report that every name declared inside it does not exist. It should recognize that the region already has a syntax error and limit diagnostics arising from that region.

## 14. Syntax errors in common constructs

### 14.1. Expressions

Expressions often fail due to missing operands, missing parentheses, or precedence mistakes:

~~~text
price + * tax
(price + tax
price > 10 and
~~~

The parser should point to the relevant operator or delimiter. In long expressions, it can point to the unexpected token and state what kind of expression was expected.

### 14.2. Parameter and argument lists

~~~text
calculateTax(order, );
function calculate(, rate: Decimal) { ... }
~~~

The grammar must define whether empty lists are valid, whether trailing commas are permitted, and what structure each element must have.

### 14.3. Nested blocks

~~~text
rule outer {
    if condition {
        approve();
    }
}
~~~

Missing or misordered closing braces can desynchronize the parser. Diagnostics should link the opening brace to the corresponding closing site if the parser can identify it.

### 14.4. Declarations and imports

~~~text
import from sales.orders;
type Order {
    id:
}
~~~

The parser can report a missing name after `import` or a missing type after the colon. For declaration syntax, messages should name the required component instead of merely reporting an invalid token.

### 14.5. Templates and interpolation

~~~text
message = "Hello, ${customer.name}!";
~~~

If the DSL supports interpolation, the parser must recognize the inner expression and its closing delimiter. When the closing delimiter is missing, the diagnostic should point near the closing quote or EOF while stating where the interpolation opened.

## 15. Syntax errors in configuration and embedded DSLs

Configuration DSLs may use YAML, JSON, HCL, or custom syntax. Syntax errors depend on the format:

- YAML: inconsistent indentation, misplaced colons or hyphens.
- JSON: missing commas, quotes, or closing brackets; standard JSON forbids comments.
- HCL: unclosed blocks or expressions.
- Embedded DSLs in Java/Kotlin: errors may be caught by the host language compiler before the DSL library runs.

For an embedded DSL using a fluent API:

~~~java
RuleDsl.ruleSet()
    .rule("discount")
    .when(orderTotal().greaterThan(limit))
    .then(applyDiscount(10))
    .build();
~~~

A missing closing parenthesis will be reported by the Java compiler. In that case, the syntax error belongs to the host language. If the DSL is represented as a string:

~~~java
engine.compile("rule discount { when order.total > then applyDiscount(10); }");
~~~

then the DSL's own parser is responsible for reporting the error. The API should return a diagnostic with the position inside the DSL string and, if possible, map it back to the file containing the string.

## 16. Fix suggestions (quick fixes)

An IDE or compiler can propose a quick fix when the correction has high confidence:

| Error | Suggested quick fix |
|---|---|
| Missing `)` before `;` | Insert `)` |
| Missing closing block brace at end | Insert `}` at the appropriate position |
| Colon mistakenly used instead of equals | Propose replacing the token if grammar and context are clear |
| Missing comma between two arguments | Insert comma |
| Missing expression after operator | Suggest completing the expression; do not guess a value |

A quick fix should include a description of the edit and apply only to a defined source span. It should not automatically alter business logic or fill in values the compiler cannot know.

A diagnostic can offer multiple fix options:

~~~text
SYN-018: Expected an expression after 'when'.
  at rules/approval.dsl:6:10
  Possible fixes:
    - Add a condition expression.
    - Remove the incomplete 'when' clause.
~~~

The user selects the option matching their intent.

## 17. Designing parsers for good diagnostics

Diagnostic quality depends on grammar and parser design, not merely error message wording.

A user-friendly parser should:

- Retain source spans for tokens and nodes.
- Know the set of valid next tokens at each state.
- Distinguish EOF from unexpected tokens.
- Have sensible synchronization points for each construct kind.
- Record opening delimiters for blocks or lists to report where unclosed constructs began.
- Limit duplicate messages.
- Expose diagnostics in a machine-readable format for tools.

With an ambiguous grammar or multiple parse paths, a parser may choose one branch and report an error late. Therefore, clear grammar design and consistent handling of precedence and associativity also make diagnostics easier to understand.

For example, an expression grammar should specify precedence:

~~~ebnf
expression = comparison ;
comparison = additive, [ comparisonOperator, additive ] ;
additive   = multiplicative, { ("+" | "-"), multiplicative } ;
multiplicative
           = unary, { ("*" | "/"), unary } ;
unary      = [ "-" | "!" ], primary ;
primary    = literal | identifier | "(", expression, ")" ;
~~~

If precedence is unspecified, the parser may build different trees for the same expression or not know how to recover on chains of operators.

## 18. Testing syntax error handling

The parser must be tested on both valid programs and intentionally invalid programs. Useful test groups:

### 18.1. Single-error tests

Each test contains a single primary syntax error, such as a missing parenthesis, missing expression, or wrong keyword order. Tests verify error code, location, and message appropriateness.

### 18.2. Multi-error tests

Create files with multiple errors across different declarations to verify whether the parser recovers and continues analyzing subsequent sections.

### 18.3. EOF and nested construct tests

Test unclosed blocks, lists, strings, and interpolations at end of file. Verify the diagnostic points to a reasonable location and names the missing element.

### 18.4. Combined lexical error tests

Combine invalid characters with syntax errors to ensure lexer and parser do not produce duplicate or excessive cascading diagnostics.

### 18.5. Diagnostic golden tests

Store expected diagnostic outputs including error code, severity, source span, and message. When grammar or parser changes, diffs show how diagnostics changed.

### 18.6. Recovery tests

After an error, verify that the parser still recognizes the next valid declaration. This is vital for IDEs and whole-file validation tools.

## 19. Common design mistakes

### Reporting only "Syntax error"

Generic messages fail to show the location, token encountered, or expected structure. Provide source spans and context.

### Dumping all expected tokens to the screen

A long list of internal tokens is confusing. Group them into concepts meaningful to users.

### Stopping immediately on every error

Fail-fast suits some batch compilers, but IDEs need recovery to find further errors. Choose the policy according to tool goals.

### Overly greedy recovery

Automatically inserting or deleting many tokens can misinterpret user intent. Apply quick fixes only with high confidence and always show the edits.

### Failing to distinguish root errors from cascading errors

One missing parenthesis can trigger a flood of false errors. Use error nodes and synchronization points to contain impact.

### Not preserving source locations

Diagnostics cannot pinpoint issues if the lexer/parser drops offsets, lines, and columns. Design source spans from the start of the pipeline.

### Leaving the grammar overly ambiguous

Unclear precedence or construct ordering makes it hard for the parser to emit specific messages. Write clear grammars and define recovery points.

### Putting semantic errors in the syntax error category

Undeclared names or type mismatches are not grammar errors. Proper classification helps users and tools pick the right remedy.

## 20. Workflow for handling and fixing syntax errors

When encountering a syntax error in a DSL, an author can follow these steps:

1. **Read the error location.** Open the exact file, line, and column given by the diagnostic.
2. **Check the offending token.** Note what token the parser saw and what token was expected.
3. **Inspect nearby structure.** Check parentheses, delimiters, keyword order, and expressions before the error site.
4. **Check nested structures.** Match previously opened pairs of braces and blocks.
5. **Fix the root error.** Prioritize the first error if later ones may be consequences.
6. **Re-run the parser.** Verify the error is gone and check if any independent diagnostics remain.
7. **Check semantics after parsing succeeds.** A syntactically valid program can still have name, type, or domain rule errors.

For DSL developers, the design workflow should include:

1. Define grammar and precedence clearly.
2. Preserve source spans across lexer and parser.
3. Establish error codes and a stable diagnostic structure.
4. Select a recovery strategy suited to compiler or IDE goals.
5. Define synchronization tokens for each construct.
6. Add error productions for frequent errors with clear explanations.
7. Test single errors, multiple errors, EOF, and recovery.
8. Offer quick fixes only when safe edits can be determined.

## 21. Conclusion

Syntax errors arise when a token stream does not conform to the DSL's grammar. The parser must point out the token or position where parsing cannot proceed, explain what was expected, and offer fix hints when possible. Good diagnostics rely on accurate source spans, stable error codes, and phrasing expressed in language concepts.

For tools that must analyze an entire file, error recovery enables continuing past an error by synchronizing at suitable boundaries, inserting or skipping tokens in clear-cut cases, or using error productions to recognize common mistakes. Recovery must avoid producing seemingly valid ASTs from invalid content and must curb cascading errors.

When designing a DSL, treat grammar, source locations, error messages, and recovery as interconnected parts. A parser does more than decide whether a program is valid or invalid; it helps the author understand which structure failed and how to return to a parseable state.
