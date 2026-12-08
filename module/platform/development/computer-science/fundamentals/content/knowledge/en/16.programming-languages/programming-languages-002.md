# Lexical Analysis, Parsing, and Syntax Trees at a Conceptual Level

> **Chapter:** Programming Languages  
> **Course:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to how programs operate across operating systems, networks, databases, and real-world problems.

When humans see the code `2 + 3 * 4`, we immediately read it as "two plus three times four". Yet to a compiler or interpreter, the initial input is just **a sequence of characters**: `'2'`, space, `'+'`, `'3'`, `'*'`, `'4'`. To decide whether this is a meaningful expression, the system must answer in turn:

1. **Which groups of characters form lexical units?** For example, `12` is **one** integer, not two numbers `1` and `2`.
2. **Which units may appear next to each other under the language rules?** For example, `+` needs valid expressions on both sides if it is binary addition.
3. **How are components grouped together?** Multiplication usually binds tighter than addition, so `2 + 3 * 4` has the form `2 + (3 * 4)`, not `(2 + 3) * 4`.
4. **What does this valid structure mean?** If `x` is undefined, `x + 1` can be **syntactically valid yet semantically invalid** in a language requiring names to be declared.

The three central layers of this lesson are **lexical analysis** → **parsing** → **syntax trees**. We will learn the concepts, illustrate them with a small language, and see how these outputs serve subsequent semantic checking or execution steps.

After this lesson, you will be able to:

1. Distinguish **characters, source substrings (*lexemes*), tokens, and token kinds**.
2. Explain rules for recognizing identifiers, numbers, operators, keywords, delimiters, whitespace, and comments.
3. Understand the role of **longest match** (*maximal munch*) and line/column positions in error reporting.
4. Read a **context-free grammar** written in basic BNF or EBNF.
5. Distinguish a **complete parse tree / concrete syntax tree (CST)** from an **abstract syntax tree (AST)**.
6. Manually construct trees for expressions with **operator precedence, associativity, and parentheses**.
7. Trace a token-driven **recursive-descent parser**.
8. Identify lexical errors, syntax errors, semantic errors, and runtime errors across different stages.
9. Connect these concepts to compilers, interpreters, code analysis tools, query languages, and safe input-processor design.

## 1. The Big Picture: From Source Text to a Structured Program

Suppose we design a teaching language that supports declaring integer variables with `let`, using `+`, `-`, `*`, and parentheses. Input:

~~~text
let x = 4;
let total = 2 + 3 * (x + 1);
~~~

A processing pipeline can be illustrated as:

~~~text
SOURCE TEXT
   "let x = 4; let total = 2 + 3 * (x + 1);"
                      |
                      v
        LEXICAL ANALYSIS (lexer/scanner)
                      |
                      v
    LET IDENT EQUAL INT SEMI LET IDENT EQUAL
    INT PLUS INT STAR LPAREN IDENT PLUS INT RPAREN SEMI EOF
                      |
                      v
             PARSING (parser)
                      |
                      v
           SYNTAX TREE (parse tree / AST)
                      |
                      v
         SEMANTIC CHECKS (if present)
         - has name x been declared?
         - are operations well-typed?
                      |
                      v
       EXECUTION OR COMPILATION TO ANOTHER FORM
                      |
                      v
                x = 4, total = 17
~~~

Splitting into **stages** gives each step a clear contract:

| Stage | Input | Output | Primary Question |
|---|---|---|---|
| Source reading | Bytes or decoded characters | Character stream | What encoding does the source use? |
| Lexer | Character stream | Token sequence | Which lexical units appear? |
| Parser | Token sequence | Tree structure | Does the token stream conform to the grammar? |
| Semantic checking | Tree + declaration environment | Annotated tree or errors | Are names, types, and scope rules valid? |
| Interpreter/compiler | Tree or intermediate representation | Result or target code | How is the program evaluated or transformed? |

Not every language or tool is organized into five strictly separate modules. A parser may integrate lexical analysis; a compiler may run multiple passes over an AST or intermediate representation. This table is a **conceptual model** for separating responsibilities, not a mandatory architectural standard.

## 2. Characters, Lexemes, and Tokens: Three Distinct Levels

Consider the source:

~~~text
let count = 123 + value;
~~~

**Characters** are individual units in the source string: `l`, `e`, `t`, space, `c`, etc.

A **lexeme** is a slice of original text recognized as a single unit, such as:

- `let`
- `count`
- `=`
- `123`
- `+`
- `value`
- `;`

A **token** is the abstract unit that the lexer provides to the parser. A token typically carries a **kind/type**, the **lexeme** or converted value, and its **source position**.

| Lexeme | Example token kind | Value/meaning |
|---|---|---|
| `let` | `LET` | Declaration keyword |
| `count` | `IDENT` | Identifier name |
| `=` | `EQUAL` | Assignment symbol in statement |
| `123` | `INT` | Integer value 123 |
| `+` | `PLUS` | Addition operator |
| `value` | `IDENT` | Identifier name |
| `;` | `SEMI` | Statement terminator |

**Do not confuse the two pieces of information:** token kind `INT` only indicates the **category** "this is an integer", while the lexeme `"123"` or numeric value 123 tells **which number it is**. Both `123` and `456` share kind `INT`, yet carry different values.

### 2.1. Why Doesn't the Lexer Return "Meaningful Code" Directly?

Lexical analysis usually does not know whether `count` is declared, what type `value` has, or whether an addition is type-valid. The lexer only identifies **symbolic units** according to lexical rules.

For instance, `let total = unknown + 1;` can be split into completely valid tokens. Only at the **semantic or execution** stage do we discover that `unknown` is undefined under the chosen language rules.

### 2.2. Source Positions and Character Spans

Information about **line, column, and character offset** helps pinpoint errors:

~~~text
let result = 2 + * 3;
                 ^
Parser: expected an expression after '+', but encountered '*'
~~~

A practical lexer in real tooling often stores both the **start position** and **end position** of a token, commonly as a **half-open interval** `[start, end)`. For example, a 3-character token starting at offset 5 has span `[5,8)`.

At an advanced level, one must distinguish offsets by **UTF-8 bytes**, **Unicode code points**, **UTF-16 code units**, and **visual display columns** (tabs, emoji, combining characters). They are not always equal. This lesson uses a simple convention: line/column counted by Python characters in decoded text, where newline `\n` starts a new line.

## 3. Lexical Rules: Names, Numbers, Keywords, Operators

Every language defines a **token set** and rules to recognize them. For this lesson's teaching language, we choose:

| Kind | Lexeme pattern | Examples |
|---|---|---|
| `LET` | Exact string `let` | `let` |
| `IDENT` | ASCII letter or `_` first, then letters/digits/`_` | `x`, `count2`, `_temp` |
| `INT` | One or more ASCII digits `0`–`9` | `0`, `42`, `007` |
| `EQUAL` | `=` | `=` |
| `PLUS` | `+` | `+` |
| `MINUS` | `-` | `-` |
| `STAR` | `*` | `*` |
| `LPAREN`, `RPAREN` | `(`, `)` | `(x)` |
| `SEMI` | `;` | `;` |
| `EOF` | End-of-file token added by the lexer | No corresponding source characters |

**Intentional scope:** identifiers use ASCII only; the lesson does not implement Unicode identifiers, floating-point numbers, string literals, `==` comparison, division, conditionals, or user-defined functions. This is a choice to keep the principles clear, **not** a claim that real programming languages only support these tokens.

### 3.1. Single-Character and Multi-Character Tokens

Recognizing a single `+` character is straightforward. For multi-character operators such as `>=`, `==`, and `+=` in other languages, the lexer must decide **how many characters belong to one token**.

For example, in a language with both `>` and `>=`, the source `a >= b` must be tokenized as:

~~~text
IDENT("a") GE(">=") IDENT("b")
~~~

rather than `GT(">")` followed by `EQUAL("=")`, if the language defines `>=` as its own operator.

### 3.2. Longest-Match Rule (*Maximal Munch*)

A common rule is that when multiple valid tokens begin at the same position, pick the **longest lexeme** allowed by the language rules, then break ties using rule priority.

For example, with keyword `let` and identifiers:

~~~text
let      → LET("let")
letter   → IDENT("letter")
let2     → IDENT("let2")
~~~

We should not split `letter` into `LET("let")` and `IDENT("ter")`: the identifier rule accepts the longer sequence `letter`. Only after scanning the complete identifier does the lexer check whether the **entire lexeme** equals a reserved keyword.

**Note:** maximal munch is a common design convention, not a universal law for every language. Some languages use context or specialized rules to split symbols.

### 3.3. Keywords vs. Identifiers

`let` is a **reserved keyword** in this language: it cannot be used as a variable name. `Let` or `LET` is an identifier because we chose **case-sensitive** rules.

Another language may use **contextual keywords**: the same lexeme acts as a keyword in one syntactic position and as an identifier in another. In that case, the lexer and parser must coordinate further.

### 3.4. Minus Sign and Negative Numbers

In our illustrative language, `-12` is tokenized as:

~~~text
MINUS("-") INT("12")
~~~

Not as a single `INT("-12")` token. The **parser** later groups it into a **unary negation** expression. This design clarifies why `1-2` is binary subtraction while `-2` is unary minus.

Another lexer might recognize negative literals directly under different rules. When designing a language, this choice affects how `1-2`, `x*-3`, and whitespace are parsed; you cannot arbitrarily change the rules between lexer and parser.

## 4. Whitespace, Comments, and Lexical Errors

In our example language:

- Spaces, tabs, and newlines **separate tokens without producing syntactically significant tokens**.
- Comments start with `#` and run until before the newline character.
- The lexer skips whitespace and comments when producing the token stream for the parser.

Two inputs:

~~~text
let x = 3 + 4;
~~~

and:

~~~text
# A simple calculation
let    x = 3
  + 4;      # continues the same expression
~~~

produce the same meaningful token stream in **this lesson's language**, because newlines do not terminate statements; `;` ends a statement.

### 4.1. When Does Whitespace Matter?

Not every language ignores all newlines or indentation. In Python, **indentation** participates in defining blocks; in some languages, newlines can terminate statements. Consequently, a lexer may emit tokens such as `NEWLINE`, `INDENT`, `DEDENT`, or the parser may handle whitespace.

Moreover, removing whitespace **between two identifiers** without preserving lexical boundaries turns `a b` into `ab`: token separation itself changes. "Ignoring whitespace" means ignoring it **after using it to find boundaries**, not gluing all text together.

### 4.2. Lexical Errors

If the lexer is not designed to recognize `@`, the source:

~~~text
let x = 3 @ 4;
~~~

causes a **lexical error** at `@`: no token rule matches. By contrast, `let x = 3 + * 4;` uses only known tokens, so lexing succeeds; the **parser** then detects the invalid structural sequence.

### 4.3. What Else Must a Lexer Decide?

A real-world design usually clarifies:

1. **Character encoding:** UTF-8, Unicode normalization, invalid characters.
2. **Literals:** numeric bases, scientific notation floats, string escapes.
3. **Comments:** single-line or multi-line, whether nested.
4. **Delimiters:** whether whitespace is significant.
5. **Error reporting:** stop immediately or attempt recovery.
6. **Resource limits:** token length, source file size.

Avoid writing a hasty regular expression and assuming it accurately describes the full lexical syntax of an industrial language.

## 5. From Token Sequence to Grammar

The lexer tells **what the symbols are**; the parser tells **whether those symbols form a valid structure**. Structural rules are described by a **grammar**.

In a **context-free grammar (CFG)**, a production rule has the form:

\[
A\longrightarrow\alpha,
\]

where \(A\) is a **nonterminal**, and \(\alpha\) is a sequence of terminals or nonterminals, possibly empty if the grammar allows it.

Example:

~~~text
Expression → Number
Expression → "(" Expression ")"
~~~

`Expression` is a nonterminal; `Number`, `"("`, `")"` are symbols the parser receives from the lexer. This grammar generates `7`, `(7)`, `((7))`, though not addition yet.

### 5.1. BNF and EBNF

**BNF** writes production rules using symbols like `::=` and `|`; **EBNF** typically adds shorthand notations such as:

- `{ X }`: repeat X **0 or more times**.
- `[ X ]`: X is **optional**, appearing 0 or 1 time.
- `( A | B )`: choose one of the alternatives.

For example:

~~~ebnf
expression = term, { ("+" | "-"), term } ;
~~~

means **one term** followed by **0 or more** pairs of "plus/minus + one term". The trailing `;` here is the **EBNF rule-termination punctuation** in this notation, not the semicolon token of our teaching language.

**Warning:** there is no single EBNF variant used across all textbooks and tools. In this lesson, quotes `"` wrap **literal** tokens, and curly braces denote **EBNF repetition**, not braces appearing in source code.

## 6. Complete Grammar for the Mini Language

We define a small language consisting only of `let` variable declarations, integers, addition/subtraction/multiplication, unary negation, and parentheses.

~~~ebnf
program      = { statement }, EOF ;
statement    = "let", IDENT, "=", expression, ";" ;
expression   = term, { ("+" | "-"), term } ;
term         = unary, { "*", unary } ;
unary        = "-", unary | primary ;
primary      = INT | IDENT | "(", expression, ")" ;
~~~

Under these conventions:

- `"let"`, `"="`, `";"`, `"+"`, `"-"`, `"*"`, `"("`, `")"` are **terminals**, corresponding in implementation to tokens `LET`, `EQUAL`, `SEMI`, etc.
- `INT`, `IDENT` are **token kinds** supplied by the lexer.
- `program`, `statement`, `expression`, `term`, `unary`, `primary` are **nonterminals**.
- `EOF` is the end-of-token-stream marker added by the lexer; it is not a typed lexeme.

### 6.1. Reading the Grammar Step by Step

A `program` consists of **zero or more** `statement`s, followed by `EOF`. Each `statement` has the form:

~~~text
let <variable name> = <expression> ;
~~~

An `expression` consists of `term`s joined by `+` or `-`.

A `term` consists of `unary` elements joined by `*`.

A `unary` is a `-` placed before another `unary`, or a `primary`.

A `primary` is an integer, a variable name, or an expression enclosed in parentheses.

### 6.2. Valid and Invalid Examples

| Source code | Syntactic result under the grammar |
|---|---|
| `let x = 4;` | Valid |
| `let y = x + 2 * 3;` | Syntactically valid; x must be checked semantically |
| `let y = -(x + 2);` | Valid |
| `let x = - - 3;` | Valid: nested negation |
| `let x = (2 + 3) * 4;` | Valid |
| `let x = 2 + ;` | Invalid: missing operand after `+` |
| `x = 2;` | Invalid: `statement` must start with `let` |
| `let = 3;` | Invalid: missing `IDENT` |
| `let x = 2` | Invalid: missing `;` |
| `let x = 2 / 3;` | Invalid in this language: no `/` token exists |
| `let x = 3; let y = x * 2;` | Valid |

In this table, **"syntactically valid" does not guarantee successful execution**. For instance, `let y = unknown + 1;` has a valid statement shape, yet the semantic environment may reject `unknown`.

## 7. Complete Parse Tree (*Parse Tree*)

The parser uses grammar rules to determine whether a token stream can be **derived from the start symbol**. If so, we can represent that derivation as a **parse tree**.

Consider `2 + 3 * 4`, assuming `expression` is the start symbol for expression parsing:

~~~text
expression
├── term
│   └── unary
│       └── primary
│           └── INT("2")
├── "+"
└── term
    ├── unary
    │   └── primary
    │       └── INT("3")
    ├── "*"
    └── unary
        └── primary
            └── INT("4")
~~~

The diagram shows the **expanded nonterminals** along with the key terminals. In a full parse tree strictly matching an implemented EBNF variant, **repetition nodes**, empty productions, and span metadata may also appear; exact rendering depends on the parser tool and how EBNF is lowered to CFG.

### 7.1. Leaves Are Tokens, Internal Nodes Are Structure

A parse tree typically retains fine-grained syntactic detail:

- Nonterminals `expression`, `term`, `primary`.
- Operators and delimiters.
- Terminal occurrences.
- Parentheses `(`, `)` where written.

This is useful for **editors, formatters, refactoring tools, and error messages** because they often need to preserve source formatting.

### 7.2. A Tree Represents Structure, Not Execution

At this stage, the tree represents an addition whose right operand is a multiplication. **Building the tree** does not yet evaluate the result `14`. An interpreter may **traverse the AST** to compute it; a compiler may lower the tree into another representation before generating machine code.

## 8. Abstract Syntax Tree (*AST*) and How It Differs from a Parse Tree

An **abstract syntax tree (AST)** keeps **structurally meaningful components** and usually omits intermediate nodes that existed purely to express grammar rules.

For `2 + 3 * 4`, an AST might be:

~~~text
        Binary("+")
        /         \
  Number(2)     Binary("*")
                /         \
           Number(3)    Number(4)
~~~

A compact textual representation:

~~~text
Add(
    Number(2),
    Multiply(Number(3), Number(4))
)
~~~

### 8.1. How Do a Parse Tree and an AST Differ?

| Aspect | Parse tree / CST | AST |
|---|---|---|
| Purpose | Shows structure per surface grammar | Shows semantic structure for downstream passes |
| Nonterminals `term`, `primary` | Usually present | Usually omitted if they carry no separate meaning |
| Parentheses | May be kept explicitly | Typically reflected by tree grouping, without paren nodes |
| Whitespace/comments | A *lossless* CST can keep them | Minimal ASTs usually omit them |
| Editing/formatting | Very helpful when preserving source | Needs extra metadata to preserve formatting |
| Semantic checks, optimization, execution | Usable, though often more verbose | Usually more convenient |

Do not assume "an AST always strips every comment": a tool may attach **source spans**, **comments**, **leading/trailing trivia**, or other metadata to AST nodes. The distinction lies in the **abstraction goal**, not a fixed set of fields enforced on every implementation.

### 8.2. Same AST from Different Surface Forms

Example:

~~~text
2 + 3 * 4
2+(3*4)
2  +  ( 3 * 4 )
~~~

Ignoring whitespace and parentheses that express the **same grouping**, all three can produce the same AST structure:

~~~text
Add(2, Multiply(3, 4))
~~~

Conversely, `(2 + 3) * 4` must produce a different AST:

~~~text
Multiply(Add(2, 3), 4)
~~~

**Never discard parentheses before analyzing their effect.** The lexer/parser uses parentheses to decide grouping; the AST may omit explicit paren nodes **only after** the grouping structure is established.

## 9. Ambiguous Grammars, Precedence, and Associativity

A grammar is **ambiguous** when at least one valid terminal string has **more than one parse tree** under that grammar.

Example of an overly naive expression grammar:

~~~bnf
E ::= E "+" E
    | E "*" E
    | "(" E ")"
    | INT
~~~

For `2 + 3 * 4`, two groupings exist:

~~~text
Way 1:                     Way 2:

      +                           *
     / \                         / \
    2   *                       +   4
       / \                     / \
      3   4                   2   3

Value: 2 + (3*4) = 14        Value: (2+3)*4 = 20
~~~

If the language intends `*` to have higher precedence than `+`, the parser must have a way to choose the first structure. **You cannot rely merely on character order** to infer the right structure unless the grammar encodes grouping rules.

### 9.1. Precedence

In our mini language:

| Precedence level | Construct | Example | Grouping |
|---|---|---|---|
| Highest among operators | Parentheses | `(2+3)*4` | `(2+3)*4` |
| High | Unary negation | `-2*3` | `(-2)*3` |
| Medium | Multiplication | `2+3*4` | `2+(3*4)` |
| Low | Binary addition/subtraction | `8-3+1` | `(8-3)+1` |

This is encoded through the nonterminals **`expression → term → unary → primary`**:

- `expression` combines **terms** with addition/subtraction.
- Each `term` completes all multiplications before becoming an operand of addition/subtraction.
- `unary` binds unary minus tightly to its operand.
- `primary` requires parentheses to wrap a **complete expression**.

**Note:** real languages may position unary minus relative to exponentiation or other operators using their own rules; this table is **solely the specification of our teaching language**.

### 9.2. Associativity

When addition/subtraction operators share the same precedence level, we must also define grouping:

~~~text
10 - 3 - 2
~~~

**Left-associative**:

\[
(10-3)-2=5.
\]

**Right-associative**:

\[
10-(3-2)=9.
\]

The mini language makes `+`, `-`, `*` **left-associative**, for instance:

~~~text
20 - 4 - 3  → (20 - 4) - 3
2 * 3 * 4   → (2 * 3) * 4
~~~

For non-overflowing integers, addition and multiplication are mathematically associative in value, but not every operator is. For floating-point numbers, even grouping additions can affect the result due to rounding, so the **grouping tree** still matters even when an operation is normally considered associative over ideal reals.

### 9.3. Recursive Unary Minus

The rule:

~~~ebnf
unary = "-", unary | primary ;
~~~

allows:

~~~text
-5       → Negate(Number(5))
--5      → Negate(Negate(Number(5)))
-(2+3)   → Negate(Add(Number(2), Number(3)))
~~~

Under this lesson's convention, `-2*3` groups as `(-2)*3`; unary negation does not "swallow" the multiplication operator outside `unary`.

### 9.4. Precedence Rules Are Not an Optimization Pass

A compiler must not arbitrarily rewrite `2 + 3 * 4` into `(2 + 3) * 4` for implementation convenience. The parser must build the **defined syntactic meaning** before any optimization pass performs transformations proven to preserve the corresponding semantics.

## 10. Building a Small Lexer in Python: From Characters to Tokens

To make the concepts concrete, below is a Python 3 lexer for the **exact lexical specification described**. It scans left to right, recognizes **digit sequences**, **identifiers**, or **single-character symbols**, skips whitespace and comments, and appends `EOF`.

The snippets from section 10 through section 13 are designed so they can be **concatenated in order** into an illustrative Python 3.10+ file. The lesson **does not claim to have executed the code to report results**; the `assert` statements express checkable expectations.

~~~python
from dataclasses import dataclass


class LexicalError(SyntaxError):
    pass


@dataclass(frozen=True)
class Token:
    kind: str
    lexeme: str
    line: int
    column: int


SINGLE = {
    "=": "EQUAL",
    "+": "PLUS",
    "-": "MINUS",
    "*": "STAR",
    "(": "LPAREN",
    ")": "RPAREN",
    ";": "SEMI",
}


def is_ident_start(ch: str) -> bool:
    return (
        "A" <= ch <= "Z"
        or "a" <= ch <= "z"
        or ch == "_"
    )


def is_ident_part(ch: str) -> bool:
    return is_ident_start(ch) or "0" <= ch <= "9"


def tokenize(source: str) -> list[Token]:
    tokens: list[Token] = []
    i = 0
    line = 1
    column = 1

    while i < len(source):
        ch = source[i]

        # Whitespace: in this language, it does not form tokens.
        if ch in " \t\r":
            i += 1
            column += 1
            continue
        if ch == "\n":
            i += 1
            line += 1
            column = 1
            continue

        # Comments extend up to before the newline character.
        if ch == "#":
            while i < len(source) and source[i] != "\n":
                i += 1
                column += 1
            continue

        start = i
        start_column = column

        if "0" <= ch <= "9":
            while i < len(source) and "0" <= source[i] <= "9":
                i += 1
                column += 1
            tokens.append(
                Token("INT", source[start:i], line, start_column)
            )
            continue

        if is_ident_start(ch):
            while i < len(source) and is_ident_part(source[i]):
                i += 1
                column += 1
            word = source[start:i]
            kind = "LET" if word == "let" else "IDENT"
            tokens.append(Token(kind, word, line, start_column))
            continue

        if ch in SINGLE:
            tokens.append(
                Token(SINGLE[ch], ch, line, start_column)
            )
            i += 1
            column += 1
            continue

        raise LexicalError(
            f"Unknown character {ch!r} at {line}:{column}"
        )

    tokens.append(Token("EOF", "", line, column))
    return tokens
~~~

### 10.1. Tracing an Example

~~~python
sample = "let letter = -12 + 3; # comment"
tokens = tokenize(sample)

assert [(t.kind, t.lexeme) for t in tokens] == [
    ("LET", "let"),
    ("IDENT", "letter"),
    ("EQUAL", "="),
    ("MINUS", "-"),
    ("INT", "12"),
    ("PLUS", "+"),
    ("INT", "3"),
    ("SEMI", ";"),
    ("EOF", ""),
]
~~~

Notable points:

1. `let` is recognized as `LET`.
2. `letter` is recognized **in full** as `IDENT`, not split at the keyword.
3. `-12` is separated into `MINUS` and `INT`.
4. Content after `#` produces no tokens.
5. `EOF` marks the **end of source**, letting the parser know when to stop.

### 10.2. Intentional Limitations of This Lexer

- The lexer supports ASCII letters only for identifiers, not Unicode identifiers.
- It accepts only decimal integers made of ASCII digits, with no floats, `0x`, underscores in literals, or type suffixes.
- Source `007` is scanned as `INT("007")`, and converting to `int` yields **7** per Python; our mini language allows this notation.
- Source `12abc` splits into `INT("12")`, `IDENT("abc")` and will typically be rejected by the parser depending on position; we **have not** added a lexer rule forbidding digits adjacent to letters.
- Tab increments column by **one character unit**, not visual tab width; `\r\n` skips `\r` and handles `\n`.
- The lexer fails on the first unrecognized character rather than collecting multiple lexical errors in one pass.

These points are part of the **illustrative implementation spec**, not to be confused with mandatory behavior of Python or industrial compilers.

## 11. Defining the AST with Structured Node Types

We use `dataclass` classes to model meaningful components:

- `IntLiteral`: an integer.
- `Identifier`: a reference to a variable name.
- `Negate`: negation of an expression.
- `Binary`: a binary operation with two child expressions.
- `Let`: a variable declaration statement.
- `Program`: an ordered tuple of statements.

~~~python
@dataclass(frozen=True)
class IntLiteral:
    value: int


@dataclass(frozen=True)
class Identifier:
    name: str


@dataclass(frozen=True)
class Negate:
    operand: "Expr"


@dataclass(frozen=True)
class Binary:
    operator: str
    left: "Expr"
    right: "Expr"


Expr = IntLiteral | Identifier | Negate | Binary


@dataclass(frozen=True)
class Let:
    name: str
    expression: Expr


@dataclass(frozen=True)
class Program:
    statements: tuple[Let, ...]
~~~

These types **do not store parenthesis or `;` tokens** because once grouping and statement boundaries are established, we do not need those symbols to compute results. However, they **do not automatically enforce every AST invariant** if someone constructs a `Binary` directly with an arbitrary operator; the parser is a path that constructs ASTs constrained by the grammar.

### 11.1. An Expression Represented as Objects

~~~python
example_ast = Binary(
    "+",
    IntLiteral(2),
    Binary("*", IntLiteral(3), IntLiteral(4)),
)
~~~

This is a data structure, **not a source string**. We can traverse the tree to check properties, evaluate values, transform it, or generate code. The AST is the **bridge** between human-written text and a machine-friendly structured program form.

### 11.2. How Does an AST Differ from an Arbitrary Data Tree?

In storage, an AST is also a **tree of nodes and edges**, but each node kind has **specific syntactic meaning**:

- `Binary("+", L, R)` has exactly **two** child expressions.
- `Negate(E)` has exactly **one** child expression.
- `Let(name,E)` binds a **declared name** to a **value-producing expression**.

These structural constraints spare downstream passes from guessing whether `(`, `)`, operators, and operands form valid syntax.

## 12. Recursive-Descent Parser: One Function per Nonterminal

**Recursive descent** implements a parser using functions corresponding to each nonterminal. With the mini grammar organized by precedence levels, the parser can inspect the **current token** to decide the next step.

~~~python
class ParseError(SyntaxError):
    pass


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.position = 0

    def current(self) -> Token:
        return self.tokens[self.position]

    def take(self, expected: str) -> Token:
        token = self.current()
        if token.kind != expected:
            raise ParseError(
                f"Expected {expected}, got {token.kind} "
                f"at {token.line}:{token.column}"
            )
        self.position += 1
        return token

    def parse_program(self) -> Program:
        statements = []
        while self.current().kind != "EOF":
            statements.append(self.parse_statement())
        self.take("EOF")
        return Program(tuple(statements))

    def parse_statement(self) -> Let:
        self.take("LET")
        name = self.take("IDENT").lexeme
        self.take("EQUAL")
        expression = self.parse_expression()
        self.take("SEMI")
        return Let(name, expression)

    def parse_expression(self) -> Expr:
        node = self.parse_term()
        while self.current().kind in ("PLUS", "MINUS"):
            operator = self.current().lexeme
            self.position += 1
            right = self.parse_term()
            node = Binary(operator, node, right)
        return node

    def parse_term(self) -> Expr:
        node = self.parse_unary()
        while self.current().kind == "STAR":
            self.take("STAR")
            right = self.parse_unary()
            node = Binary("*", node, right)
        return node

    def parse_unary(self) -> Expr:
        if self.current().kind == "MINUS":
            self.take("MINUS")
            return Negate(self.parse_unary())
        return self.parse_primary()

    def parse_primary(self) -> Expr:
        token = self.current()

        if token.kind == "INT":
            self.take("INT")
            return IntLiteral(int(token.lexeme))

        if token.kind == "IDENT":
            self.take("IDENT")
            return Identifier(token.lexeme)

        if token.kind == "LPAREN":
            self.take("LPAREN")
            node = self.parse_expression()
            self.take("RPAREN")
            return node

        raise ParseError(
            f"Expected expression, got {token.kind} "
            f"at {token.line}:{token.column}"
        )
~~~

### 12.1. How the Functions Mirror the Grammar

| Rule | Function | Implementation |
|---|---|---|
| `program = { statement } EOF` | `parse_program` | Loop until EOF |
| `statement = let IDENT = expression ;` | `parse_statement` | Sequentially `take` required tokens |
| `expression = term {(+|-) term}` | `parse_expression` | `while` loop, folding tree from the left |
| `term = unary { * unary }` | `parse_term` | `while` loop for multiplication |
| `unary = - unary \| primary` | `parse_unary` | Recursion for unary minus |
| `primary = INT \| IDENT \| (expression)` | `parse_primary` | Dispatch by leading token kind |

`take(expected)` both **checks** and **consumes a token**. If it encounters a different kind than expected, it raises `ParseError` with the current token's line and column.

### 12.2. Why Does `parse_term` Express Multiplication Precedence?

When `parse_expression` starts, it calls `parse_term()` to **finish all multiplications** first. Only after `parse_term` returns a subtree does the addition/subtraction loop combine that subtree with subsequent terms.

For `2 + 3 * 4`:

1. The first `parse_term()` returns `IntLiteral(2)`.
2. `parse_expression` sees `+`, and calls `parse_term()` for the right-hand side.
3. `parse_term` builds `Binary("*", 3, 4)`.
4. `parse_expression` builds `Binary("+", 2, Binary("*",3,4))`.

Thus **the structure of parser functions and the grammar** enforces precedence, rather than having a later pass patch an incorrect tree.

### 12.3. Why Does a `while` Loop Produce Left-Associativity?

For `10 - 3 - 2`, `parse_expression`:

~~~text
Initially:
    node = Number(10)

Sees "- 3":
    node = Binary("-", Number(10), Number(3))

Sees "- 2":
    node = Binary("-", previous node, Number(2))

Result:
          "-"
         /   \
        "-"   2
       /   \
      10    3
~~~

The AST is `(10-3)-2`, matching left-associativity. Accidentally building the tree from right to left would give a different result for subtraction.

### 12.4. Parentheses and Unary Negation

For `-(2 + 3) * 4`, the parser will:

1. See `-` in `parse_unary`: construct `Negate(...)`.
2. Inside, see `(`: parse a complete **expression** `2+3` up to `)`.
3. Return up to `parse_term`, see `*`, and combine with `4`.

Equivalent AST:

~~~text
Multiply(
    Negate(Add(Number(2), Number(3))),
    Number(4)
)
~~~

The corresponding value is **−20**, not `-(2+3*4) = -14`.

## 13. Interpreting the AST: A Minimal Interpreter

The parser built the structure; to compute results, we define the **semantics** of each node kind:

- `IntLiteral(n)`: has value n.
- `Identifier(name)`: reads the name's value from the environment.
- `Negate(expr)`: takes the arithmetic negation of the sub-expression's value.
- `Binary`: evaluates both sub-expressions and applies the operator.
- `Let(name, expr)`: binds the expression's value in the environment under a new name.

This is the **specific convention of our teaching interpreter**. It chooses to allow each name to be declared only once, execute statements sequentially, and use unbounded-precision integers following Python's `int` model.

~~~python
def evaluate(expr: Expr, environment: dict[str, int]) -> int:
    if isinstance(expr, IntLiteral):
        return expr.value

    if isinstance(expr, Identifier):
        if expr.name not in environment:
            raise NameError(f"Undefined variable: {expr.name}")
        return environment[expr.name]

    if isinstance(expr, Negate):
        return -evaluate(expr.operand, environment)

    if isinstance(expr, Binary):
        left = evaluate(expr.left, environment)
        right = evaluate(expr.right, environment)

        if expr.operator == "+":
            return left + right
        if expr.operator == "-":
            return left - right
        if expr.operator == "*":
            return left * right
        raise ValueError(f"Unknown operator: {expr.operator}")

    raise TypeError(f"Unknown expression node: {type(expr).__name__}")


def execute(program: Program) -> dict[str, int]:
    environment: dict[str, int] = {}
    for statement in program.statements:
        if statement.name in environment:
            raise NameError(f"Duplicate declaration: {statement.name}")
        value = evaluate(statement.expression, environment)
        environment[statement.name] = value
    return environment


source = """
let x = 4;
let total = 2 + 3 * (x + 1);
"""
tokens = tokenize(source)
program = Parser(tokens).parse_program()
result = execute(program)
assert result == {"x": 4, "total": 17}
~~~

### 13.1. Role of Each Layer in the Example

~~~text
source: "let total = 2 + 3 * (x + 1);"
                    |
                    v
lexer: LET IDENT EQUAL INT PLUS INT STAR LPAREN
       IDENT PLUS INT RPAREN SEMI
                    |
                    v
parser: Let("total", Binary("+", 2, Binary("*",3,...)))
                    |
                    v
evaluator: look up x, compute x+1, multiply by 3, add 2
                    |
                    v
value total = 17 (with x already bound to 4)
~~~

The parser does not need to **perform multiplication** to form `Binary("*",...)`. The evaluator does not need to **rescan text** for parentheses: the AST already encodes grouping.

### 13.2. Why Does `let y = x + 1;` Still Parse?

In the grammar, `x` is an `IDENT`, and `IDENT` is allowed as a `primary`. The parser **does not need to know** whether `x` was previously declared. Only the interpreter encounters `Identifier("x")` and checks `environment`.

Another compiler might run a **name resolution** pass before execution, detect undeclared `x`, and report a static error. Conceptually, both can use the same lexer and parser.

### 13.3. Changing Semantic Policy Without Changing the Lexer

If we want `let x = 1; let x = 2;` to mean reassigning the name, we can modify the evaluator's rule to allow overwriting. The lexer and parser still recognize the exact same tokens and structures.

If we want to support a **new syntax**, such as `x = x + 1;` without `let`, we must add a **statement grammar rule** and corresponding AST handling. These are two different kinds of changes: **changing semantics** for an existing construct, versus **extending syntax**.

## 14. Three Common Error Categories: Lexical, Syntactic, and Semantic

A "SyntaxError" message in a real programming language may cover multiple errors near the lexer/parser boundary. When studying structure, we intentionally classify by **detection layer**.

| Illustrative source | Error | Primary detection layer | Why |
|---|---|---|---|
| `let x = 2 @ 3;` | Lexical | Lexer | Character `@` is not defined as a token |
| `let x = 2 + ;` | Syntactic | Parser | After `+` there must be a `term` |
| `let x = (2 + 3;` | Syntactic | Parser | Missing `)` |
| `let = 3;` | Syntactic | Parser | Missing `IDENT` name |
| `let x = 2; let x = 3;` | Semantic | Name analysis or evaluator | Lesson policy forbids duplicate declarations |
| `let y = x + 1;` | Semantic | Name analysis or evaluator | Name `x` is undefined |
| `let x = 2 * 3;` | Valid | Respective layers | Has defined tokens, structure, and meaning |

### 14.1. Lexical Error: Unrecognized Lexeme

For example, `@` has no token rule in our mini lexer. The lexer can stop and report:

~~~text
LexicalError: Unknown character '@' at 1:11
~~~

If we extend the language to include an `@` operator, we must update the **token set**, then update the **grammar** and **semantics** accordingly. Letting the lexer recognize `@` without giving the parser a rule using that token merely shifts the failure from lexical to syntactic rather than creating a valid operator.

### 14.2. Syntax Error: Valid Tokens, Invalid Structure

With:

~~~text
let x = 2 + ;
~~~

the lexer returns completely valid tokens. Yet after `+`, `parse_expression` calls `parse_term`, leading to `parse_primary`. The current token is `SEMI`, whereas `primary` must begin with `INT`, `IDENT`, or `LPAREN`. Hence the parser detects the error.

### 14.3. Semantic Error: Valid Tree Structure, Missing Valid Meaning

~~~text
let total = missing + 1;
~~~

The AST is built successfully:

~~~text
Let(
  "total",
  Binary("+", Identifier("missing"), IntLiteral(1))
)
~~~

However, `missing` has no value in the environment. Under the interpreter in section 13, the program raises `NameError`. A compiler with static semantic analysis can report this error **before running**.

### 14.4. Runtime or Resource Errors

Even a syntactically valid program with valid variable names can still fail **at runtime**, for instance:

- Exceeding the call stack limit when deeply nested expressions are parsed or evaluated recursively.
- Running out of memory when constructing an enormous AST.
- Integer overflow in languages with fixed-width integer types (unlike the Python integer assumption here).
- Division by zero if an extended language adds division.
- I/O errors if an extended language adds file reads or network calls.

**Do not conflate layers:** the lexer recognizes characters, the parser recognizes structure, semantic analysis checks additional constraints, and the runtime bears the conditions of actual execution.

## 15. Why Can't a Grammar Express Every Language Rule?

A context-free grammar excels at describing **statement shapes** and **expression nesting**, yet some properties require extra information.

Example:

~~~text
let x = 10;
let y = x + 1;
~~~

To know whether `x` is valid in the second statement, we need to know **prior declarations**. The grammar only knows `x` is an `IDENT`; it does not carry a table of declared names.

### 15.1. Symbol Table

A compiler/interpreter can maintain a **symbol table** to store:

| Name | Example info | Role |
|---|---|---|
| `x` | Integer variable, declared | Allows lookup of `x` |
| `total` | Integer variable, declared | Prevents duplicate declarations per rules |
| `foo` | Function taking two arguments | Checks function calls |

In the mini interpreter, `environment: dict[str,int]` stores both **names** and **values**. In a real compiler, the symbol table may also hold **types**, **scope**, **mutability**, **links to declarations**, memory layout info, or other metadata.

### 15.2. Data Types and Operations

Suppose the language is extended with `STRING` and string addition. The parser can still accept:

~~~text
"abc" + 3
~~~

because the structure is "expression plus expression". Whether it is type-valid depends on semantic rules: some languages forbid it, some coerce implicitly, and some define separate string concatenation.

**Syntax decides whether parts can be combined in shape; semantics decides what that combination means and whether it is valid.**

### 15.3. Name Scope and Context Binding

In languages with functions or blocks, the same name `x` can refer to different declarations depending on **scope**. An AST often keeps `Identifier("x")` nodes; the **name resolution** pass binds each occurrence to the appropriate declaration.

Our mini language currently has only **one program-wide scope** and **disallows duplicate declarations**. That is a simplification to separate parsing from semantics; it does not represent all mechanisms of lexical scope, dynamic scope, or closures.

### 15.4. A Syntactically Valid Tree Does Not Mean Values Are Known

A compiler can build an AST for `let y = x + 1;` without knowing the concrete runtime value of `x`, yet still know `x` is declared as an integer. This enables **static name/type checking** without evaluating `y` immediately. Thus we distinguish:

- **Parsing**: building expression structure.
- **Name resolution/type checking**: determining whether the expression satisfies constraints.
- **Expression evaluation**: computing runtime values if needed.

## 16. Left Recursion and Choosing a Parser-Friendly Grammar

An expression grammar can be written as:

~~~bnf
Expression ::= Expression "+" Term
             | Term
~~~

It expresses left-associative addition in some settings, but is **unsuitable for direct implementation by naive recursive descent**:

~~~python
def parse_expression_bad():
    # Wrong idea: calls itself before consuming any token.
    left = parse_expression_bad()
    # ... hoping to see '+' later
~~~

The recursive call occurs **before consuming any token**, causing infinite recursion or stack overflow. This issue is called **left recursion**.

### 16.1. Rewriting into Iterative Form

For a left-associative addition operator, we can use:

~~~ebnf
expression = term, { "+", term } ;
~~~

Corresponding function:

~~~python
def parse_addition_conceptually():
    node = parse_term()
    while current_token_is_plus():
        consume_plus()
        right = parse_term()
        node = Binary("+", node, right)
    return node
~~~

This is **illustrative Python pseudocode**, not standalone runnable code because `parse_term`, `current_token_is_plus`, and `consume_plus` are not defined in this block. The working implementation is in `Parser.parse_expression` in section 12.

The loop both avoids direct left recursion and folds expressions with **left-associativity** by making the existing tree the left child of the new node.

### 16.2. Not Every Parser Forbids Left-Recursive Grammars

Some parsing techniques, such as the **LR** family, handle left recursion naturally. Some **packrat/PEG** variants also include mechanisms supporting left recursion by design. Therefore, the accurate statement is:

> **Direct left recursion is a problem for naive recursive descent without left-recursion handling**, not that left-recursive grammars are meaningless or unusable by all parsers.

### 16.3. Lookahead and Rule Selection

`parse_primary` only needs to inspect the current token:

- `INT`: read an integer.
- `IDENT`: read a name reference.
- `LPAREN`: read a parenthesized expression.
- Any other kind: report an error.

The starter token sets for these branches **are disjoint**, making rule selection straightforward. In a language where multiple statements begin with `IDENT` (e.g., function calls, assignments, or declarations with similar prefixes), the parser may require **multi-token lookahead, backtracking, or another parsing algorithm**.

## 17. Cost of Lexer, Parser, and AST

Let:

- \(L\) be the number of characters in the decoded source.
- \(T\) be the number of tokens produced by the lexer (including EOF if needed).
- \(N\) be the number of AST nodes created.
- \(d\) be the maximum nesting depth of expressions.

With the lexer in section 10, each character is scanned forward without backtracking over the source. Ignoring substring allocation costs, converting very long digit strings into integers, and runtime-specific allocation costs, the number of **character-scanning steps** is:

\[
\boxed{O(L).}
\]

Since each token consumes at least one source character except EOF, \(T\le L+1\). A recursive-descent parser for this unambiguous grammar, without backtracking, consumes tokens sequentially; simple structural operations can be bounded by:

\[
\boxed{O(T).}
\]

AST size is \(N=O(T)\); each operator, literal, or declaration creates a bounded number of nodes. Traversing the entire AST once to evaluate it has cost in **visited nodes** of \(O(N)\), assuming integer operations and environment lookups take constant time.

### 17.1. Recursion Stack and Deeply Nested Expressions

For an expression like:

~~~text
((((((1))))))
~~~

the parser calls `parse_expression` through `parse_primary` across many levels. A chain of negations:

~~~text
---------1
~~~

similarly creates nested calls to `parse_unary`. Stack usage grows with depth \(d\); in Python, sufficiently deep input can trigger `RecursionError`. **Linear time complexity in total input size does not mean constant stack memory.**

### 17.2. Large Integer Costs

`+` and `*` on Python arbitrary-precision integers **are not always O(1) in bit size**. If an expression builds numbers with millions of digits, literal conversion, multiplication, and storage costs can dominate token-count analysis. The \(O(T)\) bound for evaluation must be understood under a **unit-cost basic-operation model**, not a real-time guarantee for all inputs.

### 17.3. Cost Model Summary Table

| Step | Primary measure | Result in simple model | Caveats |
|---|---|---|---|
| Lexer | L characters | Forward scan: \(O(L)\) | Lexeme copying and number parsing costs |
| Parser | T tokens | \(O(T)\) | Depends on grammar/algorithm, not true of all parsers |
| AST construction | N nodes | \(O(N)\) storage, with \(N=O(T)\) | Metadata and allocation overhead |
| AST evaluation | N nodes | \(O(N)\) traversals | Big-integer arithmetic and environment lookup |
| Parser/evaluator stack | Depth d | Can be \(O(d)\) | Runtime recursion limit |

**Do not apply mechanically:** a parser for a different grammar may require backtracking, multi-token lookahead, or ambiguity handling with different costs. You must analyze the **chosen parsing algorithm**, not merely count tokens.

## 18. Source Location Data and Helpful Error Messages

For a parser used in an editor or compiler, "Expected expression" is insufficient without knowing **where** the problem occurred and **what the programmer can fix**.

A good message usually includes:

1. **Position** (line/column or source span) of the offending token.
2. **Construct being parsed** (expression, statement, parameter list).
3. **What was expected** and **what was actually found**.
4. **Grounded suggestion**, without over-guessing to the point of misleading the user.

Example:

~~~text
2 | let answer = (2 + 3;
                        ^
Syntax error at 2:20: expected ')', found ';'
~~~

The position here is illustrative; exact column counting in a specific implementation depends on code-point/byte and tab conventions. The parser in section 12 reports **token kind and line/column**, though it does not yet extract source lines or draw `^` markers.

### 18.1. Attaching Source Spans to the AST

An AST designed for an IDE may attach spans:

~~~text
Binary(
  op="+",
  left=IntLiteral(2, span=[12,13)),
  right=IntLiteral(3, span=[16,17)),
  span=[12,17)
)
~~~

Here, `span` is a **half-open** offset interval under an agreed convention. That metadata lets tools pinpoint where to place squiggles, rename symbols, or emit warnings without re-searching raw characters with fragile regular expressions.

### 18.2. Error Recovery

Our illustrative parser **stops at the first error**. Real compilers or IDEs often aim to report multiple errors in a single pass. A simple strategy:

~~~text
Encounter error inside a statement
    → skip tokens until ';' or EOF
    → continue parsing the next statement
~~~

This is a form of **panic-mode recovery**, using `;` as a synchronization point. It must be implemented carefully:

- Do not accidentally skip too much valid code.
- Ensure the parser always **advances at least one token** after an error to prevent infinite loops.
- Subsequent errors may be **cascading errors** caused by an earlier mistake rather than independent issues.
- Returning an incomplete/partial AST must be clearly flagged for later stages.

An editor tool may prioritize **graceful structural recovery** over rejecting on the very first error. That does not mean accepting a broken program as valid for execution.

## 19. An AST Can Be Traversed for Many Purposes

Because an AST is a data structure, not just an evaluator can use it. We can write **tree traversals** to analyze code, find referenced variables, count operations, convert to another representation, or check rules.

### 19.1. Counting Binary Operator Nodes

~~~python
def count_binary_operators(expr: Expr) -> int:
    if isinstance(expr, (IntLiteral, Identifier)):
        return 0
    if isinstance(expr, Negate):
        return count_binary_operators(expr.operand)
    if isinstance(expr, Binary):
        return (
            1
            + count_binary_operators(expr.left)
            + count_binary_operators(expr.right)
        )
    raise TypeError("unknown expression node")


ast = Binary(
    "+",
    IntLiteral(2),
    Binary("*", IntLiteral(3), IntLiteral(4)),
)
assert count_binary_operators(ast) == 2
~~~

This function **does not need to know the expression's value**. It inspects only **node types and child structure**, which suits static code analysis tools.

### 19.2. Converting an AST to Postfix Notation

The expression `2 + 3 * 4` has *postfix notation*:

~~~text
2 3 4 * +
~~~

From the AST, traverse **left → right → operator** for binary nodes:

~~~python
def to_postfix(expr: Expr) -> list[str]:
    if isinstance(expr, IntLiteral):
        return [str(expr.value)]
    if isinstance(expr, Identifier):
        return [expr.name]
    if isinstance(expr, Negate):
        return to_postfix(expr.operand) + ["NEG"]
    if isinstance(expr, Binary):
        return (
            to_postfix(expr.left)
            + to_postfix(expr.right)
            + [expr.operator]
        )
    raise TypeError("unknown expression node")


assert to_postfix(ast) == ["2", "3", "4", "*", "+"]
~~~

Postfix notation is helpful when explaining **stack machines** or certain intermediate representations. With unary negation, this example uses a distinct `NEG` symbol to distinguish unary negation from binary subtraction.

### 19.3. Finding Variable Names Referenced in an Expression

~~~python
def referenced_names(expr: Expr) -> set[str]:
    if isinstance(expr, IntLiteral):
        return set()
    if isinstance(expr, Identifier):
        return {expr.name}
    if isinstance(expr, Negate):
        return referenced_names(expr.operand)
    if isinstance(expr, Binary):
        return referenced_names(expr.left) | referenced_names(expr.right)
    raise TypeError("unknown expression node")


example = Binary("*", Identifier("x"), Identifier("y"))
assert referenced_names(example) == {"x", "y"}
~~~

A tool can use this name set to **detect undeclared references** or build dependency information. However, to resolve names accurately in languages with **multiple scopes and shadowing**, a mere `set[str]` is not enough; each reference must be linked to its exact declaration.

### 19.4. Structural Nature of Traversals

All three functions follow the same pattern:

1. **Leaf cases**: integer or identifier.
2. **Single-child case**: negation.
3. **Two-child case**: binary operator.
4. Combine subtree results according to the task.

This is **structural recursion**: the shape of the data dictates the shape of the algorithm. It is also the link between **language grammar** and **tree data structures**.

## 20. Parse Trees, ASTs, and Other Parsing Approaches

In a compiler, a parser can be handwritten or automatically generated from a grammar. Each approach has trade-offs:

| Approach | Idea | When useful |
|---|---|---|
| **Recursive descent** | One function per nonterminal, consuming tokens directly | Moderate grammars wanting custom error messages and clear control |
| **LL/predictive parsing** | Left-to-right parsing, leftmost derivation with lookahead under suitable rules | Grammars expressible in predictive form |
| **LR parsing** | Bottom-up tree construction from read tokens, driven by parser states | Rich grammars, handles left recursion natively |
| **Pratt parsing** | Parses expressions using operator *binding power* | Languages with many operators and rich precedence/associativity |
| **PEG/packrat** | Uses ordered choice rules, optionally memoizing parse results | Syntax and parser architectures following PEG semantics |

This is a **conceptual overview**, not an exhaustive list or a claim that one algorithm is always faster than another.

### 20.1. Handwritten Parsers vs. Parser Generators

With a handwritten parser, you directly control:

- How tokens are read and source positions recorded.
- How errors are reported.
- Where AST nodes are built.
- How special constructs are handled.

A **parser generator** takes a grammar or formal description and generates parser code using a supported algorithm. It helps manage large grammars and can detect **conflicts or ambiguities** within the tool's analysis scope, yet the language designer still must:

- Choose accurate language rules.
- Define operator precedence and associativity.
- Build the AST and semantic rules.
- Write tests and craft error messages.

**Having a parser generator does not mean the language is correctly specified.**

### 20.2. Difference Between CFG and PEG

In a conventional context-free grammar, alternation `A | B` expresses unordered alternatives for generating strings; when multiple rules can derive the same string, **ambiguity** arises.

In many **PEG** formalisms, choice is **ordered**: try the first branch; if it succeeds under PEG semantics, the second branch is not tried. Therefore, you should not treat the same `|` symbol across both systems as having identical choice semantics.

### 20.3. Parsing Expressions vs. the Rest of a Language

A good expression parser is not yet a parser for an entire programming language. Features like function declarations, blocks, generic types, lambdas, contextual operators, pattern syntax, or preprocessing introduce harder design problems. You should **extend the language feature by feature**, updating tokens, grammar, AST, semantics, and tests together.

## 21. From Syntax Tree to Compiler and Runtime

A common model:

~~~text
SOURCE CODE
    |
    v
Lexer → Parser → AST
                    |
                    v
        Name, type, constraint checks
                    |
                    v
          Intermediate Representation (IR)
                    |
                    v
       Optimizations / Semantics-preserving transforms
                    |
                    v
       Bytecode or machine code / target form
                    |
                    v
         Runtime / Operating System / CPU
~~~

An **interpreter** may walk the AST directly as in section 13, or execute compiled bytecode. A **compiler** may emit machine code, bytecode, WebAssembly, SQL, or another representation, depending on target. "Compilation" and "interpretation" can coexist in one system (for example, with a JIT), so they should not be treated as two mutually exclusive worlds.

### 21.1. AST Optimization: Constant Folding Example

A tree:

~~~text
Binary("+", Number(2), Binary("*", Number(3), Number(4)))
~~~

can be transformed into:

~~~text
Number(14)
~~~

provided all operands are literals and operator semantics on those literals **are preserved**. This technique is called **constant folding**.

Yet in another language, simplifying:

~~~text
x * 0 → 0
~~~

is **not always valid** if evaluating `x` has side effects, raises an exception, fails to terminate, or multiplication behaves specially on numeric types (such as `NaN` or infinity). An optimization must preserve **observable behavior under language semantics**, not just replace expressions with idealized algebraic identities.

### 21.2. An AST Is Not Machine Code

An AST is an **abstract structure**. A computer does not natively understand a `Binary("+", ...)` node simply because it resides in RAM. An interpreter must inspect the node and perform addition; a compiler must translate the node's meaning into operations in the target system.

Connections to core CS concepts:

- **Algorithms:** how to transform or evaluate an AST.
- **Data structures:** an AST is a typed tree with children.
- **Logic and correctness:** grammar, AST invariants, and valid transformations.
- **Complexity:** source size, token count, node count, tree depth.
- **OS/runtime:** how compiled code is loaded, allocated, and interacts with resources.

### 21.3. Compiler Front End and Back End

A common division:

- **Front end**: reads source, tokenizes, parses, checks names/types, builds intermediate representation.
- **Middle end**: performs transformations and optimizations on the IR.
- **Back end**: maps to a specific machine architecture or target, selects instructions, allocates resources, and emits code.

Not every tool has these exact layers. What matters for this lesson is that **the outputs of the lexer and parser have clear contracts**, allowing later stages to operate on structured data rather than guessing meaning directly from raw characters.

## 22. Applications Beyond Programming Source Code: Queries, Configs, and DSLs

The ideas of **tokens, grammars, and ASTs** appear in many systems not usually called "programming language compilers".

### 22.1. Database Queries

Example SQL query:

~~~sql
SELECT name
FROM products
WHERE price_cents >= 10000
ORDER BY name;
~~~

The DBMS must recognize keywords, table/column names, comparisons, numeric literals, and the `SELECT ... FROM ... WHERE ... ORDER BY ...` structure. A query tree enables **semantic checks**, **filter extraction**, and **execution planning**.

Yet the SQL parser does not guarantee that table `products` exists, that the user has read permission, or that an appropriate index is used. Those belong to **name/permission checking** and **execution optimization** over database state.

### 22.2. JSON and Hierarchical Data Structures

JSON text:

~~~json
{
  "product": "BOOK-001",
  "quantity": 3,
  "tags": ["new", "sale"]
}
~~~

has **syntax** for objects, arrays, strings, numbers, Booleans, and null. A JSON parser turns text into **nested data structures**. After successful parsing, the application still must validate **schema/domain**: is `quantity` a positive integer, does `product` exist?

Syntactically valid JSON **is not automatically valid for a business API**.

### 22.3. Domain-Specific Languages (*DSL*)

A system might support a simple filter syntax:

~~~text
price >= 10000 AND stock > 0
~~~

Instead of letting users submit arbitrary Python code to filter data, a system can define a **DSL with allowed token types and operators**, parse it into an AST, validate field names, types, and permissions, and evaluate it under controlled logic.

A DSL AST might use:

~~~text
And(
    GreaterOrEqual(Field("price"), Number(10000)),
    GreaterThan(Field("stock"), Number(0))
)
~~~

This is a conceptual diagram for a **different DSL**, not the `let` grammar built in section 6. Implementing it requires building its corresponding tokens, grammar, and semantics.

### 22.4. Compiling a Statement and System Interfacing

In real applications, an AST can generate parameterized queries, filter expressions, execution plans, or target-environment code. The AST structure helps **define the boundary between data and operations**, though it does not grant permissions or make components safe on its own; semantic checks, constraints, and authorization are still required at integration boundaries.

## 23. Parsing and Input Data Safety

Building parsers is not only for compilers. Whenever a system receives **user-supplied strings**, it must clearly separate **data** from **control syntax**.

### 23.1. Do Not Use `eval` as a Substitute for a Custom Parser

You should not turn an untrusted expression into Python code executed with `eval` or `exec` as a "quick parser". Those mechanisms expose execution capabilities **far beyond the intended mini language** unless strictly contained under an appropriate security model.

In this lesson's example, the evaluator supports only:

~~~text
IntLiteral
Identifier
Negate
Binary("+", "-", "*")
~~~

It has no nodes for arbitrary function calls, attribute access, imports, file opening, or shell commands. This is an **execution scope restriction** that precisely specifies the accepted language.

**Even so, a parser restricting operators does not automatically make a system safe against all inputs:** huge strings, multi-million-digit integers, deeply nested expressions, or massive multiplications can still exhaust resources.

### 23.2. Avoid String Concatenation to Build SQL

A query constructed by concatenating **user data** into **SQL syntax** opens the door to SQL injection if the data is interpreted as part of the command.

Instead of free-form string concatenation, applications should use **parameterized queries** and driver binding mechanisms. Those mechanisms let the database separate **query structure** from **input values**.

This idea parallels how a parser uses an AST: structure is determined by a **controlled grammar**, while values are never treated as control syntax. Still, parameter binding alone does not replace **authorization**, resource limits, and business logic.

### 23.3. Resource Limits for Parsers

For untrusted sources, system design should consider:

- Limits on **source size**, token count, and literal length.
- Limits on **parenthesis and AST depth**.
- Time and memory budgets for parsing and evaluation.
- Bounds on integer magnitude and repeated multiplications if present.
- Unicode rules, character normalization, and consistent error handling.
- Permissions for operations accessing external resources.

In Python, `RecursionError` from an overly deep tree is an obvious symptom. Raising the recursion limit arbitrarily **is not a general fix**; you may need an iterative parser/evaluator, explicit quotas, or safe rejection handling.

### 23.4. Valid Structure Does Not Mean Authorized Behavior

Suppose a user submits an expression valid under a filter grammar:

~~~text
salary > 100000
~~~

Simply because the parser builds an AST does not mean the user is authorized to query the `salary` field. **Authorization** and **schema validation** remain separate responsibilities. This connects **programming languages, data contracts, and system security**.

## 24. Common Misconceptions

| Misconception | Why it is inaccurate | Accurate understanding |
|---|---|---|
| "The lexer understands program meaning." | A lexer typically just matches token patterns | Name/type semantics belong to later layers |
| "Token and lexeme are the same." | A lexeme is raw source text; a token has kind/value/position | `INT("123")` has kind `INT`, lexeme `"123"` |
| "Each digit is one token." | Number `123` is usually one literal | The lexer scans the whole digit sequence |
| "Any identifier starting with `let` must split off the keyword." | `letter` is a longer lexeme | Scan full identifier first, then check keywords |
| "The minus in `-3` always belongs to the number token." | Depends on lexical rules | Here: `MINUS`, `INT`; parser builds `Negate` |
| "The parser must evaluate the expression immediately." | The parser only needs to build structure | Evaluator/compiler processes it next |
| "Valid syntax means it runs correctly." | Names may be undeclared or types incompatible | Semantic checks and runtime conditions are required |
| "Parse tree and AST are identical." | Parse trees keep surface grammar details; ASTs abstract them | Choose the tree matching your goal |
| "Parentheses must always be AST nodes." | Parentheses often exist only to dictate grouping | The AST keeps the grouping, not necessarily paren tokens |
| "Token order uniquely determines the AST." | Grammars can be ambiguous | Precedence, associativity, or disambiguation rules are needed |
| "The leftmost operator executes first." | Appearance order differs from precedence | `2+3*4` groups as `2+(3*4)` |
| "All operators of equal precedence are left-associative." | Associativity is a language rule | Must be specified per operator group |
| "CFGs check all name/type relationships." | Many properties need a declaration environment | Symbol tables and semantic analysis handle them |
| "Left recursion is an invalid grammar." | It is valid for LR parsers | It breaks naive recursive descent |
| "An auto-generated parser is always right." | The input grammar may be wrong or ambiguous | Test and verify against the specification |
| "Having an AST makes executing any input safe." | ASTs can still request dangerous actions or exhaust resources | Restrict node kinds, permissions, and resources |
| "`eval` is a handy parser for any DSL." | It exposes far more of the host language than intended | Build dedicated syntax and bounded evaluators |
| "A linear parser means a linear compiler." | Semantic checks, optimization, and codegen have separate costs | Analyze each stage and arithmetic model |
| "Error messages don't need source positions." | Hard to locate faulty code or support IDEs | Keep source spans and line/column info |

## 25. A Testable Process for Designing a Small Language

If you need to build a configuration language, arithmetic expression evaluator, or data filter, you can follow these steps:

**Step 1 — State the purpose.** Is the language for evaluating expressions, configuring a system, or filtering data? Do inputs come from trusted developers or external users?

**Step 2 — List valid and invalid examples.** Include empty input, parentheses, operators, keywords, long names, large numbers, and invalid characters.

**Step 3 — Define lexical rules.** Specify tokens for keywords, identifiers, literals, operators, whitespace, and comments. Decide maximal munch, case sensitivity, and Unicode scope.

**Step 4 — Write the grammar.** Pick the start symbol, define statements/expressions, precedence levels, associativity, and delimiters. Check sample strings for potential ambiguity.

**Step 5 — Choose AST node structures.** Every node type should have a clear role. Separate surface punctuation that can be dropped from info needed for semantics or tooling.

**Step 6 — Implement the lexer and parser.** Use recursive descent when the grammar fits; if left recursion or overlapping prefixes arise, redesign the grammar or pick another parsing algorithm.

**Step 7 — Define semantics.** Specify variable names, types, evaluation rules, evaluation order, errors, overflow, and environment state. Only after this step can you state **what a given AST means**.

**Step 8 — Write layered tests.** Test tokens independently, ASTs independently, semantic checks independently, and end-to-end **source → result**.

**Step 9 — Design error messages.** Include token location, context, and details needed for learners/users to fix the source.

**Step 10 — Bound resources and permissions.** Especially for untrusted input: size, depth, step count, I/O capabilities, and allowed operations.

### 25.1. Quick Test Table for the `let` Language

| Input | Lexer | Parser | Semantic outcome per example |
|---|---|---|---|
| `""` | Pass, EOF only | Pass, empty program | Returns empty environment |
| `"let x=0;"` | Pass | Pass | `x=0` |
| `"let x=2+3*4;"` | Pass | Pass | `x=14` |
| `"let x=(2+3)*4;"` | Pass | Pass | `x=20` |
| `"let x=10-3-2;"` | Pass | Pass | `x=5` |
| `"let x=-(-3);"` | Pass | Pass | `x=3` |
| `"let x = 2 + ;"` | Pass | Fail | Not evaluated |
| `"let x = 2 @ 3;"` | Fail | Does not run | Not evaluated |
| `"let x = missing;"` | Pass | Pass | Undefined name |
| `"let x=1;let x=2;"` | Pass | Pass | Duplicate declaration |
| `"let x=2"` | Pass | Fail | Missing `;` |
| `"let x=007;"` | Pass | Pass | `x=7` per lesson rules |

Values in this table are **design expectations from the illustrative code**, not the output of running an automated test suite during authoring.

### 25.2. Checking Invariants of Each Stage

**Lexer:**

- Tokens are ordered by occurrence position.
- Each token has a lexeme matching its token kind pattern.
- `EOF` appears exactly once at the end.
- Whitespace and comments are handled strictly per specification.

**Parser:**

- On success, the entire program has been consumed up to EOF.
- The resulting tree contains only valid node kinds and structures allowed by the grammar.
- Multiplication binds tighter than addition/subtraction; equal-precedence binary operators associate left.
- Parentheses alter structure exactly as written.

**Evaluator:**

- Every name must exist in the environment before use.
- Each declaration occurs at most once under the lesson policy.
- Operations evaluate from the tree without re-parsing text.
- Only the defined `+`, `-`, `*` operators are evaluated.

These **local invariants** help isolate bugs: if tokens are wrong, fix the lexer; if tokens are right but grouping is wrong, fix the parser/grammar; if the tree is right but the value is wrong, fix semantics or the evaluator.

## 26. Practice Exercises

Exercises use the **mini language** from section 6, not full Python syntax. When computing results, assume statements execute sequentially and every variable is declared before use.

**Exercise 1 — Distinguish three concepts.** In `let price = 1200;`, how do characters, lexemes, and tokens differ? List all token kinds, including EOF.

**Exercise 2 — Longest keyword match.** What token kinds must the lexer produce for `letter`, `let2`, and `let`? Why shouldn't `letter` split into `LET` and the rest?

**Exercise 3 — Negative numbers.** In the lesson language, what tokens does `let x=-42;` produce? What is the AST for `-42`?

**Exercise 4 — Ignoring whitespace.** Do `let x=2+3;` and `let   x = 2 + 3 ;` produce the same meaningful token sequence? What about `a b` and `ab`?

**Exercise 5 — Comments.** Write the token sequence for `let x = 2; # test`. Is `# test` passed to the parser in the lesson implementation?

**Exercise 6 — EBNF grammar.** Interpret `{ statement }` in `program`, and `{ ("+"|"-"), term }` in `expression`.

**Exercise 7 — Precedence.** Draw the AST of `2 + 3 * 4` and compute its value; compare with `(2 + 3) * 4`.

**Exercise 8 — Associativity.** Write the AST in functional notation for `10 - 3 - 2`. If it were right-associative instead of left-associative, how would the result change?

**Exercise 9 — Negation.** Build the AST of `-(2 + 3) * 4` and compute its value.

**Exercise 10 — Consecutive minus signs.** Is `let x = --5;` syntactically valid? Why? What is its value?

**Exercise 11 — Parse tree and AST.** Name two details a parse tree usually keeps that a minimal AST may omit. Why might a formatter need a CST or an AST retaining trivia?

**Exercise 12 — Ambiguous grammar.** Given `E ::= E + E | E * E | INT`, show two ways to group `2+3*4` and the value of each.

**Exercise 13 — Lexical error.** At which layer does `let x = 7 @ 2;` fail? If we add token `AT` without adding a grammar rule, where does the error move?

**Exercise 14 — Syntax error.** Why is `let x = 2 + ;` invalid even though every symbol has a valid token kind?

**Exercise 15 — Semantic error.** Can `let y = x + 1;` be parsed? When can it execute? Give an example scenario.

**Exercise 16 — Duplicate declaration.** Is `let x=1; let x=2;` rejected by the illustrative lexer, parser, or evaluator? Which stage must change to allow reassignment?

**Exercise 17 — Recursive descent.** Why does writing `Expression → Expression "+" Term | Term` and calling `parse_expression` immediately at the start of the function cause infinite recursion? Write a better EBNF form.

**Exercise 18 — Lexer code.** Under the ASCII-only identifier rule, is `let a2 = 10;` valid? What problem does `let tên = 10;` encounter in the illustrative lexer?

**Exercise 19 — Missing parenthesis.** In `let x = (2 + 3;`, which token does the parser expect after reading the parenthesized expression? What token does it actually find?

**Exercise 20 — Full pipeline trace.** Given:

~~~text
let x = 4;
let total = 2 + 3 * (x + 1);
~~~

describe the main token kinds, the AST of the second statement, and the final value of `total`.

**Exercise 21 — AST traversal.** What does `count_binary_operators` return for `1 + 2 * 3 - 4`? Group it according to the lesson's precedence/associativity.

**Exercise 22 — Postfix.** Convert `(2 + 3) * 4` to postfix notation. How does it differ from the postfix form of `2 + 3 * 4`?

**Exercise 23 — Cost.** Given a source of L characters yielding T tokens, why can a forward-scanning lexer take O(L) steps and a simple predictive parser take O(T)? What assumptions make actual runtime deviate from unit-step predictions?

**Exercise 24 — Safety.** Why shouldn't Python's `eval` process an arbitrary user-supplied DSL? How does an AST restricting node kinds help, and what resource limits are still needed?

**Exercise 25 — Extending the language.** To add division `/` at the same precedence as `*`, which layers must change? What semantic decisions must be specified?

### Answer Hints and Reasoning

1. **Characters** are individual letters/symbols; **lexemes** are `let`, `price`, `=`, `1200`, `;`; tokens in order are **LET, IDENT, EQUAL, INT, SEMI, EOF**. `INT` is the kind, `1200` is the lexeme.
2. `letter` and `let2` are **IDENT**, while `let` is **LET**. The lexer scans the longest identifier lexeme before comparing the **entire** lexeme against reserved keywords.
3. **LET, IDENT, EQUAL, MINUS, INT, SEMI, EOF**. The expression AST is `Negate(IntLiteral(42))`; the minus sign **does not** belong to the `INT` lexeme.
4. Both declarations produce the **same sequence of token kinds/values** under whitespace-skipping rules. `a b` is **two IDENTs**, `ab` is **one IDENT**, so they are not the same.
5. The token sequence is **LET, IDENT, EQUAL, INT, SEMI, EOF**. The `# test` comment is skipped by the lexer and not passed to the illustrative parser.
6. `{ statement }` means **0 or more statements**. `{ ("+"|"-"), term }` means **0 or more pairs** of an addition/subtraction operator and a `term`.
7. `2+3*4` has AST `Binary("+", IntLiteral(2), Binary("*", IntLiteral(3), IntLiteral(4)))`, value **14**. `(2+3)*4` yields the tree equivalent to `Multiply(Add(2,3),4)`, value **20**.
8. The AST is `Binary("-", Binary("-", IntLiteral(10), IntLiteral(3)), IntLiteral(2))`; left-associativity gives **5**, whereas right-associative `10-(3-2)` gives **9**.
9. The AST corresponds to `Multiply(Negate(Add(2,3)),4)`; value **−20**.
10. **Valid**, because `unary → "-" unary` can apply repeatedly. AST `Negate(Negate(IntLiteral(5)))`; value **5**.
11. Parse trees typically keep `term/primary` nodes and parenthesis/delimiter tokens. Formatters need whitespace/comments and source spans to reconstruct exact formatting or preserve layout intent.
12. `2+(3*4)` gives **14**, `(2+3)*4` gives **20**. The naive grammar does not establish precedence.
13. `@` lacks a token rule so the **lexer** errors. Adding `AT` without a grammar rule lets lexing pass, and the **parser** reports invalid structure.
14. After `+`, a `term` is needed, which must begin with an appropriate `unary`/`primary`; `SEMI` does not qualify.
15. **It can parse**, because `x` is a valid IDENT. It can run if **x was declared earlier** and exists in the environment, e.g., `let x=4; let y=x+1;`.
16. Lexing and parsing **succeed**; `execute` rejects it due to the **duplicate-declaration policy**. Allowing reassignment under the same syntax modifies semantics/evaluator; adding assignment without `let` requires changing grammar and AST as well.
17. It calls itself **before consuming any token**, causing non-progressing recursion. A suitable EBNF form for left-associative addition is `expression = term, { "+", term } ;`, then folding from the left with a loop.
18. `a2` is valid: starts with a letter, followed by a digit. The character `ê` in `tên` is not in the ASCII identifier set nor a single-character token, so the illustrative lexer raises **LexicalError**.
19. After parsing `2+3`, the parser expects **RPAREN**, but encounters **SEMI**. The error position is at `;`, not because `3` is wrong.
20. First statement has `LET/IDENT/EQUAL/INT/SEMI`; second adds operator and parenthesis tokens. The second AST is `Let("total", Binary("+", IntLiteral(2), Binary("*", IntLiteral(3), Binary("+", Identifier("x"), IntLiteral(1)))))`; with **x=4**, total equals **17**.
21. Expression groups as `(1+(2*3))-4`; there are operators **`+`, `*`, `-`**, so the count returns **3**.
22. `(2+3)*4` → **`2 3 + 4 *`**; `2+3*4` → **`2 3 4 * +`**. The difference reflects **AST structure**.
23. The lexer scans characters forward once, and the parser consumes tokens without backtracking on the lesson grammar. Converting huge literals to integers, string copying/allocating, arbitrary-precision arithmetic, and recursion depth can make real time/memory deviate from a unit-step model.
24. `eval` exposes broad Python capabilities beyond the intended DSL. A custom parser only constructs **allowed AST nodes**, and the evaluator executes only those nodes. You still need limits on **source length, token count, depth, numeric magnitude, and evaluation time**, plus permissions if I/O exists.
25. Add token `SLASH` and scan `/` in the lexer; update `term` to allow `*` and `/`; extend AST/parser nodes and evaluator handling. You must specify **integer vs. real division, division by zero, rounding/overflow, evaluation order, and data-type domain**.

## 27. Self-Assessment Checklist

- [ ] I can distinguish **character**, **lexeme**, **token**, token kind, and token value.
- [ ] I understand how a lexer handles **whitespace, comments, identifiers, keywords, literals, and operators** per a specification.
- [ ] I can explain the **longest-match** rule and why `letter` is not split into `let` + `ter`.
- [ ] I know unary minus can be a **separate token** attached to the AST by the parser.
- [ ] I can distinguish **terminals** and **nonterminals** in a grammar.
- [ ] I can read EBNF rules using **`{}`**, **`[]`**, and **`|`**.
- [ ] I can describe the `let` language syntax via `statement`, `expression`, `term`, `unary`, and `primary`.
- [ ] I can build the right AST for addition/multiplication/subtraction and parentheses.
- [ ] I distinguish operator **precedence** from **associativity**.
- [ ] I know what an **ambiguous** grammar is and can give a counterexample.
- [ ] I distinguish parse tree/CST from AST by how much surface detail they retain.
- [ ] I understand how a recursive-descent parser consumes tokens and creates AST nodes.
- [ ] I know why **direct left recursion** causes problems for naive recursive descent.
- [ ] I can separate **lexical**, **syntactic**, **semantic**, and **runtime** errors.
- [ ] I understand the role of name environments and **symbol tables**.
- [ ] I know an AST can be used for **evaluation, traversal, analysis, optimization, and code generation**.
- [ ] I know a syntactically valid expression can still be **ill-typed or reference undeclared names**.
- [ ] I can analyze lexer/parser costs in character count, token count, and expression depth under clear assumptions.
- [ ] I understand the role of **source positions, contextual errors, and error recovery**.
- [ ] I know why a DSL should not automatically run untrusted input through `eval`.
- [ ] I can connect lexer/parser/AST concepts to compilers, interpreters, SQL, JSON, and software tooling.

**Key takeaway:** **lexical analysis** turns source characters into typed, positioned tokens; **parsing** checks tokens against a grammar and determines how parts group together; **syntax trees** store that structure so semantic checks, interpretation, compilation, or static analysis can operate on well-defined data. Understanding these three layers explains why `2+3*4` differs from `(2+3)*4`, why a program can be syntactically valid yet semantically wrong, and why designing a reliable language must progress from **token rules → grammar → AST → semantic contracts**, not merely string manipulation.
