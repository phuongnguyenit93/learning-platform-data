# From Characters to Tokens and the Role of the Lexer

In Java static analysis, a tool cannot reason directly from a raw stream of characters consisting of letters, brackets, whitespace, and punctuation. For `.java` source code, the first step is usually **lexical analysis**: a component called a **lexer** (or *scanner*) takes input characters and groups them into **tokens** that are meaningful to the programming language.

This lesson belongs to the **Program Representation** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. Understanding the lexer provides the foundation for the subsequent steps: the parser builds the syntactic structure, semantic analysis resolves names and types, and then control-flow, data-flow, and abstract interpretation techniques support rules that detect bugs and security risks. Tokens also help tools pinpoint the location of warnings in IDEs, builds, and CI.

## 1. Where does the lexer sit in the analysis pipeline?

~~~mermaid
flowchart TD
    A["Java source file: character stream"] --> B["Input handling and Java character rules"]
    B --> C["Lexer: token recognition"]
    C --> D["Token stream + source locations"]
    D --> E["Parser: syntactic analysis"]
    E --> F["AST and program structure"]
    F --> G["Name/type resolution, control/data flow"]
    G --> H["Static analysis rules"]
    H --> I["Findings / diagnostic warnings"]
~~~

Example:

~~~java
int score = 75;
if (score >= 60) {
    System.out.println("PASS");
}
~~~

A human reads this snippet and understands that the variable `score` is assigned `75`, and then the program checks the score. The lexer performs a narrower task: it identifies `int` as a keyword, `score` as an identifier, `=` as an operator, `75` as an integer literal, `;` as a separator, and so on. It does not yet decide whether the condition `score >= 60` is true or false.

**Distinguishing four concepts:**

| Concept | Meaning | Example |
| --- | --- | --- |
| **Character** | Input unit used to form source code text | `i`, `n`, `t`, space, `>` |
| **Lexeme** | Specific sequence of characters matching a lexical pattern | `score`, `>=`, `75` |
| **Token** | Categorized unit for the parser to process; typically carries kind, lexeme, and location | `IDENTIFIER("score")` |
| **AST** (*abstract syntax tree*) | Syntactic representation structure after the parser combines tokens | Comparison node `>=` with two operands `score` and `60` |

In compiler documentation and APIs, the word "token" is sometimes used to refer only to the token kind, whereas a token object includes both the kind and additional metadata. When reading tool documentation, distinguish the token **kind** (`IDENTIFIER`) from its **concrete text** (`score`).

## 2. Scanning character by character to produce a token stream

Take the first line alone:

~~~java
int score = 75;
~~~

The characters of the line are split into lexemes in order:

~~~text
i n t _ s c o r e _ = _ 7 5 ;
|___|   |_______|   |   |___| |
 int      score     =     75  ;
~~~

The `_` mark in the diagram represents **a single space** for readability, not a character present in the Java code.

Illustrative result:

| Order | Lexeme | Token kind | Start position (line:column) |
| ---: | --- | --- | --- |
| 1 | `int` | KEYWORD | 1:1 |
| 2 | `score` | IDENTIFIER | 1:5 |
| 3 | `=` | OPERATOR | 1:11 |
| 4 | `75` | INTEGER_LITERAL | 1:13 |
| 5 | `;` | SEPARATOR | 1:15 |

The positions above use **1-based** line and column numbering; a specific API's convention may be 0-based. Whitespace between lexemes does not appear in a typical token stream, but it still affects positions.

A hypothetical token object might be represented as follows:

~~~json
{
  "kind": "IDENTIFIER",
  "lexeme": "score",
  "line": 1,
  "column": 5,
  "startOffset": 4
}
~~~

This is an **illustrative format**, not a standard Java structure. `startOffset` here is 0-based. Real tools may add an end position, file name, decoded literal value, or index into the source buffer.

### Scanning step on a conditional line

With:

~~~java
if (score >= 60) {
~~~

A typical lexer recognizes in sequence:

~~~text
KEYWORD(if)
SEPARATOR(()
IDENTIFIER(score)
OPERATOR(>=)
INTEGER_LITERAL(60)
SEPARATOR())
SEPARATOR({)
~~~

Notice that the two characters `>` and `=` become **one operator token** `>=`. If the lexer split them into two tokens `>` and `=` in this context, the parser would see a different structure and could report a syntax error.

Moving to the line:

~~~java
System.out.println("PASS");
~~~

The token stream is:

~~~text
IDENTIFIER(System), SEPARATOR(.), IDENTIFIER(out),
SEPARATOR(.), IDENTIFIER(println), SEPARATOR((),
STRING_LITERAL("PASS"), SEPARATOR()), SEPARATOR(;)
~~~

The lexer does not yet know whether `System` is a class name, `out` is a field, or `println` is a method. That is the job of the parser and name/type resolution. It only provides enough information for later stages to construct member-access and invocation expressions.

## 3. Common token groups in Java

| Group | Examples | Notes |
| --- | --- | --- |
| **Keywords** | `class`, `if`, `else`, `return`, `int`, `new` | Carry syntactic roles defined by the language. |
| **Identifiers** | `score`, `count`, `calculateTotal` | Names chosen by the programmer for variables, types, methods, packages, etc. |
| **Numeric literals** | `75`, `0xFF`, `3.14`, `2.5e-3` | Formatting rules, digit separators, and suffixes depend on the numeric kind. |
| **Character/string literals** | `'A'`, `"PASS"`, `"hello\nworld"` | The entire literal is typically recognized as a single unit. |
| **Other literals** | `true`, `false`, `null` | In Java's lexical classification, these are literals, not regular keywords. |
| **Operators** | `+`, `-`, `=`, `==`, `>=`, `&&`, `->` | Many operators consist of multiple characters. |
| **Separators** | `(`, `)`, `{`, `}`, `;`, `,`, `.`, `[`, `]` | Help define boundaries of lists, blocks, and expressions. |

**Whitespace and comments** are usually not turned into syntactic tokens for the parser. However, the lexer or an IDE-supporting tool layer may **retain** them as *trivia*, hidden tokens, or attached data to support code formatting, comment checking, refactoring, and source text preservation.

Note on Java versions: some words such as `var` and `record` have restricted roles or depend on context and language version. Therefore, an analyzer cannot always assign full syntactic meaning using a single rule like "this string is a keyword"; the parser and language mode must also participate in the decision.

## 4. How does a lexer recognize token boundaries?

A practical lexer typically uses rules equivalent to **lexical patterns**, state machines, or transition tables. Scanning from left to right, it inspects which token kinds the current character can start, continues reading up to the appropriate boundary, and then moves on to the next token.

A conceptual algorithm:

~~~text
While not at end of source:
    if whitespace:
        skip or store as trivia, update position
    else if starts a comment:
        read the entire comment according to language rules
    else if starts a string/character literal:
        read until a valid closing quote, handling escapes
    else if starts an identifier:
        read all valid identifier characters
        classify as keyword / identifier / restricted form
    else if starts a numeric literal:
        read numeric literal according to lexical grammar
    else if starts an operator or separator:
        recognize matching token, preferring the longest valid sequence
    else:
        report lexical error or produce an error token for recovery
~~~

The snippet above is **pseudocode for learning**, not a complete Java lexer. For example, Java numeric literal rules have many cases: decimal, hexadecimal, binary, underscores, exponents, and type suffixes; classifying `.` also depends on the following character.

### The longest-match rule (*maximal munch*)

Many lexers prefer the **longest valid token** starting at the current scan position. For example:

~~~java
boolean ok = total >= 10 && enabled;
~~~

The sequences `>=` and `&&` are each recognized as a single operator token, rather than `>` followed by `=`, or `&` followed by `&`.

"Longest" must not be misunderstood as merging all adjacent characters into one token. In `total >= 10`, whitespace and the validity of each pattern separate the lexemes. If two token types match the same length, the lexer needs precedence rules or context-dependent handling.

In modern Java grammar, sequences like `>>` can appear in nested type argument syntax, while the bit-shift operator also uses `>>`. The analyzer must handle the interaction between scanning and syntactic context; do not infer from seeing two `>` characters in text that a bit-shift operation is definitely present.

### Strings must be recognized before mistaking content for comments

Example:

~~~java
String url = "https://example.com/a//b";
String marker = "/* not a comment */";
// This line is actually a comment.
int count = 1; /* This is also a comment. */
~~~

Both `"https://example.com/a//b"` and `"/* not a comment */"` are **complete string literals**. The `//` or `/*` inside a string do not open a comment. Conversely, the part after `//` on the comment line and the part between `/* ... */` are genuinely comment content, so they do not become statements, operators, or identifiers for the parser.

This is why naively using a regular expression to strip everything starting with `//` often breaks source code: the program may contain those characters inside literals. The lexer must track state: whether it is currently in code, a string, a character literal, or a comment.

### Quotes and escapes

In Java:

~~~java
String text = "He said: \"Hello\"";
char newline = '\n';
~~~

The lexer must know that `\"` is an **escaped** quote that does not end the string, and that `'\n'` is a character literal. Depending on the implementation, the token may store the raw lexeme (`"He said: \"Hello\""`) and/or the decoded value. The parser must not mistake a `;` inside a literal for a statement terminator.

Features such as *text blocks* (multi-line strings) require lexical rules corresponding to the configured Java version.

### Unicode and valid characters

Java allows many Unicode characters in identifiers, for example:

~~~java
int sốLượng = 3;
~~~

Therefore, a Java lexer cannot treat only `a-z` and `A-Z` as valid letters. In addition, Java has a **Unicode escape** translation step during input reading before token recognition. For instance, the character `i` can be written with the escape `\u0069` in the source file and processed according to language rules. This differs from the `\n` escape inside a string literal. Building a spec-compliant Java analyzer requires following the character-processing order and specification version, rather than treating Unicode as arbitrary text substitution.

## 5. What does the lexer do with errors?

A lexical error occurs when no valid token can be formed under the active input rules. For example, the following line has an unclosed string literal:

~~~java
String message = "Hello;
~~~

A lexer can detect that no valid closing quote is found and report an error at the start of the literal or where the problem is detected. A compiler or IDE may attempt **error recovery** to keep analyzing subsequent code; how it reports and marks the position depends on the implementation.

Not all Java code that fails to compile is a lexer error. Compare:

| Code snippet | Can the lexer produce a token stream? | Primary place where error is detected |
| --- | --- | --- |
| `int count = 1;` | Yes | No error in this example. |
| `int count = ;` | Yes: `int`, `count`, `=`, `;` | **Parser**: missing expression after `=`. |
| `int count = "one";` | Yes | **Type analysis**: assigning a string to an `int` variable. |
| `String s = "hello;` | Cannot form a valid string literal | **Lexer**: unclosed literal (may trigger downstream parser errors). |
| `String name = null; name.length();` | Yes | Potentially a **data-flow analysis rule**: calling a method on a `null` reference. |

This boundary is very important when reading tool output: from a single warning line, you cannot assume the error occurred during token scanning. Warnings about `null`, security risks, or data paths usually require a much deeper model.

## 6. How do tokens help Java static analysis and tooling?

A token stream provides **structured input with exact positions** for downstream components:

1. **The parser builds an AST:** combining tokens `if`, `(`, conditional expression, `)`, and block to create a conditional statement node; the AST then serves as the basis for syntactic rules and subsequent models.
2. **Formatting and style rules:** some checks involving parentheses, operator usage, literal formatting, or comments can use tokens and trivia directly.
3. **IDEs and developer tools:** syntax highlighting distinguishes token categories; navigation, renaming, and quick fixes usually also require an AST and symbol table to avoid mistakenly renaming identically named strings.
4. **Warnings with source coordinates:** line, column, and offset positions are propagated through stages to highlight the exact error site; even when a tool detects a bug in a deeper model, it still needs to map back to source.
5. **Security analysis:** the lexer helps separate code from literals; data-flow rules can then track untrusted input to sinks such as SQL statements or system commands.

For example, with:

~~~java
String sql = "SELECT * FROM users WHERE id = " + requestId;
~~~

The lexer knows the lexemes `String`, `sql`, `=`, the SQL string literal, `+`, `requestId`, and `;`. **From tokens alone**, it does not yet know whether `requestId` comes from HTTP or whether the resulting string is actually passed into a SQL execution API. To determine SQL injection risk, the tool also needs name/type resolution, data-flow tracking, and appropriate source–sink rules.

Similarly, analysis on Java **bytecode** does not run a source-text lexer in this manner. The tool reads the binary structure of `.class` files (such as the constant pool, method definitions, and bytecode instructions) and constructs appropriate representations. Both approaches can converge on building control-flow models, data-flow models, and findings, but **the input ingestion path is different**.

## 7. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Tokens are words separated by spaces." | Tokens are recognized by language rules: `>=` is one token, parentheses and `;` are separate tokens, and whitespace may just be trivia. |
| "The lexer understands the logic of an `if` condition." | The lexer recognizes tokens; the parser builds structure; later analyses provide the basis for reasoning about values and execution paths. |
| "Every `//` starts a comment." | A `//` inside a string literal remains string content. |
| "Code with valid tokens is definitely valid." | Syntax, types, and semantics can still fail after token scanning succeeds. |
| "A lexer alone is enough to detect SQL injection." | Evidence of data source, propagation, and sensitive usage site is needed; many issues span multiple methods. |
| "Bytecode analysis tools must run a Java lexer first." | A `.class` reader processes a binary format; a text lexer is for source-code input. |

## 8. Practice reading tokens and self-check

### Exercise 1: identifying boundaries

Given the source code:

~~~java
int total = price + tax;
boolean eligible = total >= 100;
~~~

**Task:** list the tokens on the second line.

**Answer:**

~~~text
KEYWORD(boolean)
IDENTIFIER(eligible)
OPERATOR(=)
IDENTIFIER(total)
OPERATOR(>=)
INTEGER_LITERAL(100)
SEPARATOR(;)
~~~

Explanation: `>=` is a two-character operator; `100` is an integer literal; whitespace does not enter the regular syntactic token list.

### Exercise 2: distinguishing comments and strings

Given the source code:

~~~java
String raw = "a/*b*/c"; // Keep input string as-is
~~~

**Question:** is `/*b*/` skipped by the lexer as a comment?

**Answer:** No. It is inside the literal `"a/*b*/c"`; only the part after `//` outside the string is a line comment.

### Exercise 3: classifying errors

Given three snippets:

~~~java
int x = ;
int y = "42";
String z = null;
System.out.println(z.length());
~~~

**Question:** which category does each issue belong to?

**Answer:** (1) `int x = ;` consists of valid tokens but is syntactically invalid where the parser expects an expression. (2) `int y = "42";` is syntactically well-formed, but has a type error. (3) `z.length()` can throw `NullPointerException`; this is an issue detected by value/data-flow analysis tools, while the lexer simply produces normal tokens.

### Exercise 4: knowing the limits of a lexer

**Question:** the lexer sees that `input` is an `IDENTIFIER` concatenated into a SQL string. Does it have enough basis to report SQL injection with certainty?

**Answer:** Not yet. The lexer has not determined which declaration `input` points to, where the value originates, or where the string is executed. That information belongs to later analysis stages; a quality finding must link the corresponding evidence.

## 9. Takeaways before moving to syntactic models

The lexer is the layer that transforms **characters → lexemes → tokens**, determining lexical boundaries and kinds while providing source positions for the parser and diagnostics. It handles tricky details such as comments, literals, escapes, Unicode, and multi-character operators. The **parser** uses tokens to recognize structure; **semantic analysis and static analysis** continue clarifying meaning, data state, and risks.

When encountering a Java warning, ask yourself: *Has the tool only matched a token pattern, understood the AST structure, or proved a data-flow path?* The answer helps assess the strength of the evidence, the risk of false positives, and the appropriate fix.
