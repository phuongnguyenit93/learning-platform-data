# The Role of Symbols and Types When Comparing Two API Calls

In the **Types and Semantics** chapter of module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, a foundational question is: **do two calls that look alike in Java code actually invoke the same API?** Conversely, can two differently written calls point to the same method?

To answer this, a static analyzer must look beyond raw text, tokens, and abstract syntax tree (**AST**) shape: it needs resolved **symbols**, expression **types**, and Java's method-selection rules. This information underpins detecting bugs and security risks in source code or bytecode, reading warnings, distinguishing *false positives*, and integrating Java analysis tools into IDEs, builds, and CI.

## 1. Learning Objectives and the Practical Problem

After this lesson, you will be able to:

1. Distinguish **a name appearing in source**, **a declaration symbol**, **a static type**, and **the method executed at runtime**.
2. Explain why a rule that merely matches names like `save`, `executeQuery`, or `println` easily conflates different APIs.
3. Compare two calls by **resolved method declaration**; know when you also need to inspect overloads, overrides, generics, parameter types, and data flow.
4. Read a Java warning with enough context to distinguish real defects, false reports, and cases where the tool lacks sufficient information.

Consider a minimal example:

```java
class Sender {
    void send(String text) { /* send text */ }
    void send(byte[] bytes) { /* send binary data */ }

    void demo() {
        send("hello");
        send(new byte[] {1, 2});
    }
}
```

Both lines contain the name `send`, yet Java selects **two different overload declarations**. If an analyzer wants to check binary data transmission, comparing the text `send` alone is insufficient; it needs to know the argument types and which method the call is bound to.

Here are the **levels of identification** to separate:

| Question | Information needed | What can be concluded |
|---|---|---|
| Do two source snippets share the text `send`? | Text / tokens | Only identical written identifier text |
| Do two calls share the shape `send(x)`? | AST | Identical syntactic shape and argument count |
| Do two calls reference the same **method declaration**? | Symbol and type resolution | Same method selected at compile time |
| Can two calls run the same **concrete implementation**? | Runtime types, override relations, and dispatch possibilities | Call target sets may overlap or differ |
| Do two calls have the **same behavior/outcome**? | Argument values, state, API contracts, and control/data flow | Requires deeper analysis; cannot be inferred from symbols alone |

**Rule of thumb:** *same name* does not mean *same method*; *same method symbol* does not mean *same runtime effect*.

## 2. What Is a Symbol?

A **symbol** in Java's semantic model represents a declared or referenceable entity: a class, interface, field, local variable, parameter, constructor, or method. When the parser builds an AST, it may create a node named `send`; the **name/symbol resolution** step uses scope, imports, types, and Java rules to link that node to the right declaration.

```java
class Example {
    private String label = "field";

    String read() {
        String label = "local";
        return label;
    }
}
```

In `return label`, the name `label` resolves to the **local variable**, not the field `Example.label`. Two identical names are **two different symbols**. This is called *shadowing*.

Similarly, in an API call, an expression can involve multiple symbol bindings:

```java
service.save(document);
```

- `service` references a variable/field and has a specific **static type**.
- `save` must resolve to a method callable on that **receiver type**.
- `document` is a typed expression; its type affects overload selection.
- The whole `service.save(document)` is a **method invocation** whose result type is determined by the selected method and may be refined by generic type inference.

For API comparison rules, a resolved method identifier is typically described by its **declaring type**, **method name**, and **declared parameter types**. In compiler APIs there is also a symbol/element object representing the declaration itself. **Return type is not used to distinguish methods differing only in return type in Java's overloading mechanism**; you cannot declare two Java methods with the same name and parameter list differing only in return type.

Note the terminology differences:

- **Declaration symbol**: the method chosen by the language, e.g., `Sender.send(String)`.
- **Call-site type**: can be affected by generics, receiver type, and target type; e.g., `List<String>.get(0)` has expression type `String`.
- **Runtime implementation target**: may be a subclass override; not always identical to the declaring class chosen in source.

## 3. Two Calls Written Alike That Point to Different Methods

### 3.1. Overloading: Static Type of Arguments Decides Selection

```java
class Printer {
    void print(Object value) {
        System.out.println("object");
    }

    void print(String value) {
        System.out.println("string");
    }

    void demo() {
        String str = "hello";
        Object obj = str;

        print(str);          // selects print(String)
        print(obj);          // selects print(Object)
        print(null);         // selects print(String): more specific than Object
        print((Object) null); // selects print(Object): explicitly cast type
    }
}
```

At runtime, `str` and `obj` hold references to the same `String` object, yet **overload selection occurs at compile time based on the static type of argument expressions**. Therefore, if a tool looks only at runtime types without applying overload rules, it can predict the wrong call.

When multiple overloads are applicable, Java uses applicability and specificity phases; mechanisms like **widening**, **boxing/unboxing**, **varargs**, and **generic type inference** can affect the outcome. For example:

```java
class Metrics {
    void record(long number) { }
    void record(Integer number) { }

    void demo() {
        int i = 1;
        Integer boxed = 1;
        record(i);       // selects record(long): primitive widening is preferred
        record(boxed);   // selects record(Integer): direct match
    }
}
```

Do not guess that whichever parameter looks intuitively "closer" will always win. Use the compiler's or semantic API's resolution result. If candidates have no single most-specific method, the call may **fail to compile**:

```java
class Ambiguous {
    void use(String x) { }
    void use(Integer x) { }

    void demo() {
        // use(null); // compilation error: neither String nor Integer overload is more specific
        use((String) null); // valid, selects use(String)
    }
}
```

### 3.2. Same Name and Argument Count Can Still Be Two Different APIs

```java
import java.util.List;
import java.util.Set;

class FactoryDemo {
    void demo() {
        List<String> a = List.of("x"); // java.util.List.of(...)
        Set<String> b = Set.of("x");   // java.util.Set.of(...)
    }
}
```

Both calls have the same name `of`, one string argument, and similar AST shapes, yet **the receiver and method owner differ**. A rule meant for `List.of` that only scans for `of(...)` will also flag `Set.of`, creating a *false positive*.

Even qualified-looking names can be shadowed or altered by imports. In non-trivial cases, **do not merely match written names**; resolve to the actual declaration symbol.

## 4. Two Differently Written Calls That Share the Same API Symbol

Differences in imports or syntax do not necessarily produce two different methods.

```java
import java.util.Collections;
import java.util.List;
import static java.util.Collections.emptyList;

class Lists {
    List<String> first() {
        return Collections.emptyList();
    }

    List<String> second() {
        return emptyList();
    }
}
```

In both cases, the compiler resolves to the **same declaration**, `java.util.Collections.emptyList()`. The first call explicitly writes the class name; the second uses a static import. If a rule searches for the substring `Collections.emptyList(`, it will **miss** the second call (*false negative*).

Another case:

```java
class Counter {
    void increment() { }

    void demo(Counter other) {
        increment();      // this.increment()
        this.increment(); // same declaration Counter.increment()
        other.increment();// same declaration Counter.increment()
    }
}
```

All three calls share the same **method symbol**, yet `other.increment()` invokes it on **a different receiver object**. In a stateful application, effects can differ even when the declaration is identical. Analyses must separate "same referenced API" from "same object and same effect."

## 5. Receiver Type and Runtime Dispatch

Comparing two calls does not stop at compile time if the rule asks **what code may execute**.

```java
class BaseFormatter {
    String format(Object value) {
        return "base:" + value;
    }
}

class JsonFormatter extends BaseFormatter {
    @Override
    String format(Object value) {
        return "json:" + value;
    }
}

class Demo {
    void run() {
        BaseFormatter a = new BaseFormatter();
        BaseFormatter b = new JsonFormatter();

        System.out.println(a.format(42)); // runs BaseFormatter.format
        System.out.println(b.format(42)); // runs JsonFormatter.format
    }
}
```

On both lines, the receiver's static type is `BaseFormatter`. Compile-time resolution selects the declaration `BaseFormatter.format(Object)`. Yet for overridden instance methods, **dynamic dispatch** selects the implementation according to the actual runtime class of the receiver object.

```mermaid
flowchart TD
    A["AST: a.format(42) and b.format(42)"] --> B["Static resolution: BaseFormatter.format(Object)"]
    B --> C{"Actual receiver type?"}
    C -->|BaseFormatter| D["BaseFormatter.format(Object)"]
    C -->|JsonFormatter| E["JsonFormatter.format(Object)"]
```

In static analysis, tools can use class hierarchy analysis, receiver types, possible instantiated object sets, or call graphs to approximate **possible runtime targets**. When the receiver type is an interface or superclass with multiple implementations, the target set may have more than one entry.

Key points:

- **Overloading** chooses among declarations with different signatures, primarily by static type at compile time.
- **Overriding** chooses the implementation of the same instance-method form via runtime dispatch, by the actual object class.
- **Static methods** are selected by class type/name at compile time, without dynamic dispatch like overridden instance methods; a static method of the same name in a subclass is *method hiding*, not overriding.
- `private` methods, `final` methods, constructors, and special invocations have their own binding rules; never apply a single dispatch assumption to every call.

Therefore, concluding "two calls have the same `ExecutableElement`/method symbol" only answers a question **about source-level binding**; it does not prove they always execute the same code, receive the same data, or yield the same outcome.

## 6. Generics Change Call-Site Types

Consider two calls to `get(0)`:

```java
import java.util.List;

class GenericDemo {
    void demo(List<String> names, List<Integer> scores) {
        String name = names.get(0);
        Integer score = scores.get(0);
    }
}
```

Both calls reference the same **generic declaration** `List<E>.get(int)`, yet in the contexts of `List<String>` and `List<Integer>`, the result type is substituted to `String` and `Integer`, respectively. If a rule inspects string results, comparing `get`'s symbol alone is not enough: it also needs **the type of the full expression at the call site**.

Java uses **type erasure** when compiling generics; source type details may no longer appear directly in bytecode descriptors. For `List.get(int)`, bytecode typically invokes a method returning `Object` at the erasure level, followed by compiler-inserted type checks/casts. Consequently, a bytecode analyzer wanting to see `String` and `Integer` as a developer sees them must leverage generic metadata when available, casts, and data flow.

Further note on **type inference**:

```java
import java.util.Collections;
import java.util.List;

class TargetTyping {
    List<String> strings() {
        return Collections.emptyList();
    }

    List<Integer> numbers() {
        return Collections.emptyList();
    }
}
```

Both calls use the same symbol `Collections.emptyList()`, yet different target types cause the generic method to be inferred with different type arguments. **Same symbol does not mean same specialized expression type.**

## 7. How Should API Comparison Rules Define "Same"?

Before writing a rule, define its goal. The notions of "same" below are not automatically interchangeable:

| Goal | Comparison basis to use | Example |
|---|---|---|
| Identify a specific overload | Resolved method symbol, owner, and parameters | `print(String)` differs from `print(Object)` |
| Identify an API regardless of import style | Method symbol | `Collections.emptyList()` and `emptyList()` |
| Identify a family of methods across an interface | Symbol + inheritance/override relations or API contract | Implementations of a service method |
| Forbid a specific API with untrusted data | Sink symbol + dataflow analysis | Concatenating input into `Statement.executeQuery(String)` |
| Check return-value type | Call-expression type, including generic inference | `List<String>.get(0)` |
| Prove two calls have the same effect | Receiver object, arguments, state, paths, and semantics | Two `counter.increment()` calls may increment different objects |

**Never build a custom "method ID" by concatenating method name and argument count** and treat it as a symbol relation. Owner types, overloads, inheritance, generics, imported calls, and library versions can break string concatenation.

An AST rule with semantic resolution typically follows this flow:

```mermaid
flowchart TD
    A["Find MethodInvocation in AST"] --> B["Get scope, receiver, and argument types"]
    B --> C["Resolve overload and method symbol"]
    C --> D{"Sufficient type/classpath info?"}
    D -->|No| E["Result indeterminate, preserve evidence limits"]
    D -->|Yes| F{"What does the rule ask?"}
    F -->|API declaration| G["Compare symbol/owner/signature"]
    F -->|Runtime implementation| H["Inspect overrides and possible call targets"]
    F -->|Security impact| I["Inspect CFG, source, propagation, sink"]
    G --> J["Warn with location and rationale"]
    H --> J
    I --> J
```

If a symbol cannot be resolved due to a missing classpath or syntax errors, the honest answer is usually **"unknown"**, rather than silently assuming matching names are the same API. Some rules intentionally use name-based heuristics for speed, but diagnostics should reflect the heuristic's certainty level.

## 8. JDBC Security Example: Similar Names, Different API Contracts

A common case in Java security static analysis is distinguishing SQL execution via `Statement` versus `PreparedStatement`.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

class UserSearch {
    void unsafe(Connection db, String name) throws SQLException {
        String sql = "SELECT id FROM users WHERE name = '" + name + "'";
        try (Statement st = db.createStatement();
             ResultSet rows = st.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getLong(1));
            }
        }
    }

    void parameterized(Connection db, String name) throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1, name);
            try (ResultSet rows = ps.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}
```

Points to distinguish:

| Call | Selected API | Role of data |
|---|---|---|
| `st.executeQuery(sql)` | `java.sql.Statement.executeQuery(String)` | Accepts a complete SQL statement string |
| `ps.executeQuery()` | `java.sql.PreparedStatement.executeQuery()` | Executes pre-prepared SQL with bound values |
| `ps.setString(1, name)` | `PreparedStatement.setString(int, String)` | Binds value `name` as a data parameter |

Both `executeQuery` calls look similar, yet they **differ in method declaration and parameter count**. If `name` is user-controlled, the string-concatenation version in `unsafe` risks SQL injection. The `parameterized` version uses a placeholder and parameter binding so `name` is not interpreted as SQL syntax in a value position.

For a real security rule, **the symbol only identifies the sink or API operation**. Determining whether injection exists also requires checking **data sources**, string propagation/concatenation, sanitization, and execution paths (*taint analysis*). A query using `PreparedStatement` can still be vulnerable if untrusted data was previously concatenated into the **SQL structure** rather than bound via value placeholders; calling `prepareStatement` alone does not guarantee safety.

Conversely, flagging every call named `executeQuery` as dangerous creates many *false positives*. Custom application APIs might also be named `executeQuery`; only resolving the owner/symbol reveals whether it is JDBC.

## 9. From AST to Real Java Code: Extracting Call Symbols

The **JDK** packages `com.sun.source.tree` and `com.sun.source.util` let you traverse ASTs; `javax.lang.model.element` gives access to resolved **elements** when the compiler has sufficient context. The following example demonstrates extracting the owner and method declaration from each call in a source file.

```java
import com.sun.source.tree.CompilationUnitTree;
import com.sun.source.tree.MethodInvocationTree;
import com.sun.source.util.JavacTask;
import com.sun.source.util.TreePath;
import com.sun.source.util.TreePathScanner;
import com.sun.source.util.Trees;
import java.util.List;
import javax.lang.model.element.Element;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public class InspectCalls {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Usage: java InspectCalls <source.java>");
        }

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("Must run with a JDK containing javac");
        }

        try (StandardJavaFileManager files =
                 compiler.getStandardFileManager(null, null, null)) {
            Iterable<? extends JavaFileObject> sources =
                files.getJavaFileObjects(args[0]);
            JavacTask task = (JavacTask) compiler.getTask(
                null, files, null, List.of("-proc:none"), null, sources);

            Iterable<? extends CompilationUnitTree> units = task.parse();
            task.analyze(); // resolve names and check types
            Trees trees = Trees.instance(task);

            for (CompilationUnitTree unit : units) {
                new TreePathScanner<Void, Void>() {
                    @Override
                    public Void visitMethodInvocation(MethodInvocationTree call,
                                                      Void unused) {
                        TreePath selectPath = new TreePath(
                            getCurrentPath(), call.getMethodSelect());
                        Element method = trees.getElement(selectPath);
                        if (method == null) {
                            System.out.println(call + " -> unresolved");
                        } else {
                            System.out.println(call + " -> "
                                + method.getEnclosingElement() + "." + method);
                        }
                        return super.visitMethodInvocation(call, unused);
                    }
                }.scan(unit, null);
            }
        }
    }
}
```

Sample `Demo.java` file to inspect:

```java
class Demo {
    static void send(String s) { }
    static void send(Object o) { }

    void run() {
        String text = "hello";
        Object any = text;
        send(text); // Demo.send(java.lang.String)
        send(any);  // Demo.send(java.lang.Object)
    }
}
```

Compile and run on **JDK 11+**:

```bash
javac InspectCalls.java
java InspectCalls Demo.java
```

The output displays signatures attached to their owners, conceptually showing:

```text
send(text) -> Demo.send(java.lang.String)
send(any) -> Demo.send(java.lang.Object)
```

In practice, `Element.toString()` and line formatting can vary across APIs/versions; **never parse printed strings backward as stable identifiers**. When implementing rules, work directly with `ExecutableElement`, `TypeElement`, `TypeMirror`, and compiler APIs. You must handle resolution failures, uncompilable source, classpaths, module paths, JDK versions, and code generation. The snippet above is a learning example, not a full analyzer.

Conceptually, comparing two calls within one analysis pass looks like:

```text
callA -> resolveMethodSymbol(callA)
callB -> resolveMethodSymbol(callB)

if both symbols are resolved:
    compare their declaration identities
else:
    report "unknown" / insufficient type context

if the rule concerns runtime behavior:
    also inspect possible dynamic targets, receivers and argument flows
```

When comparing declarations across **two separate compilation environments**, do not assume compiler object reference equality (`==`) holds across sessions. Compare by API contract and normalized identity info within the same dependency context, paying special attention to generics, inheritance, and library versions.

## 10. Source Code, Bytecode, and Project Context

In source code, the AST gives `MethodInvocation`; semantic resolution identifies the method and types. In bytecode, the JVM normally represents calls via instructions like `invokestatic`, `invokevirtual`, `invokeinterface`, or `invokespecial` (plus `invokedynamic` for dynamic linkage). Class names, method names, and **descriptors** in the constant pool help tools identify JVM-level bindings, yet dispatch must still be considered to know which implementations may run.

Example of how `send(String)` and `send(Object)` overloads are distinguished in the JVM (descriptor format):

```text
send(Ljava/lang/String;)V
send(Ljava/lang/Object;)V
```

In JVM descriptors, `V` denotes a `void` return; unlike Java's overload *method signature* rule, **bytecode descriptors include the return type**. When analyzing `.class` files, erased generics may require reading extra generic signatures/metadata. Comparing bytecode descriptors against source symbols therefore requires stating the **level** of comparison.

Contextual factors that easily change analysis results:

- **Classpath and dependency versions:** a new method, overloaded API, or library change alters resolution; missing dependencies leave symbols unresolved.
- **Imports and scope:** short names alone do not identify the owner, especially when multiple identically named types exist.
- **Inheritance and interfaces:** a call may bind to an inherited method; the runtime object decides the concrete override.
- **Generics and target types:** the same generic declaration can yield different expression types at each call site.
- **Reflection, proxies, dynamic loading, dependency injection:** exact runtime targets cannot always be deduced from source expressions alone; additional models and stated limitations are required.
- **Incomplete code in the IDE:** resolution may temporarily fail, whereas a build/CI run with a full classpath reaches clear conclusions.

## 11. Reading Warnings and Avoiding False Positives

Suppose a rule reports:

```text
UserSearch.java:12: API_CALL_RISK
Call executeQuery may receive concatenated user input.
Resolved target: java.sql.Statement.executeQuery(java.lang.String)
Evidence: parameter name -> string concatenation -> sql -> executeQuery
```

This is an **illustrative** format, not a specific tool's standard warning format. During triage, inspect in order:

1. **Is the API symbol right?** Does `executeQuery` belong to `java.sql.Statement` or a custom class? Which overload is called?
2. **Are types and receiver right?** Are classpath and parameter types available? Could this actually call `PreparedStatement.executeQuery()` with bound data?
3. **What does the rule actually conclude?** "Calls this API" differs from "untrusted data reaches this API."
4. **Is path evidence sufficient?** Are the data source, concatenations, branches, sanitization steps, and sink genuinely connected along a feasible path?
5. **What action is needed?** If the risk is confirmed, fix by properly parameterizing the query; if false, document the rationale and apply narrow, explained suppression if necessary.

| Symptom | Common analysis cause | How to improve |
|---|---|---|
| Flags `print(String)` when rule targets `print(Object)` | Matches by name/argument count | Resolve overloads using types |
| Misses `emptyList()` after static import | Searches for text `Collections.emptyList` | Compare resolved symbols |
| Flags a custom API as JDBC | Does not check owner/symbol | Verify actual declaring type |
| Misses dangerous override behavior | Checks only superclass declaration | Analyze possible dispatch targets |
| Reports the same error regardless of generic type | Compares only generic declaration | Read call-site expression type |
| Fails to resolve calls in CI | Missing classpath, module path, or matching JDK | Align analysis environment with build |

Conversely, symbol resolution still does not eliminate every false report: taint analysis might miss a safe sanitization step; the call graph might over-approximate too broadly; or a rule may hit an intentional exception. **A rule's accuracy depends on the question asked and the evidence the analyzer actually possesses.**

## 12. Integrating Rules into IDEs, Builds, and CI

A practical workflow for a Java project:

1. **Write the rule contract:** specify clearly whether matching by name, declaration symbol, override family, or dangerous behavior. Define positive and negative examples.
2. **Use appropriate semantic APIs:** for Java compilation, use AST + compiler symbols/types; for bytecode, identify call sites and descriptors and add dispatch/dataflow analysis where needed. Pick APIs matching the tool (e.g., Error Prone, PMD, and SpotBugs operate differently).
3. **Ensure consistent configuration:** use matching JDKs, language levels, dependencies, annotation processing, and module/classpaths across IDE, build, and CI; mismatched context causes wrong resolution or inconsistent results.
4. **Produce explainable warnings:** log the rule, source location, resolved owner and signature, and evidence path for dataflow-based rules. Avoid definitive claims when symbols are unresolved.
5. **Manage new warnings:** prioritize new issues, severity, and well-evidenced alerts; evaluate *false positives* via review, rule refinement, or documented suppression. Re-run analysis after fixes.

Integration should help developers understand **why** two calls are treated as identical or distinct. A good diagnostic is far more useful than printing "bad API" without naming the target method.

## 13. Self-Check Exercises

### Exercise 1: Overloading by Static Type

```java
class Api {
    static void log(Object x) { }
    static void log(String x) { }

    void test() {
        Object a = "ok";
        String b = "ok";
        log(a);
        log(b);
    }
}
```

**Question:** Do the two calls share the same symbol? Why doesn't `a`'s runtime value determine the overload?

### Exercise 2: Static Import

```java
import static java.util.Collections.emptyList;
import java.util.Collections;

class Demo {
    void use() {
        System.out.println(emptyList());
        System.out.println(Collections.emptyList());
    }
}
```

**Question:** Do the two `emptyList` calls point to the same declaration? What would a string-matching rule miss?

### Exercise 3: Overriding

```java
class Parent { void run() { } }
class Child extends Parent { @Override void run() { } }

class Demo {
    void call(Parent first, Parent second) {
        first.run();
        second.run();
    }
}
```

**Question:** Do the two calls share the same statically resolved method? Are they guaranteed to run the same implementation?

### Exercise 4: JDBC

**Question:** Do `Statement.executeQuery(String)` and `PreparedStatement.executeQuery()` have the same symbol? What else must be known before concluding SQL injection?

### Exercise 5: Generics

**Question:** Can `List<String>.get(0)` and `List<Integer>.get(0)` share the same declaration `List.get(int)`? Why does a rule checking return-value types still need further analysis?

### Suggested Answers

1. **Different overload symbols**: `log(Object)` and `log(String)`. Java picks overloads based on static types `Object`/`String` at the call site, even though at runtime `a` holds a `String`.
2. **Same declaration** `Collections.emptyList()`. Searching solely for `Collections.emptyList(` misses the call via static import.
3. **Same static declaration** `Parent.run()` (in `Parent` context). However, the receiver object may be a `Child`, so runtime can execute the override `Child.run()`.
4. **Different symbols**, differing in parameter lists. Concluding injection requires knowing whether the input source is untrusted, how the SQL string is built, where data flows, and whether parameter binding is properly used.
5. **They can share the generic declaration** `List<E>.get(int)`; the call-site types are `String` and `Integer` respectively, so the rule also needs the expression type after substituting type arguments.

**Takeaway:** when comparing two API calls, first ask: **are we comparing syntax, resolved declaration, runtime implementation, or behavior?** Symbols and types accurately answer compile-time API binding questions; to reason about bugs and security, connect receivers, arguments, CFGs, data flow, and analyzer assumptions.
