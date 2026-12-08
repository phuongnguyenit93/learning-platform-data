# Whitespace

In a DSL (*Domain-Specific Language*), the *lexicon* consists of the units a tool recognizes when reading source text: keywords, identifiers, numbers, strings, operators, delimiters, and other symbols. **Whitespace** is an important part of the lexical layer because it can separate tokens, make code readable, or even express program structure.

Whitespace typically includes spaces, tabs, newline characters, and certain other line-separator characters. Depending on the DSL design, it may serve purely for formatting, act as a mandatory separator between tokens, or carry structural meaning such as defining block scopes.

Therefore, when designing a DSL, clearly specify how whitespace is handled in every context. If the specification is ambiguous, the same file may be interpreted differently by the lexer, parser, formatter, or tools running on different operating systems.

## 1. Which Characters Count as Whitespace?

In many languages, common whitespace characters include:

| Character | Common name | Common usage |
|---|---|---|
| U+0020 | Space | Separates keywords, names, and values |
| U+0009 | Horizontal tab | Indentation or alignment |
| U+000A | Line Feed (LF) | Line ending on many Unix-like systems |
| U+000D | Carriage Return (CR) | Legacy line ending or paired with LF |
| U+000D U+000A | CRLF | Common line ending on Windows |
| U+000C | Form feed | Rare in modern DSLs; must be specified if accepted |

Unicode also defines other separator and whitespace characters. A DSL may accept only ASCII space and tab, or accept a broader Unicode set. What matters is that the lexer and related tools apply the exact same rule.

Do not assume every space-like character is treated identically. For instance, a *non-breaking space* can sneak in when copying text from documents or web pages. If the DSL does not support it, the tool should report a clear error rather than silently treating it differently from an ordinary space.

## 2. Whitespace Used to Separate Tokens

A fundamental role of whitespace is establishing boundaries between tokens. The lexer reads character sequences and identifies units such as keywords, identifiers, numbers, or operators.

Example:

```text
select name from employees
```

The lexer can recognize four distinct keywords or identifiers:

```text
KEYWORD("select")
IDENTIFIER("name")
KEYWORD("from")
IDENTIFIER("employees")
```

If all whitespace is removed:

```text
selectnamefromemployees
```

this string can become a single identifier instead of four tokens. Whitespace therefore does not merely aid formatting; in many cases it is a necessary lexical delimiter.

### 2.1. Whitespace between keywords and identifiers

A keyword and an identifier usually need clear separation:

```text
service catalog
```

If the DSL defines `service` as a keyword and `catalog` as a service name, the lexer needs to recognize two tokens. Without a separator, the tool may read `servicecatalog` as one identifier.

### 2.2. Whitespace around operators

Many DSLs allow or encourage placing whitespace around operators:

```text
total = price + tax
```

Some DSLs still recognize expressions without whitespace:

```text
total=price+tax
```

However, whether whitespace can be omitted depends on how tokens are delimited. For example, if `-` can act both as a subtraction operator and appear inside identifier names, `item-count` can be hard to parse without clear grammar rules.

A lexer typically uses the *maximal munch* (longest-match) rule to select the longest valid token at the current position. This rule resolves some cases like `>=` versus `>`, but cannot substitute for designing clear token boundaries.

### 2.3. Whitespace is not always mandatory

If symbols already establish clear token boundaries, whitespace can be optional:

```text
call(name, age)
call ( name , age )
```

Both spellings can produce the same structure if the grammar assigns no distinct meaning to whitespace between a function name and parentheses. However, some languages treat that whitespace as significant, so do not assume every DSL behaves identically.

## 3. Non-Structural Whitespace

A DSL is called *whitespace-insensitive* within a given scope if changing whitespace in that scope does not alter program structure or results.

For example, if newlines are purely cosmetic, the following two statements are equivalent:

```text
select name, salary from employees where salary > 50000
```

```text
select name,
       salary
from employees
where salary > 50000
```

In this case, the lexer ignores spaces and newlines outside strings, comments, or special contexts. The parser receives only the token stream and does not need to know how many spaces the author placed between tokens.

### 3.1. Rules for skipping whitespace

A simple lexer can process whitespace in sequence:

1. Read the current character.
2. If it is a space or tab permitted to be skipped, advance to the next character.
3. If it is a non-structural newline, update line/column position and continue.
4. If it is a comment, skip the comment per the DSL's rules.
5. If it is not whitespace, begin scanning a token.

Pseudocode example:

```text
while not end_of_input:
    if current_character is horizontal_whitespace:
        advance()
    else if current_character is newline:
        update_line_and_column()
        advance()
    else if starts_comment():
        skip_comment()
    else:
        emit(next_token())
```

This is only a simplified model. A real lexer must handle strings, escapes, multiline comments, Unicode, input errors, and source locations consistently.

### 3.2. Skipping whitespace does not mean stripping all spaces

Even in a whitespace-insensitive DSL, spaces are still necessary to separate tokens that would otherwise merge. The lexer can discard whitespace only after using it to terminate the preceding token and start the next one.

For example, `from employees` must be split into `from` and `employees`. Stripping spaces prior to scanning would turn the string into `fromemployees` and lose token boundaries.

## 4. Structural Whitespace

A *whitespace-sensitive* DSL uses the position or amount of whitespace to determine structure. Most commonly, indentation levels represent code blocks.

Hypothetical syntax example:

```text
pipeline daily_report:
    source employees.csv
    filter department == "Engineering"
    output report.csv
```

The three indented lines belong inside the `pipeline` block. Removing or altering indentation can make the structure invalid.

In this kind of DSL, the lexer cannot discard all whitespace. It must track indentation levels and emit structural tokens, such as:

```text
KEYWORD("pipeline")
IDENTIFIER("daily_report")
COLON
NEWLINE
INDENT
KEYWORD("source")
IDENTIFIER("employees.csv")
NEWLINE
KEYWORD("filter")
...
NEWLINE
KEYWORD("output")
...
NEWLINE
DEDENT
```

`INDENT` and `DEDENT` are virtual tokens synthesized by the lexer. They do not correspond to dedicated characters in the file, but reflect changes in indentation level.

### 4.1. Indentation stack

A common implementation uses a *stack* to store active indentation levels. Initially, the stack holds level `0`.

When a new line begins:

- If indentation increases compared to the previous line, the lexer pushes the new level onto the stack and emits `INDENT`.
- If indentation decreases, the lexer emits one or more `DEDENT` tokens until returning to an existing level on the stack.
- If the new indentation level does not match any level currently on the stack, the lexer reports an inconsistent-indentation error.
- If indentation is unchanged, no new structural token is emitted.

Example:

```text
root:
    first:
        nested
    second
after
```

The indentation levels are `0`, `4`, `8`, `4`, `0`. The lexer emits `INDENT` when going from `0` to `4` and `4` to `8`; it emits `DEDENT` when returning to `4` and then to `0`.

### 4.2. Tab and space rules

If indentation carries syntactic meaning, the DSL must specify how tabs and spaces are handled. A common choice is allowing only spaces for indentation, or defining a tab as equal to a fixed number of columns.

Mixing tabs and spaces can make indentation render differently across editors. For instance, the same tab character can display as 2, 4, or 8 columns depending on settings. Therefore, an indentation-sensitive DSL should:

- Pick a single indentation rule.
- Detect and report errors when mixing tabs and spaces if unsupported.
- Provide a formatter to normalize indentation levels.
- Show clear error locations when indentation mismatches occur.

### 4.3. Blank lines and comment-only lines

The DSL must specify whether blank lines and comment-only lines affect structure. Typically, these lines neither open new blocks nor change indentation levels. However, if comments attach to the following declaration or carry metadata, tooling must preserve the relevant info.

## 5. Newlines and Statement Boundaries

Newlines can be purely cosmetic whitespace, or they can act as statement terminators.

For example, a declarative DSL might treat each line as one property:

```text
replicas = 3
region = "asia-southeast1"
enabled = true
```

If newlines terminate statements, the lexer or parser must recognize a `NEWLINE` token. Conversely, if the DSL allows expressions to span multiple lines, specify when newlines are ignored or continue an expression.

### 5.1. Newlines functioning like semicolons

Some DSLs use newlines to separate statements instead of `;`. This reads cleanly for configuration and short scripts, but requires rules for multiline statements.

Example:

```text
select name,
       salary
from employees
```

If a newline always ends a statement, the first line would be treated as an incomplete statement. This can be solved by allowing continuation inside parentheses, after commas, or after operators, or by requiring an explicit line-continuation marker.

### 5.2. Newlines ignored in multiline expressions

A DSL might allow:

```text
total = price
        + tax
        + shipping
```

To parse accurately, the lexer or parser must know the expression continues. A common technique tracks bracket nesting depth: inside `(` or `[`, newlines are treated as ordinary whitespace. Outside brackets, continuation rules can depend on the preceding token or a line-continuation symbol.

### 5.3. Implicit statement termination

Some languages automatically insert statement terminators when encountering a newline in eligible positions. If a DSL adopts this approach, define the exact insertion conditions to prevent the same program from being parsed differently across line breaks.

In particular, do not rely on visual wrapping alone to guess whether an expression continues. The specification must explicitly state which tokens before and after a newline permit statement termination.

## 6. Whitespace Inside Literals and Comments

Whitespace-skipping rules normally apply only outside regions with their own content rules. Inside string literals, whitespace is typically data and must be preserved verbatim.

Example:

```text
message = "Hello     world"
```

Multiple spaces inside the string may be part of the value. If the lexer collapsed them into one space, user-intended content would be altered.

### 6.1. Multiline strings

If the DSL supports multiline strings, specify whether newlines are kept, normalized, or escaped. Example:

```text
description = """
First line
    Second line
Third line
"""
```

Some languages preserve all whitespace inside multiline strings; others have rules to strip common leading indentation. This is literal semantics and must be specified separately rather than confused with program indentation rules.

### 6.2. Strings with escapes

A DSL may allow escapes to represent special characters:

```text
message = "first line\nsecond line"
path = "C:\\data\\report.csv"
```

The lexer must distinguish backslashes used for escaping from real delimiters. This rule ensures quotes, tabs, newlines, and special characters inside strings are handled accurately.

### 6.3. Comments

Comments are usually ignored during token emission, though comment locations can be useful for formatters, documentation, or editing tools.

Example:

```text
# Number of service replicas
replicas = 3
```

If the DSL supports end-of-line comments:

```text
replicas = 3  # keep three replicas
```

The lexer must know where comments start and end. If a comment marker appears inside a string, it must be treated as data:

```text
url = "https://example.com/path#section"
```

In this example, `#section` belongs to the URL string rather than starting a comment.

## 7. Whitespace Normalization

*Normalization* converts equivalent presentations into a unified form. In whitespace-insensitive DSLs, a formatter can normalize whitespace outside literals and comments according to formatting rules.

Example:

```text
before: total=price+tax
after:  total = price + tax
```

If the grammar treats both spellings as equivalent, a formatter can emit canonical output so code is readable and version-control diffs have less noise.

However, distinguish three activities:

- **Ignoring whitespace during parsing:** the lexer emits no tokens for insignificant whitespace.
- **Formatting normalization:** the formatter alters layout without changing program meaning.
- **Value normalization:** processing literal contents per domain rules, such as canonicalizing dates or units. This differs from text formatting.

Do not blindly delete or collapse whitespace across the entire source text. That can mutate strings, comments, multiline data, or embedded content.

## 8. Line Endings and Cross-OS Portability

Operating systems can store line endings differently:

- LF (`\n`), common on modern Linux and macOS.
- CRLF (`\r\n`), common on Windows.
- CR (`\r`), appearing in some legacy formats.

If the DSL treats newlines as statement delimiters or uses newlines to emit `INDENT`/`DEDENT`, the lexer must handle all line-ending styles consistently. Otherwise, the same file could produce different line counts or tokens across platforms.

Practical principles:

- Accept LF and CRLF under a unified rule if supporting multiple OSes.
- Do not count CRLF as two logical lines.
- Normalize file formatting when saving via a formatter or repository convention.
- Preserve exact source offsets if tools need character positions.
- Handle BOMs if the DSL allows UTF-8 files with a byte order mark.

## 9. Impact of Whitespace on the Lexer and Parser

Whitespace design affects multiple components of DSL tooling.

| Component | Whitespace-insensitive DSL | Whitespace-sensitive DSL |
|---|---|---|
| Lexer | Usually skips spaces, tabs, and insignificant newlines | Must preserve newlines or emit tokens from indentation levels |
| Parser | Relies mainly on content tokens | Must handle layout tokens and line boundaries |
| Grammar | Usually omits cosmetic spacing | May contain `NEWLINE`, `INDENT`, `DEDENT`, or line rules |
| Formatter | Normalizes whitespace without changing structure | Must preserve exact indentation levels and line boundaries |
| Error messages | Needs line/column locations even when whitespace is skipped | Must pinpoint indentation or line-ending errors clearly |
| Testing | Tests equivalent whitespace placements | Tests indentation levels, blank lines, and newline variants |

A lexer can skip whitespace across most of a program while still preserving newlines in specific states. For instance, newlines inside multiline strings must not be handled like newlines between two statements.

## 10. Designing a Whitespace Policy for a DSL

When designing a DSL, document the whitespace policy explicitly in the language specification instead of leaving each tool to guess.

### 10.1. Define the accepted character set

Specify which spaces, tabs, newlines, CRLF, and Unicode characters are accepted. If accepting only a narrow subset, tools should report located errors for other characters.

### 10.2. Define where whitespace matters

Distinguish clearly:

- Whitespace between tokens.
- Whitespace inside expressions.
- Leading and trailing whitespace on lines.
- Whitespace used for indentation.
- Whitespace inside strings or literals.
- Whitespace inside comments.

Not every region needs the same rule.

### 10.3. Choose indentation-sensitive vs. indentation-insensitive

Indentation-sensitive DSLs can make hierarchical configs or scripts compact and readable. In return, the lexer and formatter become more complex, and authors must follow tab/space rules.

DSLs using brackets to group blocks depend less on editors, though they require explicit opening/closing delimiters. Choose based on users, authoring environment, and structural complexity.

### 10.4. Define line breaks inside expressions

Specify whether newlines terminate statements, whether expressions can continue across lines, and how brackets affect continuation. Provide valid and invalid examples for each case.

### 10.5. Preserve whitespace inside literals

Strings and multiline literals need dedicated rules. Formatters or normalizers must not alter data inside literals without explicit semantic rules.

### 10.6. Provide a formatter and style guide

A formatter should produce consistent layout, handle strings/comments accurately, and preserve structure in whitespace-sensitive DSLs. A style guide should define indentation, line wrapping, spacing around operators, and comment placement.

## 11. Comparative Examples of Three Whitespace Approaches

### 11.1. Whitespace-insensitive DSL

These two snippets can be equivalent:

```text
set replicas=3
set region="asia-southeast1"
```

```text
set    replicas = 3

set region = "asia-southeast1"
```

The lexer skips formatting whitespace and the parser receives the same token structure, provided the DSL assigns no special meaning to blank lines.

### 11.2. DSL using newlines as statement terminators

```text
replicas = 3
region = "asia-southeast1"
```

Each newline ends a declaration. To write a multiline expression, the DSL must define line-continuation rules.

### 11.3. DSL using indentation to form blocks

```text
service catalog:
    replicas = 3
    network:
        port = 8080
```

Indentation level determines whether a property belongs to the service or to the `network` block. Changing indentation can alter the syntax tree.

All three approaches can coexist across different DSLs. What matters is that each language maintains a consistent policy and tooling implements that policy faithfully.

## 12. Testing Whitespace

Whitespace easily introduces subtle bugs because many cases look identical in an editor. Test valid cases, invalid cases, and cross-platform variants.

### 12.1. Token-separation tests

Verify that keywords and identifiers separate properly, long operators are recognized accurately, and whitespace is not stripped where it would alter tokens.

Examples to compare:

```text
from employees
fromemployees
a >= b
a > = b
```

Expected results depend on the grammar, but must be predetermined in the specification.

### 12.2. Newline tests

Test LF, CRLF, blank lines, final lines without trailing newlines, end-of-line comments, and expressions spanning multiple lines.

### 12.3. Indentation tests

If the DSL uses indentation, test:

- Indentation increasing by one level.
- Indentation decreasing by one or multiple levels.
- Lines with mismatched indentation levels.
- Mixing tabs and spaces.
- Blank lines and comment-only lines.
- Blocks unclosed at the end of the file per rules.

### 12.4. Literal and comment tests

Ensure whitespace inside strings is preserved verbatim, escapes decode properly, comment markers inside strings do not terminate strings prematurely, and multiline comments do not corrupt source positions.

### 12.5. Formatter tests

Formatters must preserve program meaning. Verify by parsing before and after formatting and comparing normalized ASTs or IR. For whitespace-sensitive DSLs, formatters must preserve exact block structure.

## 13. Common Mistakes

**Stripping all whitespace before parsing.** This glues tokens together, alters strings, and can break comments or multiline literals.

**Assuming newlines always equal spaces.** Some DSLs use newlines to terminate statements or define block structure.

**Mixing tabs and spaces in indentation-sensitive DSLs.** Differing editor display widths can make authors and lexers disagree on indentation levels.

**Failing to distinguish whitespace outside vs. inside strings.** Whitespace inside literals is typically data; normalizing it can alter program contents.

**Ignoring CRLF vs. LF differences.** When newlines carry syntactic meaning, inconsistent handling makes files behave differently across operating systems.

**Not tracking source locations while skipping whitespace.** The lexer still needs to update lines, columns, and offsets so error messages point to the right spot.

**Letting the formatter invent syntax.** A formatter must obey the specification; it must never change structure just because another layout looks prettier.

## 14. Key Takeaways

- Whitespace comprises spaces, tabs, newlines, and other separators; the valid character set must be specified.
- Whitespace typically separates tokens, though its syntactic impact depends on the DSL.
- Whitespace-insensitive DSLs can skip formatting whitespace outside literals and comments.
- Whitespace-sensitive DSLs can use newlines or indentation to delimit statements and blocks.
- Lexers for indentation-sensitive DSLs may synthesize virtual `INDENT` and `DEDENT` tokens from indentation levels.
- Whitespace inside strings is normally data and must be preserved.
- Handle LF, CRLF, tabs, Unicode, comments, and source positions consistently.
- Formatters and tests must follow the exact same whitespace policy as the language.

## 15. Self-Check Questions

1. What roles can whitespace play during lexical analysis of a DSL?
2. Why can't you strip all spaces before the lexer recognizes tokens?
3. How does a whitespace-insensitive DSL differ from a whitespace-sensitive DSL?
4. From what information are `INDENT` and `DEDENT` tokens generated?
5. Why must tab and space handling be specified in an indentation-based DSL?
6. In what scenarios can newlines serve as statement terminators?
7. Why must a formatter not arbitrarily collapse whitespace inside strings?
8. What issues can CRLF and LF cause when newlines carry syntactic meaning?
9. List the test cases needed when building a lexer for a whitespace-sensitive DSL.
10. A configuration DSL uses indentation to group properties. What must be specified so files are interpreted identically across multiple editors?
