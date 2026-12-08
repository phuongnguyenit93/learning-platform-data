# Token Channels

During lexical analysis of a Domain-Specific Language (DSL), the lexer reads the source character stream and produces a sequence of tokens. Each token represents a lexical unit such as a keyword, identifier, number, string, operator, delimiter, or comment. However, not all tokens serve the same purpose. The parser needs to see the tokens that constitute syntax, whereas formatters, IDEs, documentation tools, or comment processors may need to retain tokens that the parser does not use.

A **token channel** is classification metadata attached to a token to determine which processing stream it belongs to or which component cares about it. In lexers that support channels, the token is still created and retained in the token stream, while the parser can observe only a specific channel, usually the default channel. Tokens such as whitespace and comments can be placed on a hidden channel so they do not affect syntax while remaining available to other tools.

Token channels are especially useful when a DSL needs to support both parsing and tools operating on the original text. If the lexer discards all whitespace and comments right from the start, the parser can still work, but formatters or IDEs lose the information needed to preserve the author's layout and annotations.

## 1. What is a Token Channel?

A token typically carries information such as token type, text content, file position, and the channel to which it belongs. The **token type** answers the question "what kind of lexical unit is this?", whereas the **channel** answers "which stream is this token routed into?". These two pieces of information serve different purposes.

For example, a lexer may recognize an `IDENTIFIER` token containing the text `tong_tien`. This token normally belongs to the default channel because the parser needs it to parse expressions. A `LINE_COMMENT` token containing `// mức phí ưu đãi` may belong to the `COMMENTS` channel: the parser does not need it to determine structure, yet an editor or documentation tool can still read it.

An illustrative token sequence:

```text
policy giao_hang {
    // chính sách cho đơn hàng nội thành
    phi_co_ban = 30000 VND
}
```

The lexer may produce the following tokens:

| Token text | Token type | Illustrative channel | Purpose |
|---|---|---|---|
| `policy` | `POLICY` | Default | Keyword starting a declaration |
| `giao_hang` | `IDENTIFIER` | Default | Policy name |
| `{` | `LBRACE` | Default | Block opening brace |
| `\n    ` | `WS` | Hidden | Whitespace and newline |
| `// chính sách...` | `LINE_COMMENT` | `COMMENTS` | Comment for human readers |
| `phi_co_ban` | `IDENTIFIER` | Default | Property name |
| `=` | `ASSIGN` | Default | Assignment operator |
| `30000` | `NUMBER` | Default | Numeric value |
| `VND` | `CURRENCY` | Default | Currency code |
| `}` | `RBRACE` | Default | Block closing brace |

The channels in the table are just a design example. A DSL can place both comments and whitespace on the hidden channel, or separate them into distinct channels if tools need to handle them differently.

### 1.1. A channel is token metadata

A channel is typically an integer value or an identifier mapped to a number by the lexer/runtime. A token is not lost merely because it sits outside the channel the parser is observing. It can still remain in the token buffer, preserving its text and source position.

The channel does not alter token content. For instance, a comment token still holds the text `// ghi chú`; placing it on `COMMENTS` only changes how downstream components filter or consume the token.

### 1.2. Default channel

The default channel typically contains tokens needed by the parser to recognize program structure: keywords, identifiers, literals, operators, and delimiters.

In ANTLR, the default channel has the constant `DEFAULT_TOKEN_CHANNEL`, usually with numeric value 0. A parser using the default token stream sees tokens on this channel during lookahead and token consumption.

### 1.3. Hidden channel

The hidden channel is normally used for tokens that the parser does not need to inspect while parsing, yet the system still wants to retain. Whitespace and comments are two common examples.

In ANTLR, the constant `HIDDEN` or `HIDDEN_CHANNEL` represents the standard hidden channel. A typical `CommonTokenStream` filters out tokens not on the selected channel from parser lookahead operations, while keeping them in the buffer for retrieval.

### 1.4. Custom channels

A DSL may define custom channels such as `COMMENTS`, `DOC_COMMENTS`, `DIRECTIVES`, or `WHITESPACE`. Custom channels are useful when multiple tool groups need to fetch a specific token category without having to re-classify the entire token stream themselves.

Do not create too many channels if their consumers do not have distinct needs. A simple design usually only needs the default channel and a hidden channel; custom channels should appear when there is a specific consumer.

## 2. Why Are Token Channels Needed?

Token channels solve the problem of a single token stream serving multiple purposes. The parser needs syntactic structure; editing tools need layout information; documentation tools need comments; preprocessors may need special directives.

### 2.1. Keeping comments without cluttering the parser

Comments usually do not alter the syntactic meaning of a program. Example:

```text
policy giao_hang {
    // miễn phí cho đơn đủ điều kiện
    free_when tong_tien >= 500000 VND
}
```

The parser only needs `policy`, name, braces, keywords, and expressions. Comments can sit on a separate channel for the parser to ignore, while the IDE still displays, searches, or extracts them.

### 2.2. Preserving whitespace and formatting

Spaces, tabs, newlines, and comments are usually ignored when determining structure. However, they matter when reformatting code or rendering text close to the original.

If the lexer drops these tokens, a formatter may have to reconstruct whitespace from scratch using its own rules. Keeping them on a hidden channel lets tools preserve the original formatting or perform localized edits without losing unrelated text.

### 2.3. Supporting IDEs and editing tools

An IDE can use different channels to:

- Render comments with distinct syntax colors.
- Distinguish documentation comments from ordinary comments.
- Preserve whitespace and newlines when a user edits a code region.
- Find tokens near the cursor without changing how the parser operates.
- Provide features to select, hide, or fold certain comment types.

### 2.4. Processing source directives or metadata

A DSL may have directives meant for tooling, such as marking auto-generated code regions, marking code that formatters must not alter, or attaching documentation metadata.

These directives can be routed to a separate channel if they are not executable DSL syntax yet still need to be handled by another component.

### 2.5. Separating responsibilities across components

Token channels establish clear boundaries: the parser handles the syntax channel, a comment processor handles the comment channel, a formatter handles layout tokens, and a documentation tool handles doc comments. Components do not have to guess token kinds from raw text when the lexer has already classified them accurately.

## 3. Distinguishing Channel, Token Type, and Skip

These three concepts are easy to confuse when designing a lexer.

| Mechanism | What it determines | Is a token created? | Accessible after lexing? |
|---|---|---:|---:|
| Token type | Kind of lexical unit | Yes | Yes |
| Token channel | Group/stream the token belongs to | Yes | Yes, if retained by the token stream |
| `skip` | Do not create a token for the match | No | Not via the normal token stream |

### 3.1. Token type

Token type is the category of token such as `IDENTIFIER`, `NUMBER`, `STRING`, `COMMENT`, or `PLUS`. Two tokens can have the same type yet sit on different channels if the lexer or architecture allows context-based classification.

Usually, each lexer rule produces a specific token type. Token types help the parser recognize syntactic constructs.

### 3.2. Channel

Channel is a routing label attached to an already-created token. The token still exists in the token stream, though a consumer may observe only tokens on channels it cares about.

For example, `LINE_COMMENT` remains the token type of a line comment; `COMMENTS` is that token's channel. Tools can filter by type to tell line comments apart from block comments, or filter by channel to collect all comments.

### 3.3. Skip

The `skip` command tells the lexer to discard the matched characters without emitting a token. It is suitable when that information is unnecessary for any downstream component.

For instance, if the DSL does not need to preserve whitespace and no formatter requires original layout tokens, the lexer can skip whitespace. However, if comments or whitespace need to be retained, using a channel is usually better.

### 3.4. When to choose skip, hidden, or a custom channel?

- Use `skip` when the text does not need to appear in the token stream at all.
- Use the hidden channel when the parser does not need the token but other tools need to keep it.
- Use a custom channel when a group of tokens must be processed by a dedicated consumer or distinguished from other hidden tokens.

Base the decision on data lifecycle. If a formatter, IDE, or documentation tool is needed after lexing, discarding tokens early may force the system to re-parse the text or lose source information.

## 4. Structure of a Multi-Channel Token Stream

A token stream can contain tokens across multiple channels in their exact order of appearance in the source text. The parser usually reads one selected channel, while other tools can access the full sequence.

### 4.1. Processing flow illustration

```mermaid
flowchart TD
    A[DSL Text] --> B[Lexer]
    B --> C[Token stream]
    C --> D[Default channel]
    C --> E[Hidden channel]
    C --> F[Custom channels]
    D --> G[Parser]
    E --> H[Formatter / IDE]
    F --> I[Comment / Directive processor]
    G --> J[AST]
```

The diagram depicts the conceptual flow. An implementation may share a single token buffer and filter by channel when a consumer reads, rather than creating three physically separate token streams.

### 4.2. Tokens still preserve source order

Suppose the source contains:

```text
name = "Lan" // tên người nhận
```

The token stream may contain:

| Index | Token | Channel |
|---:|---|---|
| 0 | `name` | Default |
| 1 | ` ` | Hidden |
| 2 | `=` | Default |
| 3 | ` ` | Hidden |
| 4 | `"Lan"` | Default |
| 5 | ` ` | Hidden |
| 6 | `// tên người nhận` | `COMMENTS` |
| 7 | `\n` | Hidden |

The parser on the default channel sees `name`, `=`, `"Lan"`, and other syntactic tokens. A formatter or comment processor can use tokens on other channels to reconstruct or analyze formatting.

### 4.3. Token index and source position

A token usually carries an index in the token stream, start/end offsets in the source, line number, and column. These indices are useful when retrieving comments before or after an AST node, determining text ranges to format, or reporting diagnostics.

If a token is skipped (`skip`), it has no token index in the normal stream. If a token is on a hidden channel, it still occupies a position in the token sequence and helps maintain alignment with the original text.

## 5. Default and Hidden Channels in ANTLR

ANTLR is a popular tool for building lexers and parsers. ANTLR's channel mechanism clearly illustrates how to retain tokens not intended for the parser.

### 5.1. Default channel

Ordinary lexer rules emit tokens on the default channel unless another channel is specified. A parser using `CommonTokenStream` normally reads the default channel.

Example grammar:

```antlr
lexer grammar PolicyLexer;

POLICY    : 'policy';
IDENTIFIER: [a-zA-Z_] [a-zA-Z_0-9]*;
NUMBER    : [0-9]+;
ASSIGN    : '=';
LBRACE    : '{';
RBRACE    : '}';
```

These tokens belong to the default channel. The parser can use them to recognize policy declarations.

### 5.2. Routing whitespace to the hidden channel

Instead of discarding whitespace with `skip`, it can be kept:

```antlr
WS
    : [ \t\r\n]+ -> channel(HIDDEN)
    ;
```

By default, the parser does not have to deal with `WS` tokens, yet the tokens remain in the buffer. A formatter can read them to preserve spaces and line breaks.

### 5.3. Routing comments to the hidden channel

Simple comments can be written as:

```antlr
LINE_COMMENT
    : '//' ~[\r\n]* -> channel(HIDDEN)
    ;

BLOCK_COMMENT
    : '/*' .*? '*/' -> channel(HIDDEN)
    ;
```

This way, the parser does not see comments while parsing. Tools can still pull comment tokens from the token stream for display or processing.

### 5.4. When comments serve multiple purposes

If documentation comments need to be distinguished from regular comments, custom channels can be used instead of putting both into `HIDDEN`. That approach is covered in the next section.

### 5.5. Parser grammar using default tokens

Example parser grammar:

```antlr
parser grammar PolicyParser;

options { tokenVocab = PolicyLexer; }

policyFile
    : policyDeclaration* EOF
    ;

assignment
    : IDENTIFIER ASSIGN NUMBER
    ;
```

Whitespace and comment tokens on the hidden channel do not appear in the parser productions. The parser can still parse text containing whitespace and comments interspersed between syntactic tokens.

## 6. Defining Custom Channels in ANTLR

When tokens need to be categorized into distinct groups, a lexer grammar can declare custom channels.

### 6.1. Declaring channels

Example:

```antlr
lexer grammar PolicyLexer;

channels {
    COMMENTS,
    DOC_COMMENTS,
    DIRECTIVES
}
```

Names inside the `channels` block create channel identifiers for lexer rules to use. In generated code, the tool provides corresponding constants for consumers to reference.

### 6.2. Assigning tokens to channels

```antlr
DOC_COMMENT
    : '///' ~[\r\n]* -> channel(DOC_COMMENTS)
    ;

LINE_COMMENT
    : '//' ~[\r\n]* -> channel(COMMENTS)
    ;

DIRECTIVE
    : '#@' ~[\r\n]* -> channel(DIRECTIVES)
    ;

WS
    : [ \t\r\n]+ -> channel(HIDDEN)
    ;
```

In this example, documentation comments are separated from regular comments. Directives starting with `#@` are kept in a dedicated channel for build or documentation tools to process.

### 6.3. Lexer rule ordering

When multiple rules can match the same slice, the lexer applies the tool's token-selection rules, usually checking match length and rule order on ties. Thus, the `DOC_COMMENT` rule starting with `///` should be placed before `LINE_COMMENT` starting with `//` to make the intent explicit.

For complex overlapping patterns, verify the actual lexer behavior and write dedicated tests. Do not rely on ambiguous declaration ordering.

### 6.4. Custom channels do not automatically teach the parser new syntax

Routing a token to the `DIRECTIVES` channel does not mean the parser will automatically handle that directive. By default, the parser ignores tokens outside the channel it reads. A separate component must fetch tokens from this channel and define how they are used.

If a directive is truly a mandatory syntactic element, it should probably stay on the default channel and be declared in the parser grammar rather than separated out.

## 7. Accessing Tokens by Channel

Once the lexer has produced a token stream, components can retrieve tokens by channel as needed.

### 7.1. Default token stream for the parser

In ANTLR Java, typical usage is:

```java
PolicyLexer lexer = new PolicyLexer(CharStreams.fromString(source));
CommonTokenStream tokens = new CommonTokenStream(lexer);
PolicyParser parser = new PolicyParser(tokens);

var tree = parser.policyFile();
```

`CommonTokenStream` filters tokens for lookahead operations by `DEFAULT_CHANNEL` by default. Tokens on hidden or custom channels remain retained in the buffer.

### 7.2. Retrieving all tokens

Once the token stream is loaded, you can iterate over tokens to inspect type, text, channel, and source position. Illustrative example:

```java
tokens.fill();

for (Token token : tokens.getTokens()) {
    System.out.printf(
        "type=%s channel=%d text=%s line=%d column=%d%n",
        lexer.getVocabulary().getSymbolicName(token.getType()),
        token.getChannel(),
        token.getText(),
        token.getLine(),
        token.getCharPositionInLine()
    );
}
```

`fill()` instructs the token stream to load all tokens from the lexer. In large applications, load everything only when needed; a regular parser can consume tokens on demand.

### 7.3. Retrieving hidden tokens near a syntactic token

ANTLR provides methods on `CommonTokenStream` to fetch hidden-channel tokens preceding or following another token. Example:

```java
List<Token> commentsBefore = tokens.getHiddenTokensToLeft(
    targetToken.getTokenIndex(),
    PolicyLexer.COMMENTS
);
```

This example fetches tokens on the `COMMENTS` channel ahead of the target token within the scope defined by the API. Some versions or configurations may generate slightly different channel constant names; reference the constants from your generated lexer.

### 7.4. Creating a stream reading a single channel

`CommonTokenStream` can be configured to filter a specific channel for lookahead operations. This is handy for specialized consumers, provided you ensure that consumer truly wants to read only that channel.

For instance, a comment analysis tool can scan the token stream and filter `COMMENTS` or `DOC_COMMENTS`; the main program parser should still use a stream configured for the default channel.

### 7.5. Distinguishing invisible tokens from nonexistent tokens

When the parser does not see comments, you cannot conclude the lexer discarded them. The tokens may simply be sitting on a hidden channel. To know for sure, inspect the full token buffer or query the corresponding channel.

## 8. Token Channels in a DSL Processing Pipeline

Token channels create a clean split between the lexer and token consumers.

### 8.1. Overall processing flow

```text
Source text
    |
    v
Lexer
    |
    v
Token stream (token type + channel + source position)
    |                     |                     |
    v                     v                     v
Default channel       Hidden channel       Custom channels
    |                     |                     |
    v                     v                     v
Parser                Formatter / IDE       Comment / directive tools
    |
    v
AST
    |
    v
Semantic analysis and runtime
```

### 8.2. Parser

The parser primarily consumes syntactic tokens on the default channel. Hiding comments and whitespace lets the grammar focus on language structure instead of writing rules for interleaved whitespace or comments everywhere.

### 8.3. Formatter

A formatter can use hidden tokens to see where the author put line breaks, indentation, or comments. It can generate new formatting according to standard rules while keeping comments attached to appropriate nodes.

### 8.4. IDE and syntax highlighting

An IDE can highlight tokens by type and channel. For example, `DOC_COMMENTS` render as documentation comments, `COMMENTS` as regular comments, and default tokens are colored by keyword, string, and operator.

### 8.5. Documentation tools

A documentation generator can read `DOC_COMMENTS` to extract descriptions attached to declarations. It needs rules deciding which comment belongs to the next declaration, which comments are inline, and how to handle comments separated from declarations.

### 8.6. Preprocessor

If the DSL supports directives like `#include`, `#region`, or build-specific annotations, a separate channel helps a preprocessor find them without putting them into the executable grammar. However, if a directive alters program structure, the processing order between the preprocessor and parser must be explicitly defined.

## 9. Token Channels and Source Text Preservation

A major goal of hidden channels is retaining parts of text that do not affect syntax yet are needed by developer tooling.

### 9.1. Trivia

In many compiler systems, whitespace, comments, and certain layout delimiters are collectively called **trivia**: information that does not directly affect syntactic semantics yet has value when displaying or editing code.

Hidden channels are one way to keep trivia in the token stream. Other architectures store trivia attached before or after main tokens, or use a concrete syntax tree to preserve all source details.

### 9.2. Concrete syntax trees vs. abstract syntax trees

An AST focuses on abstract structure meaningful to the compiler. It usually omits whitespace and comments. A CST retains more concrete syntactic details, including layout tokens.

Token channels can support building a CST or associating trivia tokens with AST nodes. However, having channels does not automatically create a CST; the application needs mechanisms to store and link tokens.

### 9.3. Preserving comments when the formatter runs

A good formatter typically needs to preserve comments and associate them with the right declarations or expressions. If only an AST is kept, comments may already be gone. Retaining tokens on hidden/custom channels lets the formatter determine whether a comment sits before, after, or inside a code region.

### 9.4. Localized edits

When an IDE edits only a single expression, it can leave trivia tokens outside the changed region untouched. This avoids having a tiny edit reformat the whole file or lose comments.

### 9.5. Source mapping

Tokens on every channel should preserve consistent source positions. When tools generate errors or edits, token positions map back to the original text. If the lexer normalizes or transforms input, keep a mapping between transformed positions and original source positions.

## 10. Designing Channels for a DSL

There is no fixed number of channels. A good design depends on actual consumers and the information they require.

### 10.1. Start from usage needs

Before creating a new channel, identify which component will read those tokens and what it will do. If there is no dedicated consumer, a new channel may just add complexity.

For example, if the formatter only needs all comments, routing comments to a single `COMMENTS` channel suffices. If a doc generator needs to tell documentation comments apart, splitting out `DOC_COMMENTS` makes sense.

### 10.2. Channel naming conventions

Channel names should describe the purpose or kind of routed tokens, such as:

- `COMMENTS`: regular comments.
- `DOC_COMMENTS`: comments used to generate documentation.
- `DIRECTIVES`: directives for build or editing tools.
- `WHITESPACE`: whitespace if it needs to be distinguished separately.

Avoid vague names like `OTHER`, `MISC`, or `CHANNEL_2`, because they do not indicate what consumers should do with them.

### 10.3. Should whitespace be separated from comments?

If the parser skips both and the formatter just reads all trivia back, both can live in `HIDDEN`. If a tool needs to process comments separately, put comments in `COMMENTS` and whitespace in `HIDDEN` or `WHITESPACE`.

There is no rule saying every comment must sit on the hidden channel. Some tools need a separate channel for quick retrieval or to distinguish doc comments.

### 10.4. Distinguishing documentation comments

Documentation comments are typically attached to the following declaration and have their own syntax or convention. Example:

```text
/// Tính phí giao hàng theo khu vực.
policy giao_hang {
    ...
}
```

If `///` differs in meaning from `//`, the lexer can create a `DOC_COMMENT` token type and place it on `DOC_COMMENTS`. The doc tool reads this channel to build descriptions for `policy`.

### 10.5. Avoid overly broad context-dependent channels

A token may need to be interpreted differently in different lexer modes. Do not use channels as a substitute for context-aware lexer recognition. Channels classify tokens after a rule has matched; they do not decide which rule set is active.

## 11. Distinguishing Channels from Lexer Modes

Both channels and modes relate to the lexer, yet they solve two different problems.

| Concept | Question solved | Effect |
|---|---|---|
| Lexer mode | Which rule set is the lexer currently using to recognize characters? | Changes how the lexer recognizes the next token |
| Token channel | Which group is the just-recognized token routed into? | Classifies tokens for consumers |

### 11.1. Mode example

A DSL has interpolated strings such as:

```text
"Xin chào ${khach_hang.ten}"
```

The lexer can switch to an interpolation mode upon encountering `${`, apply expression rules in that mode, and return to string mode on `}`. Modes determine which rules are active at any given moment.

### 11.2. Channel example

After recognizing a comment, the lexer can place the comment token onto `COMMENTS`. That does not change which rule set the lexer uses to read subsequent characters.

### 11.3. Both can be used together

A lexer can use modes to recognize content inside strings or special blocks while assigning the produced tokens to appropriate channels. The two mechanisms are orthogonal and can work together.

## 12. Token Channels and Lexical Error Handling

Token channels are not an error-reporting mechanism. A character sequence matching no valid rule should not be placed onto a hidden channel to hide the error.

### 12.1. Invalid characters

If the DSL disallows `@` at the current position, the lexer should emit a lexical diagnostic or create an error token per its defined policy. Putting that character on a hidden channel can make the error vanish from the parser without a proper message.

### 12.2. Dedicated error tokens

Some lexers may create an `INVALID` token type for recovery or IDE support. If doing so, define the error token's channel and ensure the parser or diagnostic collector can see it.

### 12.3. Unclosed comments

A block comment starting with `/*` without a closing `*/` is a lexical error if the DSL requires comments to be closed. Do not dump the rest of the file onto a comment channel as if it were a valid comment without raising a warning or error.

### 12.4. Diagnostics keep source positions

Lexical errors should attach to the starting character position and relevant text slice. Token channels do not replace line, column, or offset data.

## 13. Token Channels in Formatters and IDEs

Editing tools typically need more information than the parser. Channels give them access to data without forcing every detail into the grammar.

### 13.1. Syntax highlighting

An IDE can use token types to color keywords, strings, and operators. Channels add the ability to differentiate doc comments, regular comments, and directives.

### 13.2. Code folding

Comments or region directives like `#region` and `#endregion` can live on a separate channel. The IDE reads them to create foldable regions without requiring the parser to understand them as DSL statements.

### 13.3. Comments attached to nodes

A tool can locate `DOC_COMMENTS` tokens immediately preceding a declaration and attach their text to the corresponding AST node. Define maximum distance, blank line handling, and how to distinguish inline comments from declaration-describing comments.

### 13.4. Refactoring

When renaming an identifier, the IDE needs to update the right identifier tokens while keeping comments and whitespace intact. A complete token stream helps locate text ranges to modify without overwriting unrelated trivia.

### 13.5. Format-preserving formatters

A formatter can choose between two strategies:

- **Canonical formatting:** Regenerates whitespace and newlines according to a unified standard.
- **Minimal formatting:** Modifies only what is necessary, preserving other trivia tokens as much as possible.

Hidden and custom channels are particularly helpful for the second strategy.

## 14. Token Channels and Documentation Tools

DSLs often use doc comments to explain the purpose of policies, variables, resources, or functions.

### 14.1. Documentation comment syntax

Example:

```text
/// Chính sách miễn phí giao hàng cho khách hàng thành viên.
policy mien_phi_thanh_vien {
    free_when khach_hang.hang_thanh_vien == VANG
}
```

The lexer can recognize `///...` as `DOC_COMMENT` on the `DOC_COMMENTS` channel. The doc generator reads this token and associates it with the following `policy` declaration.

### 14.2. Associating comments with declarations

Do not assume the nearest comment always belongs to the next declaration. Specify:

- Must the comment be adjacent, or are blank lines allowed?
- Are multiple consecutive comment lines allowed?
- Which node does a trailing end-of-line comment on a declaration belong to?
- Can one comment group describe multiple declarations?
- How do comments inside a block body bind to scopes?

### 14.3. Parsing documentation content

After retrieving comment tokens, a tool can strip `///`, normalize leading prefixes, and parse Markdown or doc tags. This belongs to the comment processor, not the DSL's main syntax parser, unless specified otherwise by the language.

## 15. Token Channels and Preprocessing Directives

A DSL may support directives that do not directly belong to the executable program yet affect how tools process the file.

### 15.1. Region directives

Example:

```text
#@region Thông tin vận chuyển
policy giao_hang {
    ...
}
#@endregion
```

The lexer can recognize `#@...` lines as `DIRECTIVE` tokens on a separate channel. IDEs use them to construct collapsible regions.

### 15.2. Include or import directives

If a directive affects the set of programs being parsed, determine whether it belongs to DSL syntax or preprocessing. If the parser needs to understand module relationships, imports should reside on the default channel. If a directive is strictly for external tooling, a separate channel may fit.

### 15.3. Processing order

If a preprocessor modifies text before the parser runs, clarify whether token channels are created before or after that step. If both the lexer and preprocessor inspect the source, avoid having a directive consumed twice or skipped unintentionally.

## 16. Token Channels and Performance

Keeping extra tokens can increase memory and processing cost, though the impact depends on source size and how the token stream is used.

### 16.1. Memory overhead

Retaining whitespace and comments produces more tokens in the stream than using `skip`. For large files or batch processing, token counts can grow significantly.

### 16.2. Lazy token loading

A parser stream can load tokens on demand. Calling `fill()` to materialize all tokens for a formatter or comment processor forces the system to keep all tokens in memory. Balance backward-access capabilities against resource consumption.

### 16.3. Optimizing channels

Do not create separate channels for every minor token type if consumers do not need to distinguish them. Use token types for fine-grained classification within the same channel.

For instance, `LINE_COMMENT` and `BLOCK_COMMENT` can share `COMMENTS`; consumers inspect token type to distinguish comment style. Split channels only when they follow different processing pipelines.

### 16.4. Handling large sources

For DSLs with very large files, tools can store trivia by region or use an optimized syntax tree structure. However, if exact editing and text preservation are needed, retain sufficient offsets and original text.

## 17. Ensuring Token Channel Consistency

Token channels are part of the contract between the lexer and its consumers. Changing a channel can break the parser or editor tools even when token types stay unchanged.

### 17.1. Documenting channels

For each channel, document:

- Name and identifier.
- Allowed token types.
- Intended consumers.
- Whether the parser consumes its tokens.
- How to retrieve its tokens.
- Position rules and AST node association rules.

### 17.2. Testing classification

For each lexer rule, verify token type, channel, text, and source position. A comment rule might still get the right type yet accidentally land on the default channel, feeding unexpected tokens to the parser.

### 17.3. Testing the parser

Verify the parser parses properly when comments and whitespace appear in valid positions. Verify that hidden/custom tokens do not alter AST structure.

### 17.4. Testing auxiliary tools

Verify that formatters, IDEs, or doc generators can retrieve tokens from their respective channels. A lexer change might not break the parser yet silently cause doc comments to vanish from output.

### 17.5. Version compatibility

If plugins or external tools depend on channel names, renaming or merging channels can break integrations. Treat public channel names as part of the API and version changes accordingly.

## 18. Complete Example: Multi-Channel Lexer for a Policy DSL

The following example illustrates an ANTLR lexer with a default channel, a hidden channel, and custom channels for comments and directives.

```antlr
lexer grammar ShippingPolicyLexer;

channels {
    COMMENTS,
    DOC_COMMENTS,
    DIRECTIVES
}

POLICY      : 'policy';
FREE_WHEN   : 'free_when';
IDENTIFIER  : [a-zA-Z_] [a-zA-Z_0-9]*;
NUMBER      : [0-9]+ ('.' [0-9]+)?;
CURRENCY    : 'VND' | 'USD';
ASSIGN      : '=';
GE          : '>=';
LBRACE      : '{';
RBRACE      : '}';

DOC_COMMENT
    : '///' ~[\r\n]* -> channel(DOC_COMMENTS)
    ;

LINE_COMMENT
    : '//' ~[\r\n]* -> channel(COMMENTS)
    ;

DIRECTIVE
    : '#@' ~[\r\n]* -> channel(DIRECTIVES)
    ;

WS
    : [ \t\r\n]+ -> channel(HIDDEN)
    ;
```

The parser grammar can use only tokens on the default channel:

```antlr
parser grammar ShippingPolicyParser;

options { tokenVocab = ShippingPolicyLexer; }

policyFile
    : policyDeclaration* EOF
    ;

policyDeclaration
    : POLICY IDENTIFIER LBRACE policyMember* RBRACE
    ;

policyMember
    : FREE_WHEN expression
    | IDENTIFIER ASSIGN NUMBER CURRENCY
    ;

expression
    : IDENTIFIER GE NUMBER CURRENCY
    ;
```

Source program:

```text
/// Miễn phí khi tổng tiền đạt ngưỡng.
policy giao_hang {
    // Ngưỡng tính theo VND
    free_when tong_tien >= 500000 VND
}
```

The parser sees structural tokens such as `POLICY`, `IDENTIFIER`, `LBRACE`, `FREE_WHEN`, `GE`, `NUMBER`, `CURRENCY`, and `RBRACE`. The `DOC_COMMENT`, `LINE_COMMENT`, `DIRECTIVE`, and `WS` tokens remain retrievable from the token stream by their respective tools.

This example only demonstrates the channel mechanism. A complete DSL may require additional rules for dots, expressions, negative numbers, strings, block comments, escapes, lexical errors, and domain literal types.

## 19. Common Mistakes

### 19.1. Confusing channels with token types

Token types identify lexical kind; channels classify consumer streams. Using channels to represent every token kind erases distinctions the parser needs.

### 19.2. Using `skip` for comments when documentation is needed

If the lexer drops comments, downstream tools have no tokens left to fetch. Keep comments on hidden or custom channels when needed.

### 19.3. Assuming hidden tokens were deleted

Hidden simply means the default parser stream ignores those tokens during lookahead. The tokens can still remain in the buffer and be accessed.

### 19.4. Routing syntactic tokens to a hidden channel

If the parser needs a token to understand the program, putting it on a hidden channel hides it from the parser. Route tokens only after their roles are clear.

### 19.5. Creating too many channels

Every new channel expands the contract between the lexer and consumers. If you only need to differentiate token kinds, token types may already suffice; a separate channel is not always needed.

### 19.6. Failing to check overlapping rule order

Doc comments and regular comments share a common prefix. If the lexer matches the wrong rule, tokens can go to the wrong channel. Test overlapping inputs.

### 19.7. Treating channels as lexer modes

Modes select active rule sets; channels classify tokens after recognition. Confusing the two makes the lexer hard to follow and can misread input.

### 19.8. Failing to preserve source positions

Tokens retained without offsets, lines, or columns are difficult for formatters, IDEs, and diagnostics to use. Preserve source locations for all required channels.

### 19.9. Assuming the parser handles custom channels automatically

Declaring a channel creates no automatic behavior. A consumer must explicitly read tokens on that channel and define how they are used.

## 20. Key Terms

| Term | Meaning |
|---|---|
| Token | Lexical unit produced by the lexer |
| Token Type | Kind of token such as identifier, number, or comment |
| Token Channel | Label classifying a token by consumer stream |
| Default Channel | Channel containing tokens normally consumed by the parser |
| Hidden Channel | Channel holding tokens skipped by default during parser lookahead |
| Custom Channel | Channel declared by a DSL or lexer for a dedicated consumer |
| Token Stream | Sequence of tokens in source order |
| Lexer | Component converting source characters into tokens |
| Parser | Component combining tokens into syntactic structures |
| `skip` | Lexer action discarding matched characters without creating a token |
| Trivia | Whitespace, comments, and layout details not directly affecting syntax |
| Lexer Mode | Mode determining which lexer rule set is active |
| AST | Tree representing the abstract structure of a program |
| CST | Concrete syntax tree preserving more textual detail than an AST |
| Source Span | Position range of a token or node in the source |
| ANTLR `CommonTokenStream` | Token stream supporting channel-based token filtering for a parser |

Token channels allow a single lexer to serve both the parser and tools operating on the original text. The default channel carries syntactic tokens, the hidden channel preserves tokens the parser does not need yet other tools require, and custom channels categorize groups of tokens that have dedicated consumers. By clearly distinguishing channels from token types, `skip`, and lexer modes—while preserving source locations and testing inter-component contracts—a DSL can parse efficiently while supporting formatters, IDEs, and documentation without losing comments or the author's layout.
