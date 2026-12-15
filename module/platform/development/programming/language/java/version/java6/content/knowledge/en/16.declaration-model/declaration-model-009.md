# Limitations on Accessing Method Bodies Through the Java Declaration Model

## 1. Nature of the Problem

In annotation processing (JSR 269), a processor typically holds an `Element`, `TypeElement`, or `ExecutableElement` representing classes, methods, and constructors. These objects describe **declarations** and **types**, not the full statement tree of the source code.

Central question: **Can you retrieve a method body (`{ ... }`), `if`/`return` statements, expressions, or method calls using only `ExecutableElement` or `Elements`?**

**No.** The `javax.lang.model` declaration model API lets you read **names, modifiers, signatures, parameters, return types, throws clauses, annotations, and relationships with other declarations**, yet there is **no standard method such as `ExecutableElement.getBody()`**. Likewise, `Elements` is not a parser and does not expose statement/expression trees.

To analyze a method body **when the compiler has a source tree available**, an application running on `javac` can use the **public Compiler Tree API** in module `jdk.compiler`:

- `com.sun.source.util.Trees`: maps an `Element` to its source syntax tree or `TreePath`.
- `com.sun.source.tree.MethodTree`: method declaration in syntax tree form, providing `getBody()`.
- `com.sun.source.tree.BlockTree` and other `Tree` kinds: statements and expressions inside the body.
- `com.sun.source.util.TreePathScanner`: traverses the syntax tree, e.g., to find `MethodInvocationTree`.
- `Trees.getElement(TreePath)` and `Trees.getTypeMirror(TreePath)`: retrieves symbol/type information for a node when resolved by the compiler environment.

This is a **publicly documented JDK API**, **not** internal implementation classes under `com.sun.tools.javac.*`. Even so, it is an **extension for compiler environments supporting `com.sun.source`** (typically `javac`), not a mandatory contract across every JSR 269 implementation. When no source tree exists, method bodies cannot be treated as guaranteed by the declaration model.

This lesson focuses on that boundary, when to use each API layer, null-return cases, risks, and a **runnable Java 17+ program**.

### Learning Outcomes

After this lesson, you will know:

1. Which method data `ExecutableElement` does and does not expose.
2. Why `Element.getEnclosedElements()` and `Elements.getAllMembers()` do not find statements inside a body.
3. The difference between **having no source tree** and **having a source declaration whose method has no body**.
4. How to retrieve `TreePath`, `MethodTree.getBody()`, and traverse with `TreePathScanner` when running with `javac`.
5. How to handle classes from JARs/classpath, abstract/default/native methods, generated sources, multiple processing rounds, and module compatibility.
6. How to test a body-analyzing processor without depending on JDK internals.

## 2. The Declaration Model: What Can It Read?

### 2.1. `ExecutableElement` Is an Executable Declaration

`javax.lang.model.element.ExecutableElement` models **method**, **constructor**, and certain initializer declarations per the model contract, including methods of annotation interfaces. Key members:

| API | What can be read? | Is it the method body? |
| --- | --- | --- |
| `getSimpleName()` | Method name; constructors follow a specific naming rule | No |
| `getModifiers()` | `public`, `static`, `abstract`, `final`... | No |
| `getParameters()` | List of `VariableElement` representing parameters | No |
| `getReturnType()` | `TypeMirror` of return type, or `void` when applicable | No |
| `getThrownTypes()` | Types listed in `throws` | No |
| `getTypeParameters()` | Type parameters of a generic method | No |
| `getReceiverType()` | Receiver type per the API contract, when present | No |
| `isVarArgs()` | Whether varargs is used | No |
| `isDefault()` | Whether it is an interface `default` method | No |
| `getDefaultValue()` | Default value of an **annotation element** | **No** |
| `asType()` | `ExecutableType` of the declaration | No |
| `getAnnotationMirrors()` | Annotation metadata attached to the declaration | No |
| `getEnclosingElement()` | Class/interface enclosing the method | No |

Example:

```java
ExecutableElement m = /* method obtained from RoundEnvironment */;

String name = m.getSimpleName().toString();
int paramCount = m.getParameters().size();
String returns = m.getReturnType().toString();
boolean isAbstract = m.getModifiers().contains(Modifier.ABSTRACT);
```

*This is a non-standalone illustrative snippet: `m`, `Modifier`, and imports belong inside a real processor.* This information is sufficient for validating signatures, generating adapters, or emitting compiler errors **without inspecting the implementation body**.

### 2.2. `getDefaultValue()` Is Unrelated to `return` in a Method Body

This is a frequent API misunderstanding. For an annotation interface:

```java
public @interface Rule {
    int limit() default 10;
}
```

`ExecutableElement.getDefaultValue()` on annotation member `limit` returns the default value `10`. It **cannot** be used to extract `return 10;` from a method inside a class:

```java
public int limit() {
    return 10;
}
```

The two declarations have entirely different meanings in the Java language.

### 2.3. `getEnclosedElements()` Does Not Traverse Statements

`ExecutableElement` has related declared elements such as parameters and type parameters. However, `return`, `if`, `while`, assignments, or method calls inside a block **are not** `Element`s enclosed in the usual declaration sense.

`TypeElement.getEnclosedElements()` returns **members declared directly** in the class such as fields, methods, constructors, and nested types; it does not imply deep parsing of method bodies.

`Elements.getAllMembers(type)` also includes **inherited members**, yet still returns only declarations, not statements inside inherited methods.

### 2.4. `TypeMirror` Describes Types, Not Code

`m.getReturnType()` and `m.getParameters().get(0).asType()` return type models. `Types.isSameType` or `Types.isAssignable` can check type relationships, but they are not designed to recover `return` statements, call sites, or execution order.

**Key takeaway:** `Element/Elements` answers "what is declared?". `TypeMirror/Types` answers "what types and type relationships exist?". Only the Compiler Tree API can answer "what syntax nodes appear in the source?", provided source is available.

## 3. Why Cannot Method Bodies Be Read Portably via JSR 269?

A processor may be invoked on symbols originating from:

- `.java` files currently being parsed by `javac`.
- Generated source files produced in an earlier annotation processing round.
- Precompiled classes located in a directory/JAR on the classpath.
- Modules in the JDK or another named module.
- Compiler-synthesized/modeled declarations that have no straightforward source node.

`javax.lang.model` deliberately models shared declaration semantics so compilers are not forced to supply a method AST for every source. When a class is seen only as a `.class` file, **bytecode does not contain the verbatim Java source body**; many source details such as comments, expression phrasing, or syntactic sugar are gone or lowered.

Consequently:

- You cannot assume `ExecutableElement` carries a syntax tree.
- You cannot derive `getBody()` from `getParameters()` or `getEnclosingElement()`.
- You cannot use runtime reflection expecting source statements. `java.lang.reflect.Method` likewise exposes only signatures, modifiers, and annotations, not method body source.
- You cannot rely on `getDocComment(...)` and treat Javadoc as code. Javadoc comments are documentation and may be completely absent.
- You cannot look solely at a method signature to conclude which methods it **calls** internally.

When the requirement is solely **declaration contract validation**, such as "the method must be `public`, non-`static`, returning `CompletableFuture<T>`", keep the logic in the declaration model. Do not introduce a dependency on syntax trees unnecessarily.

## 4. The Public Compiler Tree API: The Path When Source Exists

### 4.1. Module and Packages

The API serving Java compiler ASTs resides in module `jdk.compiler`:

| API | Role |
| --- | --- |
| `com.sun.source.util.Trees` | Bridge between the compiler `Element` model and source trees. |
| `com.sun.source.util.TreePath` | A node together with the path from the compilation unit to that node. |
| `com.sun.source.tree.MethodTree` | Method/constructor declaration AST, providing `getBody()`. |
| `com.sun.source.tree.BlockTree` | Block of statements inside a concrete method body. |
| `com.sun.source.tree.MethodInvocationTree` | Method call node in source. |
| `com.sun.source.util.TreePathScanner` | Path-aware walker for deep traversal. |
| `com.sun.source.util.TreeScanner` | Tree walker when paths are unnecessary. |
| `com.sun.source.util.SourcePositions` | Character offsets of source nodes when available. |

**The package name `com.sun.source.*` does not mean "unsupported internal API".** Those types are **publicly documented interfaces and classes in module `jdk.compiler`**. Nevertheless, running an annotation processor on a compiler other than `javac` **does not guarantee** `Trees.instance(processingEnv)` is available.

If a program is a **named module** and uses both JSR 269 and the Compiler Tree API, declare the appropriate modules in `module-info.java`, for example:

```java
module demo.processor {
    requires java.compiler;
    requires jdk.compiler;
    provides javax.annotation.processing.Processor
            with demo.processor.BodyProcessor;
}
```

*This illustrates a module declaration for a properly modularized processor.* The hands-on example uses the classpath and does not require `module-info.java` or service registration because `javac` is given `-processor` explicitly.

### 4.2. Obtaining `Trees` from `ProcessingEnvironment`

In a processor running under `javac`:

```java
private Trees trees;

@Override
public synchronized void init(ProcessingEnvironment env) {
    super.init(env);
    try {
        trees = Trees.instance(env);
    } catch (IllegalArgumentException unsupported) {
        trees = null;
    }
}
```

`Trees.instance(env)` can throw if there is no implementation matching the processing environment. Therefore, code targeting multiple compilers should have a fallback path:

- If the processor feature **only** needs signature checks: proceed using `Element` when `trees == null`.
- If body analysis is mandatory: emit a clear diagnostic such as "this compiler does not provide source trees" or intentionally fail the build; do not silently pretend every method lacks a body.
- If another plugin/compiler-specific AST is needed, define its contract and coupling explicitly; do not call it a portable JSR 269 API.

### 4.3. From Method Element to `MethodTree`

A common pattern:

```java
TreePath path = trees == null ? null : trees.getPath(method);
MethodTree tree = path != null && path.getLeaf() instanceof MethodTree
        ? (MethodTree) path.getLeaf()
        : null;
BlockTree body = tree == null ? null : tree.getBody();
```

This is an illustrative snippet with `ExecutableElement method` inside a processor, importing `TreePath`, `MethodTree`, `BlockTree`.

**Three states must be distinguished:**

1. **No `TreePath`**: `trees == null` or `trees.getPath(method) == null`. The compiler provides no source tree for this element; for instance, because the method comes from a JAR or `.class` file.
2. **`MethodTree` exists, `getBody() == null`**: the source declaration is present, yet the method has no block body; typical for `abstract` methods on interfaces/classes, or `native` methods.
3. **`MethodTree` and `BlockTree` exist**: AST statements inside the body can be traversed.

**Do not collapse states 1 and 2 into the same error.** In practice they carry distinct meanings: "cannot observe source implementation" versus "declaration has no source block implementation".

`Trees.getTree(ExecutableElement)` also returns `MethodTree` directly if found, or `null` otherwise. `getPath(...)` is often more useful for further analysis because it retains the compilation unit and enclosing node context.

## 5. Traversing Statements and Expressions in `MethodTree`

When `body != null`, you can inspect:

```java
List<? extends StatementTree> statements = body.getStatements();
```

`StatementTree` has many subtypes:

| Node | Syntactic construct |
| --- | --- |
| `ReturnTree` | `return expression;` statement |
| `IfTree` | `if/else` conditional |
| `ForLoopTree`, `EnhancedForLoopTree` | Standard `for` and enhanced `for` loops |
| `WhileLoopTree`, `DoWhileLoopTree` | Loop statements |
| `TryTree` | `try`, catches, and finally/resources |
| `ThrowTree` | `throw` statement |
| `VariableTree` | Local variable declaration |
| `ExpressionStatementTree` | Expression used as a statement |
| `SwitchTree` or `SwitchExpressionTree` | Switch statement or switch expression |
| `SynchronizedTree` | `synchronized` block |

A method call such as `Math.abs(n)` is a `MethodInvocationTree`, often nested **deep inside an expression** like `return Math.abs(n);`; iterating only top-level `body.getStatements()` is insufficient if you want to find every invocation node.

### Context-Aware Scanner

`TreePathScanner<R, P>` can capture each invocation:

```java
private static final class CallCounter
        extends TreePathScanner<Void, Void> {
    int count;

    @Override
    public Void visitMethodInvocation(
            MethodInvocationTree tree, Void unused) {
        count++;
        return super.visitMethodInvocation(tree, unused);
    }
}

// Only scan when methodPath and MethodTree.getBody() are present.
CallCounter counter = new CallCounter();
counter.scan(methodPath, null);
System.out.println(counter.count);
```

This is an **illustrative snippet, not a standalone Java file**. `methodPath` is the method's `TreePath`. `scan(methodPath, null)` walks the method declaration's subtree, including syntax underneath. Hence `count` is the **count of `MethodInvocationTree` syntax nodes scanned**, **not** "how many times the method ran at runtime". An invocation inside a loop yields one syntax node regardless of runtime iterations; an unreached branch is still counted.

Also watch out for nested lambdas, anonymous classes, local classes, and annotation syntax: a scanner may visit nested code, which does not mean all invocations execute directly in the outer method's control flow. If bounded analysis is required, customize the visitor to skip out-of-scope subtrees.

### Linking a Syntax Node Back to a Declaration

To know which **method** an invocation `helper(value)` calls, do not rely solely on `tree.getMethodSelect().toString()`. Resolve the symbol via:

```java
@Override
public Void visitMethodInvocation(
        MethodInvocationTree node, Void unused) {
    Element target = trees.getElement(getCurrentPath());
    if (target instanceof ExecutableElement called) {
        // Inspect called.getEnclosingElement(), name, and signature.
    }
    return super.visitMethodInvocation(node, unused);
}
```

This is an **illustrative pattern for a scanner holding `Trees trees`**, not part of the main demo. `getElement(TreePath)` may return `null` if the symbol is unresolved or the path is inapplicable. For generic methods/overloads, use the symbol and type model; do not guess from method name strings.

## 6. Comparing Different Kinds of Methods

| Scenario | Does `ExecutableElement` have declaration info? | `TreePath` available? | `MethodTree.getBody()` |
| --- | --- | --- | --- |
| Instance method compiled from source | Yes | Usually yes when `javac` provides trees | `BlockTree` if source declares a body |
| Interface `default` method with body | Yes | Usually yes when source is available | `BlockTree` |
| `abstract` method declared in source | Yes | May exist | `null` because there is no body |
| `native` method in source | Yes | May exist | `null` because body is `;` |
| Dependency method read only from `.class` or JAR | Yes if symbol loads | Typically **`null`** | Not accessible via source tree |
| Generated source from an earlier processor round | Yes once added to model | May exist in the proper round when trees are supported | Depends on generated source |
| Method from JDK module/classpath binary | Yes if resolved | Should not be expected | No source AST by contract |
| Compiler implementation not supporting `Trees` | Yes per JSR 269 | Not guaranteed | Compiler Tree API unavailable |

The table describes **API capabilities**, not a rule forcing all compilers to behave identically. In particular, **check for `null` on both the source path lookup and `getBody()`**.

A method **without a Java source body** can still have runtime behavior via concrete subclasses or a native implementation. Conversely, an interface `default` method **does have a source body** even though it lives inside an interface. Do not assume "interface methods never have bodies".

## 7. Complete Example: Inspecting Bodies When Source Exists, Not Guessing from `.class`

The demo creates an annotation processor running on JDK 17+ that combines both APIs:

- `ExecutableElement`: reads **return type** and **parameter count** regardless of whether a method has a body.
- `Trees.getPath(method)`: checks whether a source tree is available.
- `MethodTree.getBody()`: distinguishes a method with a body from an abstract method.
- `TreePathScanner`: counts **syntactic invocations** in source methods that have bodies.
- `Elements.getTypeElement("demo.lib.Binary")`: looks up a **precompiled dependency** and verifies it exposes a signature while having **no source path** in the fixture.
- `Filer.createSourceFile`: generates `BodyReport.java` so the application can print the inspection results.

### 7.1. Directory Tree

```text
method-body-demo/
├── src/
│   └── demo/
│       ├── api/
│       │   └── CheckBody.java
│       └── processor/
│           └── BodyProcessor.java
├── lib/
│   └── demo/lib/
│       └── Binary.java
├── app/
│   └── demo/app/
│       ├── Rules.java
│       ├── Calculator.java
│       └── Main.java
└── build/
    ├── library/        # Precompiled Binary.class
    ├── processor/      # Annotation and processor classes
    ├── generated/      # BodyReport.java
    └── classes/        # App classes and BodyReport.class
```

In the final application compile step, **`Binary.java` is not a source input**; `javac` sees only `Binary.class` on the classpath. This condition is essential to test the absence of a source AST.

### 7.2. `src/demo/api/CheckBody.java`

```java
package demo.api;

import java.lang.annotation.*;

@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.METHOD)
public @interface CheckBody {}
```

The processor only needs the annotation in source, without retaining it in runtime bytecode. `@Target(METHOD)` prevents users from accidentally placing the annotation on fields or classes.

### 7.3. `src/demo/processor/BodyProcessor.java`

```java
package demo.processor;

import com.sun.source.tree.MethodInvocationTree;
import com.sun.source.tree.MethodTree;
import com.sun.source.util.TreePath;
import com.sun.source.util.TreePathScanner;
import com.sun.source.util.Trees;

import demo.api.CheckBody;

import java.io.IOException;
import java.io.Writer;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Set;

import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.ProcessingEnvironment;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.ExecutableElement;
import javax.lang.model.element.TypeElement;
import javax.lang.model.util.ElementFilter;
import javax.tools.Diagnostic;
import javax.tools.JavaFileObject;

@SupportedAnnotationTypes("demo.api.CheckBody")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class BodyProcessor extends AbstractProcessor {

    private Trees trees;

    @Override
    public synchronized void init(ProcessingEnvironment env) {
        super.init(env);
        try {
            trees = Trees.instance(env);
        } catch (IllegalArgumentException unsupported) {
            trees = null;
        }
    }

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment round) {

        if (round.processingOver()) {
            return true;
        }

        List<String> rows = new ArrayList<>();

        for (Element e :
                round.getElementsAnnotatedWith(CheckBody.class)) {

            if (e.getKind() != ElementKind.METHOD) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "@CheckBody requires a method", e);
                continue;
            }

            ExecutableElement method = (ExecutableElement) e;

            TreePath path = trees == null
                    ? null : trees.getPath(method);

            MethodTree tree = path != null
                    && path.getLeaf() instanceof MethodTree
                    ? (MethodTree) path.getLeaf()
                    : null;

            boolean hasBody =
                    tree != null && tree.getBody() != null;

            CallCounter counter = new CallCounter();
            if (hasBody) {
                counter.scan(path, null);
            }

            rows.add(method.getSimpleName()
                    + ":source=" + (path != null)
                    + ",body=" + hasBody
                    + ",calls=" + counter.count
                    + ",return=" + method.getReturnType()
                    + ",params=" + method.getParameters().size());
        }

        if (rows.isEmpty()) {
            return true;
        }

        Collections.sort(rows);

        TypeElement binary = processingEnv.getElementUtils()
                .getTypeElement("demo.lib.Binary");

        if (binary == null) {
            processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.ERROR,
                    "Missing binary dependency");
            return true;
        }

        ExecutableElement external =
                ElementFilter.methodsIn(
                        binary.getEnclosedElements())
                        .stream()
                        .filter(x -> x.getSimpleName()
                                .contentEquals("external"))
                        .findFirst()
                        .orElseThrow();

        rows.add("binaryPath="
                + (trees != null
                        && trees.getPath(external) != null));

        try {
            JavaFileObject output = processingEnv.getFiler()
                    .createSourceFile("demo.app.BodyReport");

            try (Writer writer = output.openWriter()) {
                writer.write(
                        "package demo.app; "
                        + "public final class BodyReport { "
                        + "public static String details() { return \""
                        + String.join("|", rows)
                                .replace("\\", "\\\\")
                                .replace("\"", "\\\"")
                        + "\"; } }");
            }
        } catch (IOException ex) {
            processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.ERROR, ex.getMessage());
        }
        return true;
    }

    private static final class CallCounter
            extends TreePathScanner<Void, Void> {
        int count;

        @Override
        public Void visitMethodInvocation(
                MethodInvocationTree node, Void unused) {
            count++;
            return super.visitMethodInvocation(node, unused);
        }
    }
}
```

This processor was tested with a Java 17 target. Key observations:

1. `Trees.instance(env)` is a compiler-specific bridge with availability checking; `ExecutableElement` is still handled even when `trees == null`.
2. `TreePath path` differs from `MethodTree.getBody()`; having a path with no body is tested directly on the abstract method.
3. `CallCounter` runs `scan` only when a body exists; no `null` dereference occurs.
4. `getTypeElement("demo.lib.Binary")` still returns the declaration of the `Binary.class` dependency; `trees.getPath(external)` does not necessarily return a source path.
5. `Collections.sort(rows)` keeps the report order deterministic regardless of how the processor iterates annotated elements.
6. `Filer` generates the report file within the same compilation invocation without writing to existing user source files.
7. `@SupportedAnnotationTypes` and `@SupportedSourceVersion` declare processor scope; `-processor` on the CLI selects the implementation explicitly.

**Demo limitations:** A single batch of annotated sources in package `demo.app` generates **one** `BodyReport`. In production libraries with multiple rounds and modules, manage output ownership to avoid duplicate class creation in the same compilation; handle generated sources, missing libraries, duplicate class names across modules, and error/fallback policies.

### 7.4. `lib/demo/lib/Binary.java`

```java
package demo.lib;

public final class Binary {
    public int external(int value) {
        return value + 1;
    }
}
```

This class is compiled **first** into `build/library`, and then the application build places only the **class directory** on the classpath without passing `Binary.java` as a source input. Thus the processor sees the method signature while having no source path for `external` in this test.

### 7.5. `app/demo/app/Rules.java`

```java
package demo.app;

import demo.api.CheckBody;

public interface Rules {

    @CheckBody
    int required(int number);

    @CheckBody
    default int fallback(int number) {
        return Math.abs(number);
    }
}
```

`required` is an abstract interface method, **with no body**. `fallback` is a default interface method, **with a body** containing one `Math.abs(number)` invocation node.

### 7.6. `app/demo/app/Calculator.java`

```java
package demo.app;

import demo.api.CheckBody;

public final class Calculator {

    @CheckBody
    public int twice(int value) {
        return helper(value);
    }

    private int helper(int value) {
        return value * 2;
    }
}
```

Method `twice` has a body containing the invocation `helper(value)`. `helper` is not annotated, so the processor only reads it if it actively traverses the source tree or model; this fixture counts syntactic invocations in `twice` without attempting to execute `helper` in the processor.

### 7.7. `app/demo/app/Main.java`

```java
package demo.app;

public final class Main {
    public static void main(String[] args) {
        System.out.println(BodyReport.details());
        System.out.println("value=" + new Calculator().twice(7));
    }
}
```

`BodyReport` does not exist before compiling the application; it is generated by the processor via `Filer` and then compiled by the compiler.

### 7.8. Commands on Linux/macOS

From the `method-body-demo` directory:

```bash
mkdir -p build/library build/processor build/classes build/generated

# Step 1: create compiled-class dependency with no source input
# during the application build.
javac --release 17 -d build/library lib/demo/lib/Binary.java

# Step 2: build the annotation and processor.
javac --release 17 -d build/processor \
  src/demo/api/CheckBody.java \
  src/demo/processor/BodyProcessor.java

# Step 3: compile app, selecting processor explicitly; Binary dependency is .class.
javac --release 17 \
  -cp "build/processor:build/library" \
  -processorpath build/processor \
  -processor demo.processor.BodyProcessor \
  -s build/generated \
  -d build/classes \
  app/demo/app/Rules.java \
  app/demo/app/Calculator.java \
  app/demo/app/Main.java

# Step 4: run the generated report.
java -cp build/classes demo.app.Main
```

### 7.9. Commands on Windows PowerShell

```powershell
New-Item -ItemType Directory -Force build/library,build/processor,build/classes,build/generated | Out-Null

javac --release 17 -d build/library lib/demo/lib/Binary.java

javac --release 17 -d build/processor src/demo/api/CheckBody.java src/demo/processor/BodyProcessor.java

javac --release 17 -cp "build/processor;build/library" -processorpath build/processor -processor demo.processor.BodyProcessor -s build/generated -d build/classes app/demo/app/Rules.java app/demo/app/Calculator.java app/demo/app/Main.java

java -cp build/classes demo.app.Main
```

Classpath entry separators are **`:` on Linux/macOS** and **`;` on Windows**. In PowerShell, quote the entire classpath string when it contains `;`. `-processorpath` is for the **processor implementation**; `-cp` is for dependencies that source and processor models must resolve, including the annotation API and `Binary.class`.

**Note on JDK 23+:** The example includes `-processor demo.processor.BodyProcessor` to actively enable annotation processing; do not rely on old implicit classpath discovery. The processor must run in a JDK containing `jdk.compiler` and the Compiler Tree API; stripped-down JRE runtimes do not necessarily include the compiler.

### 7.10. Exact Stdout

```text
fallback:source=true,body=true,calls=1,return=int,params=1|required:source=true,body=false,calls=0,return=int,params=1|twice:source=true,body=true,calls=1,return=int,params=1|binaryPath=false
value=14
```

Additionally, these files exist:

```text
build/generated/demo/app/BodyReport.java
build/classes/demo/app/BodyReport.class
```

**Explanation of each output segment:**

- `fallback:source=true,body=true`: the interface default method has both a source path and a block body.
- `fallback:calls=1`: the source tree has one `MethodInvocationTree` for `Math.abs(number)`.
- `required:source=true,body=false`: the abstract method declared in source has a path, yet `MethodTree.getBody() == null`.
- `required:calls=0`: not scanned because there is no body; **do not infer** that every abstract interface method has a runtime call count of 0.
- `twice:source=true,body=true,calls=1`: the block contains one call to `helper(value)`.
- All three methods expose `return=int` and `params=1` from `ExecutableElement`, **including the bodyless method**.
- `binaryPath=false`: `Binary.external` has a model declaration read from `.class`, yet **no source path** in this compilation fixture.
- `value=14`: at runtime, executing `new Calculator().twice(7)` yields `14`. This runtime value is **independent** of the processor's syntactic invocation count.

The compiler emits no errors on the valid fixture; `BodyReport.java` and `BodyReport.class` exist after compilation.

## 8. A Source Tree Is Neither Bytecode Nor a Control-Flow Graph

`MethodTree.getBody()` provides the **source-code** syntax tree:

- Preserves the structure of statements, expressions, lambdas, local classes... according to AST nodes represented in `com.sun.source.tree`.
- Does not execute the program.
- Does not tell how many times a branch or loop executes at runtime.
- Does not provide compiled bytecode.
- Does not guarantee the observed source represents code "after all compiler transformations"; the AST may be augmented or transformed depending on phase and implementation.
- Does not supply a control-flow graph (CFG), reachability, data-flow facts, or symbolic execution results.

Example:

```java
public void printIf(boolean enabled) {
    if (enabled) {
        System.out.println("yes");
    }
}
```

A scanner counting `MethodInvocationTree` sees **one** `println` invocation. At runtime it may execute **0** times if `enabled == false` or **1** time in a single invocation if true. Counting AST nodes does not determine which branches execute.

To analyze complex invariants such as "every path closes the resource", "variables are assigned before reading", "taint flow from input to sink", or "this call always executes", you need a proper static analysis engine built over a parser/AST + semantic model and (where needed) CFG/data-flow analysis, not just `MethodTree.getBody()`.

## 9. Distinguishing Syntactic Reading from Semantic Reading

A `MethodInvocationTree` node can represent:

```java
helper(value)
obj.helper(value)
Math.abs(value)
```

Reading `getMethodSelect().toString()` only reflects syntax/text structure; overload resolution and dynamic dispatch cannot be reliably determined from name strings alone.

When the compiler has symbol mapping available, use:

```java
@Override
public Void visitMethodInvocation(
        MethodInvocationTree call, Void ignored) {

    Element resolved = trees.getElement(getCurrentPath());
    if (resolved instanceof ExecutableElement target) {
        String owner = target.getEnclosingElement().toString();
        String methodName = target.getSimpleName().toString();
        // Use Elements/Types to check owner, params, and return type.
    }
    return super.visitMethodInvocation(call, ignored);
}
```

This is a **non-standalone integration example**, running inside a `TreePathScanner` with access to `Trees trees`. `getCurrentPath()` is the path currently being visited. `Trees.getElement(path)` can return `null` when the compiler has not resolved enough information or on nodes lacking symbols; code must check for `null`.

To check an expression's type, `Trees.getTypeMirror(path)` can return a type model when available. To compare types with generic substitutions, use `Types` instead of string representations. Also remember that the resolved compile-time target of a virtual method call is not always the implementation executed at runtime due to dynamic dispatch.

## 10. Processing Lifecycle and Generated Sources

An annotation processor can run for **multiple rounds**. Sources generated via `Filer.createSourceFile(...)` in one round can participate in subsequent rounds. Therefore:

- `round.processingOver()` marks the final round; do not create more source as a way to trigger another round.
- Do not create the same output file multiple times (which can throw `FilerException`).
- Do not keep `TreePath`, `Element`, or source trees from an old round/task in a global cache for reuse across new compilation tasks; models and source positions are tied to a specific compilation environment.
- If analyzing newly generated sources, verify they are actually present in the subsequent round and that the compiler provides a corresponding path. Do not assume `Filer.createSourceFile` immediately yields a complete `ExecutableElement` and AST for the new file at the same point of processing.
- A processor running on classpath or module inputs may encounter symbols without ASTs, even though those symbols expose method signatures.

If a tool is designed to work across **different compilers**, detecting `Trees` and defining a fallback policy are part of the tool's own API contract. If statement-level source access is **mandatory**, document the "must run with `javac`/JDK compiler" requirement explicitly.

## 11. Which Approach Should Be Used for Which Task?

| Need | Appropriate tool | Notes |
| --- | --- | --- |
| Check whether a method is `public` | `ExecutableElement.getModifiers()` | Purely declaration-level. |
| Check parameters/return type | `ExecutableElement` + `Types` | Works even for methods from compiled dependencies. |
| Inspect `throws`, type parameters, annotations | `ExecutableElement` | No AST needed. |
| Inspect annotation member default | `ExecutableElement.getDefaultValue()` | Not a method body. |
| Check method overriding/hiding | `Elements.overrides(...)` / `hides(...)` | Declaration semantics; no source body needed. |
| Read `return`, `if`, loops | `Trees` + `MethodTree`/`BlockTree` | Only when the compiler has source trees. |
| List invocations **in source code** | `TreePathScanner` | Result is syntax nodes, not runtime call counts. |
| Know which declared method an expression calls | `Trees.getElement(TreePath)` | Requires resolved symbols; check for `null`. |
| Analyze methods from a JAR without source | Standalone bytecode/classfile analysis library | Verbatim Java source cannot be recovered from the declaration model. |
| Obtain real source from dependencies | Provide matching sources via sourcepath/build tooling or tool-managed source archives | Externally supplied sources do not attach automatically to `Trees` when the compiler reads only `.class`. |
| Obtain runtime call counts | Controlled profiling/instrumentation/tracing | Not obtained from `MethodTree`. |

For code generation driven by signatures (DTOs, API adapters, serializer metadata...), avoid the Tree API to keep the processor portable. Depend on ASTs only when the task genuinely requires inspecting or transforming body logic.

## 12. Tricky Cases and Design Pitfalls

### 12.1. Methods from JARs: Model Present, No Source

When a processor sees `demo.lib.Binary` on the classpath, `Elements.getTypeElement` finds the class, `ElementFilter.methodsIn(binary.getEnclosedElements())` finds `external`, and `ExecutableElement` lets you read return type/parameters/modifiers. However, `Trees.getPath(external)` typically returns `null`.

**Do not** treat `null` as proof that the original source never had a method body. It merely means the compiler **cannot supply a source path** in the current compilation environment. `Binary.external` actually has compiled bytecode.

### 12.2. Abstract/Native Methods: Source Path Present, No Body

Given:

```java
public abstract class Parent {
    public abstract int compute(int number);
}
```

`compute` has an `ExecutableElement` and may have a `MethodTree` if source is available, yet `getBody() == null`. Similarly, `native` methods have no source body. This differs from a binary dependency having a null path.

### 12.3. Interface Default Methods Can Have Bodies

`default int fallback(int n) { return Math.abs(n); }` has a body. Do not use `element.getEnclosingElement().getKind() == INTERFACE` as a condition meaning "body is always empty".

### 12.4. Code Inside Lambdas, Local/Anonymous Classes

A visitor counting across an entire method subtree may descend into lambdas, local classes, or anonymous classes declared inside it. If an algorithm only cares about direct invocations in the outer body, define what "direct" means and explicitly restrict or adjust traversal.

### 12.5. Unnecessary Access to `javac` Internals

Classes such as `com.sun.tools.javac.tree.JCTree`, `TreeMaker`, `JavacProcessingEnvironment`, and similar **are not** part of the portable JSR 269 public contract. They can change across releases and require special module exports. If you only need to read source, prefer the documented `com.sun.source.*` APIs.

### 12.6. Source Positions and Byte Offsets

`Trees.getSourcePositions()` can return start/end positions of a tree node within a compilation unit. Do not confuse these with UTF-8 file byte offsets or assume a range is always present for every AST node. The source compiler uses character/position indices per the API contract and may return an undefined position.

To extract exact text for display, you need `CompilationUnitTree.getSourceFile()`, encoding, and access to the source content; **do not** use positions to edit original files inside an annotation processor. The Compiler Tree API is for analysis, while `Filer` is for generating **new files**.

### 12.7. A Class Loader Does Not Give You Java Source Bodies

Runtime reflection (`Method`) can retrieve types, modifiers/annotations, and invoke methods, yet it cannot recover source statements. Having bytecode does not equate to having matching source. Decompilers are separate tools that reconstruct approximate code rather than verbatim source; they do not replace `Trees` when the compiler is analyzing source.

### 12.8. Analyzing Untrusted or Generated Code

A processor is Java code executed during the build with the build process's permissions. Trust, pin versions of, and control processor dependencies. Merely *reading an AST* is not equivalent to running the code being compiled; however, **loading/running** freshly compiled classes is a separate risky step and should not be done just to "see what a method does".

## 13. Testing by Compiler State and Capabilities

A valuable test suite verifies **both layers**: what data the declaration model always provides, and when ASTs appear under the right conditions.

| Test | Fixture | What to assert |
| --- | --- | --- |
| Concrete source method | `Calculator.twice(int)` | `ExecutableElement` has params/return; `Trees.getPath` and body exist. |
| Default interface method | `Rules.fallback(int)` | Path exists; body has one invocation syntax node. |
| Abstract interface method | `Rules.required(int)` | Path exists; body is `null`, yet return/parameter are still readable. |
| Compiled binary method | `Binary.external(int)` only as `.class` on classpath | `ExecutableElement` has metadata; in the fixture `Trees.getPath(...) == null`. |
| Generated source | `BodyReport.java` | Generated source/class created during a valid build. |
| No `Trees` support | Compiler implementation not supporting `Trees` | Tool reports lack of support or falls back to signature-only; does not throw `NullPointerException`. |
| Missing type | `demo.lib.Binary` absent from classpath | Processor emits a clear diagnostic, no `NullPointerException` on `getTypeElement`. |
| Invalid annotation target | Annotation placed on a non-`METHOD` kind if target allows | Processor checks `ElementKind` and emits `ERROR`. |
| Source method without body | Native/abstract method | `MethodTree` may exist, `getBody() == null`. |
| Multi-round processor | Source generated in first round | Does not overwrite the same `Filer` output or hold stale trees across rounds. |
| Nested code | Lambda/local class inside body | Traversal counts per defined scope, without treating node count as runtime call count. |
| Java target version | `--release 17` on different JDKs | Demo does not depend on APIs newer than Java 17; explicit processor activation on JDK 23+. |

Do not write tests like `assertEquals(1, getAllMembers(...).size())` or assert byte-for-byte compiler AST output: model/AST details can depend on code and compiler versions. Assert **meaningful individual behaviors**, including `null` vs. non-`null`.

In Java compilation tests, errors can be captured via `DiagnosticCollector<JavaFileObject>` alongside checking `task.call()`:

```java
boolean success = Boolean.TRUE.equals(task.call());
boolean hasError = diagnostics.getDiagnostics().stream()
        .anyMatch(d -> d.getKind() == Diagnostic.Kind.ERROR);
```

*This is a non-standalone illustrative pattern*, requiring preconfigured `task` and `diagnostics`. For valid source, expect `success` and no `ERROR`; for input violating the processor's contract, expect compilation failure and an `ERROR`.

## 14. Common Mistakes

**1. Calling a nonexistent method: `ExecutableElement.getBody()`.**  
The `ExecutableElement` API has no such method. For source trees, use `Trees.getTree(method)` or `getPath(method)` followed by `MethodTree.getBody()`.

**2. Treating `Elements.getAllMembers(type)` as a statement listing.**  
It returns **members of a type**, including inheritance; it does not return statements inside bodies.

**3. Using `getDefaultValue()` to get a `return` expression.**  
This method only reads the default value of an annotation element.

**4. Calling `Trees.instance(processingEnv)` without considering other compilers.**  
A JSR 269 processor running on an implementation without `Trees` support can fail during initialization. Catch unsupported errors and define a fallback policy.

**5. Not checking `Trees.getPath(method) == null`.**  
Symbols read from `.class`/JARs may lack a source tree. Do not conclude the method has no implementation.

**6. Not distinguishing a present `MethodTree` with `getBody() == null`.**  
Abstract/native methods are classic examples of declarations without a block body.

**7. Assuming interface methods never have bodies.**  
Interface `default` and `static` methods have source bodies; do not guess based on container kind.

**8. Iterating only one level of `BlockTree.getStatements()` and thinking all calls were seen.**  
Invocations can appear in return expressions, `if` conditions, loops, or lambdas. Use a scanner with sufficient depth and defined traversal boundaries.

**9. Counting `MethodInvocationTree` nodes and calling that a runtime call count.**  
Syntax node count does not equal execution count, let alone profiling.

**10. Identifying a call target via `toString()` of the invocation.**  
Overloading, generics, instance receivers, and dynamic dispatch make text-only inference unreliable. Use symbol mapping `Trees.getElement(path)` and `Types` when needed.

**11. Treating source positions as byte offsets to edit original files.**  
Account for encoding, undefined positions, and compiler ownership. JSR 269 primarily generates new files via `Filer`, not rewriting user sources.

**12. Claiming classfile bytecode preserves verbatim Java method bodies.**  
Bytecode omits original formatting and comments; decompilation is an approximation/reconstruction, not access to the original source AST.

**13. Switching to `com.sun.tools.javac.*` when only reading trees.**  
Internal APIs risk JDK incompatibility; use documented `com.sun.source.*` when available.

**14. Failing to enable annotation processing on JDK 23+.**  
Examples specify `-processor` and processor path explicitly so tools run. Do not rely on old implicit classpath discovery.

**15. Putting source JARs of dependencies on the classpath expecting `Trees` to read them automatically.**  
The compiler model may rely solely on `.class`. Source attachments are external to compilation and do not automatically materialize as `TreePath`s for binary methods.

**16. Modifying source files directly inside a processor.**  
`Filer` generates new outputs; it is not an API to rewrite method bodies being compiled. If code transformation is the goal, use appropriate architecture/compiler tooling rather than "hacking" through the `Element` model.

## 15. Self-Check Questions

**Question 1.** Does `ExecutableElement` let you read the return type and parameters of a method in a JAR?  
**Yes**, when the compiler resolves the declaration. However, there is **no** standard method to retrieve its body.

**Question 2.** Is there a difference between `trees.getPath(method) == null` and `methodTree.getBody() == null`?  
**Yes**: the first means no path to a source node could be found, whereas the second means a source tree declaration exists, but the method has no block body.

**Question 3.** Can an interface `default` method have a body?  
**Yes**, when source defines a block, e.g., `default int twice(int x) { return x * 2; }`.

**Question 4.** Can `Elements.getAllMembers` be used to find `return` statements?  
**No**. That retrieves members, not an AST traversal.

**Question 5.** If `TreePathScanner` counts two invocation nodes, does that mean the method runs twice?  
**No**. It counts source structure traversed by the scanner, not runtime executions.

**Question 6.** Does `Trees` belong to `java.compiler` like `ExecutableElement`?  
**No**. `ExecutableElement` is in module `java.compiler`; `Trees`/`MethodTree` belong to **`jdk.compiler`**, applicable when running on a supporting JDK compiler.

**Question 7.** If `Trees.getPath(binaryMethod) == null`, should you report the method as `abstract`?  
**No**. A binary method may have bytecode; the source tree is simply unavailable in the current environment.

**Question 8.** To know which declaration `helper(value)` refers to, is checking `MethodInvocationTree.toString()` enough?  
**No**. Use `Trees.getElement(TreePath)` when symbol mapping is available and inspect the `ExecutableElement`.

**Question 9.** Which approach should a processor use to verify a method is `public` and check its return type?  
**Use the declaration/type model**: `getModifiers()`, `getReturnType()`, `Types`. No AST is required.

**Question 10.** Which portable JSR 269 API edits the body of an existing source file?  
**No such standard API exists**. JSR 269 supports declaration analysis, diagnostics, and creating new files; body rewriting requires different tooling.

## Official, Currently Applicable Documentation

- [Java SE 26 — `ExecutableElement`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/ExecutableElement.html): method/constructor declaration interface, with no method to access bodies.
- [Java SE 26 — `Element`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/Element.html) and [`Elements`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/Elements.html): members, enclosing elements, and declaration lookups.
- [Java SE 26 — `TypeMirror`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/type/TypeMirror.html) and [`Types`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/Types.html): type model and type relationships.
- [Java SE 26 — `Trees`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.compiler/com/sun/source/util/Trees.html): obtaining `Tree`/`TreePath` from `Element`, bridging with the source compiler.
- [Java SE 26 — `MethodTree`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.compiler/com/sun/source/tree/MethodTree.html) and [`BlockTree`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.compiler/com/sun/source/tree/BlockTree.html): method declaration tree, `getBody()`, and statement lists.
- [Java SE 26 — `TreePathScanner`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.compiler/com/sun/source/util/TreePathScanner.html) and [`MethodInvocationTree`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.compiler/com/sun/source/tree/MethodInvocationTree.html): traversing source trees and method invocations.
- [Java SE 26 — `ProcessingEnvironment`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/ProcessingEnvironment.html): `getElementUtils()`, `getTypeUtils()`, and processor environment.
- [Java SE 26 — `javac`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): configuring `-processor`, `-processorpath`, `-s`, and `--release`.

**Conclusion:** The Java declaration model tells **what a method is**, yet does not guarantee telling **the statements inside the method**. When a source AST is available from `javac`, use `Trees` and `MethodTree.getBody()` with thorough `null` handling; when only `.class` files exist or the compiler does not support trees, keep analyses at the declaration level or use another bytecode/source-analysis tool with a clear contract.