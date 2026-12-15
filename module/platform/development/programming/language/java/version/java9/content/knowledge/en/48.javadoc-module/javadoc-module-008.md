# `DocletEnvironment`, Language Elements, and Comment Content in Modular Javadoc

**Scope:** Java 9 and later, using the JDK's modern Doclet API. Hands-on examples compile on Java 17+ and rely solely on tools included in the JDK. This lesson explains how `javadoc` models modules, packages, classes, methods, and comments so a **custom doclet** can inspect or generate API documentation.

> **Core idea:** `DocletEnvironment` provides **documentation scope and analysis utilities**; `javax.lang.model` models **Java declarations**; `DocTrees` and `DocCommentTree` model **Javadoc comment structure**. All three layers work together to interpret source code and doc comments accurately.

## 1. What Is Modular Javadoc?

In modular Java, Javadoc can document multiple levels:

- `module-info.java`: declares the module (`requires`, `exports`, `opens`, `uses`, `provides`) and may include a module Javadoc comment.
- `package-info.java`: the standard location for a package-level Javadoc comment.
- Classes, interfaces, enums, records, and annotation types: each has its own comment.
- Constructors, methods, and fields: have comments describing behavior, parameters, return values, and exceptions.
- The default **Standard Doclet** turns this information into HTML; a **custom doclet** can emit a custom format or enforce Javadoc quality rules in CI.

APIs used:

| JDK Module | API | Role |
| --- | --- | --- |
| `jdk.javadoc` | `jdk.javadoc.doclet.Doclet`, `DocletEnvironment`, `Reporter` | Extension point for the `javadoc` tool. |
| `java.compiler` | `javax.lang.model.element`, `.type`, `.util` | Model of Java declarations and data types. |
| `jdk.compiler` | `com.sun.source.doctree`, `com.sun.source.util.DocTrees` | Comment syntax trees, paths into source, and reference resolution. |

The Java 9 Doclet API replaced the legacy doclet API in `com.sun.javadoc`. When writing new tools, use only `jdk.javadoc.doclet` and the supported Language Model / DocTree APIs; do not follow legacy examples based on `RootDoc`, `ClassDoc`, or old `com.sun.javadoc.Doclet`.

**Three concepts not to confuse:** `module-info.java` is a file declaring **an application module**; `jdk.javadoc` is a **JDK module**; `DocletEnvironment` is the object representing **one `javadoc` invocation**, passed into the doclet.

## 2. How the Classes Work Together

```text
javadoc --module demo.docs -doclet InspectDoclet ...
                  |
                  v
       Doclet.run(DocletEnvironment env)
                  |
      +-----------+---------------------------+
      |                                       |
      v                                       v
getIncludedElements()                   getDocTrees()
      |                                       |
      v                                       v
javax.lang.model.element.Element         DocCommentTree
  ModuleElement                            |-- getFirstSentence()
  PackageElement                           |-- getBody()/getFullBody()
  TypeElement                              |-- getBlockTags()
  ExecutableElement                        +-- DocTree nodes
  VariableElement                               TextTree, LinkTree,
      |                                          ParamTree, ReturnTree...
      v
javax.lang.model.type.TypeMirror
```

`Element` represents a **Java declaration** during compilation/analysis, not a `Class<?>` loaded via reflection. You can inspect names, modifiers, annotations, members, generic types, and module/package relationships without executing the class. `TypeMirror` represents a Java type such as `DeclaredType`, `ArrayType`, `TypeVariable`, or `WildcardType`; to compare types semantically, use `Types` rather than string comparisons.

`DocTree` is a node in a **parsed Javadoc comment**. A comment may contain plain text, inline tags such as `{@link ...}` and `{@code ...}`, and block tags such as `@param` and `@return`. A node is not pre-rendered HTML; the doclet is responsible for handling each node kind and escaping output for the target format.

## 3. Role of `DocletEnvironment`

The `javadoc` tool instantiates a custom doclet via its public no-arg constructor, calls `init(...)`, queries supported options and source version, and then calls `run(DocletEnvironment)`.

```java
@Override
public boolean run(DocletEnvironment env) {
    // env represents only the current javadoc invocation.
    return true;
}
```

This is an **illustrative snippet inside a `Doclet` implementation**, not a standalone program.

| Method | Meaning |
| --- | --- |
| `getSpecifiedElements()` | Elements **explicitly specified** when invoking `javadoc`, such as modules from `--module`. |
| `getIncludedElements()` | **Module, package, and type elements** included in the documentation scope. This set does not list every field/method directly. |
| `isSelected(Element)` | Whether an element passes selection/visibility rules. |
| `isIncluded(Element)` | Whether an element is both selected and within documentation scope; use this when deciding whether to emit a member. |
| `getElementUtils()` | Returns `Elements` for looking up modules/packages/types and reading annotations or element metadata. |
| `getTypeUtils()` | Returns `Types` for analyzing `TypeMirror`s, comparing types, checking subtyping, and type erasure. |
| `getDocTrees()` | Returns `DocTrees` for retrieving comment trees, AST paths, source positions, and resolving links. |
| `getSourceVersion()` | Source level parsed during this run. |
| `getModuleMode()` | Module documentation detail level: `API` or `ALL`. |
| `getFileKind(TypeElement)` | File kind for a type, such as `SOURCE` or `CLASS`. |
| `getJavaFileManager()` | File manager for this run if the doclet needs file access via standard APIs. |

### Differences Between `specified`, `selected`, and `included`

Under the current Doclet API definition:

1. **Specified**: elements directly requested by command-line arguments. With `--module demo.docs`, the module can be specified.
2. **Selected**: elements permitted to be documented by visibility and selection filters (type/package/module). Compiler-synthesized elements are not considered selected.
3. **Included**: elements that are selected **and** are themselves specified, enclose a specified element, or are enclosed by a specified element. This is the subset belonging to the output scope.

In the module example, `getSpecifiedElements().contains(module)` can be `true`, while `demo.api.Greeter`—not named explicitly on the CLI—still belongs to `getIncludedElements()`. `getIncludedElements()` returns only modules, packages, and types; public methods inside a class should be checked with `env.isIncluded(method)`.

**Do not use `getSpecifiedElements()` to enumerate the entire API**, and do not equate `isSelected` with `isIncluded`. Returned sets do not guarantee deterministic output order; when writing reports, sort by module, qualified type name, and signature.

## 4. Model of Language Elements

| `Element` Subtype | Represented Construct | Notable APIs |
| --- | --- | --- |
| `ModuleElement` | Module from `module-info.java` | `getQualifiedName()`, `getDirectives()`, `isOpen()` |
| `PackageElement` | Package | `getQualifiedName()`, `getEnclosedElements()` |
| `TypeElement` | Class/interface/enum/record/annotation | `getQualifiedName()`, `getEnclosedElements()`, `getSuperclass()`, `getInterfaces()` |
| `ExecutableElement` | Method/constructor | `getSimpleName()`, `getParameters()`, `getReturnType()`, `getThrownTypes()` |
| `VariableElement` | Field, enum constant, parameter | `getSimpleName()`, `asType()`, `getConstantValue()` |
| `TypeParameterElement` | Type parameter such as `<T>` | `getSimpleName()`, `getBounds()` |

`getEnclosedElements()` returns **declarations directly enclosed** by the element; it does not restrict to public methods, nor does it automatically include inherited methods. To obtain the methods of a class:

```java
// Illustrative: type is a TypeElement, env is a DocletEnvironment.
for (ExecutableElement method :
        javax.lang.model.util.ElementFilter.methodsIn(type.getEnclosedElements())) {
    if (env.isIncluded(method)) {
        System.out.println(method.getSimpleName());
    }
}
```

This snippet must sit inside a method with valid `type` and `env`. For overloaded methods, printing only `getSimpleName()` causes collisions; when indexing documentation, include parameter types or full signatures.

### Comments for Modules and Packages

A Javadoc comment placed **before** the `module` declaration in `module-info.java` attaches to `ModuleElement`. Likewise, a comment before `package` in `package-info.java` attaches to `PackageElement`. You can call `env.getDocTrees().getDocCommentTree(moduleElement)` or `getDocCommentTree(packageElement)` to read them. An element without a comment returns `null`—always check for `null` before accessing parts of the tree.

## 5. `DocCommentTree`: Splitting the First Sentence, Body, and Block Tags

Example of a documented method:

```java
/**
 * Returns a greeting. This sentence provides more details.
 *
 * @param name recipient name
 * @return greeting text
 */
public String greet(String name) {
    return "Hello, " + name;
}
```

Javadoc parses this into:

- **First sentence**: `Returns a greeting.`; the Standard Doclet typically uses this for summary sections.
- **Body**: the remainder of the description before block tags, e.g. `This sentence provides more details.`.
- **Full body**: includes both the first sentence and the rest of the body, **excluding** block tags.
- **Block tags**: `@param ...`, `@return ...`, `@throws ...`, etc.

```java
// Illustrative inside a doclet: method is a valid ExecutableElement.
DocCommentTree comment = env.getDocTrees().getDocCommentTree(method);
if (comment != null) {
    var firstSentence = comment.getFirstSentence();
    var fullBody = comment.getFullBody();
    var blockTags = comment.getBlockTags();
}
```

These methods return **`List<? extends DocTree>`**, not a pre-rendered HTML `String`. `getFirstSentence()` and `getBody()` can contain multiple nodes when inline tags, HTML, or nested structures appear. Do not assume the first sentence boundary is simply the first period, as Javadoc applies its own sentence-breaking rules.

| API | Result |
| --- | --- |
| `DocCommentTree.getFirstSentence()` | Nodes belonging to the comment's opening sentence |
| `DocCommentTree.getBody()` | Nodes after the first sentence and before block tags |
| `DocCommentTree.getFullBody()` | Nodes of both the first sentence and the remaining body |
| `DocCommentTree.getBlockTags()` | Nodes of block tags at the end of the comment |
| `DocTrees.getDocCommentTree(Element)` | `DocCommentTree`, or `null` when no comment exists |

### Common Node Types

| Node Type | Javadoc Syntax | API |
| --- | --- | --- |
| `TextTree` | Plain text | `getBody()` |
| `LinkTree` | `{@link Type#method}` or `{@linkplain Type}` | `getReference()`, `getLabel()` |
| `LiteralTree` | `{@code x < y}` or `{@literal ...}` | `getBody()` |
| `ParamTree` | `@param name ...`, `@param <T> ...` | `getName()`, `isTypeParameter()`, `getDescription()` |
| `ReturnTree` | `@return ...` | `getDescription()` |
| `ThrowsTree` | `@throws IOException ...` | `getExceptionName()`, `getDescription()` |
| `SeeTree` | `@see ...` | `getReference()` |
| `UnknownBlockTagTree` | Custom tag without built-in tool interpretation | `getTagName()`, `getContent()` |

Newer JDKs add nodes such as `SnippetTree` for `{@snippet ...}` (introduced in Java 18). If a doclet must **compile on Java 17**, avoid importing `SnippetTree` in Java 17 source. This does not mean newer tags are deprecated; just establish your source/runtime baseline before referencing APIs added in later JDKs.

When handling nested node structures, use `DocTreeVisitor` or `DocTreeScanner` instead of regex. `DocTree.toString()` is useful only for simple demos; do not treat its output as safe HTML or resolved links.

## 6. Complete Lab: Custom Doclet Reading Modules, Classes, Methods, and Tags

This lab requires **JDK 17+** with `javac` and `javadoc`; no external libraries are needed. Create the following layout:

```text
demo-project/
├── InspectDoclet.java
├── src/
│   └── demo.docs/
│       ├── module-info.java
│       └── demo/
│           └── api/
│               ├── package-info.java
│               └── Greeter.java
└── out/               # created after compiling
```

**File `src/demo.docs/module-info.java`:**

```java
/** API documentation for the greeting module. */
module demo.docs {
    exports demo.api;
}
```

**File `src/demo.docs/demo/api/package-info.java`:**

```java
/** Greeting API package. */
package demo.api;
```

**File `src/demo.docs/demo/api/Greeter.java`:**

```java
package demo.api;

/** Greets a caller. Supports custom names. */
public class Greeter {
    /**
     * Returns a greeting.
     * @param name recipient name
     * @return greeting text
     */
    public String greet(String name) {
        return "Hello, " + name;
    }
}
```

**File `InspectDoclet.java`:**

```java
import com.sun.source.doctree.DocCommentTree;
import com.sun.source.doctree.DocTree;
import com.sun.source.doctree.ParamTree;
import com.sun.source.doctree.ReturnTree;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.stream.Collectors;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.ExecutableElement;
import javax.lang.model.element.ModuleElement;
import javax.lang.model.element.TypeElement;
import javax.lang.model.util.ElementFilter;
import jdk.javadoc.doclet.Doclet;
import jdk.javadoc.doclet.DocletEnvironment;
import jdk.javadoc.doclet.Reporter;

public class InspectDoclet implements Doclet {
    @Override
    public void init(Locale locale, Reporter reporter) { }

    @Override
    public String getName() { return "InspectDoclet"; }

    @Override
    public Set<? extends Option> getSupportedOptions() { return Set.of(); }

    @Override
    public SourceVersion getSupportedSourceVersion() {
        return SourceVersion.latestSupported();
    }

    @Override
    public boolean run(DocletEnvironment env) {
        ModuleElement module = env.getElementUtils().getModuleElement("demo.docs");
        TypeElement type = env.getElementUtils().getTypeElement("demo.api.Greeter");

        System.out.println("Specified module: "
                + env.getSpecifiedElements().contains(module));
        System.out.println("Included class: "
                + env.getIncludedElements().contains(type));
        System.out.println("Module included: " + env.isIncluded(module));
        System.out.println("Class kind: " + type.getKind());

        DocCommentTree classComment = env.getDocTrees().getDocCommentTree(type);
        System.out.println("Class first sentence: "
                + text(classComment.getFirstSentence()));

        ExecutableElement method = ElementFilter.methodsIn(
                type.getEnclosedElements()).stream()
                .filter(m -> m.getSimpleName().contentEquals("greet"))
                .findFirst().orElseThrow();
        System.out.println("Method selected: " + env.isSelected(method));

        DocCommentTree methodComment = env.getDocTrees().getDocCommentTree(method);
        System.out.println("Method first sentence: "
                + text(methodComment.getFirstSentence()));
        for (DocTree tag : methodComment.getBlockTags()) {
            if (tag instanceof ParamTree param) {
                System.out.println("@param " + param.getName() + ": "
                        + text(param.getDescription()));
            } else if (tag instanceof ReturnTree ret) {
                System.out.println("@return: " + text(ret.getDescription()));
            }
        }
        return true;
    }

    private static String text(List<? extends DocTree> nodes) {
        return nodes.stream().map(Object::toString)
                .collect(Collectors.joining()).trim();
    }
}
```

**Compile and run** inside `demo-project` (create the `out` directory first):

```bash
mkdir out
javac --release 17 -d out InspectDoclet.java
javadoc --module-source-path src --module demo.docs -doclet InspectDoclet -docletpath out
```

These commands were run on **OpenJDK 24**. Observed output:

```text
Constructing Javadoc information...
Specified module: true
Included class: true
Module included: true
Class kind: CLASS
Class first sentence: Greets a caller.
Method selected: true
Method first sentence: Returns a greeting.
@param name: recipient name
@return: greeting text
```

`javadoc`'s status line may vary by version or locale; the doclet's own output lines reflect the exact sample data.

**Explanation:**

1. `--module-source-path src --module demo.docs` selects the module and matching source layout, creating a `ModuleElement` for `demo.docs`.
2. `-doclet InspectDoclet -docletpath out` activates the custom doclet; the lab prints a report to the console and **does not** generate Standard Doclet HTML.
3. `getSpecifiedElements().contains(module)` is `true` because the module was named on the CLI.
4. `getIncludedElements().contains(type)` is `true` because the class belongs to exported package `demo.api` and falls within the doc scope.
5. `TypeElement.getKind()` returns `CLASS`; `ElementFilter.methodsIn(...)` extracts methods declared inside the class.
6. `DocTrees.getDocCommentTree(type)` returns the class's comment tree, and `getFirstSentence()` returns its opening summary.
7. `getBlockTags()` retrieves the method's `@param`/`@return` tags; `ParamTree` and `ReturnTree` give structured access to their contents.
8. `getSupportedSourceVersion()` is what the doclet **declares it supports**, whereas `env.getSourceVersion()` reflects the source level the tool parsed.

`init` was left empty to keep focus on the core topic. Production doclets should retain `Reporter` and call `reporter.print(Diagnostic.Kind.ERROR, "...")` on invalid inputs; `run` returns `false` to signal failure to the tool.

## 7. Resolving and Checking `{@link}`: From Comment Back to Java Declaration

A comment might contain:

```java
/**
 * Dùng {@link java.lang.String} để xử lý tên;
 * tên được chuẩn hóa qua {@code trim()}.
 * @see java.lang.CharSequence
 */
```

This comment is just an illustrative fragment and must precede a valid Java declaration. `LinkTree` holds the reference and label; `LiteralTree` holds inline code; `SeeTree` is a block tag. You **cannot** just split out the string `java.lang.String` from raw text and assume it resolves to the right Java element across modules.

Using `DocTrees` from `env`, the proper sequence is:

1. `docTrees.getPath(element)` gets the `TreePath` of the declaration owning the comment (may be `null` if no source path exists).
2. `docTrees.getDocCommentTree(element)` gets the comment.
3. Traverse nodes to locate a `LinkTree` and call `link.getReference()` (a `ReferenceTree`).
4. `DocTreePath.getPath(treePath, comment, referenceTree)` constructs the path to the reference node within its source context.
5. `docTrees.getElement(docTreePath)` resolves the referenced `Element`; handle `null` when it fails to resolve.

If a link references a Java type, `DocTrees.getType(docTreePath)` is the corresponding API. If you need source locations to report warnings, use `DocTrees.getSourcePositions()`. When emitting HTML output, escape text and render links properly; **developer comments are still untrusted input**, not inherently safe HTML.

## 8. Documentation Scope by Visibility and Module

Modern `javadoc` provides options controlling which API elements enter the report:

| Option | Purpose |
| --- | --- |
| `--module name` | Module requested for documentation. |
| `--module-source-path path/to/src` | Location of module sources. |
| `--show-types public|protected|package|private` | Visibility of types considered. |
| `--show-members public|protected|package|private` | Visibility of members considered. |
| `--show-packages exported|all` | Exported packages only or all packages. |
| `--show-module-contents api|all` | Detail level for module declarations documented. |
| `--expand-requires transitive|all` | Expands required modules according to the chosen policy. |

`env.getModuleMode()` returns the requested detail level (`API` or `ALL`). Do not assume `ALL` means **bypassing** all visibility filters; still check `isIncluded` on each element.

When running a custom doclet, some Standard Doclet HTML options are unsupported; if your doclet needs **custom** flags, implement `Doclet.Option` and return them from `getSupportedOptions()`.

## 9. Practical Application: Checking API Javadoc in CI

A useful tool reports public API methods missing Javadoc or missing `@param` descriptions. Recommended workflow:

1. Read `env.getIncludedElements()` and filter `TypeElement`s with `ElementFilter.typesIn(...)`.
2. Iterate `type.getEnclosedElements()` and filter methods with `ElementFilter.methodsIn(...)`.
3. Inspect only methods where `env.isIncluded(method) == true`.
4. Read `DocTrees.getDocCommentTree(method)`; if `null`, report the missing comment clearly without calling `getFullBody()`.
5. For comments with tags, read `ParamTree.getName()`, `isTypeParameter()`, and `getDescription()`; cross-check against `method.getParameters()` and type parameters.
6. Match `@return` against the return type; do not require `@return` on `void` methods or constructors.
7. Emit reports in deterministic order by module/class/method signature; use `Reporter` for accurate error reporting.

**Illustrative snippet inside `run`**:

```java
for (TypeElement type : ElementFilter.typesIn(env.getIncludedElements())) {
    for (ExecutableElement method :
            ElementFilter.methodsIn(type.getEnclosedElements())) {
        if (!env.isIncluded(method)) {
            continue;
        }
        DocCommentTree comment = env.getDocTrees().getDocCommentTree(method);
        if (comment == null) {
            System.out.println("Missing Javadoc: " + method);
        }
    }
}
```

In production, never use `method.getSimpleName()` alone as a report key, because overloaded methods share the same name. Include parameter signatures, generic types, and module/type context. Do not rely on `DocTree.toString()` to verify tag validity; inspect specific node types and policies.

### Extending to Modules and Packages

A doclet can also check module-level Javadoc in `module-info.java`, package-level Javadoc in `package-info.java`, and require documentation across exported APIs. Use `Elements.getModuleElement(...)` / `getPackageElement(...)` when looking up by name; avoid inferring package names from file path strings because projects use varied module layouts and source roots.

When emitting machine-readable metadata, distinguish **parsed source** from **bytecode/runtime**: `Element` describes source code without needing compiled classes loaded for reflection. Documentation checkers should usually run right inside the build/Javadoc step with accurate source paths.

## 10. Common Mistakes and Fixes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Using only `getSpecifiedElements()` to emit the whole API | Misses types inside selected modules | Use `getIncludedElements()` and `isIncluded` |
| Expecting `getIncludedElements()` to contain every method and field | Skips members | Read `getEnclosedElements()` on types and check `isIncluded(member)` |
| Confusing `isSelected` with `isIncluded` | Emits elements outside the intended documentation scope | Rely on `isIncluded` when deciding output |
| Calling `getFullBody()` after `getDocCommentTree(...)` without a null check | Can throw `NullPointerException` | Handle missing comments explicitly |
| Parsing `@param` or `{@link}` with regex | Fails on nested tags, HTML, and inline tags | Use `DocTree` subtypes and `DocTreePath` |
| Treating `DocCommentTree` as pre-rendered HTML | Broken output and potential XSS | Render node by node and escape for the target format |
| Using Java reflection to read comments from code | Source comment trees are unavailable at runtime | Use `javax.lang.model` and `DocTrees` |
| Starting a new doclet with legacy `com.sun.javadoc` | Depends on a superseded API | Use `jdk.javadoc.doclet.Doclet` |
| Using `SnippetTree` in a doclet that must run on Java 17 | Fails to compile on JDK 17 | Stick to APIs present in your target baseline |
| Relying on `Set` iteration order | Non-deterministic reports across builds | Sort explicitly |
| Assuming every `{@link}` resolves | Can crash or produce broken links | Check `getElement` for `null` and emit a diagnostic |

## 11. Self-Check Exercises

1. Add a public method without Javadoc to `Greeter`; use `Reporter` to emit an error instead of only `System.out.println`.
2. Create two overloads `greet(String)` and `greet(String, int)`; how do you keep report keys distinct instead of colliding on `greet`?
3. Use `getDocCommentTree(...)` to fetch the first sentence in comments on `ModuleElement` and `PackageElement`; when must you guard against `null`?
4. Add an inline `{@link java.lang.String}` to the class comment and resolve the referenced element using `DocTreePath`/`DocTrees`.
5. Add a package-private method and vary the selection flags; observe the difference between `isSelected` and `isIncluded`.
6. A generic method has `@param <T>` and `@param item`. Why is `ParamTree.isTypeParameter()` needed when validating documentation?

**Answer guide:** `DocletEnvironment` defines scope; `Element` and `TypeMirror` represent code; `DocCommentTree` and typed `DocTree` nodes represent comment content. Always handle missing comments, visibility, overloaded methods, unresolved links, and output escaping.

## Applicable Standard References

- [Java SE 26 — `jdk.javadoc.doclet` package](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.javadoc/jdk/javadoc/doclet/package-summary.html)
- [Java SE 26 — `Doclet`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.javadoc/jdk/javadoc/doclet/Doclet.html)
- [Java SE 26 — `DocletEnvironment`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.javadoc/jdk/javadoc/doclet/DocletEnvironment.html)
- [Java SE 26 — `DocTrees`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.compiler/com/sun/source/util/DocTrees.html)
- [Java SE 26 — `DocCommentTree`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.compiler/com/sun/source/doctree/DocCommentTree.html)
- [Java SE 26 — Language Model `Elements`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/Elements.html)

**Remember:** A custom doclet receives one `DocletEnvironment` per run. Use the environment to determine which elements to document, the Language Model to inspect declarations, and `DocTrees` to read comments, then render or validate with explicit rules. These APIs remain supported in modern Java.
