# Elements and Declaration Structure Lookup in Java

## 1. Goal and Role of Elements

In the **Java declaration model** (`javax.lang.model`), an annotation processor or source analysis tool often needs to answer questions such as: "Which package does this type belong to?", "Is this a class/interface?", "Which members are inherited?", "What is the binary name of a nested class?", "Does this method override a superclass method?", or "What is the default value of an annotation member?".

`javax.lang.model.util.Elements` is the **interface providing lookup and utility operations on declared elements** (`Element`). Inside an annotation processor it is obtained via:

```java
Elements elements = processingEnv.getElementUtils();
```

`processingEnv` is supplied by the framework to the processor in `init(...)`; the snippet above **is not a standalone program**. `Elements` is a maintained Java SE API, not an internal `javac` API. For working with Java types, the companion API is `Types` from `processingEnv.getTypeUtils()`.

After this lesson, you will be able to:

- Distinguish `Element`, `TypeElement`, `PackageElement`, `ModuleElement`, `ExecutableElement`, `VariableElement`, `TypeMirror`, and `Elements`.
- Look up classes/packages/modules by name, and detect when a type is missing or ambiguous across modules.
- Traverse direct declaration trees with `getEnclosedElements()`; retrieve inherited members as well via `getAllMembers(...)`.
- Distinguish simple, canonical/qualified, and **binary names** (especially for nested types).
- Use `overrides(...)`, `hides(...)`, `isFunctionalInterface(...)`, `getAllAnnotationMirrors(...)`, `getElementValuesWithDefaults(...)`, and `getDocComment(...)` properly.
- Write a runnable Java 17+ annotation processor that tests both structural lookup and generated source files.

**Scope:** The knowledge and APIs remain applicable in modern Java. Examples use `javac --release 17`, and core `Elements` operations were verified on JDK 24. Some module-system utility overloads and newer methods should only be used when a project targets a Java version that supports them.

## 2. Declaration Model Map

```text
        Java source or class observed by the compiler
                         │
                         ▼
                  Element (declaration)
                         │
        ┌────────────────┼─────────────────────┐
        ▼                ▼                     ▼
   TypeElement     ExecutableElement      VariableElement
 (class/interface,  (method, constructor) (field, parameter,
  enum, record)                           enum constant...)
        │
        ├─ getSimpleName()
        ├─ getQualifiedName()
        ├─ getEnclosedElements()       (direct elements only)
        ├─ getSuperclass()
        └─ getInterfaces()
                         │
                         ▼
               Elements (utilities)
            ┌────────────┼──────────────────────┐
            ▼            ▼                      ▼
      getTypeElement  getPackageOf         getAllMembers
      getBinaryName   getModuleOf          overrides / hides
                         │
                         ▼
                      Types
            (analyzing type relations,
          TypeMirror, generics, assignability)
```

### Distinguishing Objects from Tools

- **`Element`:** a modeled declaration, such as class `demo.Child`, method `greet`, or field `own`. It is not a `java.lang.reflect.Member` or a runtime object.
- **`TypeElement`:** an `Element` representing a **type declaration** such as a class, interface, enum, annotation interface, or record.
- **`PackageElement`:** a package declaration. `ModuleElement` represents a module in a modular environment.
- **`ExecutableElement`:** methods, constructors, and modeled executable elements. `VariableElement` is typically used for fields, parameters, and enum constants.
- **`TypeMirror`:** the **type** model. For example, `List<String>` is a type with type arguments; do not equate it with the `List` declaration.
- **`Elements`:** a group of utility methods over declarations; **not** a collection containing "all elements" of the program.
- **`Types`:** a group of type-model operations such as `isSameType`, `isAssignable`, `isSubtype`, and `erasure`.

Java source code may **not yet be compiled into a loadable class** when a processor runs, so avoid calling `Class.forName(...)` or runtime reflection to resolve the structure of user code being compiled.

## 3. Common Element Types

| Model | Represents | How to identify/inspect |
| --- | --- | --- |
| `PackageElement` | `package demo;` | `getQualifiedName()`, `isUnnamed()` |
| `ModuleElement` | Named or unnamed module | `getQualifiedName()`, `isUnnamed()` |
| `TypeElement` | Class, interface, enum, annotation interface, record | `getKind()`, `getQualifiedName()`, `getEnclosedElements()` |
| `ExecutableElement` | Method, constructor | `getParameters()`, `getReturnType()`, `getThrownTypes()` |
| `VariableElement` | Field, parameter, enum constant | `getSimpleName()`, `asType()`, `getConstantValue()` (when applicable) |
| `TypeParameterElement` | Type variable declared on a generic class/method | `getBounds()`, `getGenericElement()` |
| `RecordComponentElement` | Record component (Java 16+) | `getAccessor()`, `asType()` |
| `AnnotationMirror` | Annotation model on a construct | `getAnnotationType()`, `getElementValues()` |

`ElementKind` helps classify them. For example:

```java
if (element.getKind() == ElementKind.CLASS) {
    TypeElement type = (TypeElement) element;
    // Continue looking up class declaration details.
}
```

This is an **illustrative snippet inside a processor**, with an existing `element`. You must check the kind before casting: `@Target(ElementType.TYPE)` allows attaching an annotation to more declaration kinds than just classes, and a processor may enforce its own rules.

### Querying Directly Declared Elements

Every `Element` has `getEnclosingElement()` and `getEnclosedElements()`, forming a containment relationship. Given:

```java
package demo;

public class Child {
    public int own;
    public void greet() {}
    public static class Nested {}
}
```

`Child` directly encloses field `own`, method `greet`, nested type `Nested`, and other modeled declarations. However, `getEnclosedElements()` **does not automatically list fields/methods inherited from a superclass**. To retrieve inherited members, use `Elements.getAllMembers(type)`.

## 4. How to Obtain Elements in an Annotation Processor

The standard way is extending `AbstractProcessor`, which receives `ProcessingEnvironment` from the compiler:

```java
@SupportedAnnotationTypes("demo.Inspect")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class ModelProcessor extends AbstractProcessor {

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment round) {

        Elements elements = processingEnv.getElementUtils();
        // Use elements to inspect declarations in this round.
        return true;
    }
}
```

This is an **illustrative skeleton**, without imports or file generation; Section 9 provides a standalone runnable project. Key methods of `ProcessingEnvironment`:

- `getElementUtils()` returns `Elements` for looking up declarations.
- `getTypeUtils()` returns `Types` for examining type relationships.
- `getMessager()` emits diagnostics attached to elements.
- `getFiler()` creates new source/class/resource files.

`Elements` reflects the **current compilation environment**. A given type name might not be observable due to the classpath/module path or the source set currently processed, rather than because the type does not exist on the internet or on disk.

## 5. Looking Up Classes, Packages, and Modules by Name

### 5.1. `getTypeElement(...)`

```java
TypeElement stringType =
        elements.getTypeElement("java.lang.String");
TypeElement child =
        elements.getTypeElement("demo.Child");

if (child == null) {
    // Not found or cannot be uniquely determined.
}
```

Use the **canonical name** when calling the overload accepting `CharSequence`; for example `java.util.Map.Entry`, not the path `java/util/Map$Entry.class`. Under the current API contract, `getTypeElement(name)` may return `null` if the type cannot be found or **cannot be uniquely resolved** in a modular environment.

This has two consequences:

1. **Do not unconditionally wrap in `Objects.requireNonNull(...)`** if the queried name comes from configuration data or arbitrary sources. Check for `null` and emit a clear diagnostic.
2. In multi-module JPMS projects, the canonical name alone may **not suffice** to pinpoint a type. Use the `ModuleElement` overload when the target module is known.

Example:

```java
ModuleElement module =
        elements.getModuleElement("my.app.module");
TypeElement service = module == null ? null :
        elements.getTypeElement(module, "com.acme.Service");
```

This snippet is **illustrative**: `my.app.module` and `com.acme.Service` must exist in the actual environment; the classpath-based demo in Section 9 does not have this module. Module-aware overloads were added in Java 9 and remain useful in current JPMS projects.

### 5.2. `getPackageElement(...)`

```java
PackageElement pkg =
        elements.getPackageElement("demo");
boolean found = pkg != null;
```

The empty string `""` can query the unnamed package, though unnamed packages should be avoided in large-scale code generator designs due to naming and module boundary issues.

In JPMS, a package name can appear in multiple modules; use `getPackageElement(module, "demo")` when targeting a specific module, or `getAllPackageElements(...)` if you want to inspect multiple matches instead of ignoring potential ambiguity.

### 5.3. `getModuleElement(...)` and `getModuleOf(...)`

```java
ModuleElement moduleOfChild =
        elements.getModuleOf(child);

if (moduleOfChild != null && moduleOfChild.isUnnamed()) {
    // Child belongs to the unnamed module in the current environment.
}
```

`getModuleOf` (Java 9+) returns the module containing an element. In some compiler environments that do not model modules, the result may be `null`; **do not dereference unconditionally** when writing cross-version processors or testing across environments.

Note that `getPackageOf(element)` on a **module element** can return `null`; do not assume every `Element` belongs to a package.

### 5.4. `getAllTypeElements` / `getAllPackageElements`

Current utilities also provide:

```java
Set<? extends TypeElement> candidates =
        elements.getAllTypeElements("demo.Service");
```

This illustrates the case of the same canonical name appearing across multiple modules. It returns a `Set`, which may be empty or contain multiple `TypeElement`s. Do not assume the first element is the right type; determine the module/scope explicitly.

**When to use what?**

| Need | Preferred API |
| --- | --- |
| A unique type in a simple environment | `getTypeElement("p.Type")` |
| A type in a specific module | `getTypeElement(module, "p.Type")` |
| All types sharing a canonical name | `getAllTypeElements("p.Type")` |
| A unique package | `getPackageElement("p")` |
| Package of an element | `getPackageOf(element)` |
| Module of an element | `getModuleOf(element)` |
| A specifically named module | `getModuleElement("module.name")` |

## 6. Simple, Qualified, and Binary Names: Do Not Mix Them Up

An illustrative nested class:

```java
package demo;
public class Child {
    public static class Nested {}
}
```

Key naming forms:

| API or representation | Value for nested type |
| --- | --- |
| `nested.getSimpleName()` | `Nested` |
| `nested.getQualifiedName()` | `demo.Child.Nested` |
| `elements.getBinaryName(nested)` | `demo.Child$Nested` |
| Class file path on classpath | `demo/Child$Nested.class` |
| URI/path of Java source defining outer | Usually tied to `Child.java`, does not default to `Nested.java` |

The `Name` returned by APIs like `getSimpleName()` or `getBinaryName(...)` is not a `String`, though it implements `CharSequence` and provides `contentEquals(...)`. When comparing a name to a literal:

```java
boolean isNested =
        nested.getSimpleName().contentEquals("Nested");
```

The **binary name** differs from the qualified name for nested types. It matters when managing `.class` outputs, looking up bytecode, and interacting with tools that follow JVM naming rules. Do not synthesize a binary name by replacing every dot with `$`, because package separator dots must remain intact and nesting structure must be distinguished.

`elements.getBinaryName(type)` is the standard lookup; do not take `type.getQualifiedName()` and assume it fits every purpose. For local/anonymous classes, names, qualified name availability, and declaration models have distinct rules; do not apply a single naming rule to all of them.

## 7. Directly Declared Members vs. Inherited Members

### 7.1. `getEnclosedElements()` Only Reflects Containment

```java
List<? extends Element> declared =
        child.getEnclosedElements();
```

These are the elements whose enclosing element is `child`, not the full list of members visible through inheritance.

Example:

```java
package demo;

public class Base {
    public int inherited;
    public String greet() { return "base"; }
}

public class Child extends Base {
    public int own;
    @Override public String greet() { return "child"; }
}
```

*This illustrates two declarations, not a single valid Java file when both are `public`; in a complete project they reside in two separate files.*

`child.getEnclosedElements()` contains field `own` and `Child`'s method `greet`, but **does not contain field `inherited` declared only in `Base`**.

### 7.2. `getAllMembers(TypeElement)` Considers Inheritance

```java
List<? extends Element> all =
        elements.getAllMembers(child);
```

The `Elements` Javadoc describes these as the members of the type, including directly declared members and **inherited members**. For a class, the result includes applicable constructors; it does not include local/anonymous classes as ordinary members.

To extract the desired kind, `ElementFilter` is cleaner than manually casting every `Element`:

```java
List<VariableElement> fields = ElementFilter.fieldsIn(
        elements.getAllMembers(child));
List<ExecutableElement> methods = ElementFilter.methodsIn(
        elements.getAllMembers(child));
```

These snippets belong in code where `elements` and `child` are initialized; the compiler returns collections of the corresponding sub-interfaces.

**Do not assert that `getAllMembers` always has a fixed total count**: `Object` methods, constructors, inherited interfaces, accessibility, and member representation can affect the result. In tests, verify **the presence of required members** rather than asserting the total entry count.

### 7.3. `ElementFilter` Simplifies Querying by Kind

`javax.lang.model.util.ElementFilter` provides `fieldsIn(...)`, `methodsIn(...)`, `constructorsIn(...)`, `typesIn(...)`, and other appropriate helpers. Inside an annotation processor:

```java
boolean hasOwn = ElementFilter.fieldsIn(
        child.getEnclosedElements()).stream()
        .anyMatch(f -> f.getSimpleName().contentEquals("own"));

boolean inheritedVisible = ElementFilter.fieldsIn(
        elements.getAllMembers(child)).stream()
        .anyMatch(f -> f.getSimpleName().contentEquals("inherited"));
```

These are **two different checks**: the first asks whether a field **is declared in `Child`**; the second asks whether the field **belongs to `Child`'s member set** including inheritance.

## 8. Properly Understanding `overrides`, `hides`, and Semantic Operations

### 8.1. Checking Method Overriding

A class with an instance method:

```java
public class Base {
    public String greet() { return "base"; }
}

public class Child extends Base {
    @Override public String greet() { return "child"; }
}
```

*The two classes above are illustrated as separate files.* To check overriding according to Java semantics rather than just comparing names:

```java
boolean overrides = elements.overrides(
        childGreet, parentGreet, child);
```

Parameters:

- `childGreet`: `ExecutableElement` of the method in the subtype.
- `parentGreet`: `ExecutableElement` of the method in the supertype.
- `child`: `TypeElement` serving as the context for evaluating the override.

`Elements.overrides(...)` applies Java's overriding rules (signatures, inheritance, accessibility, generics, and type relations). Two methods sharing a name are not enough to constitute an override; `private` or `static` methods have different semantics.

### 8.2. Checking Member Hiding

With a static method:

```java
public class Base {
    public static String tag() { return "base"; }
}

public class Child extends Base {
    public static String tag() { return "child"; }
}
```

*These are two illustrative files.* `Child.tag()` **hides** `Base.tag()`, rather than overriding it via dynamic dispatch. Use:

```java
boolean hides = elements.hides(childTag, parentTag);
```

`hides(...)` also applies to type/field hiding scenarios per JLS rules. Do not use `overrides` for static methods or assume same-named members are hidden if access/scope conditions are not met.

### 8.3. Other Semantic Utilities

| API | Meaning / notes |
| --- | --- |
| `isFunctionalInterface(TypeElement)` | Checks whether an interface is a functional interface, e.g., `java.lang.Runnable`. |
| `isDeprecated(Element)` | Determines whether an element is marked deprecated per the API; do not just search annotation names as strings. |
| `getConstantExpression(Object)` | Produces a Java constant expression representing a primitive/String; useful during code generation. |
| `getOrigin(Element)` | Origin info `EXPLICIT`, `MANDATED`, or `SYNTHETIC` when provided by the implementation (Java 9+). |
| `getOutermostTypeElement(Element)` | Finds the outermost type enclosing an element (Java 18+). |
| `getFileObjectOf(Element)` | Retrieves the file object associated with an element if available; may be `null` depending on environment/element. |
| `getName(CharSequence)` | Creates a `Name` with the same character sequence. |

Do not use recently added methods in source compiled with `--release 17` if the method appeared after that target. The standalone demo in Section 9 uses only operations compatible with Java 17. Newer contracts may add default methods to `Elements` over time; always check the Javadoc for the Java version your project targets.

## 9. Java 17+ Example: Writing a Processor That Queries Elements and Generates a Report

The demo has **one annotation**, **one processor**, and **three application classes**. It checks package/module, type lookup, declared vs. inherited fields, nested class binary name, overriding/hiding, functional interface, annotation default values, and Javadoc comments.

The processor does not merely print logs; it **generates `ModelReport.java`** via `Filer`. The application calls `ModelReport.describe()` to print deterministic stdout. This demonstrates that `Elements` queries run **at compile time** and turn into data usable at runtime.

### 9.1. File Tree

```text
elements-demo/
├── src/
│   └── demo/
│       ├── Inspect.java
│       └── ModelProcessor.java
├── app/
│   └── demo/
│       ├── Base.java
│       ├── Child.java
│       └── Main.java
└── build/
    ├── processor/              # Annotation API + processor
    ├── generated/              # Generated ModelReport.java
    └── classes/                # Class files, including ModelReport.class
```

### 9.2. `src/demo/Inspect.java`

```java
package demo;

import java.lang.annotation.*;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface Inspect {
    String value() default "default";
}
```

`@Retention(SOURCE)` suffices for the processor to find the annotation on code being compiled; runtime reflection does not need to see it. `value()` has a default so the demo illustrates `Elements.getElementValuesWithDefaults(...)`.

### 9.3. `src/demo/ModelProcessor.java`

```java
package demo;

import java.io.IOException;
import java.io.Writer;
import java.util.List;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.AnnotationMirror;
import javax.lang.model.element.Element;
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.ExecutableElement;
import javax.lang.model.element.TypeElement;
import javax.lang.model.util.ElementFilter;
import javax.lang.model.util.Elements;
import javax.tools.Diagnostic;
import javax.tools.JavaFileObject;

@SupportedAnnotationTypes("demo.Inspect")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class ModelProcessor extends AbstractProcessor {
    @Override
    public boolean process(Set<? extends TypeElement> types,
                           RoundEnvironment round) {
        if (round.processingOver()) {
            return true;
        }

        Elements elements = processingEnv.getElementUtils();
        for (Element element : round.getElementsAnnotatedWith(Inspect.class)) {
            if (element.getKind() != ElementKind.CLASS) {
                processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.ERROR,
                    "@Inspect requires a class", element);
                continue;
            }

            TypeElement child = (TypeElement) element;
            TypeElement parent = elements.getTypeElement("demo.Base");

            TypeElement nested = ElementFilter.typesIn(
                    child.getEnclosedElements()).stream()
                    .filter(x -> x.getSimpleName().contentEquals("Nested"))
                    .findFirst().orElseThrow();

            ExecutableElement childGreet = method(child, "greet");
            ExecutableElement parentGreet = method(parent, "greet");
            ExecutableElement childTag = method(child, "tag");
            ExecutableElement parentTag = method(parent, "tag");

            AnnotationMirror mirror = elements
                    .getAllAnnotationMirrors(child).stream()
                    .filter(a -> a.getAnnotationType().asElement()
                            .getSimpleName().contentEquals("Inspect"))
                    .findFirst().orElseThrow();

            String defaultValue = elements
                    .getElementValuesWithDefaults(mirror).entrySet().stream()
                    .filter(e -> e.getKey().getSimpleName()
                            .contentEquals("value"))
                    .findFirst().orElseThrow()
                    .getValue().getValue().toString();

            List<String> lines = List.of(
                    "type=" + child.getQualifiedName(),
                    "package=" + elements.getPackageOf(child)
                            .getQualifiedName(),
                    "moduleUnnamed=" + elements.getModuleOf(child).isUnnamed(),
                    "packageLookup=" + (elements.getPackageElement("demo")
                            != null),
                    "typeLookup=" + (elements.getTypeElement("demo.Child")
                            != null),
                    "missingType=" + (elements.getTypeElement("demo.Missing")
                            == null),
                    "directOwn=" + ElementFilter.fieldsIn(
                            child.getEnclosedElements()).stream()
                            .anyMatch(f -> f.getSimpleName()
                                    .contentEquals("own")),
                    "inheritedField=" + ElementFilter.fieldsIn(
                            elements.getAllMembers(child)).stream()
                            .anyMatch(f -> f.getSimpleName()
                                    .contentEquals("inherited")),
                    "nestedBinary=" + elements.getBinaryName(nested),
                    "overrides=" + elements.overrides(
                            childGreet, parentGreet, child),
                    "hides=" + elements.hides(childTag, parentTag),
                    "functional=" + elements.isFunctionalInterface(
                            elements.getTypeElement("java.lang.Runnable")),
                    "defaultValue=" + defaultValue,
                    "doc=" + elements.getDocComment(child).trim());

            try {
                JavaFileObject generated = processingEnv.getFiler()
                        .createSourceFile("demo.ModelReport", child);
                try (Writer out = generated.openWriter()) {
                    out.write("package demo;\n"
                            + "public final class ModelReport {\n"
                            + "  private ModelReport() {}\n"
                            + "  public static String describe() { return \""
                            + escape(String.join("\n", lines)) + "\"; }\n"
                            + "}\n");
                }
            } catch (IOException e) {
                processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.ERROR, e.getMessage(), child);
            }
        }
        return true;
    }

    private static ExecutableElement method(
            TypeElement type, String name) {
        return ElementFilter.methodsIn(type.getEnclosedElements())
                .stream()
                .filter(x -> x.getSimpleName().contentEquals(name))
                .findFirst().orElseThrow();
    }

    private static String escape(String s) {
        return s.replace("\\", "\\\\")
                .replace("\"", "\\\"")
                .replace("\n", "\\n")
                .replace("\r", "\\r");
    }
}
```

**Important explanation:**

1. `processingEnv.getElementUtils()` provides the lookup utility; do not instantiate `Elements` via a constructor, as it is an interface supplied by the compiler implementation.
2. `round.getElementsAnnotatedWith(Inspect.class)` finds annotated declarations in the current round; `processingOver()` avoids creating new source in the final round.
3. `elements.getTypeElement("demo.Base")` retrieves the superclass from the **compilation model** even though `Base` may be compiled in the same task; do not call `Class.forName("demo.Base")`.
4. `ElementFilter.typesIn(child.getEnclosedElements())` finds the **directly declared** nested type; `elements.getBinaryName(nested)` gives `demo.Child$Nested`.
5. `ElementFilter.fieldsIn(child.getEnclosedElements())` finds `own`; `fieldsIn(elements.getAllMembers(child))` finds `inherited`.
6. `elements.overrides(childGreet, parentGreet, child)` checks instance-method overriding per Java semantics. `elements.hides(childTag, parentTag)` checks static-method hiding.
7. `getAllAnnotationMirrors(child)` locates the annotation mirror; `getElementValuesWithDefaults(mirror)` includes the default member `value="default"` even when `@Inspect` omits `value`.
8. `elements.getDocComment(child)` extracts the Javadoc text from the **commented fixture source**; the result can be `null` in other cases. The demo calls `trim()` because the controlled fixture always has a comment.
9. `Filer.createSourceFile("demo.ModelReport", child)` creates the new source file and records the originating element; `try-with-resources` closes the writer.
10. The `escape` helper protects quotes, backslashes, and line endings when embedding the report into a Java string literal. If building a generator supporting arbitrary text, a full Java literal encoder and tests for control characters/Unicode are required; the demo only generates lines with known structure.

### 9.4. `app/demo/Base.java`

```java
package demo;

public class Base {
    public int inherited;

    public String greet() {
        return "base";
    }

    public static String tag() {
        return "base";
    }
}
```

### 9.5. `app/demo/Child.java`

```java
package demo;

/** Child example. */
@Inspect
public class Child extends Base {
    public int own;

    @Override
    public String greet() {
        return "child";
    }

    public static String tag() {
        return "child";
    }

    public static class Nested {}
}
```

`Child` has its own declared field, inherits field `inherited`, overrides instance method `greet`, hides static method `tag`, and contains nested class `Nested`. This fixture covers the key relationships needed to test `Elements`.

### 9.6. `app/demo/Main.java`

```java
package demo;

public class Main {
    public static void main(String[] args) {
        System.out.println(ModelReport.describe());
    }
}
```

`ModelReport` **does not exist when writing `Main.java`**; it is generated by the annotation processor and compiled by the compiler during the invocation that processes the application sources.

### 9.7. Build and Run — Linux/macOS

From the `elements-demo` directory:

```bash
mkdir -p build/processor build/classes build/generated

# Build the annotation API and processor first.
javac --release 17 -d build/processor \
  src/demo/Inspect.java \
  src/demo/ModelProcessor.java

# Select the processor explicitly for JDK 23+ compatibility as well.
javac --release 17 \
  -cp build/processor \
  -processorpath build/processor \
  -processor demo.ModelProcessor \
  -s build/generated \
  -d build/classes \
  app/demo/Base.java \
  app/demo/Child.java \
  app/demo/Main.java

# Run the report generated by the compile-time processor.
java -cp build/classes demo.Main
```

### 9.8. Build and Run — Windows PowerShell

```powershell
New-Item -ItemType Directory -Force build/processor,build/classes,build/generated | Out-Null

javac --release 17 -d build/processor src/demo/Inspect.java src/demo/ModelProcessor.java

javac --release 17 -cp build/processor -processorpath build/processor -processor demo.ModelProcessor -s build/generated -d build/classes app/demo/Base.java app/demo/Child.java app/demo/Main.java

java -cp build/classes demo.Main
```

**JDK 23+ note:** Because `-processor demo.ModelProcessor` is passed, `javac` is explicitly instructed to execute the annotation processor. Do not rely on implicit classpath discovery behavior of older JDKs. `-cp build/processor` lets application code see `@Inspect`; `-processorpath build/processor` is where the compiler loads `ModelProcessor`.

### 9.9. Verified Stdout

```text
type=demo.Child
package=demo
moduleUnnamed=true
packageLookup=true
typeLookup=true
missingType=true
directOwn=true
inheritedField=true
nestedBinary=demo.Child$Nested
overrides=true
hides=true
functional=true
defaultValue=default
doc=Child example.
```

Alongside stdout, two new files exist:

```text
build/generated/demo/ModelReport.java
build/classes/demo/ModelReport.class
```

The line `moduleUnnamed=true` reflects a **classpath-based fixture without `module-info.java`**; it does not mean every Java class belongs to an unnamed module. The line `missingType=true` verifies `getTypeElement("demo.Missing") == null`. The line `defaultValue=default` shows the default annotation value is returned even though the source only wrote `@Inspect`.

**Example repeatability note:** the name `ModelReport` is fixed, so the example assumes **only one class is annotated with `@Inspect`**. If multiple origins exist in one compilation task, the processor must name outputs per type or aggregate data before generating a single report, avoiding `FilerException` from duplicate file creation.

## 10. Deeper Traversal of the Declaration Tree

In real processors, picking a type and walking its members is often the central task. A visitor can handle packages, types, methods, and fields by `ElementKind`, or use `ElementVisitor`/`AbstractElementVisitor`, `SimpleElementVisitor`, and scanners in `javax.lang.model.util`.

### 10.1. Simple Child Traversal

```java
static void walk(Element root) {
    System.out.println(root.getKind() + ": " + root.getSimpleName());
    for (Element child : root.getEnclosedElements()) {
        walk(child);
    }
}
```

This is an **illustrative method** requiring `import javax.lang.model.element.Element`. It traverses the **containment relationship** and does not automatically expand into superclasses/superinterfaces. Therefore `walk(childType)` will not discover `Base`'s `inherited` field.

For large models, bound the scope, select the kinds of interest, and avoid treating simple structural traversal as a type-relation check.

### 10.2. Finding the Top-Level Type from a Nested Member

A method inside a nested class has multiple enclosing layers. You can walk upward via `getEnclosingElement()` to the top-level type; on Java 18+, `Elements.getOutermostTypeElement(element)` is also available. If code must compile with Java 17, walk enclosing elements using existing APIs rather than calling a method newer than the target.

### 10.3. Constructors, Record Components, and Methods

- Constructors are represented by `ExecutableElement` with `ElementKind.CONSTRUCTOR`, not a `java.lang.reflect.Constructor`.
- Records (Java 16+) have `ElementKind.RECORD` and `RecordComponentElement`; a record component is not identical to a field or accessor method.
- `getAllMembers(type)` relates to members and inheritance; do not treat it as a list of every node in the source AST.
- `getEnclosedElements()` can include elements modeled by the compiler even when user source did not explicitly declare them (such as an implicit constructor). When you need to distinguish origin, `Elements.getOrigin(element)` provides info per the contract, though classfile/model details may be limited.

## 11. AnnotationMirrors, Default Values, and Metadata

### 11.1. Direct vs. All Annotation Mirrors

`element.getAnnotationMirrors()` gives the annotations present **directly** on the element in the model. `elements.getAllAnnotationMirrors(element)` also considers inherited annotations under applicable semantics, though **it does not mean every annotation from every superclass is automatically inherited**. In Java, `@Inherited` takes effect only in specified cases, primarily on class declarations.

When you need to read annotation values generically without depending on runtime classes:

```java
for (AnnotationMirror mirror :
        elements.getAllAnnotationMirrors(type)) {
    Map<? extends ExecutableElement, ? extends AnnotationValue> values =
            elements.getElementValuesWithDefaults(mirror);
    // Iterate entries where key is the annotation member declaration method,
    // and value is AnnotationValue (can call getValue()).
}
```

This is an **illustrative snippet** requiring imports `AnnotationMirror`, `AnnotationValue`, `ExecutableElement`, `Map`, and a `type` variable from the processor. Note that `mirror.getElementValues()` itself **is not guaranteed** to contain defaulted members; if you want the full effective configuration, use `Elements.getElementValuesWithDefaults(mirror)`.

### 11.2. Class Values in Annotations

When an annotation has a member of type `Class<?>`, do not rely on `type.getAnnotation(...).someClassMember()` as a general access pattern in a processor, because it can throw `MirroredTypeException`: the target class may not be loadable yet. Use `AnnotationMirror`, `AnnotationValue`, and `TypeMirror` to keep analysis within the compile-time model.

### 11.3. Javadoc Comments

`elements.getDocComment(element)` returns the documentation comment text if the compiler/environment has that information; otherwise, the result may be `null`. The API does not guarantee source comments for every type looked up from the classpath; many types read from `.class` files do not carry verbatim Javadoc source.

Do not check for "no documentation" with `getDocComment(element).isBlank()` before handling `null`. For example, the demo has an explicit comment:

```java
/** Child example. */
@Inspect
public class Child extends Base { /* ... */ }
```

so `elements.getDocComment(child).trim()` yields `Child example.`. That is a property of the controlled fixture, not a guarantee that every element has a doc comment.

## 12. Module-Aware Scenarios and Lookup Precision

JPMS projects can have independent modules observing identical package or type names. `getTypeElement("p.Name")` and `getPackageElement("p")` are only safe when resolution is unique. If `null` is returned, besides non-existence, consider **ambiguity across modules**.

An appropriate workflow:

1. Determine the `ModuleElement` of the originating element using `getModuleOf(origin)`, or a user-configured module name resolved via `getModuleElement(name)`.
2. If the lookup target must reside in that module, call `getTypeElement(module, name)` or `getPackageElement(module, name)`.
3. If the user intentionally searches for *all* candidates by name, use `getAllTypeElements(name)`/`getAllPackageElements(name)`.
4. If resolution fails, emit a diagnostic about the module/name rather than silently picking the first element.
5. With named modules, pay attention to `uses/provides`, module path, source path, and visibility; file manager/processor path configurations must also be consistent.

Do not treat `TypeElement.getQualifiedName()` as a globally unique key across all compilation environments; module identity may need to be part of the key when building registries or indexes.

## 13. Using Elements to Validate APIs Instead of String Comparison

Suppose a processor acts as a validator: a class annotated with `@Handler` must have a public instance method `handle(Request)` returning `Response`. How should it check?

**Do not** merely check:

```java
method.getSimpleName().contentEquals("handle")
        && method.getReturnType().toString().equals("demo.Response")
```

Because overloaded methods, generics, package resolution, inheritance, accessibility, and type erasure can cause string-based checks to fail.

**Instead**, combine:

- `Elements.getAllMembers(handlerType)` to see inherited methods as well.
- `ElementFilter.methodsIn(...)` to filter out fields/types from the list.
- `ExecutableElement.getParameters()`, `getReturnType()`, and `getModifiers()` to inspect the signature.
- `Elements.overrides(...)` when override rules must be compared.
- `Types.isSameType(...)`, `isAssignable(...)`, or `isSubtype(...)` when evaluating type relationships.
- `Elements.getTypeElement("demo.Request")`/`getTypeElement("demo.Response")` to retrieve target declarations.
- `Messager.printMessage(Diagnostic.Kind.ERROR, message, offendingElement)` so users see errors attached to source.

`Types` and `Elements` both live at compile time, yet answer two different kinds of questions: **`Elements` finds/inspects declarations**, while **`Types` checks type relationships**. No runtime reflection is needed.

## 14. Testing and QA for Processors Using Elements

| Test | Fixture | Expectation |
| --- | --- | --- |
| Type lookup | Compiled source `demo.Child` | `getTypeElement("demo.Child") != null`. |
| Missing lookup | No `demo.Missing` | `getTypeElement("demo.Missing") == null`. |
| Package | `package demo;` | `getPackageOf(child).getQualifiedName()` is `demo`. |
| Classpath module | No `module-info.java` | `getModuleOf(child).isUnnamed()` is `true` in the demo environment. |
| Declared field | `Child.own` | `fieldsIn(child.getEnclosedElements())` finds `own`. |
| Inherited field | `Base.inherited` | `fieldsIn(getAllMembers(child))` finds `inherited`. |
| Nested binary name | `Child.Nested` | `getBinaryName(nested)` is `demo.Child$Nested`. |
| Method override | `Child.greet` / `Base.greet` | `overrides(..., child) == true`. |
| Static hiding | `Child.tag` / `Base.tag` | `hides(...) == true`. |
| Functional interface | `java.lang.Runnable` | `isFunctionalInterface(...) == true`. |
| Annotation default | `@Inspect` without `value` | `getElementValuesWithDefaults` returns `default`. |
| Doc comment | `/** Child example. */` | `getDocComment(child).trim()` is `Child example.`. |
| Generated source | Processor generates `ModelReport` | Both generated `.java` and compiled `.class` exist. |

**Do not test by asserting the total count of `getAllMembers`** when what you need is a specific member. That makes tests brittle due to implicit or platform-provided members. Asserting the semantics of expected elements is better.

With JUnit Jupiter, an integration test typically compiles fixtures using `JavaCompiler`, configures the processor, and then asserts diagnostics and generated artifacts. The short illustrative snippet below assumes a preconfigured `JavaCompiler.CompilationTask task` and `DiagnosticCollector<JavaFileObject> diagnostics`:

```java
boolean ok = Boolean.TRUE.equals(task.call());

boolean hasError = diagnostics.getDiagnostics().stream()
        .anyMatch(d -> d.getKind() == Diagnostic.Kind.ERROR);

// Use Assertions.assertTrue(ok) and assertFalse(hasError)
// in tests for valid fixtures.
```

The snippet above **is not a standalone program**. For invalid fixtures, expect the compiler to fail and emit an error attached to the element. Do not assert verbatim `javac` stderr output, as paths, locales, and JDK versions can vary.

## 15. Common Mistakes When Looking Up Declaration Structure

**Mistake 1 — Confusing `Elements` with `Element`.**  
`Element` represents a declaration; `Elements` is a utility service. From a processor, call `processingEnv.getElementUtils()`; do not instantiate it with `new Elements()`.

**Mistake 2 — Using only `getEnclosedElements()` and concluding a type has no inherited members.**  
`getEnclosedElements()` reflects directly enclosed members; `getAllMembers(type)` is required to consider inherited members.

**Mistake 3 — Using `getAllMembers` as an AST traversal.**  
It is a member query per Java rules, not a full syntax tree, and does not carry every node/expression in source.

**Mistake 4 — Using the qualified name instead of the binary name for nested classes.**  
`demo.Child.Nested` differs from `demo.Child$Nested`. Use `getBinaryName` when a binary class name is required.

**Mistake 5 — Assuming `getTypeElement(name)` always returns a result.**  
The method can return `null` if the name is not found or is ambiguous in a module-aware environment. Handle `null` and use the module-specific overload when appropriate.

**Mistake 6 — Comparing method names and treating that as an override.**  
Overloading, static hiding, accessibility, and generics can invalidate naive name checks. Use `Elements.overrides` or `hides` per language rules.

**Mistake 7 — Using runtime reflection on uncompiled source.**  
`TypeElement`/`TypeMirror` are compile-time models; `Class.forName` does not replace compiler symbol lookup.

**Mistake 8 — Casting `Element` without checking `ElementKind`.**  
Annotation target `TYPE` is broader than classes; check `element.getKind() == ElementKind.CLASS` before casting when a validator requires a class.

**Mistake 9 — Ignoring default annotation values.**  
`AnnotationMirror.getElementValues()` does not always include default values; use `getElementValuesWithDefaults(...)`.

**Mistake 10 — Assuming all superclass annotations are inherited.**  
`getAllAnnotationMirrors` applies inheritance semantics, but does not make every annotation inheritable; understand `@Inherited` and annotation placement.

**Mistake 11 — Calling `getDocComment(element).trim()` without checking `null`.**  
Source docs are not always available in the processing environment, especially for classpath binaries.

**Mistake 12 — Creating the same generated file on every round.**  
`Filer` rejects duplicate outputs and may throw `FilerException`. Handle `processingOver()` and design clear naming/ownership.

**Mistake 13 — Relying on the iteration order of `Set`/`Map` elements when generating output.**  
If deterministic output is needed, sort by a stable key; do not rely on arbitrary iteration order.

**Mistake 14 — Using APIs added in newer JDKs inside a processor targeting an older release.**  
Some default methods in `Elements` were added across releases. Check APIs against the Javadoc of the target `--release`, not only the installed JDK.

**Mistake 15 — Forgetting to enable annotation processing during build.**  
Starting in JDK 23, configure processors explicitly such as `-processor`/`--processor-path` rather than relying on implicit classpath scanning.

**Mistake 16 — Ignoring module identity.**  
With multiple modules, `getTypeElement("p.Type")` may not resolve uniquely. Use module-aware lookups or handle multiple candidates.

## 16. Self-Check Questions

**1. How do `Elements` and `Types` differ?**  
`Elements` handles **declarations** (lookups, members, binary names, overriding, annotations); `Types` handles **type relations** (`TypeMirror`, assignability, erasure, subtyping).

**2. To find an inherited field, do you choose `getEnclosedElements` or `getAllMembers`?**  
`getAllMembers(TypeElement)` followed by `ElementFilter.fieldsIn(...)`.

**3. Why can `getTypeElement("demo.Missing")` return `null`?**  
The type was not found; in a module-aware environment it can also mean the lookup was not uniquely resolved.

**4. What is `getBinaryName` of the nested class `demo.Child.Nested`?**  
`demo.Child$Nested`.

**5. Is `Child.greet` an instance override or static hiding in the demo?**  
`overrides(...)` returns `true` because `greet` is an instance method override. `Child.tag` is static hiding, and `hides(...)` returns `true`.

**6. Why should you not call `Class.forName("demo.Child")` inside a processor?**  
The class being compiled may not yet have bytecode or a loadable runtime class. Use `TypeElement` from the compiler environment.

**7. What two tasks do `getAllAnnotationMirrors` and `getElementValuesWithDefaults` solve?**  
The first retrieves annotation mirrors (including inheritance per rules); the second retrieves **member values including defaults**.

**8. Is `getDocComment` guaranteed to be non-`null`?**  
No. Source comments may not exist or may not be provided by the environment model.

**9. If you need to query types with the same name across multiple modules, what do you use?**  
Overload `getTypeElement(module, name)` when the module is known; `getAllTypeElements(name)` when examining all candidates.

**10. Is `@Retention(SOURCE)` suitable for annotation processors?**  
Yes. Processing occurs at compile time, so `SOURCE` retention is appropriate when the annotation is not used at runtime.

## Current Official Documentation

- [Oracle Java SE 26 — `Elements`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/Elements.html): class/package/module lookup, members, binary names, overriding/hiding, annotation defaults, doc comments, and newer methods.
- [Oracle Java SE 26 — `Element`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/Element.html): `getEnclosedElements()`, `getEnclosingElement()`, `getKind()`, and modifiers.
- [Oracle Java SE 26 — `TypeElement`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/TypeElement.html): type declaration model, simple/qualified names, and inheritance.
- [Oracle Java SE 26 — `ElementFilter`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/ElementFilter.html): filtering fields/methods/types/constructors.
- [Oracle Java SE 26 — `Types`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/Types.html): type relations and `TypeMirror`.
- [Oracle Java SE 26 — `ProcessingEnvironment`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/ProcessingEnvironment.html): `getElementUtils()` and `getTypeUtils()`.
- [Oracle Java SE 26 — `AnnotationMirror`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/AnnotationMirror.html): annotation model and values.
- [Oracle Java SE 26 — `javac`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): configuring `-processor`, `-processorpath`, `-s`, `-d`, and `--release`.

**Key takeaway:** `Element` is a declaration, `Elements` is the utility for looking up and analyzing declarations, and `Types` operates on type relationships. For source currently processed by the compiler, these three tools are far more reliable than runtime reflection; always distinguish declared vs. inherited members, canonical vs. binary names, and module context when writing modern annotation processors.