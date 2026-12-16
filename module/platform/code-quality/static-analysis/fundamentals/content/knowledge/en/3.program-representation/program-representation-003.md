# Concrete Syntax Trees (CST) and Abstract Syntax Trees (AST)

## 1. Where syntax trees sit in static analysis

When reading a Java program, a programmer recognizes variable declarations, expressions, method calls, conditionals, and loops. Static analysis tools must also recognize these constructs, but they must convert text into a **structured representation** so they can search, check, and reason consistently.

Two key representations at this stage are:

- **Concrete Syntax Tree (CST):** represents structure according to the language's syntactic components and closely follows grammar rules. Depending on the parser, punctuation, brackets, keywords, and token information are kept in the tree or linked to it.
- **Abstract Syntax Tree (AST):** represents meaningful programming constructs such as *variable declaration*, *addition*, *method invocation*, and *`if` statement*. It typically omits or normalizes some syntactic details unnecessary for analysis.

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, understanding CST and AST bridges **Java source code** with **control-flow graphs (CFG)**, **data flow**, **abstract interpretation**, and rules for detecting bugs or security risks. A syntax tree tells you *what constructs the program is written with*; to determine *which paths can execute* and *which values can reach a usage site*, tools typically must build additional semantic models or graphs.

**Learning objectives:** after this lesson, you can distinguish tokens, CST, and AST; read expression trees by operator precedence; point out the role of name and type resolution; explain the limits of AST-only rules; and know when to use Java source analysis vs. bytecode analysis tools.

## 2. From character stream to tree

Consider a Java statement:

```java
int total = price + tax * 2;
```

Before building the tree, an analyzer typically performs two related steps:

1. **Lexical analysis (lexing/tokenization):** groups characters into tokens such as `int` (keyword), `total` (identifier), `=` (operator), `price`, `+`, `tax`, `*`, `2` (integer), and `;` (statement terminator).
2. **Syntactic analysis (parsing):** verifies tokens against Java's grammar and builds a tree structure showing the relationships among them.

Whitespace and comments may be treated as *trivia* or stored via a separate mechanism rather than becoming executable-meaning AST nodes. Preserving source positions and text is vital for tools that display warnings on exact lines or auto-fix code.

Overall diagram:

```mermaid
flowchart TD
    A["Java source code"] --> B["Tokenizer (lexer)"]
    B --> C["Token stream"]
    C --> D["Parser"]
    D --> E["CST / parse tree"]
    E --> F["AST (constructed or normalized)"]
    F --> G["Name, type, and call resolution"]
    G --> H["CFG, data-flow analysis, checking rules"]
```

This is a **conceptual model**, not a requirement that every library create a CST object before creating an AST. Some parsers emit an AST directly during parsing; some provide a CST and an API for users to build an AST; some tools combine multiple steps into a single internal structure.

### Grammar explains why intermediate nodes exist

A miniature grammar for illustration—**not the full Java grammar**—could be written as:

```text
declaration -> type identifier "=" expression ";"
expression  -> term (("+" | "-") term)*
term        -> primary (("*" | "/") primary)*
primary     -> identifier | integer | "(" expression ")"
```

The rules `expression`, `term`, and `primary` let the parser represent multiplication's precedence over addition. In the example code, `tax * 2` is grouped into a sub-expression before combining with `price`.

## 3. CST: a tree closely following source form

An **illustrative CST** for the statement above can be sketched as follows (node names vary across parsers):

```text
LocalVariableDeclaration
├── Type
│   └── Keyword("int")
├── Identifier("total")
├── Token("=")
├── Expression
│   ├── Term
│   │   └── Identifier("price")
│   ├── Token("+")
│   └── Term
│       ├── Identifier("tax")
│       ├── Token("*")
│       └── IntegerLiteral("2")
└── Token(";")
```

The figure highlights two traits:

- **Intermediate nodes reflect grammar rules** such as `Expression` and `Term`. They explain the exact syntactic structure accepted by the parser.
- **Syntactic punctuation is explicitly represented:** `=`, `+`, `*`, `;`. With a full CST or attached token storage, tools can locate components for formatting or text editing.

**A CST is not strictly synonymous with the entire original text.** Some libraries omit whitespace or comments from the tree itself, even if they remain accessible via a source buffer or token table. When exact code reconstruction is required, check your library's contract for preserving tokens, positions, comments, and trivia.

### Cases that often need CST or original tokens

- **Formatters and style linters:** handling spaces, line breaks, brace placement, or commas.
- **Style-preserving refactoring/fix tools:** replacing an operator or branch while minimizing loss of nearby comments and formatting.
- **IDEs while the user types:** parsing incomplete code snippets, marking error regions, and updating trees as text changes.
- **Syntax error reporting:** pointing out extra tokens, missing tokens, or constructs violating the grammar.

CSTs are especially useful for tools that care about **how code is written**, alongside what that construct means.

## 4. AST: a tree keeping meaningful structure

For the same statement `int total = price + tax * 2;`, an **illustrative AST** might take the form:

```text
VariableDeclaration
├── type: int
├── name: total
└── initializer: Add
    ├── Name(price)
    └── Multiply
        ├── Name(tax)
        └── IntegerLiteral(2)
```

This structure focuses on a variable declaration whose initializer is an **addition** whose right operand is a **multiplication**. ASTs usually provide nodes or properties such as `VariableDeclaration`, `BinaryExpression`, `MethodInvocation`, `IfStatement`, `ReturnStatement`, and `ClassDeclaration` rather than generic grammar groupings.

Differences at a glance:

| Criterion | CST | AST |
| --- | --- | --- |
| Primary goal | Express the parsed syntactic form | Express meaningful programming structure |
| Punctuation details | Typically represented directly or via linked tokens | May be omitted or partially kept, depending on design |
| Grammar-driven nodes | Typically has many intermediate node layers | Typically condensed into expression and statement kinds |
| Formatting/comments | Often more convenient for source-preserving edits if tokens/trivia are stored | May lose details without positions, tokens, or separate source storage |
| Structural rule checks | Possible, but often requires traversing many grammar nodes | Usually more convenient for `if`, assignments, calls, and declarations |
| Semantic analysis | Requires adding name, type, and symbol-binding info | Also **requires** that info; AST alone is not enough |

### Operator precedence changes AST shape

These two statements have different expression structures:

```java
int a = price + tax * 2;
int b = (price + tax) * 2;
```

```text
a: Add                    b: Multiply
   ├── Name(price)           ├── Add
   └── Multiply              │   ├── Name(price)
       ├── Name(tax)         │   └── Name(tax)
       └── Literal(2)        └── Literal(2)
```

In `a`, multiplication happens first and then addition. In `b`, parentheses alter the grouping to addition first and then multiplication. An AST may still retain an *enclosed/parenthesized expression* node to preserve parentheses; the diagram omitted it to emphasize **operator structure**. Analyses and transformations must never arbitrarily strip parentheses if doing so changes structure or semantics—especially with floating-point numbers, integer overflow, or expressions with side effects.

### What does a Java program AST contain?

Example:

```java
class OrderService {
    int applyDiscount(int total, boolean vip) {
        if (vip) {
            return total - 10;
        }
        return total;
    }
}
```

Main node kinds visible:

```text
CompilationUnit
└── ClassDeclaration(OrderService)
    └── MethodDeclaration(applyDiscount)
        ├── ReturnType(int)
        ├── Parameter(total: int)
        ├── Parameter(vip: boolean)
        └── Block
            ├── IfStatement
            │   ├── condition: Name(vip)
            │   └── then: ReturnStatement
            │       └── Subtract(Name(total), IntegerLiteral(10))
            └── ReturnStatement(Name(total))
```

Exact organization depends on the library. For example, `total - 10` might be a `BinaryExpr` node with attribute `operator = MINUS` instead of a dedicated `Subtract` class. When using an AST library, read the API of the **actual node classes** rather than relying on conceptual diagram names.

Other features commonly appearing in Java ASTs include type/generic declarations, annotations, lambdas, method references, `try`/`catch`, `switch` expressions, and class/record declarations. The parser must support the Java syntax version used by the project.

## 5. Syntax is not semantics: from AST to symbol tables and types

An AST confirms that two expressions share the name `value`, but **that is not enough to conclude** both uses belong to the same variable. Consider:

```java
class Counter {
    private int value = 10;

    int calculate(int value) {
        return value + this.value;
    }
}
```

In `return value + this.value`, the first `value` refers to the **method parameter**, whereas `this.value` is the **instance field**. The two expressions differ syntactically; to identify the exact target declaration, a tool needs **name/symbol resolution** and scope information.

Continuing with a call:

```java
String s = "hello";
int n = s.length();
```

The AST shows a `length()` invocation on expression `s`. To know **which method** it calls, an analyzer must also look up the type of `s`, resolve members, argument types, and *overloading*. With *virtual dispatch*, determining the exact method body executed may also depend on the runtime object type.

Information layers commonly built atop or linked to the AST:

| Information | Answers the question |
| --- | --- |
| Scope and symbol table | Does this name refer to a parameter, local variable, field, or class? |
| Resolved type | What type does the expression have; which operators and calls are valid? |
| Target declaration (*symbol binding*) | Which specific declaration does a variable read or call bind to? |
| Inheritance/dispatch relationships | For a given call, which implementations could be chosen at runtime? |
| Source range | Which text span should be warned on, underlined, or edited? |

Many tools call the combination of an AST and these semantic links a **typed AST / resolved AST**. This is a key foundation for rules on type safety, API misuse, and parts of security analysis.

## 6. How do ASTs and other program models work together?

An AST describes the **nested structure of a program**. However, advanced static analysis problems typically require additional representations:

```mermaid
flowchart LR
    A["Java AST"] --> B["Types + symbols + call bindings"]
    B --> C["CFG: control-transfer paths"]
    C --> D["Data-flow / abstract interpretation"]
    D --> E["Bug and security warnings"]
    B --> F["Call graph: method call relationships"]
    F --> D
```

| Representation | Primary relationship | Best suited for questions like |
| --- | --- | --- |
| CST | Grammar nodes and source tokens | What is the exact syntax, where is punctuation? |
| AST | Meaningful syntactic constructs and parent–child relations | Which assignment, call, or `if` statement is this? |
| CFG (*Control-Flow Graph*) | Edges between blocks that can execute next | Where can control go after `if`? Where does a loop jump back? |
| DFG / data-flow analysis | Definition–use relations and reachable values | Which values can reach this read? Can the variable still be `null`? |
| Call graph | Possible call relationships between methods | Through which calls can data travel? |
| JVM bytecode | Compiled virtual execution instructions | What can a tool check when source code is absent? |

For example, with:

```java
static int nameLength(String name) {
    if (name == null) {
        return 0;
    }
    return name.length();
}
```

The AST shows an `IfStatement` and two `ReturnStatement`s, where the `if` branch compares `name` to `null`. The **CFG** shows that the path reaching `name.length()` must pass through the `name != null` branch (since the `name == null` branch already `return`ed). **Data-flow analysis** uses that branch condition info to deduce that the subsequent `length()` call is guarded.

If a checker simply scans the AST for `.length()` calls on reference-type variables, it could falsely warn on this example. That is a common source of **false positives** in naive analysis rules.

### Source AST and bytecode are not a single tree form

Java is compiled into JVM bytecode. From source `if` or `while`, the compiler typically generates jump instructions and stack/local-variable operations; details like parentheses or exact loop syntax may not remain intact in bytecode.

```java
static boolean positive(int x) {
    return x > 0;
}
```

A compiler may emit compare, jump, and boolean-return instructions (or equivalent representations). **Bytecode** analyzers like SpotBugs build their own models from JVM instructions; **source** analyzers like JavaParser or IDE semantic engines operate on ASTs. Do not assume you can reconstruct the exact original AST, comments, or formatting from `.class` files.

## 7. How to write an AST checking rule

An AST-based rule typically follows three steps: **traverse the tree**, **match a node pattern**, and **report location and message**. Illustrative example: finding `if` statements whose condition is the constant `true`.

```java
class Demo {
    static void send() {
        if (true) {
            System.out.println("Sent");
        }
    }
}
```

Pseudocode using conceptual node kind names:

```text
visit(node):
    if node.kind == IfStatement:
        condition = node.condition
        if condition.kind == BooleanLiteral
           and condition.value == true:
            report(condition.sourceRange,
                   "If condition is always true")

    for each child in node.children:
        visit(child)
```

This rule only matches `if (true)` directly. Given `if (2 > 1)`, the AST represents `>` with two operands; concluding the condition is always true requires **constant evaluation**. Given `if (flag)`, proving it is always true requires data on how `flag` is assigned and the paths reaching the condition.

### Practice inspecting an AST with JavaParser

The following snippet uses **JavaParser**, an external library outside the JDK, to parse source code and list binary operations. A `javaparser-core` dependency compatible with your Java version must be added to the project before running:

```java
import com.github.javaparser.StaticJavaParser;
import com.github.javaparser.ast.CompilationUnit;
import com.github.javaparser.ast.expr.BinaryExpr;

class AstWalk {
    public static void main(String[] args) {
        String source = "class Calc { int run(int p, int t) { return p + t * 2; } }";
        CompilationUnit unit = StaticJavaParser.parse(source);

        unit.findAll(BinaryExpr.class).forEach(expr -> {
            System.out.println(expr.getOperator() + " -> " + expr);
        });
    }
}
```

The output will show **two `BinaryExpr` nodes**: an outer one for `+`, and an inner one for `*`. Line printing order depends on the API's traversal mechanism; the key takeaway is the nested structure of the expression. This example analyzes **syntax** and does not yet need the actual types or declarations of `p` and `t`.

Across other libraries, APIs and position/comment retention vary. For example:

- **JavaParser:** convenient for traversing/transforming Java source ASTs; resolving declarations and types requires configuring an appropriate symbol solver.
- **Eclipse JDT AST:** integrated with the Eclipse ecosystem; provides binding APIs to query symbol/type info when the analysis environment is properly configured.
- **ANTLR:** generates lexers and parsers from grammars; typically produces grammar-driven parse trees from which applications can construct ASTs.
- **Tree-sitter:** creates syntax trees supporting incremental updates and handling code under active editing; often suitable for highlighting/editor tools, though Java semantic reasoning still requires additional layers.

No tool automatically turns every syntactic rule into sound verification across all execution paths.

## 8. When do AST rules easily yield wrong conclusions?

### Case 1: two expressions look identical but have side effects

```java
if (nextValue() == nextValue()) {
    System.out.println("equal");
}
```

The two calls have the same name and arguments, but they **execute twice**. If `nextValue()` mutates state or reads new data, the results may differ. Any rule that sees two identically shaped AST subtrees and automatically concludes `x == x` is always true will be wrong here. Expression kind, *purity*, side effects, and operator semantics must be considered.

### Case 2: shorter syntax changes behavior

```java
Boolean enabled = null;
if (enabled == true) {
    System.out.println("enabled");
}
```

Comparing `enabled == true` uses `Boolean` *unboxing*; **if `enabled` is `null`, it throws `NullPointerException`**. Simplifying to `if (enabled)` also performs unboxing and still throws. By contrast, `if (Boolean.TRUE.equals(enabled))` is safe when `enabled == null` and evaluates to `false`. Automated fix suggestions must check **types, nullability, and semantics**; the AST only reflects written structure.

### Case 3: same method name, different APIs

```java
String text = "abc";
int count = text.length();
```

You cannot conclude solely from the name `length` that every `length()` call is `String.length()`. You must resolve **receiver type**, method declaration, and related types. Rules checking sensitive APIs—for instance detecting a SQL execution call—need even more accurate resolution to avoid falsely flagging custom methods with the same name.

### Case 4: a statement is only safe on a specific path

```java
static int size(String s) {
    if (s == null) {
        return 0;
    }
    return s.length();
}
```

A checker looking only at `MethodInvocation` with a reference-type receiver might flag a potential `null` dereference. A warning is only accurate if the tool has analyzed branch conditions and still found a path capable of calling `s.length()` when `s == null`.

**Rule of thumb:** ASTs are very useful input for syntactic rules, but when conclusions depend on **runtime values**, tools usually need type resolution, control flow, data flow, and call modeling.

## 9. Automated code fixes: preserving positions, parentheses, and comments

Suppose a tool wants to simplify a redundant condition:

```java
// Check account status
if (active == true) {
    notifyUser(); // Send notification
}
```

A simple AST transformation can produce `if (active)` when `active` is of **primitive `boolean` type**, because the two expressions share the same logical value. If `active` is `Boolean`, that transformation preserves the unboxing behavior on `null`, though other type-related reasoning and fixes must be carefully checked. A reliable code-fix engine needs to:

1. Verify **applicability conditions** based on syntax as well as required types/semantics.
2. Obtain accurate **source positions** for the span to replace.
3. Preserve **comments**, line breaks, and unrelated code when constructing the patch.
4. Maintain **operator precedence** and parentheses so program behavior does not change unexpectedly.
5. Re-parse the fix to ensure valid syntax, then verify functionality via appropriate steps in the development workflow.

For instance, when replacing `a * (b + c)` with another expression, parentheses must not simply be stripped because doing so alters evaluation order. The AST gives operator grouping, while tokens/CST or a *pretty printer* helps produce a properly formatted patch.

### Incomplete code and error recovery

When a developer has only typed `if (user != )`, the program is not yet valid. A parser accepting only complete code may return an error; an IDE parser may create **error nodes**, **missing nodes**, or a partial tree to keep supporting suggestions and squiggles. In that state, rules should avoid drawing confident inferences on incompletely parsed nodes. Error recovery capability depends on the specific parser—it is not a property every AST possesses.

## 10. Practice identifying CST, AST, and semantic info

**Exercise 1 — Operator precedence**

```java
int result = 4 + 2 * 3;
```

Is the root node of the initializer expression `Add` or `Multiply`? If parentheses are added to make `(4 + 2) * 3`, how does the tree change?

**Exercise 2 — CST/AST differences**

```java
int sum = (a + b);  // note
```

In a tool that must preserve parentheses, `;`, whitespace, and comments for automated code fixes, should it also consult CST/tokens/source or rely solely on an AST that stripped all details?

**Exercise 3 — Name resolution**

```java
class Example {
    int id;
    int read(int id) {
        return id + this.id;
    }
}
```

Do the two `id`s in the `return` expression refer to the same declaration? What information is needed to confirm?

**Exercise 4 — From AST to CFG**

```java
static int safeLength(String s) {
    if (s == null) return 0;
    return s.length();
}
```

Why is a rule that merely looks for `s.length()` in the AST insufficient to accurately report a `null` dereference bug?

<details>
<summary>Answers and explanations</summary>

1. The root is `Add`, with right operand `Multiply(2, 3)`. With `(4 + 2) * 3`, the root is `Multiply` and the left operand is `Add(4, 2)`.
2. A mechanism preserving source syntax—such as CST, tokens/trivia and source ranges, or an AST supporting lexical preservation—is needed. An AST that has discarded all such details is insufficient to reconstruct the original text accurately.
3. No. The standalone `id` is the method parameter; `this.id` is the instance field. Systematic resolution requires scope, target declaration, and symbol binding.
4. The `s == null` branch returns immediately. The CFG shows the call on the remaining path is reachable only when `s != null`; path-sensitive analysis can confirm this. An AST alone does not encode that data-flow conclusion.

</details>

## 11. Takeaways when reading Java analysis tools

**CST** helps read and manipulate syntactic form; **AST** provides a convenient programmatic structure for rules; **symbol/type resolution** identifies actual objects and methods; **CFG and data-flow** support reasoning about execution paths and value states. When reading a warning, determine which layers of information the tool had: did it merely match an expression pattern, or did it prove a condition along feasible control-flow paths?

Making this distinction helps evaluate warning quality, identify false positives, and choose the right approach when integrating Java source or bytecode analysis into IDEs, builds, and CI.
