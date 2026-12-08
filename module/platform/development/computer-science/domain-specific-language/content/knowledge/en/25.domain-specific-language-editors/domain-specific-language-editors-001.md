# Syntax Highlighting

## 1. What Is Syntax Highlighting?

Syntax highlighting is a source code editor feature that uses colors, font styles, or visual presentation cues to distinguish components within program text. For a DSL (Domain-Specific Language), the editor can display keywords, variable names, data types, strings, numbers, operators, comments, and domain-specific elements in different color styles.

For example, a rule in a DSL:

~~~text
rule high-value-order {
    when order.total > money(10000000, VND)
    then requireManualReview(order.id)
}
~~~

The editor can display `rule`, `when`, and `then` in the keyword color; the names `order` and `requireManualReview` in the identifier color; `total` and `id` in the property color; `10000000` in the numeric literal color; and brackets and operators in a neutral color.

The goal is to help readers recognize structure faster, spot typing mistakes more easily, and navigate the program conveniently. This is a presentation feature of the editor. Colors do not change semantics, do not replace the parser, and do not prove a program is correct.

A code snippet can be highlighted normally yet still contain syntax or type errors. Conversely, an editor might not yet highlight a new language construct properly while the compiler can still parse and run the program.

## 2. Why Does a DSL Need Syntax Highlighting?

A DSL often uses vocabulary close to the business domain: `rule`, `policy`, `condition`, `action`, `entity`, `workflow`, or `schema`. Users may be developers, analysts, or domain experts. Highlighting helps quickly distinguish language syntax from domain names and data.

Key benefits:

1. **Structural recognition:** keywords, literals, operators, and comments are easy to tell apart.
2. **Fast scanning:** users can scan through a long rule and locate conditions or actions.
3. **Typing error detection:** unclosed strings, misspelled keywords, or unexpected delimiters can stand out visually.
4. **Language learning:** newcomers can easily tell which parts are language syntax and which parts are user-defined names.
5. **Improved navigation:** combines well with bracket matching, symbol navigation, and semantic highlighting.
6. **Domain type support:** `Money`, `Duration`, `CustomerId`, or `OrderStatus` can be presented consistently.

Highlighting should not be overly bright or use too many similar colors close together. The goal is to emphasize useful distinctions, not turn every word into a different color that makes it hard for readers to focus.

## 3. Syntax Highlighting and Semantic Highlighting

These two techniques are related but use different information.

### 3.1. Lexical Syntax Highlighting

Lexical highlighting classifies tokens based on their lexical form: character sequences, patterns, keywords, and delimiters. It typically runs fast without needing to understand the entire program.

For example, the word `order` can be highlighted as an identifier even before the editor knows whether that variable has been declared.

### 3.2. Semantic Highlighting

Semantic highlighting uses information from a parser, symbol table, or language server to understand the role of a name within the program.

For example, the same word `customer` could be a local variable, function parameter, data type, namespace, property, or built-in function. A lexical highlighter usually colors these cases almost identically because they share the identifier form. A semantic highlighter can distinguish them by symbol kind.

| Criterion | Lexical highlighting | Semantic highlighting |
|---|---|---|
| Input information | Characters and tokens | AST, symbols, types, or name resolution info |
| Complexity | Low to medium | Higher |
| Response speed | Usually very fast | May depend on the language server |
| Understanding declarations and references | Limited | Can distinguish accurately |
| Incomplete code | Usually works well with simple patterns | Depends on parser error recovery |
| Example | Highlights all names as identifiers | Highlights parameters, variables, types, and functions differently |

A good editor can combine both. Lexical highlighting provides base colors immediately as the user types; semantic highlighting adds or refines colors once semantic information is available.

## 4. Commonly Highlighted Token Groups

A DSL can define its own token groups:

| Group | Examples | Meaning |
|---|---|---|
| Keyword | `rule`, `when`, `then`, `import` | Reserved words of the language |
| Identifier | `order`, `calculateTotal` | Names declared or referenced by users |
| Type | `Money`, `Order`, `CustomerId` | Type or schema names |
| Function | `requireReview`, `sum` | Function or callable names |
| Property | `total`, `status`, `id` | Properties or fields |
| String | `"APPROVED"` | String literals |
| Number | `1000000`, `3.14` | Numeric literals |
| Boolean | `true`, `false` | Boolean literals |
| Null-like | `null`, `none` | Absent values |
| Operator | `+`, `>=`, `and` | Operators |
| Punctuation | `.`, `,`, `:`, `;` | Punctuation and separators |
| Bracket | `(`, `)`, `{`, `}`, `[`, `]` | Brackets and braces |
| Comment | `// note` | Comment text |
| Annotation | `@deprecated` | Metadata or annotations |
| Constant | `VND`, `MAX_RETRIES` | Constants |
| Invalid token | Invalid characters | Source spans flagged as errors by the lexer |

Not every DSL needs all groups. If the language has no annotations or generic types, there is no need to create scopes for them. Start from the actual grammar and expand as needed.

### 4.1. Keywords and Identifiers

Keywords are recognized via a list of reserved words. Identifiers are names chosen in the program. A common issue is when a newly added keyword conflicts with an identifier that was allowed in an earlier version.

For example:

~~~text
let match = "approved";
rule match-order {
    when order.status == match
    then approve()
}
~~~

If `match` is a soft keyword that only has keyword meaning in a specific syntactic position, the highlighter must respect the context. A simple regex that highlights every occurrence of `match` as a keyword can display it incorrectly.

### 4.2. Types, Functions, and Properties

Based on lexical patterns alone, it is hard for an editor to tell whether an identifier is a type or a function. Naming conventions such as PascalCase for types can be used, but that is only a heuristic. Only semantic highlighting can rely on symbol resolution to determine this accurately.

### 4.3. Literals and Escapes

In a string:

~~~text
message = "Order status: \n APPROVED";
~~~

The editor can highlight the entire string with the string color and escape sequences with a secondary color. Unclosed strings can be highlighted with an error scope if the lexer or grammar identifies their span.

## 5. General Architecture of a Syntax Highlighter

A highlighter receives text from the editor, analyzes it into tokens or nodes, and then maps each source span to a display style.

~~~mermaid
flowchart TD
    A["Document text"] --> B["Tokenizer / Parser"]
    B --> C["Token or syntax nodes"]
    C --> D["Highlight scopes"]
    D --> E["Theme mapping"]
    E --> F["Editor decorations"]
    G["Semantic information"] --> H["Semantic token provider"]
    H --> F
~~~

Main components:

- **Tokenizer or parser:** identifies tokens and structure.
- **Highlight grammar:** specifies which tokens or nodes belong to which scopes.
- **Semantic provider:** provides classification by symbol or type.
- **Theme:** maps scopes/token types to colors, font styles, and effects.
- **Editor renderer:** applies decorations to text spans.

An editor can use a tokenizer library, regex grammar, incremental parser, or language server. The choice depends on the complexity of the DSL and accuracy requirements.

## 6. TextMate Grammars and Lexical Highlighting

A TextMate grammar is a common way to describe token highlighting using patterns, typically regular expressions. Many editors support TextMate-compatible grammars or can reuse grammars from the VS Code ecosystem.

A grammar typically defines:

- The scope name of the entire language.
- Patterns to match keywords, comments, strings, numbers, and operators.
- Capture groups to highlight sub-parts of a pattern.
- Begin/end rules for multiline regions such as strings or block comments.
- A repository containing reusable rules.
- Includes to compose other grammars or embed languages.

Simplified JSON structure example:

~~~json
{
  "scopeName": "source.exampledsl",
  "patterns": [
    { "include": "#comments" },
    { "include": "#strings" },
    { "include": "#keywords" },
    { "include": "#numbers" },
    { "include": "#identifiers" }
  ],
  "repository": {
    "keywords": {
      "patterns": [
        {
          "name": "keyword.control.exampledsl",
          "match": "\\b(rule|when|then|else|import)\\b"
        }
      ]
    },
    "numbers": {
      "patterns": [
        {
          "name": "constant.numeric.exampledsl",
          "match": "\\b[0-9]+(\\.[0-9]+)?\\b"
        }
      ]
    }
  }
}
~~~

This is an illustrative example, not a complete grammar. Pattern ordering matters because a region already recognized as a string or comment usually should not continue to be highlighted as a keyword or identifier.

### 6.1. Scope Naming

A scope name describes the role of a text span. Common TextMate scope names include:

- `keyword.control`
- `keyword.operator`
- `entity.name.function`
- `entity.name.type`
- `variable`
- `variable.parameter`
- `constant.numeric`
- `string.quoted`
- `constant.character.escape`
- `comment.line`
- `comment.block`
- `punctuation.definition`

DSL-specific scopes can add a suffix, such as `keyword.control.exampledsl`. Structured scope names allow existing themes to apply default colors and specialized themes to override them.

### 6.2. Pattern Precedence

In TextMate, patterns are tried according to the grammar structure and declaration order when competing. A grammar must place enclosing regions like comments and strings properly so that keywords inside them are not mis-highlighted.

For example:

~~~text
message = "when order.status == 'PAID'";
// when this rule is enabled
~~~

The word `when` inside the string and comment is not a syntactic keyword. The grammar must match strings/comments first or use begin/end rules to keep the entire region in the corresponding scope.

### 6.3. Begin/End Rules for Multiline Regions

A block comment can start on one line and end on another:

~~~text
/*
  Explanation of the policy.
  when and then here are plain comment text.
*/
~~~

A rule that only matches single-line patterns may fail to preserve comment state across newlines. Begin/end rules allow the grammar to remember an opened region until the closing delimiter is encountered.

## 7. Tree-sitter and Syntax-Based Highlighting

Tree-sitter is a parser generator that supports incremental parsing. It builds a concrete syntax tree (CST) and can update the tree when text changes without re-parsing the entire file.

For DSLs with complex grammars, Tree-sitter can help the highlighter understand structure better than regex:

- Distinguish identifiers at declaration sites from references.
- Highlight function names in function calls.
- Recognize keywords by syntactic position.
- Handle nested expressions and brackets.
- Update affected regions when the user edits text.

A Tree-sitter query can capture nodes:

~~~scheme
((rule_declaration
   name: (identifier) @function))

((type_declaration
   name: (type_identifier) @type))

((call_expression
   function: (identifier) @function))

((string_literal) @string)
((number_literal) @number)
((line_comment) @comment)
~~~

Node names depend on the actual grammar. The query illustrates how to capture nodes and assign highlight categories.

### 7.1. Concrete Syntax Tree and AST

A CST usually retains syntactic details such as brackets, separators, and comments. An AST usually omits purely syntactic details and focuses on semantic structure.

For highlighting, a CST can be useful because the editor also needs to highlight punctuation and token trivia. An AST can be useful for semantic highlighting but requires source spans to map nodes back to text.

### 7.2. Error Recovery

While the user is typing, a document is often temporarily invalid:

~~~text
rule discount {
    when order.total >
    then applyDiscount(
}
~~~

A parser serving an editor should be able to produce a partial tree and continue past error regions. If the parser stops at the first error, much of the rest of the file will lose highlighting until the user finishes fixing it.

## 8. Semantic Tokens and the Language Server Protocol

The Language Server Protocol (LSP) allows an editor to receive language information from a language server. In addition to diagnostics, completion, and definition, the server can send semantic tokens for semantic highlighting.

A semantic token can describe:

- Token type: `namespace`, `type`, `class`, `parameter`, `variable`, `property`, `function`, `keyword`, or `enumMember`.
- Modifiers: `declaration`, `readonly`, `static`, `deprecated`, `abstract`, `async`, or `modification`.
- Position and length of the text span.

DSL example:

~~~text
let threshold: Money = money(1000000, VND);

function isLarge(order: Order): Boolean {
    return order.total > threshold;
}
~~~

A semantic provider can distinguish `threshold` at its declaration as a variable declaration; `Money` and `Order` as types; `money` as a function; `VND` as an enum member or constant; `order` as a parameter; `total` as a property; and `threshold` in the return expression as a variable reference.

### 8.1. Semantic Token Encoding

In LSP, semantic tokens are sent as groups of integers, typically five values per token:

1. Delta line: line offset relative to the previous token.
2. Delta start: relative starting character position.
3. Length: token length.
4. Token type: index in the legend advertised by the server.
5. Token modifiers: bitset representing modifiers.

Server and client must agree on the token legend and position conventions. LSP has a position encoding mechanism; UTF-16 is the traditional default unless another encoding is negotiated. If offsets provided by the parser use code points or bytes, the server must convert them accurately.

### 8.2. Full and Delta Semantic Tokens

The server can send all tokens for a document or only the changes relative to the previous result. Deltas reduce data transfer when the document is large and the user edits only a small region.

The client can request semantic tokens when the document changes or when the server signals that prior results are no longer valid. The server must track document versions so stale analysis results are not applied to newer content.

### 8.3. Combining Lexical and Semantic Tokens

Semantic tokens can override or supplement lexical highlighting depending on the editor. Token types and themes should be designed so results do not conflict. When the server is not yet ready, the lexical highlighter still provides baseline colors.

## 9. Context-Aware Highlighting for a DSL

A DSL may have keywords that are meaningful only in one position:

~~~text
rule approval {
    when order.status == APPROVED
    then approve(order)
}
~~~

In this example, `rule` starts the declaration; `when` starts the condition; `then` starts the action; `APPROVED` may be an enum member; `approve` may be a function.

A purely regex-based highlighter might color `approve` and `APPROVED` the same because both are identifiers. A parser or semantic provider can distinguish them.

### 9.1. Soft Keywords

A soft keyword is treated as a keyword only in the appropriate context:

~~~text
let match = "approved";

match order.status {
    case APPROVED -> approve(order)
}
~~~

If `match` is both an identifier and a pattern-matching keyword, a simple lexical highlighter may mis-highlight one of the two positions. A better approach is to rely on the parse tree or restrict the keyword pattern to an identifiable context.

### 9.2. Identifiers with Naming Conventions

Some DSLs use conventions like PascalCase for types and camelCase for variables. These can be used for fallback highlighting, but naming conventions should not be treated as semantic proof. A valid type can use a lowercase name if the grammar permits it.

## 10. Embedded Languages and Interpolation Regions

A DSL sometimes contains another language:

- SQL inside a query block.
- JSON or YAML inside configuration.
- Regex inside a pattern literal.
- Template expressions inside a string.
- JavaScript inside an action block.

For example:

~~~text
query activeCustomers {
    sql """
        SELECT id, name
        FROM customer
        WHERE status = 'ACTIVE'
    """
}
~~~

The editor should highlight the SQL inside the `sql` region using the SQL grammar, and the outside using the DSL grammar. Using a single highlighter would treat the `SELECT` keyword as an identifier or an unrelated DSL keyword.

### 10.1. Injection Grammars

TextMate supports injecting another grammar into an identified region. The DSL grammar recognizes the delimiters of the SQL region, then includes the SQL scope for the inner content.

### 10.2. Nested Parsers

With parsers such as Tree-sitter, you can define an external scanner or a node holding embedded language content and then use injection queries to parse that region with another grammar.

### 10.3. Interpolation

Template strings can mix text and expressions:

~~~text
message = "Hello, " + customer.name;
~~~

If the DSL has dedicated interpolation syntax, the lexer must distinguish opening/closing interpolation delimiters from the string text and switch to the expression parser inside that region. The highlighter must return to the string scope once the expression ends.

## 11. Comments, Strings, and Lexical State

Comments and strings often contain words matching keywords. The highlighter must maintain region state to avoid mis-highlighting:

~~~text
message = "then approve the request";

/*
  when order.total is large,
  then ask for review.
*/
~~~

Common states include:

- Normal code.
- Single-line comment.
- Block comment.
- Quoted string.
- Raw string.
- String escape.
- Template interpolation.
- Embedded language.

For multiline comments, multiline strings, or interpolation, the grammar must describe opening/closing delimiters. If delimiters can be escaped, the highlighter must apply the DSL's exact escaping rules.

A common bug is matching keywords before strings in regex. Then the word `when` inside string content gets highlighted as a keyword. Identify enclosing regions first, then analyze inner tokens if the language allows interpolation.

## 12. Themes and Color Mapping

A theme defines how token scopes or semantic tokens are rendered. A theme can specify foreground color, font styles like bold or italic, underline or strikethrough, and background decorations for errors or selected regions.

Do not hardcode colors directly into the grammar. The grammar describes roles; the theme decides presentation. This separation allows the same DSL to work with light, dark, high-contrast, and user-created themes.

Conceptual mapping table example:

| Token category | Theme role |
|---|---|
| Keyword | Keyword color |
| Type | Type/class color |
| Function | Function color |
| Variable | Variable color |
| Parameter | Parameter color |
| String | String color |
| Number | Numeric constant color |
| Comment | Comment color, usually muted |
| Invalid | Underline or error decoration |
| Deprecated | Strikethrough or subtle warning color |

Specific colors should be decided by the theme to match the background and user preferences.

## 13. Accessibility and Readability

Color should never be the sole signal. Users may have color blindness, use low-contrast displays, or choose a monochrome theme.

Principles:

1. Maintain sufficient contrast between text and background.
2. Do not use two very similar colors for two groups that frequently appear side by side.
3. Combine color with font style or decorations when needed.
4. Do not rely purely on red/green to indicate valid/invalid status.
5. Allow users to switch themes or disable parts of semantic highlighting.
6. Test on light, dark, and high-contrast themes.
7. Limit the number of categories so readers do not have to learn an overly large palette.

For example, deprecated APIs can use a muted color with strikethrough; errors can use a wavy underline rather than changing foreground color alone. That way, information remains recognizable when colors do not render distinctly.

## 14. Performance and Incremental Updates

The editor needs to highlight while the user types, so the highlighter must respond quickly. Re-parsing the entire document on every keystroke can cause lag on large files.

Strategies:

- Tokenize by line or region.
- Re-analyze only affected spans.
- Use an incremental parser such as Tree-sitter.
- Cache lexical state at line boundaries.
- Debounce semantic requests during continuous typing.
- Cancel stale tasks if the document version has changed.
- Use semantic token deltas instead of sending all tokens when appropriate.

### 14.1. Incremental Lexing

If a user edits a line inside a multiline comment, the lexer may need to re-analyze from an earlier stable state until the ending state matches the previous version. A change to an opening comment delimiter can affect many subsequent lines.

Therefore, not every edit affects only a single line. The highlighter must track region start/end states to determine the range that needs updating.

### 14.2. Preventing Stale Results from Overwriting New Ones

A language server may process requests asynchronously. If a request for document version 10 finishes after version 11, the editor must not apply old tokens onto newer text. Attach a version or result identifier to each result and discard stale responses.

### 14.3. Bounding Cost

Regexes with heavy backtracking or unbounded parsers can freeze the editor on special inputs. Grammars must avoid overly complex patterns and parsers need strategies for handling incomplete input.

## 15. Diagnostics and Error Highlighting

Syntax highlighting classifies elements; diagnostics point out problems. Both features can work together:

- The lexer flags invalid tokens.
- The parser detects malformed structure.
- The type checker detects incompatible types.
- The language server sends diagnostics to the editor.

For example:

~~~text
rule approval {
    when order.total >
    then approve(order)
}
~~~

The editor can still highlight keywords, identifiers, and brackets while underlining the missing expression span after the greater-than operator.

Do not use syntax colors as a substitute for diagnostics. A token colored as a keyword does not mean it is allowed in the current position. Similarly, a name colored as an identifier does not prove it has been declared.

## 16. Integrating Syntax Highlighting into an Editor

Different editors have different integration mechanisms.

### 16.1. VS Code and TextMate-Compatible Editors

An extension typically provides:

- Language ID and file extensions.
- A TextMate grammar or compatible grammar.
- Language configuration for comments, brackets, and auto-closing pairs.
- A semantic token provider or language server if needed.
- Theme scopes or theme mapping documentation.

File extensions help the editor recognize document types. The Language ID links the document to its grammar, formatter, language server, and language configuration.

### 16.2. Tree-sitter-Based Editors

An editor can integrate a Tree-sitter grammar for incremental parsing and use node capture queries for highlighting. The grammar, queries, and theme mappings must be packaged according to the editor's API.

### 16.3. Custom-Built Editors

A custom editor can take document text, tokenize or parse it, build a list of spans with categories, map categories through a theme, render decorations within the viewport, and update spans when text changes.

Separate the grammar from the renderer so themes can be swapped or the editor framework changed without rewriting all analysis logic.

## 17. Bracket Matching and Structural Regions

Highlighting is often paired with bracket matching, which emphasizes matching bracket pairs:

~~~text
rule approval {
    when (order.total > threshold) {
        approve(order)
    }
}
~~~

The editor needs to know delimiter pairs: parentheses, curly braces, square brackets, and string or interpolation delimiters.

Bracket matching is not purely syntax highlighting, but shares token or parse tree information. If an editor only searches for bracket characters as raw text, it may mistakenly match brackets inside comments or strings.

Indentation guides, folding ranges, and document outlines can also share the same parse structure. When a grammar is well designed, a single parser can power multiple editor features.

## 18. Testing Syntax Highlighting

Highlighting must be tested with simple tokens, nested contexts, and erroneous documents.

### 18.1. Token Fixtures

Create examples containing every token group:

~~~text
rule order-check {
    let count: Integer = 10;
    let enabled = true;
    let label = "APPROVED";
    // A comment
    when count >= 5 and enabled
    then approve(label)
}
~~~

Verify each source span is assigned the expected scope or semantic token type.

### 18.2. Keywords Inside Strings and Comments

~~~text
message = "rule when then import";
// function and type are ordinary comment text
~~~

Words matching keywords must not be highlighted as keywords inside strings or comments.

### 18.3. Nested and Multiline Constructs

Test block comments, multiline strings, template interpolation, nested blocks, and brackets inside literals.

### 18.4. Semantic Token Tests

Create programs containing variables, parameters, functions, types, properties, and enum members. Confirm that the language server classifies declarations and references accurately.

### 18.5. Incomplete Document Tests

Test while the user is mid-typing:

~~~text
rule example {
    when order.total >
~~~

The highlighter should still highlight recognized parts and continue past the error region if the parser supports recovery.

### 18.6. Snapshot or Scope Tests

For TextMate grammars, save fixtures alongside expected scope outputs per span. For Tree-sitter, assert query captures on the parse tree. For LSP, assert token types, modifiers, ranges, and document versions.

### 18.7. Theme Tests

Inspect results on light, dark, and high-contrast themes. Verify important categories remain distinguishable without relying on a single specific color.

## 19. Common Design Mistakes

### Matching Keywords with Overly Broad Regex

Regex matches keywords inside longer identifiers or inside strings/comments. Use proper word boundaries and match string/comment regions first.

### Confusing Lexical with Semantic

Highlighting every uppercase identifier as a type can misclassify variables or constants. Use naming conventions only as a fallback; use a semantic provider for accurate information.

### Failing to Handle Incomplete Documents

A parser that stops at the first error causes the rest of the file to lose colors while the user types. Use a parser with error recovery or a lexical fallback.

### Grammar Ignoring Multiline Constructs

Multiline comments or strings terminate prematurely. Use begin/end states or a structure-aware parser.

### Forgetting Embedded Languages

SQL or JSON inside the DSL gets highlighted with the outer grammar. Identify embedded regions and use grammar injection or nested parsers.

### Hardcoding Colors in the Grammar

The grammar becomes unusable across different themes. Assign scopes/categories and let the theme decide colors.

### Stale Semantic Tokens

Asynchronous results from an old document version overwrite newer tokens. Attach versions and discard stale responses.

### Too Many Categories

Giving every kind of name its own color makes themes noisy and inaccessible. Only create groups that aid reading comprehension.

### Ignoring Unicode and Offsets

Ranges drift when Unicode characters or emojis are present. Standardize position encoding across parser, server, and editor.

## 20. Workflow for Building DSL Syntax Highlighting

When adding highlighting for a DSL, follow this sequence:

1. **List token groups.** Identify keywords, identifiers, types, functions, literals, operators, comments, and delimiters.
2. **Review the DSL grammar.** Identify soft keywords, nested regions, strings, comments, and embedded languages.
3. **Choose the analysis level.** Use TextMate/regex for lexical highlighting, Tree-sitter or a parser for structure, and LSP for semantic tokens.
4. **Define scope/token legends.** Use stable and meaningful category names.
5. **Design theme mappings.** Let themes control colors, supporting light/dark/high-contrast.
6. **Handle multiline state.** Ensure strings, comments, and interpolation are not mis-highlighted.
7. **Support incomplete code.** Use error recovery and lexical fallback.
8. **Integrate incremental updates.** Update only affected regions and discard stale results.
9. **Add semantic highlighting.** Distinguish symbols once an AST or language server is available.
10. **Test fixtures and themes.** Cover tokens, nested syntax, error cases, Unicode, and performance.

Start with a small but accurate lexical highlighting set. Once users need symbol and type differentiation, semantic tokens can be added without overhauling the entire theme system.

## 21. End-to-End Example for a DSL

Consider the program:

~~~text
namespace sales;

type OrderStatus {
    PENDING,
    APPROVED
}

rule approval {
    when order.status == OrderStatus.PENDING
    then approve(order.id)
}
~~~

A lexical highlighter can identify:

| Source span | Lexical category |
|---|---|
| `namespace`, `type`, `rule`, `when`, `then` | Keyword |
| `sales`, `OrderStatus`, `OrderStatus.PENDING` | Identifier or type-like name |
| `PENDING`, `APPROVED` | Identifier/constant by grammar convention |
| `order`, `approve`, `id` | Identifier |
| Brackets, dots, commas | Punctuation |

After the parser and symbol resolver run, a semantic highlighter can refine this:

| Source span | Semantic category |
|---|---|
| `OrderStatus` | Type |
| `PENDING` and `APPROVED` | Enum member |
| `order` | Variable or parameter |
| `status` and `id` | Property |
| `approve` | Function |
| `sales` | Namespace |

Combined pipeline:

1. The lexer identifies keywords, identifiers, and punctuation.
2. The parser builds a CST or AST.
3. The symbol resolver classifies types, enums, properties, functions, and namespaces.
4. The language server emits semantic tokens.
5. The editor combines lexical scopes with semantic tokens.
6. The theme maps categories to colors and styles.
7. When the document changes, the parser and semantic provider update the affected regions.

As a result, the editor provides baseline colors immediately and more accurate semantic colors after analysis.

## 22. Conclusion

Syntax highlighting helps users read a DSL by distinguishing keywords, identifiers, types, functions, literals, operators, comments, and other constructs. Lexical highlighting relies on patterns or tokens; semantic highlighting relies on a parser, symbol table, and language server to understand the actual role of names.

TextMate grammars suit lightweight, easy-to-integrate lexical highlighting; Tree-sitter supports incremental parsing and structural highlighting; LSP semantic tokens add symbol and type information. An editor can combine these mechanisms while handling strings, comments, embedded languages, interpolation, incomplete documents, and asynchronous updates.

When designing, separate grammar from themes, use meaningful categories, keep results consistent with the parser, support accessible themes, and test both valid code and mid-edit code. Good highlighting makes a DSL easier to learn and maintain, though it always remains a reading aid alongside syntax parsing and semantic checking.
