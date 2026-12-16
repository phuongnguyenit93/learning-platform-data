# Textual, Token, Syntactic, and Semantic Checks

In static source code analysis, a rule may simply search for a character string, recognize a sequence of tokens, match syntactic structures, or reason about meaning and data paths. The four levels **textual → token → syntactic → semantic** explain why two tools inspecting the same Java code detect different kinds of issues, require different amounts of information, and may emit different warnings.

This lesson belongs to the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module: understand the principles of static source and bytecode analysis, from control flow, data flow, and abstract interpretation to bug-detection and security-risk rules; know how to read warnings, evaluate *false positives*, and integrate Java analyzers into the IDE, build, and CI. The scope here is **classifying how rules observe a program**, not ranking tools from "good" to "bad." A practical tool often combines multiple levels.

## 1. The Big Picture

| Check level | Primary representation | Can detect | Typical limitations |
|---|---|---|---|
| **Textual** | Characters, lines, regular expressions | Trailing whitespace, forbidden keywords in comments, simple naming patterns | Cannot reliably distinguish executable code from string literals/comments; easily affected by formatting |
| **Token** (*lexical*) | Keywords, identifiers, operators, delimiters, literals | Keyword/operator conventions, notable token sequences, shallow structures | Knows token kinds but does not fully understand statement trees, scopes, or identifier types |
| **Syntactic** | Abstract Syntax Tree (**AST**) | Empty `catch`, unbraced `if` blocks per policy, call or expression shapes | Identical structures can have different meanings depending on types, objects, and execution paths |
| **Semantic** | AST + symbol table, types, call relationships; optionally **CFG**, data flow | Misused types/APIs, potential `null` access, unclosed resources, untrusted data flowing into SQL | Depends on classpath, library models, and analysis assumptions; can be resource-intensive, still subject to false positives/false negatives |

**Key distinction:** "Syntax" answers *what structure is the program written in?*; "semantics" answers *what do the names, types, and execution paths mean in this context?*. The `javac` compiler also checks syntax and types; static analysis tools add quality, latent-bug, and security rules, sometimes requiring deeper reasoning than standard compilation.

A simplified Java pipeline looks like this:

```mermaid
flowchart LR
    A["Source .java"] --> B["Tokenization (lexer)"]
    B --> C["Tokens"]
    C --> D["Parsing (parser)"]
    D --> E["AST"]
    E --> F["Name and type resolution"]
    F --> G["CFG / data-flow analysis"]
    G --> H["Apply rules, emit warnings"]
    P["Classpath, libraries, related source code"] --> F
    Q["Bytecode .class"] --> R["Read JVM instructions, build flow graph"]
    R --> G
```

The diagram shows steps that *may* exist; not every tool runs the entire pipeline. A trailing-whitespace check does not need a parser; a check for data reaching an SQL query typically needs to know which call actually executes SQL and how data reaches it.

## 2. Textual Checks: Viewing Code as a Character File

Textual rules rely on characters or lines; they can use string matching or regex. They fit **formatting style**, terminology lists, special directives in comments, or simple policies applied across all files.

For example, suppose there is a rule prohibiting trailing spaces at the end of lines and requiring review of `TODO` tags. A character-pattern search solves that quickly without parsing Java code.

However, when searching for `System.out.println` by scanning a file, all three locations below match the text pattern:

```java
class MessageDemo {
    String example = "System.out.println(\"hello\")"; // just a string

    void run() {
        // System.out.println("old code"); // comment
        System.out.println("real call");  // actual call
    }
}
```

If the goal is to forbid direct print calls in runnable code, the first two matches are **false positives**: strings and comments do not execute calls. Regex can add a few exceptions, but struggles to handle multiline literals, escapes, comments, and formatting variations consistently. Conversely, if the real goal is to find *every occurrence of the character string* for a documentation migration, textual scanning is exactly what is needed.

**When to use:** formatting rules, detecting tags in documentation/comments, rough pre-filtering before deep analysis. **Do not rely on a single string match alone to conclude that a dangerous execution path exists.**

## 3. Token Checks: Recognizing Lexical Units

A **lexer** reads characters and produces tokens such as `if` (keyword), `name` (identifier), `(`, `)`, `==` (operator), `"abc"` (literal). Whitespace and comments are usually skipped in the token stream passed to the parser, though many tools preserve them on a separate channel for style checks.

For instance, the following two statements are formatted differently but share the basic token sequence `if`, `(`, `ready`, `)`, `{`, `run`, `(`, `)`, `;`, `}`:

```java
if (ready) { run(); }

if(ready){
    run();
}
```

As a result, a token-based rule is unaffected by many whitespace differences. A token scanner can also skip the text `System.out.println` when it appears inside a literal or comment in the earlier example and keep only the actual code-token call.

Even so, the token `executeQuery` only tells us that this is a *name appearing in an expression*. Without symbol/type resolution, we do not yet know which method that name binds to or whether it is truly a sensitive JDBC API. Similarly, the token sequence `a == b` does not prove an invalid comparison: for integers, `==` is usually valid; for two `String`s, it compares **references**, which is usually wrong when content comparison is intended.

**When to use:** lexical rules, token conventions, pattern pre-filtering before more expensive stages. Token scanning does not replace a parser for understanding which condition an expression belongs to, or which scope a name resides in.

## 4. Syntactic Checks: Understanding AST Structure

A **parser** uses the Java grammar to build an *Abstract Syntax Tree (AST)*. The AST represents nesting relationships: a class declaration contains methods; a method contains `if` statements; an `if` condition may be a comparison expression; a call has a method name and an argument list.

For the snippet:

```java
if (user != null) {
    audit(user.getName());
}
```

a simplified AST can be pictured as:

```text
IfStatement
├── condition: BinaryExpression (!=)
│   ├── Name(user)
│   └── NullLiteral
└── then: Block
    └── ExpressionStatement
        └── MethodInvocation audit(...)
            └── MethodInvocation user.getName()
```

This is an educational structural illustration; actual node names vary by parser. An AST enables writing rules like "detect empty `catch` blocks" because it knows which `catch` attaches to which `try` and how many statements are in its body:

```java
try {
    service.send();
} catch (Exception e) {
    // ignore all errors
}
```

An AST rule detects an empty block even when whitespace and comment lines change. However, **not every empty `catch` is definitely a bug**: sometimes it is an intentional policy, requiring context inspection and proper documentation/justification. The AST provides structure only; it does not confirm the author's intent on its own.

An AST can also spot the expression `a == b`, but if you want to warn specifically about `String` content comparison, the rule needs **type information** (semantic level), rather than relying solely on the operator.

**When to use:** code-structure rules, grammar-aware code style, *code smells* with clear AST patterns, or as a foundation for deeper analyses.

## 5. Semantic Checks: Understanding Names, Types, and Possible Behavior

Semantic analysis comes in varying depths. Not all of the steps below are required for an analysis to be called "semantic":

1. **Name/symbol resolution:** which declaration does `db.executeQuery(...)` point to; two variables with the same name in different scopes are two distinct symbols.
2. **Type and API resolution:** does the expression have type `String`, `int`, `Connection`, or a subclass? Which method does an *overloaded* call actually invoke?
3. **Control Flow Graph (CFG):** from a statement, which `if` branches, loops, `return`, `throw`, `catch`, or `finally` blocks can execution reach?
4. **Data flow:** where is a value defined, can it be `null`, has a resource been closed, and does untrusted data reach a sensitive operation?
5. **Abstract interpretation:** instead of running with every concrete input, track an approximate state such as `NULL`, `NON_NULL`, `MAYBE_NULL`; merge states at branch join points so the analysis terminates in finite time.

### 5.1. Type Example: Same Syntax, Different Meaning

```java
int retries = 3;
boolean sameCount = (retries == 3);      // integer value comparison

String name = request.getParameter("name");
boolean isAdmin = (name == "admin");    // String reference comparison
```

On the last line, the goal is usually to compare *content*. It can be fixed to `"admin".equals(name)` to also avoid `NullPointerException` when `name == null`. An AST-only rule sees two identical `==` operators; a rule with type resolution distinguishes `int` from `String`. Sometimes `String` reference comparison is intentional, so warnings must be read in context.

### 5.2. CFG and Nullness Example: Path-Aware Checking

```java
static int length(String input) {
    if (input == null) {
        System.out.println("missing input");
    }
    return input.length(); // the input == null branch still reaches here
}
```

Simplified execution flow diagram:

```mermaid
flowchart TD
    A["input == null ?"] -->|Yes| B["Print message"]
    A -->|No| C["Skip if branch"]
    B --> D["input.length()"]
    C --> D
```

A check based solely on the presence of `if (input == null)` might mistakenly assume the variable is guarded. The CFG reveals that the `null` branch still reaches the `input.length()` access. If the print statement is replaced with `return 0;`, the `null` branch terminates early and the access below is safer according to the evidence within this method.

To reason about this, an analyzer can carry abstract information `input ∈ {NULL, NON_NULL}` along each branch. When encountering assignments, calls, or join points, it updates the information based on rules. This is the idea behind **abstract interpretation**; the level of detail depends on the tool and does not mean the analyzer actually tested every real input.

### 5.3. Security Example: From Data Source to Dangerous Use

```java
import java.sql.*;

class AccountLookup {
    void unsafe(Connection db, String email) throws SQLException {
        String sql = "SELECT id FROM account WHERE email = '" + email + "'";
        try (Statement stmt = db.createStatement();
             ResultSet rows = stmt.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getLong(1));
            }
        }
    }

    void safer(Connection db, String email) throws SQLException {
        String sql = "SELECT id FROM account WHERE email = ?";
        try (PreparedStatement stmt = db.prepareStatement(sql)) {
            stmt.setString(1, email);
            try (ResultSet rows = stmt.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}
```

In `unsafe`, if `email` comes from an HTTP request or an untrusted source, the value is concatenated into an SQL string and passed to `Statement.executeQuery`: this is a **data flow with SQL injection risk**. A *taint* analysis tracks **source** (untrusted origin) → **propagation** (string concatenation) → **sink** (SQL execution point). Merely looking at the variable name `sql` or searching for the string `executeQuery` is not enough to prove that path.

In `safer`, the statement uses the `?` parameter and `PreparedStatement.setString`, so the email value is passed as **data** rather than becoming part of the SQL syntax. Note: naming a method `safer` does not make it safe; the parameterization mechanism itself is the reason.

Cross-method taint analysis can be difficult when data passes through wrappers, callbacks, reflection, frameworks, or unmodeled libraries. Therefore, security warnings still require reading the **evidence path** and checking which sources, sinks, and intermediate operations the tool knows about.

## 6. How Do Source Code Analysis and Bytecode Analysis Differ?

For Java, there are two common entry points:

- **Source code `.java`:** the parser builds an AST; well-suited for reporting statement/expression locations, comments, formatting conventions, and suggesting quick fixes. To resolve types accurately, tools usually need the right JDK, classpath, and related sources/dependencies.
- **Bytecode `.class`/`.jar`:** the analyzer reads JVM instructions, jump branches, stack operations, calls, and compiled types; well-suited for checking built artifacts and libraries without source code. Information such as comments, original phrasing, some local variable names, and source syntax is gone or depends on debug metadata; generics may undergo *type erasure*.

Bytecode **still has instruction syntax and control-flow structure**, and tools can still perform semantic analysis on bytecode. Do not equate "source = syntactic" and "bytecode = semantic." For example, checking `null` risk can be done on a type-resolved AST or on bytecode instructions with a CFG; conversely, a trailing-whitespace rule only makes sense on source files.

Examples from the Java ecosystem (categorized by primary focus, **not strict boundaries**):

| Tool | Common focus area | Examples of suitable tasks |
|---|---|---|
| **Checkstyle** | Conventions/style from source, tokens, and AST | Naming, layout, braces, imports |
| **PMD** | Rules on source/AST, some data-flow checks depending on the rule | Empty `catch` blocks, code smells, bug patterns |
| **Error Prone** | Participates in Java compilation, using AST with types/symbols | Java bug patterns requiring type context |
| **SpotBugs** | Bytecode and data-flow patterns | Potential defects in compiled code |

This list helps guide tool selection; a specific rule ultimately determines which analysis level it needs. Capabilities and rule sets may vary by version and configuration.

## 7. Reading and Evaluating a Warning Properly

Consider a hypothetical warning:

```text
AccountLookup.java:6
SQL_INJECTION_RISK: Untrusted value 'email' reaches Statement.executeQuery
```

Verify in order:

1. **What is the rule claiming?** Here it claims an untrusted data flow reaches a query execution point, not merely "contains the word SQL."
2. **Where is the evidence?** Inspect the input source location, value propagation steps, and sink call; examine whether the execution path is feasible.
3. **Is the analysis context complete?** Missing classpath entries, libraries, wrappers, annotations, or generated code can cause the analyzer to reason inadequately.
4. **Does the code have real protection?** For SQL, parameterizing queries is far more grounded than renaming variables, deleting warning strings, or applying context-unaware manual escaping.
5. **Conclusion and action:** if it is a real bug (*true positive*), fix the root cause; if it is a false alarm (*false positive*), verify and document the rationale when suppressing; if a bug was missed (*false negative*), check tool limitations, rules, and configuration.

A very simple rule can be fast but noisy due to lack of context. A deep analysis can improve accuracy for a class of bugs, yet can also produce false positives when approximating branches or assuming library behavior. **There is no guarantee that "deeper level always means right."** When reading a warning, examine input data, the evidence path, and the rule's limitations.

## 8. Choosing the Check Level by Goal and Integrating into the Workflow

| Need | Reasonable starting level | Condition to upgrade |
|---|---|---|
| Forbid trailing spaces | Textual | Almost never needs an AST |
| Detect restricted tokens in code, ignoring comments | Token | Needs AST if restricting to a specific statement kind |
| Warn on empty `catch` | Syntactic/AST | Needs broader analysis to inspect error-handling behavior |
| Distinguish `String == String` from `int == int` | AST + types | Needs expression type resolution |
| Warn on potentially `null` dereference | Semantic + CFG/data flow | Needs to track branches, reassignments, and feasible paths |
| Find HTTP data flowing into JDBC | Semantic + cross-method taint when needed | Needs source, propagation, sink, and dependency models |

In a real Java project, check layers can be arranged as follows:

1. **IDE:** fast textual, token, AST rules, and built-in type analyses for feedback while editing code.
2. **Build:** run rules requiring compilation, classpath, or bytecode; manage rule configurations in the repository for reproducible results.
3. **CI:** re-run the same configuration, publish warnings by file/line/rule, prioritize new defects and severe issues; manage exceptions with rationale, avoiding ad-hoc rule toggling.
4. **Triage:** for warnings with potential security or quality impact, read the evidence path and re-check after fixing; for uncertain findings, confirm through code review or appropriate testing.

Adding multiple tools helps when they **complement observation levels and defect types**, but you also need to control duplicate warnings, runtime cost, and false-positive noise that causes teams to ignore important signals.

## 9. Self-Check on Classification

Determine the minimum reasonable level for each rule, then compare with the explanation:

| Scenario | Suitable level | Why? |
|---|---|---|
| A. Find lines containing `TODO:` in comments | Textual (or token if distinguishing comments is required) | The target is a character string; restricting strictly to comments requires recognizing comment regions. |
| B. Detect `catch (Exception e) {}` regardless of line breaks | AST | Needs to recognize the `catch` node and an empty body block. |
| C. Warn on `a == b` when both operands are `String` | AST + type semantics | Needs the types of `a` and `b`, not just the operator. |
| D. Prove the `input == null` branch still reaches `input.length()` | CFG + data-flow analysis | Needs to track execution paths and nullness state. |
| E. Warn on SQL injection when input passes through two helper methods before reaching JDBC | Interprocedural taint analysis | Needs to connect the data source, cross-call propagation steps, and sink. |

**Takeaway:** text recognizes *written characters*; tokens recognize *lexical units*; AST recognizes *program structure*; semantics reasons about *names, types, and possible behavior*. When encountering a Java warning, the first question should be: **what information did the tool observe to reach this conclusion?**
