# Error Recovery

During the parsing of a Domain-Specific Language (DSL), a parser may encounter input that does not conform to the grammar. Authors might forget a closing `}`, omit an operand, place a keyword in the wrong position, or mistype a construct name. If the parser stops immediately at the first error, users have to fix errors one by one and re-run parsing repeatedly. This is frustrating, especially when the DSL is used in an IDE, configuration editor, or model design tool.

**Error recovery** is the set of techniques that allow a parser to continue parsing after detecting a syntax error, in order to find additional errors or construct a partial syntactic structure useful enough for subsequent stages. Good recovery helps users receive multiple relevant diagnostics in a single parse pass while preserving the positions and context of program parts that remain valid.

Recovery does not mean treating a syntactically invalid program as valid. The parser must mark erroneous regions, record missing or extra tokens if speculative repairs are made, and avoid producing output that tricks the compiler into thinking the input is completely correct. A DSL may accept a partial syntactic model in an editor, but the build or execution step must still reject programs with serious errors.

## 1. What Is Error Recovery?

A parser typically reads a token stream and applies a grammar to build a parse tree or AST. When the current token does not match the token or production the parser expects, the parser detects a syntax error. **Recovery** is how the parser brings itself back to a state where it can continue parsing the remainder of the input.

For example, a policy DSL snippet has:

```text
policy giao_hang {
    base_fee = 30000 VND
    free_when tong_tien >= 500000 VND
    area = NOI_THANH
```

The file is missing the closing `}` brace. The parser can detect the error upon reaching EOF, report that it was expecting `RBRACE`, and then synthesize a closing brace token to complete the partial structure. As a result, the AST can still contain the `policy` declaration and its inner members.

In another example:

```text
base_fee = 30000 VND;
free_when tong_tien >= 500000 VND;
area = NOI_THANH;
```

If the grammar does not use semicolons after each member, the parser may encounter an unexpected `;`. It can skip that token and resume at `free_when` instead of aborting the whole file.

### 1.1. Three goals of recovery

Error recovery typically balances three goals:

- **Progress:** The parser must keep advancing through input to avoid getting stuck on the same token.
- **Error localization:** The parser must pinpoint the offending region and explain the expected token or violated rule.
- **Preserving useful structure:** Valid portions before and after the error should be retained so IDEs, validators, or other tools can continue operating.

No algorithm achieves all three goals perfectly in every case. Overly aggressive recovery can guess intent wrongly and generate cascading errors; overly cautious recovery can skip most of the file after a minor mistake.

### 1.2. Recovery differs from editing source code

The parser may assume a token is missing or extra in order to continue parsing, but that does not mean it modified the original text. For instance, the parser can create a synthetic `}` token in the parse tree without inserting characters into the file.

Applying real edits to source code is a separate action of the IDE or a quick-fix tool. It requires user confirmation or a clearly defined auto-fix policy. Keeping this distinction clear prevents the parser from silently altering text written by the user.

## 2. Syntax Error Handling Lifecycle

Recovery is part of the parsing workflow. A common pipeline may include these steps:

1. The lexer turns characters into tokens and reports lexical errors if needed.
2. The parser receives the token stream and applies the grammar.
3. When a token does not fit, the parser creates a syntax diagnostic.
4. The recovery strategy chooses how to synchronize or perform a local repair.
5. The parser continues parsing the remaining input.
6. The parse tree or AST marks erroneous regions and synthetic tokens.
7. Semantic steps decide which parts can be checked safely.

```mermaid
flowchart TD
    A[Token stream] --> B[Parser applies grammar]
    B --> C{Does token match?}
    C -->|Yes| D[Continue parsing]
    C -->|No| E[Detect syntax error]
    E --> F[Create diagnostic]
    F --> G[Select recovery strategy]
    G --> H[Insert, delete, or synchronize tokens]
    H --> I[Build error node / partial structure]
    I --> D
    D --> J[Parse tree or AST]
```

The diagram shows the conceptual flow. An actual parser may perform diagnostics, recovery, and error-node construction within the same function or via callbacks.

### 2.1. Error detection

An error is detected when the parser cannot apply a matching production for the current token, or when finishing a production leaves the next token outside the valid token set.

The parser can know expected tokens from the grammar, FIRST/FOLLOW sets, automaton states, or lookahead. Message quality depends on whether the parser preserves context and possible syntactic alternatives.

### 2.2. Error reporting

A diagnostic should be created where the parser has enough context to describe the mistake. A diagnostic needs the source position, actual token, expected token or construct, and the syntactic context currently being parsed.

### 2.3. Choosing a recovery method

The parser can repair a local mistake by inserting or deleting a token, skipping tokens until a synchronization point, or using pre-designed error productions. The right strategy depends on the error kind and its position in the grammar.

### 2.4. Controlled continuation

After recovery, the parser must ensure it consumed a token, changed state, or moved into a new context. Otherwise, the parser can loop infinitely at the same position. Termination conditions and bounds are needed to handle severely corrupted inputs.

## 3. Types of Errors Related to Parsing

Not every error encountered while analyzing a DSL is a syntax error. Categorizing them helps assign the right component to handle each.

| Error type | Example | Typical handling component |
|---|---|---|
| Lexical error | Unclosed string literal, invalid character | Lexer |
| Syntax error | Missing `}`, `ELSE` in wrong position | Parser |
| Name resolution error | Using an undeclared variable | Name resolver |
| Type error | Adding `Money` and `Date` | Type checker |
| Domain constraint error | Negative weight when domain requires positive | Domain validator |
| Runtime error | Division by zero at execution | Runtime |

Parser recovery focuses on syntactic structure. The lexer may have its own recovery mechanism, such as skipping invalid characters and continuing lexing, yet the parser must be informed of those errors so it does not treat the token stream as completely reliable.

### 3.1. Lexical errors affecting the parser

If the lexer cannot recognize a character sequence, it can emit a diagnostic and skip characters, emit an error token, or stop lexing. If the lexer skips characters without recording an error, the parser may see a token sequence that looks valid yet lacks critical data.

Example:

```text
name = "Lan
```

If the string lacks a closing quote, the lexer must report an error at the start of the string. The parser can continue with an error token or synthetic token depending on design, but must not hide the original lexical error.

### 3.2. Local syntax errors vs. major structural errors

A missing comma in a list is usually a local error. A missing block brace can cause the parser to lose boundaries across multiple declarations and trigger cascading errors. Recovery should weigh how severely an error affects subsequent structure.

## 4. Synchronization Sets

A basic technique is skipping tokens until encountering a token likely to mark the start or boundary of a valid construct. These tokens form a **synchronization set**.

For instance, in a DSL with declarations ending in `;` and blocks closed by `}`, the parser can synchronize at:

```text
;   }   EOF
```

When an error occurs inside a declaration, the parser skips tokens until hitting one of these landmarks, then resumes at the next construct.

### 4.1. Synchronizing at statement terminators

For a statement-based DSL:

```text
set quota = 10;
set timeout = 30;
set retries = 3;
```

If the second statement has a syntax error, `;` can act as a synchronization point for the parser to begin the third statement.

### 4.2. Synchronizing at block closers

In nested structures, `}` is often an important synchronization point. If a member inside a block has an error, the parser can skip to `;` or `}` to avoid swallowing the rest of the block.

However, `}` can also close a deeper nested block. The parser must track its current context so it does not synchronize prematurely onto a closing brace from another nesting level.

### 4.3. Synchronizing at construct-opening keywords

A DSL may use keywords like `policy`, `resource`, `rule`, or `function` to start declarations. When an error occurs at file scope, these keywords make suitable synchronization points.

For example, if a `policy` declaration is malformed, the parser can skip the remainder until the next `policy` or EOF. This preserves independent declarations that follow.

### 4.4. Grammar-context synchronization

Do not use a single global synchronization set everywhere. Inside a parameter list, comma or `)` can synchronize; inside an expression, `;`, `)`, or `}` may fit; at file level, new declaration keywords can be useful.

The closer the synchronization set ties to grammar context, the less risk there is of skipping valid code.

## 5. Panic-Mode Recovery

**Panic-mode recovery** is a simple, widely used strategy: upon encountering an error, the parser discards tokens until finding a synchronization token, then resumes parsing.

Example:

```text
policy giao_hang {
    base_fee = 30000 VND
    free_when >= 500000 VND
    area = NOI_THANH
}
```

In `free_when >= 500000 VND`, the expression lacks a left operand. The parser can skip the broken part up to the newline or next member boundary, then continue parsing `area = NOI_THANH`.

### 5.1. Basic steps

A simplified panic-mode algorithm:

```text
function recover(syncSet):
    reportSyntaxError(currentToken)

    while currentToken is not EOF
          and currentToken not in syncSet:
        consume(currentToken)

    return toParser
```

This is pseudocode. A real parser must decide whether the synchronization token itself should be consumed or left for an enclosing production to handle.

### 5.2. Advantages

- Easy to implement and understand.
- Can recover from major errors without guessing the exact missing token.
- Avoids some cascading errors by skipping unparseable regions.
- Fits parsers that need to report multiple errors in one pass.

### 5.3. Limitations

- Can discard many valid tokens.
- Can lose an entire declaration or expression over a minor typo.
- Quality depends heavily on the synchronization set.
- If the synchronization set is too broad, the parser can resume at an unsuitable position.

### 5.4. Choosing synchronization points

Some common synchronization points:

| Context | Usable synchronization tokens |
|---|---|
| Parameter list | `,`, `)`, EOF |
| Element list | `,`, `]`, EOF |
| Statement block | `;`, `}`, EOF |
| Member declaration | Member keywords, `}`, EOF |
| File level | Declaration keywords, EOF |
| Parenthesized expression | `)`, `;`, `}`, EOF |

These sets are only examples. A specific grammar must determine synchronization points from FIRST/FOLLOW sets and nesting structure.

## 6. Phrase-Level Recovery

**Phrase-level recovery** tries to repair a small mistake right where it is detected instead of skipping a whole span of tokens. The parser can insert, delete, or replace a token to continue.

For example, the author forgets `)`:

```text
check(total >= 500000 VND {
    allow()
}
```

If the parser expects `)` yet sees `{`, it can assume `)` is missing, insert a synthetic `)` token, and continue parsing the block.

### 6.1. Inserting a speculative token

If the current token looks valid in the context immediately following a missing token, the parser can insert the expected token without consuming the current token.

Example:

```text
policy giao_hang {
    base_fee = 30000 VND
    area = NOI_THANH
```

Upon reaching EOF while expecting `}`, the parser can insert a synthetic `}` to complete the construct.

### 6.2. Deleting an extra token

If the current token is unexpected while the following token fits, the parser can drop the current token from parsing.

Example:

```text
base_fee = = 30000 VND
```

If the grammar expects `ASSIGN NUMBER` and the second token is `=`, the parser can treat the first `=` or the second token as redundant depending on context and algorithm. Avoid deleting tokens arbitrarily when multiple interpretations exist.

### 6.3. Replacing a token

Replacement can be viewed as deleting the current token and inserting the expected token. Some parsers do not implement direct replacement, instead expressing it in two steps.

For example, if the grammar requires `)` but input has `]`, the parser can report the wrong closing delimiter kind. Silently swapping `]` for `)` is only sensible when context is unambiguous; otherwise, report the error and fall back to broader recovery.

### 6.4. Limiting the number of repaired tokens

Parsers should limit how many local repairs are attempted per error. If too many tokens must be inserted or deleted, the input likely has a larger structural error and panic-mode is safer.

### 6.5. Recording synthetic tokens

Speculatively inserted tokens should carry a flag or metadata showing they do not exist in the source text. This keeps IDEs from displaying the token as user-written and helps diagnostics point accurately to where a fix is needed.

## 7. Error Prediction and Lookahead

Some parsers use lookahead to inspect upcoming tokens before deciding how to repair an error. Prediction helps prevent premature recovery.

### 7.1. Single-token deletion

If the current token is unexpected but the next token matches what is expected, the parser can discard the current token.

For instance, the parser wants `IDENTIFIER` yet encounters `; IDENTIFIER`. If `;` cannot be valid at that spot and the next token is an identifier, it can report an extra `;` and continue.

### 7.2. Single-token insertion

If the current token can validly follow a missing token, the parser can insert the expected token. For example, when expecting `)` and seeing `{`, insert `)` to start the block.

### 7.3. Multi-token lookahead

In complex grammars, the parser can look ahead several tokens to evaluate which repair disrupts the structure least. Deeper lookahead can raise cost and still does not guarantee recovering the author's true intent.

### 7.4. Minimal edit does not equal intended edit

An edit changing the fewest tokens is not necessarily what the author meant. For example, `>` might be mistyped as `>=`, yet the parser cannot know business intent without broader context. Recovery should prioritize continuing parsing and reporting errors; fix suggestions should be presented as proposals, not certainties.

## 8. Error Productions and Error Grammars

Some grammars predefine common mistake patterns so the parser recognizes them and emits tailored messages. This technique is called **error productions** or error rules.

For example, if a DSL requires `=` between a property name and value, the parser can include a branch recognizing a missing equals sign:

```ebnf
Assignment
    = Identifier, "=", Expression
    | Identifier, Expression        (* error form: missing = *)
    ;
```

The second branch does not represent valid DSL syntax; it helps the parser recognize the specific error and report "missing `=` after property name". Error production syntax depends on the notation and parser generator.

### 8.1. Predictable common errors

Error productions work well for recurring, easily recognized mistakes such as:

- Missing delimiters between elements.
- Missing required keywords.
- Mismatched bracket pairs.
- Swapping the order of two familiar components.
- Omitting a mandatory clause in a declaration.

### 8.2. Advantages

- Error messages can be specific and aligned with how users think.
- The parser can recover more accurately than skipping tokens to a synchronization point.
- Preserves more surrounding structure near the error.

### 8.3. Limitations

- The grammar can bloat if every possible mistake is added.
- Error productions can conflict with valid productions.
- Error branches must be clearly marked so output is not treated as a valid program.
- Cannot cover every way a user might write invalid syntax.

### 8.4. Separating valid grammar from error grammar

In some architectures, the valid grammar stays concise while error patterns are detected in a recovery strategy or a separate diagnostic layer. This separation prevents the main grammar from turning into a long list of invalid variants.

## 9. Error Nodes and Partial Parse Trees

After recovery, the parser can produce an incomplete syntax tree. To represent erroneous regions, the system can use **error nodes**, **missing token nodes**, or error metadata attached to existing nodes.

### 9.1. Error nodes

An error node represents an input segment that could not be parsed according to the grammar. The node can hold source tokens, position, and diagnostic info.

Example:

```text
PolicyDeclaration
  name: "giao_hang"
  members:
    BaseFeeDeclaration
    ErrorNode
    AreaDeclaration
```

The parser kept the two valid members and marked the middle region as erroneous.

### 9.2. Missing token nodes

If the parser assumes a token is missing, it can create a synthetic token flagged as `synthetic` or `missing`. For example, an `RBRACE` node synthesized at EOF to close a block.

### 9.3. Unknown or incomplete nodes

In an IDE, users are often mid-typing. The parser can emit incomplete nodes like `IncompleteExpression` or `MissingIdentifier` rather than treating every mid-edit state as a fatal error.

Incomplete nodes keep autocomplete and document outlines working before a program is finished.

### 9.4. Preserving source spans

Error nodes must keep source locations so the editor highlights the right range. For a missing token, the position can be the speculative insertion point; for an extra token, the span covers the actual offending tokens.

### 9.5. ASTs must not conceal errors

If the AST contains only valid nodes and drops all error information, subsequent steps may not know the parser recovered from errors. Keep diagnostics or an error status alongside the parse result so the compiler can decide whether to proceed with type checking, code generation, or execution.

## 10. Recovery in LL and Recursive Descent Parsers

LL or recursive descent parsers typically mirror grammar nonterminals with functions. Recovery can be implemented per function or through a shared error handler.

### 10.1. Synchronizing via FOLLOW sets

When a production cannot finish, the parser can skip tokens until reaching a token in the production's FOLLOW set. The FOLLOW set holds tokens that can appear after the current construct in a valid derivation.

For example, if the parser is reading an expression inside parentheses, `)` may be in the expression's FOLLOW set. When the expression is malformed, synchronizing at `)` allows the parser to continue with the enclosing construct.

### 10.2. FIRST sets and production selection

FIRST sets determine which tokens can begin a production. If the current token is not in the FIRST set of any alternative, the parser must report an error and recover.

In predictive parsers, FIRST/FOLLOW also help decide which tokens to retain so outer productions can proceed.

### 10.3. `consume` and `match` functions

A recursive descent parser often has a `match(expectedToken)` function to verify the current token. If it does not match, the function can invoke the error handler.

Pseudocode:

```text
function match(expected):
    if current.type == expected:
        return consume()

    report(expected, current)

    if lookahead(2).type == expected:
        discard(current)       // extra token
        return consume()

    if current can follow expected:
        return synthetic(expected)  // missing token

    synchronize(followSet(expected))
    return syntheticOrFailure(expected)
```

This is a conceptual outline. An actual parser must distinguish consumed tokens, synthetic tokens, and error state to avoid misaligning token positions.

### 10.4. Avoiding non-progressing loops

If a parser function returns without consuming a token and the caller invokes it again in the same state, the parser can loop infinitely. Every recovery branch must ensure one of these conditions:

- The token stream advanced.
- The parser exited the current production.
- Parser state changed in a way guaranteeing the next call makes progress.
- The parser terminated due to EOF or an unrecoverable error.

## 11. Recovery in LR and Generated Parsers

LR parsers are typically generated from grammars and use state tables to decide shift, reduce, or error. Recovery can leverage parser states and tokens allowed to continue.

### 11.1. Error tokens or error symbols

Some parser generators support an error symbol in the grammar. Upon hitting an error, the parser can pop stack states until finding a state accepting the error symbol, then discard tokens up to a point where parsing can continue.

### 11.2. Popping states from the stack

The parser can pop some already-parsed states or symbols to return to the nearest valid context. This can discard prior structure, so appropriate diagnostics and error nodes must be emitted.

### 11.3. Synchronization tokens

The parser can skip input tokens until hitting a token valid in the current state. Selecting synchronization tokens should be guided by the grammar and nesting structure.

### 11.4. Tool-specific mechanisms

Parser generators like ANTLR, Bison, or JavaCC each have their own recovery mechanisms. API names, rules, and customization hooks differ by tool and version. When implementing a DSL, consult the documentation for your exact tool version and test actual behavior rather than assuming all tools share the same algorithm.

## 12. Recovery Example in ANTLR

ANTLR provides default error reporting and recovery, while permitting custom error strategies. Parsers typically use `DefaultErrorStrategy`; when different behavior is needed, you can subclass or implement `ANTLRErrorStrategy`.

### 12.1. Simple grammar

```antlr
grammar ShippingPolicy;

policyFile
    : policyDeclaration* EOF
    ;

policyDeclaration
    : 'policy' IDENTIFIER '{' member* '}'
    ;

member
    : 'base_fee' '=' NUMBER CURRENCY
    | 'area' '=' IDENTIFIER
    ;

IDENTIFIER : [a-zA-Z_] [a-zA-Z_0-9]*;
NUMBER     : [0-9]+;
CURRENCY   : 'VND' | 'USD';
WS         : [ \t\r\n]+ -> skip;
```

This grammar defines two primary member forms. If a user writes one member incorrectly, the parser can report the error and attempt to synchronize to parse the next member.

### 12.2. Using an error listener

In ANTLR, error listeners receive notifications when the lexer or parser detects an error. A custom listener can record position, message, and error source:

```java
public final class DslErrorListener extends BaseErrorListener {
    @Override
    public void syntaxError(
            Recognizer<?, ?> recognizer,
            Object offendingSymbol,
            int line,
            int charPositionInLine,
            String message,
            RecognitionException exception) {

        diagnostics.add(new Diagnostic(
            "DSL-PARSE-001",
            line,
            charPositionInLine,
            message
        ));
    }
}
```

This is a simplified example; `diagnostics` must be provided via a suitable field or service in the listener class. The listener receives diagnostics, while continuation policy belongs to the error strategy.

### 12.3. Replacing the error strategy

The parser can be configured with a custom strategy:

```java
ShippingPolicyParser parser = new ShippingPolicyParser(tokens);
parser.removeErrorListeners();
parser.addErrorListener(new DslErrorListener());
parser.setErrorHandler(new DefaultErrorStrategy());
```

The example above keeps the default strategy while swapping the listener. If you need a different recovery algorithm, provide a custom implementation. Avoid writing a custom strategy if the default mechanism meets requirements, because changing it can affect grammar compatibility.

### 12.4. Bail strategy

ANTLR also provides `BailErrorStrategy`, often used when you want the parser to stop immediately on the first error instead of attempting recovery. It fits scenarios like fail-fast input checks or auxiliary parsers that do not need multiple diagnostics.

For IDEs needing multiple errors in one parse pass, fail-fast is usually unsuitable. A recovering strategy can be used to produce a partial parse tree.

### 12.5. Missing and unwanted tokens

ANTLR's default recovery can perform single-token insertion or deletion in specific cases. The parser can report a missing or extraneous token and continue. Exact behavior depends on parser state and runtime version.

## 13. Recovery in PEG Parsers

PEG (Parsing Expression Grammar) uses ordered choice. When one branch fails, the parser can try another branch. Consequently, recovery in PEG must account for backtracking and the point where the parser decides an error is a true error.

### 13.1. Ordered choice

In PEG, `A / B` means try `A` first; if `A` fails under PEG rules, try `B`. This is not quite the same as unordered alternatives in EBNF.

### 13.2. Errors masked by another branch

If a branch starts matching but fails deep inside, the parser may rewind and try a later branch. If the grammar lacks suitable commit or cut points, the final error message may be less specific.

### 13.3. Recovery via synchronization points

A PEG parser can define a recovery expression that consumes tokens up to a statement terminator or block closer. Ensure recovery does not cause ordered choice to accept a malformed segment as a valid construct.

### 13.4. Parser combinators

In parser combinators, recovery can be built as a reusable combinator: when the inner parser fails, the combinator scans to a synchronization token and returns an error node. Composing combinators must keep input positions and error info consistent.

## 14. Recovery While Typing in an IDE

IDEs constantly parse code before the user finishes typing. A state such as `if (x >` is normal during editing, even though it is not a complete program.

### 14.1. Incomplete input

An IDE parser should distinguish:

- Syntax errors in a completed program.
- Incomplete constructs because the user is actively typing.
- Temporary tokens not yet complete enough to classify.
- Real errors that the user must fix.

For instance, if the cursor sits at the end of `base_fee =`, the parser can emit `IncompleteExpression` and suggest valid values instead of emitting a severe error that breaks structure across the whole editor.

### 14.2. Partial parse trees

A partial parse tree keeps parseable nodes and marks incomplete parts. Outlines, navigation, and autocomplete can all rely on those valid nodes.

### 14.3. Parser-state-driven autocomplete

If the parser knows the current position expects `NUMBER`, `CURRENCY`, or `IDENTIFIER`, the IDE can suggest the right token types. Recovery therefore supports code completion as well as error reporting.

### 14.4. Incremental parsing

An incremental parser re-parses only the modified region and dependent regions. When the user edits a single line, the system can reuse prior nodes if unaffected.

Recovery must keep source ranges and node states stable so the parser can update the tree efficiently. If an error alters nested structure, the region needing re-parsing may be wider.

### 14.5. Diagnostics should not flicker

In an editor, the parser runs continuously as the user types. If recovery produces different errors on every transient keystroke, red squiggles can flicker. You can debounce certain diagnostics, categorize incomplete-input errors, or stabilize root errors briefly.

## 15. Recovery for Nested Structures

DSLs frequently have nested blocks, lists, parenthesized expressions, and nested declarations. Recovery must respect nesting boundaries.

### 15.1. Missing closing delimiters

Example:

```text
workflow giao_hang {
    step tiep_nhan {
        action xac_nhan()
    step dong_goi {
        action dong_goi()
    }
}
```

The `tiep_nhan` block lacks `}` before `step dong_goi`. If the parser synchronizes only on the final closing brace, it could misinterpret `step dong_goi` as a member of the first block. Good recovery recognizes that the `step` keyword opens a new member and synthesizes the missing closing brace when context is clear enough.

### 15.2. Delimiter stacks

A parser or lexer can track the depth of `()`, `[]`, and `{}` delimiters to avoid synchronizing on a closing delimiter from a different nesting level.

For example, a `)` inside a nested expression should not cause the parser to exit a `policy` block. Still, counting delimiters alone is insufficient if delimiter kinds can be mismatched; pair matching must be checked.

### 15.3. Synchronize at the nearest level

When an error happens inside a sublist, look for a synchronization point in that list first. Only widen to the parent block or file level if none is found.

### 15.4. Do not swallow the next construct

A missing closing delimiter can cause the parser to consume the entire following declaration. Keywords opening parent-level declarations should be treated as potential recovery stopping points, provided the parser determines the context matches.

## 16. Error Diagnostics and User-Friendly Messages

Recovery is only useful if users understand what went wrong. Diagnostics must be accurate, concise, and anchored to source locations.

### 16.1. Components of a diagnostic

A diagnostic may contain:

- A stable error code.
- Severity: error, warning, or info.
- Main message.
- Start and end positions.
- Actual token.
- Expected token or construct.
- Current grammar or declaration context.
- A fix suggestion or quick fix when well-founded.
- A link to the root error if this is a cascading error.

### 16.2. Specific messages

Generic messages like `mismatched input` may suffice for parser developers but are not friendly enough for domain users.

Better example:

```text
DSL-PARSE-014: Missing '=' after property name.
File: shipping.dsl
Line: 8, column: 14
Reading: base_fee 30000 VND
Expected: '=' before fee value.
Suggestion: Write `base_fee = 30000 VND`.
```

### 16.3. Clearly state missing or extra tokens

If the parser inserted a synthetic token, the diagnostic should say "missing `}` before `policy tiep_theo`". If the parser dropped a token, it should say "unexpected token `,` at this position".

### 16.4. Avoid over-guessing

Suggestions should be offered only when one fix is highly likely. If multiple interpretations exist, describe the issue and let the user decide.

### 16.5. Linking cascading errors

A single missing `}` can cause a series of subsequent tokens to parse wrongly. The parser or diagnostic engine should mark errors likely stemming from the same structural issue, preventing users from thinking every line is independently broken.

## 17. Recovery and Post-Parsing Stages

A recovering parser can produce a partial AST, yet not every downstream step can run safely on that tree.

### 17.1. Name resolution

If a declaration is malformed, references to names declared inside that region may fail to resolve. The name resolver needs to know which nodes are erroneous to avoid emitting floods of secondary "name not found" errors.

### 17.2. Type checking

Error nodes can be assigned a special type such as `ErrorType` so the type checker continues checking independent parts. This uncovers additional type errors without repeating diagnostics on the same broken syntax region.

### 17.3. Domain validation

Validators should only check properties and relationships parsed reliably enough. If a node contains synthetic tokens or lacks required fields due to recovery, the validator can skip certain checks and record an unknown status.

### 17.4. Code generation and execution

Generally, you should not generate code or execute a program with serious syntax errors. An IDE may use a partial AST for suggestions and display, while the build or runtime requires a stricter acceptance threshold.

### 17.5. Distinguishing parse success from parse completion

A parse API may return a tree even when errors exist. Therefore, the result should include both the tree and a diagnostics list or a flag such as `hasErrors`. Having a tree does not mean parsing succeeded cleanly.

## 18. Designing Recovery for Domain DSLs

A DSL should select recovery strategies based on its structure and target users.

### 18.1. Prefer clear domain boundaries

Constructs like `policy`, `resource`, `rule`, `step`, or `entity` usually form strong synchronization boundaries. Keywords starting declarations help the parser find a meaningful position after an error.

### 18.2. Define consistent terminators

If every declaration kind has a different termination rule, recovery becomes unpredictable. Consistent terminators or block structures make building effective synchronization sets much easier.

### 18.3. Design error-friendly grammars

A grammar with clear structure, low ambiguity, and recognizable endpoints recovers more cleanly. Consider:

- Using opening keywords for major constructs.
- Using consistent delimiters.
- Limiting productions with hard-to-distinguish overlapping prefixes.
- Giving expressions clear delimiters.
- Avoiding syntax where a single token can start many unrelated constructs.

### 18.4. Separate editor mode from build mode

Editors need partial trees and continued error reporting. Builds usually need to reject invalid programs. Both modes can share the same parser while applying different result-handling policies.

### 18.5. Context-configurable recovery

A large DSL may have distinct syntactic regions: expressions, declarations, queries, and workflows. Each region may require its own synchronization set and diagnostics. Still, common rules should be centralized so modules do not recover unpredictably.

## 19. Comprehensive Example: Recovery in a Policy DSL

Consider a program with several errors:

```text
policy giao_hang {
    base_fee 30000 VND
    free_when tong_tien >= 500000 VND
    area = NOI_THANH

policy uu_tien {
    base_fee = 0 VND
    area = NGOAI_THANH
}
```

The first error is a missing `=` after `base_fee`. The second error is that the `giao_hang` block lacks `}` before the `policy uu_tien` declaration.

### 19.1. Detecting the first error

The parser is parsing `BaseFeeDeclaration` and expects `=` after the identifier `base_fee`, yet sees `30000`. Phrase-level recovery can insert a speculative `=`.

The parser records the diagnostic:

```text
Missing '=' after property name 'base_fee'.
```

### 19.2. Detecting the missing block closer

When the parser encounters `policy uu_tien` while still inside the `giao_hang` block, the `policy` keyword signals the start of a file-level declaration. The parser can assume `}` is missing before this token, finish the first block, and proceed to parse the second declaration.

Diagnostic:

```text
Missing '}' to close policy 'giao_hang' before declaration 'policy uu_tien'.
```

### 19.3. Partial syntax tree

The result can be represented as:

```text
PolicyFile
  PolicyDeclaration("giao_hang")
    BaseFeeDeclaration
      name: base_fee
      ASSIGN: <synthetic>
      value: 30000 VND
    FreeWhenDeclaration
    AreaDeclaration
    RBRACE: <synthetic>

  PolicyDeclaration("uu_tien")
    BaseFeeDeclaration
    AreaDeclaration
```

### 19.4. Diagnostics and result state

The parser returns a partial tree along with two diagnostics. The IDE can display both accurately. The build system marks the program invalid due to syntax errors, even though the parser recovered and parsed the second declaration.

## 20. Testing Error Recovery

Recovery must be tested explicitly because a parser might produce a tree yet still drop constructs or report inaccurate errors.

### 20.1. Single-error tests

Create a program with a single error: missing delimiter, extra token, missing closing brace, or wrong keyword order. Verify diagnostic location and the portion of the program still parsed.

### 20.2. Multiple independent errors

Place errors in separate declarations. Confirm the parser continues past the first error and detects subsequent errors without emitting excessive cascading errors.

### 20.3. Errors in nested structures

Test missing or extra delimiters in lists, nested expressions, workflow blocks, and child declarations. Verify recovery does not prematurely escape parent blocks.

### 20.4. EOF tests

Test cases where the file ends mid-string, mid-expression, mid-list, or mid-block. The parser must report the missing token or construct and never loop infinitely.

### 20.5. Progress tests

On severely corrupted input such as random characters or unparseable token sequences, the parser must terminate in finite time. Verify every recovery branch consumes tokens or exits context.

### 20.6. Partial AST tests

Check that error nodes, synthetic tokens, and source spans are attached properly. Valid declarations before and after errors must remain in the tree when permitted by the recovery strategy.

### 20.7. IDE tests

Test mid-typing states, autocomplete, diagnostic stability, and tree updates after edits. Incomplete programs should not cause the editor to lose all inferable structure.

### 20.8. Non-execution tests for broken code

Verify the build pipeline or runtime rejects programs with serious syntax errors, even if the parser produced a partial tree.

## 21. Performance and Safety of Recovery

Malformed input can trigger repeated parser attempts, backtracking, or synchronization. Recovery must have bounds so it does not slow down tools or exhaust resources.

### 21.1. Limit repair attempts

Cap how many tokens can be inserted or deleted for a single error. If no quick local fix is found, fall back to a broader synchronization point.

### 21.2. Avoid quadratic behavior

If the parser repeatedly re-scans the same token span after every error, total cost can surge. Record synchronized positions, avoid retrying identical fixes, or cap diagnostics per region.

### 21.3. Cap diagnostics

A corrupted file can produce thousands of cascading errors. Tools can enforce a maximum diagnostic count, group errors, and prioritize root errors to protect performance and readability.

### 21.4. Adversarial inputs

DSLs may parse untrusted files. Recovery must not trigger infinite loops, stack overflows, or unbounded memory growth when given unusual token sequences.

### 21.5. Do not use recovery to mask malicious input

The parser must preserve and report invalid tokens. Do not silently skip unrecognized content if it might carry directives or data that downstream systems need to inspect.

## 22. Common Mistakes

### 22.1. Stopping at the first error in every mode

Fail-fast suits some pipelines but hurts IDE usability. If interactive editing is a goal, support recovery and partial parse trees.

### 22.2. Synchronizing with a single global token set

One synchronization set shared across all productions can skip too many tokens or resume at the wrong nesting depth. Build context-specific sets.

### 22.3. Skipping too broadly

A minor typo should not cause the parser to discard an entire following declaration. Prefer local repair when well-founded and panic-mode when structure is lost.

### 22.4. Inserting tokens without marking them synthetic

If speculative tokens look like real tokens, IDEs may display things inaccurately and later stages may treat the program as valid. Keep missing/synthetic metadata.

### 22.5. Dropping error nodes

Omitting broken regions from the tree leaves tools unaware of what failed. Error nodes or span-linked diagnostics let downstream stages handle partial trees safely.

### 22.6. Reporting cascading errors as independent errors

One missing brace can cause many downstream errors. Link secondary errors to the root error or suppress redundant diagnostics.

### 22.7. Failing to verify progress

Recovery that neither consumes a token nor exits a production can trap the parser in an infinite loop. Every branch needs an explicit progress guarantee.

### 22.8. Executing a program just because the parser returned a tree

A parser may return a partial tree for IDE usage. Builds and runtimes must still inspect diagnostics and reject syntactically invalid programs.

## 23. Key Terms to Remember

| Term | Meaning |
|---|---|
| Error Recovery | Recovering the parser after detecting a syntax error |
| Panic-mode Recovery | Skipping tokens up to a synchronization point and continuing |
| Phrase-level Recovery | Locally repairing an error by inserting, deleting, or replacing speculative tokens |
| Synchronization Set | Set of tokens used as resumption landmarks |
| FIRST Set | Set of tokens that can begin a grammar construct |
| FOLLOW Set | Set of tokens that can appear after a grammar construct |
| Single-token Insertion | Assuming a token is missing and inserting a synthetic token |
| Single-token Deletion | Skipping an extra token to continue parsing |
| Error Production | A production recognizing a common erroneous syntactic form |
| Error Node | A node representing an unparseable input region |
| Synthetic Token | A token speculatively created by the parser, absent from source text |
| Partial Parse Tree | A parse tree produced despite errors in the input |
| Stuck Parser | A parser unable to advance or looping in the same state |
| Error Strategy | Policy governing how the parser reports and recovers from errors |
| Incremental Parsing | Re-parsing changed portions rather than the entire file |
| Diagnostic | Error or warning information anchored to a source location |

Error recovery enables parsers to keep working on incomplete or erroneous programs while preserving useful structure for users and tools. A sound design combines accurate error detection, context-aware synchronization points, bounded token repairs, span-bearing error nodes, and clear diagnostics. Above all, the parser must clearly separate partial trees meant for editing from valid programs cleared for building or execution. That way, a DSL delivers a friendly developer experience while safeguarding syntactic correctness.
