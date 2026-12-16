# Language Syntax, Parsers, and Syntax Errors

## Learning Objectives

After this lesson, you can:

- Explain **language syntax**, **grammar**, **token**, **parser**, **parse tree**, and **abstract syntax tree (AST)**.
- Describe how Java source code moves from a character stream through lexical analysis and syntactic analysis to a program structure for static analysis.
- Distinguish lexical errors, syntax errors, name/type errors, convention violations, and runtime behavior bugs even when code parses successfully.
- Read error locations, find root causes, and recognize situations where a parser recovers after an error to continue analyzing.
- Understand why control-flow analysis, data-flow analysis, and bug/security rules require more information than a syntax tree alone.

This lesson belongs to the **Program Representation** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module examines static analysis of Java source code and bytecode, from program representation, control flow, data flow, and abstract interpretation to reading warnings and integrating tools into IDEs, builds, and CI. The parser is a foundational link: before finding bugs in a statement, a tool must understand what structure that statement has.

## 1. What is syntax, and why must code be parsed?

**Syntax** is the set of rules specifying which sequences of symbols form valid structures in a programming language. Java syntax defines how to declare variables, write expressions, call methods, declare classes, use brackets, semicolons, and many other constructs.

For example, the following two lines illustrate two different states (assuming they are inside a Java method):

```java
int sum = left + right;   // Syntactically valid
int other = ;             // Invalid: missing expression after '='
```

On the second line, the parser encounters `;` where the grammar requires an expression. Whether variables `left` and `right` exist or not does not change the conclusion that the first line **can be parsed**: checking whether variables have been declared is a separate step.

Grammar answers questions of the form **"is this structure written in valid form?"**; it does not answer **"does this structure have the right meaning, right types, right business requirements, and safe runtime behavior?"**.

### A map of the stages

```text
Java source code (characters)
        |
        v
Lexical analysis / lexer
        |  produces tokens: keyword, identifier, literal, operator, ...
        v
Syntactic analysis / parser
        |  checks structures against grammar
        v
Parse tree or AST
        |
        +--> Name resolution and type checking
        |         (symbol, type, method binding, ...)
        |
        +--> Subsequent representations/analyses
                  (CFG, data flow, abstract interpretation, ...)
                            |
                            v
                  Static analysis rules and warnings
```

This diagram illustrates conceptual relationships; **not every compiler or tool is required to implement these as strictly separate phases**. They may combine phases, use different internal structures, or analyze incomplete code.

## 2. From characters to tokens: the role of the lexer

A **lexer (scanner, lexical analyzer)** reads a character stream and groups characters into **tokens** consumed by the parser. A token usually carries a kind, original text, and position information in the file.

Consider the line:

```java
int total = base + fee * 2;
```

A simple token representation:

| Order | Text | Illustrative token kind |
|---|---|---|
| 1 | `int` | Primitive type keyword |
| 2 | `total` | Identifier |
| 3 | `=` | Assignment operator |
| 4 | `base` | Identifier |
| 5 | `+` | Addition operator |
| 6 | `fee` | Identifier |
| 7 | `*` | Multiplication operator |
| 8 | `2` | Integer literal |
| 9 | `;` | Statement terminator |

Whitespace in the example mainly separates tokens; the lexer typically omits most whitespace and comments from the token stream processed by the parser, while potentially retaining location/comment info for later tool use. **Do not conclude that a newline always terminates a Java statement**: `;` and grammar constructs determine that.

Example of an error at the lexical stage:

```java
String message = "Xin chào;
```

The string literal is missing its closing double quote. A tool may diagnose an **unclosed string literal**. This error occurs during token recognition or right at the lexer/parser boundary, depending on the implementation.

Lexical errors and syntax errors are often grouped together in UIs as **syntax errors**, but technically they should be distinguished:

- **Lexical error:** invalid character/token, unclosed literal, or inability to recognize a token under lexical rules.
- **Syntax error:** tokens exist, but their order or combination does not match the grammar.

## 3. Grammar describes program structure

A **formal grammar** describes how valid structures are built from smaller symbols. In the simulation below:

- **Terminal:** a final symbol appearing in the token stream, e.g., `+`, `*`, `(`, `)`, `IDENT`, `INT`.
- **Nonterminal:** the name of a structural category to be expanded, e.g., `Expr`, `Term`, `Factor`.
- **Production rule:** describes how a nonterminal can be replaced by other components.

A **simplified grammar for teaching arithmetic expressions**, not full Java:

```text
Expr   -> Term ( "+" Term )*
Term   -> Factor ( "*" Factor )*
Factor -> IDENT | INT | "(" Expr ")"
```

In this illustrative notation, `|` means choose one of the alternatives, while `*` **outside** quotes means repeat 0 or more times. The token `"*"` **inside** quotes is the actual multiplication operator in source code.

The rules show that multiplication is grouped inside `Term`, whereas addition combines `Term`s. Thus the expression:

```java
base + fee * 2
```

is understood as corresponding to:

```text
       (+)
      /   \
    base   (*)
          /   \
        fee    2
```

Rather than `(base + fee) * 2`. The parse structure expresses **operator precedence**; other rules also specify *associativity* and parenthesization. The real Java grammar is much larger: data types, generics, method calls, lambdas, patterns, class declarations, etc.

### Why does grammar need to be precise?

Consider:

```java
if (first)
    if (second)
        actionA();
    else
        actionB();
```

By Java rules, `else` binds to the nearest unmatched `if`, which is `if (second)`. **Indentation does not change this.** If the author assumed `else` belonged to `if (first)`, the program is still syntactically valid but may violate intent. Use curly braces to express intent:

```java
if (first) {
    if (second) {
        actionA();
    } else {
        actionB();
    }
}
```

This is an example where **the parser understands the syntax properly, but a human reader might misread the structure**. Adding braces makes reading and analysis more consistent.

## 4. How does a parser build a parse tree or AST?

A **parser** consumes the token stream, checks whether it conforms to the grammar, and builds a structural representation. Depending on the technique, a parser may be:

- **Top-down**, such as recursive descent or LL: starts from high-level constructs and expands smaller rules.
- **Bottom-up**, such as LR: recognizes and combines smaller constructs into larger ones.
- **Other variants** such as PEG, GLR, or incremental parsers for IDEs.

The algorithm name tells you how structure is recognized; **it does not by itself determine the quality of static analysis warnings**. A deep analyzer still needs name, type, and downstream analyses.

### How do a parse tree and an AST differ?

A **parse tree (concrete syntax tree)** details how source code matches grammar rules, so it may contain intermediate nodes for `Expr`/`Term`/`Factor` as well as separators and parentheses.

An **AST (abstract syntax tree)** keeps constructs meaningful for downstream processing, typically omitting or normalizing purely grammatical nodes. The AST is often the direct output of a parser or transformed from a parse tree.

For example, with:

```java
int result = base + fee * 2;
```

A conceptual AST might look like:

```text
VariableDeclaration
├── Type: int
├── Name: result
└── Initializer: BinaryExpr(+)
    ├── Name(base)
    └── BinaryExpr(*)
        ├── Name(fee)
        └── IntegerLiteral(2)
```

Node names **depend on the parser API**; the diagram is not a mandatory Java AST standard. However, parent–child relationships are the core information: the parser knows `*` sits inside the right operand of `+`.

### Why is an AST valuable for static analysis?

A checker detecting real method calls must distinguish:

```java
String note = "System.exit(0)"; // Just a string literal
System.exit(0);                // Method invocation
```

A plain text search for `System.exit(0)` would flag both lines. An AST distinguishes a **string literal** from a **method invocation**. However, to determine with certainty which method a call refers to, a tool may also need **name/type resolution**, since names in code can be shadowed or refer to other entities.

An AST answers **"what kind of construct is this?"** well. Questions like **"what values can flow here along which execution paths?"** belong to control-flow and data-flow analysis in subsequent stages.

## 5. Common Java syntax errors

The examples below illustrate **snippets inside a method body**, unless noted otherwise. Lines are viewed independently so errors from surrounding code do not affect the conclusion.

| Code snippet | Assessment | Reason |
|---|---|---|
| `int x = ;` | Syntax error | An initializer expression is required after `=`. |
| `int x = 10` | Syntax error if this is a complete statement | Missing `;`. |
| `if (ready { work(); }` | Syntax error | Missing `)` after the condition expression. |
| `call(1, 2;` | Syntax error | Missing `)` closing the argument list. |
| `String s = "abc;` | Lexical error | Unclosed string literal. |
| `int n = "abc";` | **Valid syntax**, type error | A `String` expression cannot be assigned to `int`. |
| `int n = unknown + 1;` | **Valid syntax**, possible name error | If `unknown` is undeclared/not visible, name resolution reports an error. |
| `if (ready) ;` | **Valid syntax** | `;` is an empty statement, potentially a behavioral bug. |

A common source of confusion is the semicolon:

```java
if (hasPermission);
{
    grantAccess();
}
```

This is **not a parser error**. The `;` forms an empty statement as the body of `if`; the subsequent brace block is standalone and executes regardless of `hasPermission`. If this is real authorization logic, the consequences are severe even though the code passed the lexer, parser, and potentially the compiler.

The proper way to express the intent "grant access only when permitted":

```java
if (hasPermission) {
    grantAccess();
}
```

A linter can warn about the suspicious empty statement; a control-flow analyzer or security rule can examine the impact further. **Not every bug is a syntax error.**

## 6. Syntax differs from type checking, name binding, and semantics

A compiler typically requires more checks than the parser accepting tokens:

| Check layer | Question | Java example | Outcome |
|---|---|---|---|
| Lexical | Can valid tokens be recognized? | `String s = "abc;` | Unclosed literal |
| Syntax | Do tokens form valid statements? | `int n = ;` | No valid expression |
| Name resolution | Does this identifier point to a valid declaration? | `int n = missing;` with `missing` undeclared | Name not found |
| Types | Are operations, values, and calls type-compatible? | `int n = "5";` | Cannot assign `String` to `int` |
| Runtime behavior | Given possible inputs and states, does code behave properly? | `s.length()` when `s == null` | May throw `NullPointerException` |
| Conventions/quality | Does it follow chosen standards? | Variable name violates team convention | May be a style violation even if it runs correctly |

**Compilation errors** are a broader category than **syntax errors**: they can stem from non-existent names, type mismatches, invalid access permissions, or other language constraints.

Example:

```java
static int total(String input) {
    return input.length();
}
```

This method is syntactically and type-valid. However, if `input` can be `null`, there is a `NullPointerException` risk. To detect this risk, a static analysis rule needs input contract info and possible values; the parser alone cannot conclude it.

At the same time, **Java-defined semantics** must be distinguished from **business intent**. For instance, an `if` statement with a `;` still has well-defined semantics in Java, even though it differs from what the programmer wanted.

## 7. Where do parsers report errors and why do cascading errors happen?

Look at an intentionally broken Java snippet:

```java
static void demo(boolean enabled) {
    if (enabled {
        System.out.println("OK");
    }
}
```

The parser reads `if` and `(`, then expects an expression and a closing `)` for the condition. When it encounters `{`, it may report something like **"expected ')'"** or another diagnostic depending on compiler and version. **The highlighted location may be where the parser noticed the anomaly, not necessarily the first character that needs fixing.**

A missing closing delimiter near the top of a file can cause the rest of the file to be parsed with the wrong structure, producing many secondary errors. For example, missing a method's `}` can cause the parser to treat subsequent declarations as inside the method, reporting extra errors that are not independent of the first one.

A useful error-reading workflow:

1. **Inspect the first error by file position.** Read a few lines before and after, not just the line with the caret.
2. **Match delimiters:** `( )`, `{ }`, `[ ]`, string quotes, and `;`.
3. **Look for missing or extra tokens** and compare against the construct being written (declaration, expression, call, block...).
4. **Fix one root cause**, re-parse, and see which independent errors remain.
5. **Only after no syntax errors remain**, reliably evaluate downstream warnings about names, types, control flow, and data flow.

Do not assume every warning after the first error is bogus: there may be multiple independent bugs. Still, when the parse tree/AST is incomplete, **the reliability of some downstream analyses decreases**.

## 8. Error recovery: why can an IDE still display a code tree while you are mid-typing?

While typing, code is often temporarily invalid:

```java
int amount =
```

If a parser stopped completely at the first error, the IDE could hardly provide structural highlighting, code navigation, autocomplete, and warnings for the rest of the file. Therefore, many parsers built for developer tools include **error recovery**:

- **Skipping tokens to a synchronization point** such as `;` or `}` when continuing immediately is unsafe (*panic mode*).
- **Assuming an inserted or deleted token** to reconstruct a temporary structure, e.g., assuming a missing `)`.
- **Creating error nodes or missing nodes** in the tree to record invalid regions while allowing the IDE to keep understanding other constructs.
- **Incremental parsing** to recompute only the changed region of code as the user types.

These techniques are **possibilities**, not guarantees that every parser supports them the same way. A recovered tree is an **approximation to keep working**, not proof that the source code is valid.

That is why an IDE-integrated static analyzer may surface warnings even while code does not compile yet. When evaluating such a warning, check whether it is based on a complete AST or a recovered partial tree. After fixing syntax errors, re-run checks to discard artifacts generated from the parser guessing the structure.

### Successful parsing differs from generating bytecode

In Java:

- **Source analysis** needs a parser that understands Java constructs; some tools can process broken snippets via recovery.
- **Compilation** additionally requires name resolution, type checking, and code generation; a successful parse does not guarantee `.class` files can be produced.
- **Bytecode analysis** works on the compiled representation; reading class file structures and verifying bytecode is **not** parsing Java source syntax. A source file that does not compile usually has no updated bytecode corresponding to it to analyze.

When running tools in builds/CI, ensure `.class` artifacts were actually compiled from the exact code version being evaluated. Analyzing stale class files can yield technically valid results that do not reflect the latest source changes.

## 9. From AST to static analysis warnings

Suppose we want to find `null` dereferences:

```java
static int sizeOf(String text) {
    if (text == null) {
        return text.length();
    }
    return text.length();
}
```

Different representation/analysis layers contribute differently:

1. **Lexer** splits `if`, `(`, `text`, `==`, `null`, `)`, brackets, and tokens of `length()`.
2. **Parser/AST** knows there is an `if`, an equality check against `null`, and `text.length()` inside the true branch.
3. **Name/type resolution** determines that `text` in the condition and in the call refer to the same `String` parameter; checks that the method call is type-valid.
4. **Control flow (CFG)** captures the path entering the `if` branch when the condition holds.
5. **Data flow/abstract interpretation** can determine that in that branch `text` is definitely `null`, leading to a `NullPointerException` risk when calling `length()`.
6. **Analysis rule** emits a warning at the dangerous access site along with path evidence.

Thanks to the AST, the rule avoids confusing real calls with text inside comments or strings. Yet **the AST alone does not prove runtime values**. To reason about paths, input values, library contracts, or untrusted data reaching SQL, a tool must analyze further.

For security warnings, a tool may trace from a **source** (untrusted data source) to a **sink** (sensitive usage site) built atop recognized syntactic constructs and data relationships. The parser provides the foundation to identify precisely "where is the call," while data-flow analysis determines "what data reaches the call."

## 10. Practice reading and classifying cases

**General assumption:** snippets are inside a Java method; mentioned variables/methods are already declared with appropriate types unless stated otherwise. Decide whether the parser accepts each snippet, and if not, where the error lies.

**A.**

```java
int score = ;
```

**B.**

```java
int score = "100";
```

**C.**

```java
int score = base + bonus * 2;
```

**D.**

```java
if (authorized);
    saveRecord();
```

**E.**

```java
String label = "done;
```

**F.**

```java
int score = unknownScore + 1;
```

In case F, assume `unknownScore` is not declared in any visible scope.

**Answers and explanations:**

| Case | Parser accepts? | Conclusion |
|---|---|---|
| A | No | Syntax error: missing expression after `=`. |
| B | Yes | Type error at compile time: cannot assign `String` to `int`. |
| C | Yes | Valid syntax; AST groups `bonus * 2` before adding to `base`. |
| D | Yes | `;` is an empty body of `if`; `saveRecord()` runs independently of the condition, likely a bug. |
| E | Fails to form a valid string token | Unclosed string literal, lexical error. |
| F | Yes | Name resolution error: `unknownScore` does not exist in the assumed scope. |

### Practice fixing errors and reviewing behavior

Fixing case A to:

```java
int score = 0;
```

The syntax error disappears, but **is `0` the right initial value for business requirements?** The parser has no data to answer that. If `score` was supposed to come from a calculation, "putting 0 to appease the compiler" can mask a logic issue. Fixing syntax is a necessary condition to continue analysis; it is not sufficient to confirm the program is correct.

Fixing case D to:

```java
if (authorized) {
    saveRecord();
}
```

The second fix **does not make the syntax any more valid** because the original code was already valid; it fixes the condition–action relationship and reduces operational risk.

## 11. Checklist when encountering syntax analysis errors in a Java project

Before concluding a static analysis warning is an application bug, check:

1. **Was the source parsed completely?** If not, locate lexical/syntax errors first.
2. **Which token does the diagnostic start at?** Read the whole construct containing that token and check for missing closing delimiters earlier.
3. **Are there cascading errors from a bracket, quote, or `;`?** Fix the root error and re-run.
4. **Once parsed, are there independent name or type errors?** Check compiler diagnostics or semantic analysis output.
5. **If code compiles cleanly, is the warning based on AST alone or does it require CFG/dataflow?** Read the path and rule assumptions.
6. **Across IDE, build, and CI, are tools analyzing the same code/bytecode version?** Avoid relying on stale artifacts or recovered trees.

**Key takeaway:** the *lexer* recognizes tokens, the *parser* recognizes structure, and the *AST* represents structure for downstream steps. **Syntactically valid** source code can still have wrong types, wrong control flow, wrong business logic, or vulnerabilities; a **syntax** error can starve subsequent analyses of data. Knowing the boundaries between stages helps you read warnings accurately and integrate Java static analysis into your development workflow effectively.
