# ProcessingEnvironment, Elements, and Types in Annotation Processing

## 1. How Do These Three Components Work Together?

**Annotation processing** is the mechanism for inspecting Java declarations at compile time. An annotation processor can validate type contracts, emit error or warning diagnostics, generate source code, or generate resources using standard Java APIs. Unlike reflection, a processor operates on the **compiler's language model**, so it can inspect types and elements currently being compiled even when they **do not yet have `.class` files for the JVM to load**.

Inside a processor:

- **`ProcessingEnvironment`** is the environment supplied by the compiler tool when initializing the processor. It provides utilities, diagnostic reporting, file creation, and processing options.
- **`Elements`** (in `javax.lang.model.util`) is the utility suite for working with **program declarations**: classes/interfaces, methods, fields, packages, modules, annotations, and so on.
- **`Types`** (also in `javax.lang.model.util`) is the utility suite for working with **Java types**: assignability, subtyping, type identity, generic types, erasure, and member types in generic contexts.

These three components routinely work together:

~~~text
javac / JavaCompiler API
        |
        v
Processor.init(ProcessingEnvironment env)
        |
        +--> env.getElementUtils() --> Elements
        |       - look up TypeElement
        |       - binary names, package/module
        |       - members, annotation mirrors...
        |
        +--> env.getTypeUtils() ----> Types
        |       - isAssignable, isSubtype, isSameType
        |       - erasure, getDeclaredType, asMemberOf...
        |
        +--> env.getMessager() -----> emit ERROR/WARNING/NOTE
        +--> env.getFiler() --------> generate source/class/resource
        +--> env.getOptions() ------> -A... options
        |
        v
Processor.process(annotations, RoundEnvironment round)
        |
        +--> Element / TypeElement / ExecutableElement
        +--> TypeMirror / DeclaredType / ExecutableType
        +--> emit diagnostics or generate files (may trigger next round)
~~~

Keep them distinct: **`ProcessingEnvironment` is shared for a single processor run**, whereas **`RoundEnvironment` describes the elements and annotations belonging to each individual processing round**. They are not two names for the same object.

## 2. Current API and Package Landscape

| Type or Interface | Package | Purpose |
| --- | --- | --- |
| `AbstractProcessor`, `Processor` | `javax.annotation.processing` | Build annotation processors |
| `ProcessingEnvironment` | `javax.annotation.processing` | Obtain utilities and configuration for the processing session |
| `RoundEnvironment` | `javax.annotation.processing` | Inspect elements belonging to each round |
| `Element`, `TypeElement`, `ExecutableElement` | `javax.lang.model.element` | Declaration model |
| `TypeMirror`, `DeclaredType`, `ExecutableType` | `javax.lang.model.type` | Type model |
| `Elements`, `Types` | `javax.lang.model.util` | Lookups and type computations |
| `Messager`, `Filer` | `javax.annotation.processing` | Diagnostic reporting and file generation |
| `Diagnostic.Kind` | `javax.tools` | Classify errors, warnings, and notes |

The `javax.annotation.processing` and `javax.lang.model` packages **remain standard APIs used in modern Java**. Do not rename them to `jakarta.*` simply because other Jakarta EE libraries changed namespaces: annotation processing belongs to **Java SE**, not a relocated Jakarta EE API.

These APIs live in the **`java.compiler`** module. When authoring a named module containing a processor, declare `requires java.compiler;`; depending on registration style, the module may also declare `provides javax.annotation.processing.Processor with ...`. When deploying on the classpath, you can select the processor explicitly via `-processor` as shown in the example below.

## 3. `ProcessingEnvironment`: The Processor's Primary Utility Source

The framework calls `Processor.init(ProcessingEnvironment)` **before** calling `process(...)`. If extending `AbstractProcessor` and overriding `init`, call `super.init(environment)` before accessing the inherited `processingEnv` field.

~~~java
@Override
public synchronized void init(ProcessingEnvironment environment) {
    super.init(environment);
    elements = environment.getElementUtils();
    types = environment.getTypeUtils();
}
~~~

This is a **snippet inside a processor class** with two fields `Elements elements` and `Types types`; the complete runnable program in Section 6 uses this exact pattern.

Key methods:

| Method | Return Value | When to Use |
| --- | --- | --- |
| `getElementUtils()` | `Elements` | Look up classes/methods/packages/modules, names, annotations |
| `getTypeUtils()` | `Types` | Check types, generics, subtypes, assignability |
| `getMessager()` | `Messager` | Emit errors/warnings/notes attached to an `Element` |
| `getFiler()` | `Filer` | Generate sources/classes/resources per compiler contract |
| `getOptions()` | `Map<String,String>` | Read `-Akey=value` options configured for the build |
| `getSourceVersion()` | `SourceVersion` | Inspect the source language level configured for the tool |
| `getLocale()` | `Locale` or `null` | Format messages appropriately for locale |
| `isPreviewEnabled()` | `boolean` | Check whether preview features are enabled for this session |

Example reading a custom option (illustrative snippet, not part of the Section 6 program):

~~~java
String mode = processingEnv.getOptions()
        .getOrDefault("service.mode", "strict");
~~~

If the processor supports this option, it can declare `@SupportedOptions("service.mode")` and accept `-Aservice.mode=strict` on `javac`. Reading `getOptions()` does not automatically alter behavior: the processor must interpret the value itself.

**Lifecycle:** never cache `ProcessingEnvironment`, `Elements`, or `Types` statically for reuse across **separate compilation sessions**. They are tied to the type-analysis environment of the current run. Lookups and `Element`/`TypeMirror` handles should only be used within the compilation session currently being processed.

## 4. What Is `Elements`? A Declaration Model Instead of Runtime Objects

### 4.1. `Element` Represents Program Structure

Common representations:

- `TypeElement`: declaration of a class, interface, enum, annotation type, or record.
- `ExecutableElement`: declaration of a method, constructor, or supported initializer form.
- `VariableElement`: field, parameter, enum constant, or local variable in applicable contexts.
- `PackageElement` and `ModuleElement`: package and module recognized in the compilation environment.
- `AnnotationMirror`, `AnnotationValue`: models of annotations and annotation values without requiring runtime objects.

From an `Element` you can obtain `getSimpleName()`, `getKind()`, `getModifiers()`, `getEnclosingElement()`, `getEnclosedElements()`, and `asType()`. For a class, cast to `TypeElement` **after checking the appropriate `ElementKind`** to access type-level APIs.

`Element#getKind()` describes the **kind of declaration** (such as `CLASS`, `INTERFACE`, `METHOD`), whereas `TypeMirror#getKind()` describes the **kind of type** (such as `DECLARED`, `ARRAY`, `TYPEVAR`, `ERROR`). These two kind enums are not interchangeable.

### 4.2. Common `Elements` Methods

| API | Meaning / Notes |
| --- | --- |
| `getTypeElement("demo.Service")` | Looks up a `TypeElement` by canonical name if uniquely resolvable; may return `null` |
| `getPackageElement("demo")` | Looks up a package; may return `null` |
| `getBinaryName(type)` | Returns the binary name; nested classes may include `$` |
| `getPackageOf(element)` | Returns the enclosing package of a declaration |
| `getModuleOf(element)` | Returns the enclosing module in module-aware environments |
| `getAllMembers(type)` | Direct **and inherited** members, including class constructors |
| `getAllAnnotationMirrors(element)` | Returns annotations including inherited ones per model rules |
| `getElementValuesWithDefaults(annotationMirror)` | Reads annotation values including defaults |
| `getDocComment(element)` | Retrieves documentation comment text if available |
| `getTypeElement(module, name)` | Looks up a type in a **specific module** when disambiguating multiple modules |

**Different names serve different purposes:** `TypeElement#getQualifiedName()` gives the canonical name, whereas `Elements.getBinaryName(...)` returns the JVM binary name (for example, `demo.Outer$Inner`). Do not hand-concatenate or guess nested class names using incomplete rules.

When multiple modules contain a type of the same name, `getTypeElement(name)` **can return `null` because it is not uniquely resolvable**, not solely because the class is missing. Use the `ModuleElement` overload or `getAllTypeElements(name)` when disambiguating across modules.

**API choice:** use `element.getEnclosedElements()` when you want members **declared directly on the class**; use `elements.getAllMembers(type)` when inherited members are also needed. For generic inherited methods, reading `ExecutableElement#getReturnType()` at the declaration alone may not reflect type substitution in a subtype: when generic context matters, use `Types.asMemberOf(...)` below.

## 5. `Types`: Compile-Time Type Relationships

`TypeMirror` represents a Java type in the model. It is not `Class<?>` and does not require runtime loading. Inside a processor:

~~~java
TypeElement service = elements.getTypeElement("demo.Service");
TypeMirror serviceType = service.asType();
TypeMirror candidateType = candidate.asType();
boolean allowed = types.isAssignable(candidateType, serviceType);
~~~

This is a **snippet inside a processor** where `elements`, `types`, and `candidate` are initialized and `service != null`. `isAssignable(from, to)` asks **whether a value of type `from` can be assigned to a variable of type `to`**. In the demo, if `GoodService implements Service`, the result is `true`. If `BadService` does not implement `Service`, the result is `false`.

### 5.1. Distinguishing `isSameType`, `isSubtype`, and `isAssignable`

| Method | Question Asked | Illustrative Example |
| --- | --- | --- |
| `types.isSameType(a, b)` | Do both `TypeMirror`s represent the same type? | `String` vs. `String` |
| `types.isSubtype(a, b)` | Is type `a` a subtype of `b`? | `ArrayList<String>` is a subtype of `List<String>` |
| `types.isAssignable(a, b)` | Can a value of type `a` be assigned to a variable of type `b`? | May include conversions permitted in assignment context |
| `types.erasure(t)` | What is type `t` after type erasure? | `List<String>` erased to raw `List` |
| `types.directSupertypes(t)` | What are the direct supertypes? | Inspect single-step inheritance relationships |
| `types.getDeclaredType(element, args...)` | Construct a parameterized `DeclaredType` | `List<String>` from `List` and `String` |
| `types.asMemberOf(containing, member)` | Type of a member as viewed through a specific generic type | `T get()` of `Box<String>` has return type `String` |
| `types.asElement(type)` | Map a type with a corresponding declaration to an `Element` | From `DeclaredType` to its type declaration |
| `types.boxedClass(primitive)`, `unboxedType(wrapper)` | Boxing and unboxing in the type model | `int` ↔ `Integer` |

**Never compare `TypeMirror`s using `==` or `equals()` to check semantic type identity.** Use `Types.isSameType(...)`; note specifically per the specification that when **either argument is a wildcard**, `isSameType` may return `false` even if the exact same wildcard object is passed for both arguments. Also, `isAssignable` is **not identical** to `isSubtype`: assignment allows conversions beyond pure subtyping.

Do not reverse the arguments of `isAssignable(candidate.asType(), required.asType())` when checking whether "a candidate implements a contract." The order in the demo is the correct one.

### 5.2. Parameterized Generic Types

Suppose we have:

~~~java
interface Box<T> {
    T get();
}
~~~

This is a **separate illustrative declaration**, not part of the demo files below. In a processor, you can retrieve the `TypeElement`s for `Box` and `String`, then call `types.getDeclaredType(boxElement, stringElement.asType())` to represent `Box<String>`. Next, `types.asMemberOf((DeclaredType) boxOfString, getMethodElement)` yields the signature of `get()` **as viewed through `Box<String>`**, with return type `String` instead of the original type variable `T`.

Notes:

- `TypeElement` represents the **generic declaration** `Box<T>`; `DeclaredType` can represent a **parameterized invocation** `Box<String>`.
- A `TypeMirror` is not always a `DeclaredType`: primitives, arrays, type variables, executable types, and error types have distinct subinterfaces and `TypeKind` values.
- Use `types.erasure(...)` only when **intentionally discarding generic type arguments**. Do not carelessly compare `List<String>` and `List<Integer>` via erasure and conclude they are equivalent.
- To inspect method overloads or method structures, use `ExecutableElement`, `ExecutableType`, and `Types.isSubsignature(...)` when checking signatures per the specification.
- During multi-round compilation, an `ErrorType` may appear for an as-yet-unresolved type; do not immediately conclude a type "will never exist" if another processor may generate it in the next round.

## 6. Complete Java 17+ Example: Using `ProcessingEnvironment`, `Elements`, and `Types` to Validate Services

Problem: an annotation `@VerifiedService` may only mark **classes implementing the `demo.Service` interface**. The processor will:

1. Obtain `Elements` and `Types` from `ProcessingEnvironment` inside `init(...)`.
2. Call `elements.getTypeElement("demo.Service")` to locate the contract declaration.
3. Call `RoundEnvironment.getElementsAnnotatedWith(...)` to find annotated classes.
4. Call `types.isAssignable(candidate.asType(), contract.asType())` to determine whether the candidate is assignable to `Service`.
5. Call `elements.getBinaryName(candidate)` to include the class name in diagnostics.
6. Emit `NOTE` if valid; emit `ERROR` if the class does not implement the contract, causing `javac` to fail with a non-zero exit code.

This is a **compile-time source validation processor**, not logic executed inside `main`.

### 6.1. File Layout

~~~text
annotation-demo/
└── src/
    └── demo/
        ├── VerifiedService.java
        ├── Service.java
        ├── ServiceProcessor.java
        ├── GoodService.java
        └── BadService.java
~~~

### 6.2. The Processed Annotation

`src/demo/VerifiedService.java`:

~~~java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface VerifiedService {}
~~~

`RetentionPolicy.SOURCE` is suitable when the annotation is only needed for **compile-time checking**; the running application does not need annotation metadata stored in class files. This does not mean annotation processors can only handle `SOURCE` retention: other retention policies are equally observable during compilation.

### 6.3. The Service Contract

`src/demo/Service.java`:

~~~java
package demo;

public interface Service {
    String execute();
}
~~~

### 6.4. Processor Using Both `Elements` and `Types`

`src/demo/ServiceProcessor.java`:

~~~java
package demo;

import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.ProcessingEnvironment;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.TypeElement;
import javax.lang.model.util.Elements;
import javax.lang.model.util.Types;
import javax.tools.Diagnostic;

@SupportedAnnotationTypes("demo.VerifiedService")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class ServiceProcessor extends AbstractProcessor {
    private Elements elements;
    private Types types;

    @Override
    public synchronized void init(ProcessingEnvironment environment) {
        super.init(environment);
        elements = environment.getElementUtils();
        types = environment.getTypeUtils();
    }

    @Override
    public boolean process(Set<? extends TypeElement> annotations,
                           RoundEnvironment round) {
        if (round.processingOver()) {
            return true;
        }

        TypeElement contract = elements.getTypeElement("demo.Service");
        if (contract == null) {
            processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.ERROR, "Cannot resolve demo.Service");
            return true;
        }

        for (Element element :
                round.getElementsAnnotatedWith(VerifiedService.class)) {
            if (element.getKind() != ElementKind.CLASS) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR, "Only classes are supported",
                        element);
                continue;
            }

            TypeElement candidate = (TypeElement) element;
            boolean valid =
                    types.isAssignable(candidate.asType(), contract.asType());
            String name = elements.getBinaryName(candidate).toString();

            if (valid) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.NOTE,
                        "Accepted service: " + name, candidate);
            } else {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "Must implement demo.Service: " + name, candidate);
            }
        }
        return true;
    }
}
~~~

**Notable details:**

- `AbstractProcessor` provides `processingEnv`, populated when calling `super.init(environment)`; this environment is supplied by the compiler, never created with `new ProcessingEnvironment(...)`.
- `@SupportedAnnotationTypes("demo.VerifiedService")` specifies which annotation the processor handles. `@SupportedSourceVersion(SourceVersion.RELEASE_17)` declares the supported language level; the example commands use `--release 17` to match it. To support newer source levels, update and test the processor rather than assuming compatibility with every new feature.
- `round.processingOver()` signals the final round, where no new sources should be assumed pending. Because this example generates no files, it only validates observed annotations.
- `ElementKind.CLASS` guarantees safe casting to `TypeElement` for this problem. Because the annotation specifies `@Target(TYPE)`, it could apply to other type declarations; the example deliberately accepts only classes.
- `getTypeElement("demo.Service")` returns `null` if the type cannot be uniquely resolved in the current environment. The processor emits an error rather than skipping validation.
- `isAssignable(candidate, contract)` validates **type relationship correctness**, instead of comparing class names as `String`s.
- `Messager.printMessage(kind, message, candidate)` attaches the diagnostic to the candidate's declaration site. The compiler handles formatting the path, line, and column.
- Returning `true` from `process(...)` means the processor **claims the assigned annotations**; it does not mean every class was valid or that compilation ends immediately. If other processors also need to receive the same annotation, return `false` per coordination design.

### 6.5. Valid Case

`src/demo/GoodService.java`:

~~~java
package demo;

@VerifiedService
public final class GoodService implements Service {
    @Override
    public String execute() {
        return "READY";
    }

    public static void main(String[] args) {
        System.out.println("Service: " + new GoodService().execute());
    }
}
~~~

### 6.6. Rejected Case

`src/demo/BadService.java`:

~~~java
package demo;

@VerifiedService
public final class BadService {
}
~~~

`BadService` does not implement `Service` yet bears `@VerifiedService`; the processor emits `Diagnostic.Kind.ERROR`. This file is **only included in the separate negative-test compilation**, never in the successful build.

### 6.7. Compiling the Processor and Running Tests (Java 17+)

From the `annotation-demo` directory, on Linux/macOS:

~~~sh
mkdir -p build/processor build/classes
javac --release 17 -d build/processor src/demo/VerifiedService.java src/demo/ServiceProcessor.java
javac --release 17 -cp build/processor -processorpath build/processor -processor demo.ServiceProcessor -d build/classes src/demo/Service.java src/demo/GoodService.java
java -cp build/classes demo.GoodService
~~~

On Windows PowerShell, replace the initial directory creation command with:

~~~powershell
New-Item -ItemType Directory -Force build/processor,build/classes | Out-Null
~~~

The remaining three `javac`/`java` commands run identically because they reference **a single directory** for each `-cp` and `-processorpath` argument. When a classpath contains multiple directories or JARs, the path separator depends on the OS (`;` on Windows; `:` on Linux/macOS).

**Build order explained:**

1. Compile `VerifiedService` and `ServiceProcessor` into `build/processor` so the compiler can **load and run the processor** in the next compilation.
2. `-cp build/processor` exposes `demo.VerifiedService` to the sources being compiled. `-processorpath build/processor` exposes the processor and its dependencies to the compiler on a separate path.
3. `-processor demo.ServiceProcessor` **explicitly activates the processor**, independent of whether the compiler auto-discovers processors placed on the classpath.
4. The processor validates `GoodService`, and `javac` writes class files into `build/classes`.
5. The application executes `GoodService.main(...)` and prints the result.

**Exact stdout of the `java` command** (verified on JDK 24):

~~~text
Service: READY
~~~

During the `javac` step, the processor also emits a `NOTE`:

~~~text
Accepted service: demo.GoodService
~~~

This message is **diagnostic content**, not fixed `javac` stdout. Compilers and IDEs may prepend paths, line numbers, carets, and `Note:` prefixes or surface messages via the diagnostics API; do not require byte-for-byte identical compiler logs across machines.

**Testing the failure branch:** run separately:

~~~sh
javac --release 17 -cp build/processor -processorpath build/processor -processor demo.ServiceProcessor -d build/classes src/demo/Service.java src/demo/BadService.java
~~~

The command is expected to **fail with a non-zero exit code**, producing a diagnostic containing:

~~~text
error: Must implement demo.Service: demo.BadService
~~~

Because `BadService` does not implement `Service`. If the processor did not run, this diagnostic would not appear, so the negative test verifies annotation processing wiring. Do not invoke `java demo.BadService` as a success case; compilation is designed to fail. Both branches were verified with JDK 24's `javac`.

## 7. Distinguishing Two Model Layers Inside a Processor

Consider the declaration:

~~~java
package example;

class Box<T> {
    T value;
    T get() { return value; }
}
~~~

This is a **hypothetical source snippet for analysis**, not part of the `annotation-demo` project. A processor encounters two data layers:

**Declaration layer (elements):**

- `TypeElement`: declaration `Box<T>`.
- `VariableElement`: field `value`.
- `ExecutableElement`: method `get()`.
- `TypeParameterElement`: type parameter declaration `T`.

**Type layer (mirrors):**

- `DeclaredType`: a specific usage such as `Box<String>`.
- `TypeVariable`: type `T`.
- `ExecutableType`: full type of method `get()` in context.
- `TypeMirror` representing `java.lang.String`, `T`, arrays, primitives, etc., depending on site.

An `Element` maps to a `TypeMirror` via `element.asType()`; going in reverse uses `types.asElement(typeMirror)` for types **that have a corresponding declaration**, though not every type has an element (`int`, `void`, wildcards, etc.).

Using `element.toString()` or `typeMirror.toString()` for logging is acceptable; **never rely on those strings for semantic type comparisons**. Use the `Types` API.

### 7.1. Generic Methods and `Types.asMemberOf`

For instance, `Box<T>.get()` is declared to return `T`. When inspecting `Box<String>`, a processor needing the method's type **in that specific context** must call `Types.asMemberOf(declaredBoxOfString, getMethodElement)` to get an `ExecutableType` whose return type has substituted `String` for `T`.

You can construct the parameterized type with `types.getDeclaredType(boxElement, stringElement.asType())`, then locate the method from `getAllMembers(boxElement)` or `getEnclosedElements()` as needed. Reading `ExecutableElement#getReturnType()` directly on the raw declaration will not reflect generic parameter substitution.

This is why frameworks performing type-safe mapping, dependency injection, serialization, or source generation use **`Elements` to locate declarations** and **`Types` to compute exact type relationships**.

## 8. Processing Rounds and the Role of `RoundEnvironment`

Annotation processing may run across **multiple rounds** when processors generate additional sources. In each round, the framework supplies `RoundEnvironment` for accessing elements matching the current compilation state.

Key points:

- `round.getElementsAnnotatedWith(MyAnnotation.class)` returns elements bearing the annotation in the current round; do not interpret it as the **entire project in every round**.
- `round.processingOver()` indicates the final round. At that point, do not continue attempting to generate new sources expecting another round.
- `round.errorRaised()` reports whether an error was raised in a previous round; a processor may use it to skip generating further artifacts when compilation is already invalid.
- `getFiler().createSourceFile(...)` generates new source files, typically triggering a subsequent round; generated files may contain annotations handled by other processors.
- Do not create the **same output path/FQN multiple times in a single processing session**. `Filer` tracks created names and can throw `FilerException` on duplicates. Track state to write once and distinguish rounds.
- A processor must gracefully handle rounds with no matching elements. Never assume `getElementsAnnotatedWith(...)` always returns a non-empty set.

**Separation of responsibilities:** `RoundEnvironment` tells you **which objects to handle in this round**; `Elements`/`Types` tell you **how to look up, interpret, and type-check those objects**; `ProcessingEnvironment` provides **tools spanning the entire processor run**.

Since the example above generates no files, it needs no duplicate-write guard. Even so, checking `processingOver()` and scoping work to the `round` passed to each `process` call matches modern API structure.

## 9. Notes on Processor Activation on Modern JDKs

**Do not rely on the compiler automatically running every processor found on the classpath**. Starting in JDK 23, running annotation processors requires explicit configuration; this is a major change for current environments.

Common `javac` options:

| `javac` Option | Effect |
| --- | --- |
| `-processor demo.ServiceProcessor` | Name the processor explicitly; this example uses this option |
| `-processorpath <path>` or `--processor-path <path>` | Search path for processors in classpath mode |
| `--processor-module-path <path>` | Module path containing processors when using processor modules |
| `-proc:full` | Enable annotation processing and compilation (on JDKs supporting this option) |
| `-proc:only` | Run processors only, skipping normal compilation afterward |
| `-proc:none` | Disable annotation processing |

For Maven/Gradle projects, declare processors and their dependencies in the build tool's **annotation processor configuration** rather than adding processors as ordinary runtime libraries. Verify that the plugin/build tool version properly supports the active JDK.

If `-processor` is not specified, the tool can discover processors from a `META-INF/services/javax.annotation.processing.Processor` service descriptor on the processor path or a `provides ... with ...` declaration in a module descriptor. This example **does not need a service descriptor**, because it activates the processor via `-processor`.

**Separate the paths:** the source classpath resolves annotations and application dependencies; the processor path is where the compiler **loads processor code to run during the build**. They can be completely distinct. Do not bundle build-time processor code into the production runtime classpath unless the application genuinely needs it at runtime.

## 10. Diagnosing and Avoiding Common `Elements` / `Types` Errors

### 10.1. `getTypeElement(...) == null`

This can occur because the class is missing from source/classpath/module path, has a misspelled canonical name, or is ambiguous across multiple modules. Check dependencies, module context, and timing. In multi-round source generators, a type not yet generated may appear in the next round; do not treat an initial `null` lookup as meaning "the type will never exist."

### 10.2. `TypeMirror` Is an `ErrorType`

When the compiler processes unresolved sources, `TypeMirror#getKind()` may be `TypeKind.ERROR`. Depending on requirements, a processor can defer a check to a later round or emit a clear diagnostic, rather than treating an `ErrorType` as a fully resolved `DeclaredType`.

### 10.3. Incorrect Type Comparison or Reversed Direction

- Wrong: `candidate.asType().equals(contract.asType())` to check if a candidate implements an interface.
- Wrong: `types.isAssignable(contract.asType(), candidate.asType())` when asking whether a candidate can be used as a contract.
- Right for the demo's check: `types.isAssignable(candidate.asType(), contract.asType())`.
- Use `isSameType` for **exact type identity**; `isSubtype` for **subtyping**; and `isAssignable` for **assignability**.

With generics, never infer equivalence from type names or erasure alone; use `getDeclaredType`/`asMemberOf` when type arguments are present.

### 10.4. Using Reflection Instead of the Compile-Time Model

Source code being compiled is normally **not yet defined as `Class<?>` in the JVM running the processor**. Never call `Class.forName("demo.GoodService")` to inspect newly written source classes, because the processor classpath and target program differ. Use `elements.getTypeElement(...)` and `Types` to read source metadata.

For annotations with `Class<?>` members, calling the annotation proxy directly can throw `MirroredTypeException` because the target class is not loadable in the processor's JVM. When handling complex annotations, use `AnnotationMirror` and `AnnotationValue` from the compiler model rather than reflection.

### 10.5. Processor Does Not Run

If the build succeeds yet expected diagnostics or generated sources are missing:

- Check whether `-processor` or build tool configuration actually enables the processor.
- Check `-processorpath` and processor dependencies.
- Check that the processor supports the target annotation and source version.
- Confirm `-proc:none` is not disabling processing.
- Try a negative test like `BadService`: if invalid classes still compile cleanly, the processor almost certainly did not run.

### 10.6. Managing Errors via Diagnostics Instead of Free-Form Stdout

Use `processingEnv.getMessager().printMessage(...)` instead of `System.out.println(...)` to report build errors. `Messager` links messages to an `Element` or annotation value, allowing IDEs and build tools to highlight exact source positions. Emitting `Diagnostic.Kind.ERROR` normally fails compilation; `NOTE` is informational. Compiler output formatting is not a stable cross-IDE contract.

## 11. Building Robust Processors

1. **Initialize once:** retrieve `Elements`, `Types`, `Messager`, and `Filer` from `ProcessingEnvironment` after `super.init`.
2. **Process by round:** use `RoundEnvironment`; avoid duplicate file creation or redundant work.
3. **Use the right model layer:** `Element` for declarations, `TypeMirror` for types; avoid string parsing when type-safe APIs exist.
4. **Guard lookups for `null`/`TypeKind.ERROR`:** handle dependencies and multi-round generation explicitly.
5. **Emit diagnostics on the relevant element:** help IDEs and CI pinpoint errors in source files.
6. **Manage options and source version:** declare `@SupportedAnnotationTypes`, `@SupportedSourceVersion`, and `@SupportedOptions` as needed.
7. **Register explicitly:** configure processor path/module path and activation compatible with current JDKs; avoid accidental auto-discovery.
8. **Separate processors from runtime application code:** processors execute **at compile time**, not as default runtime services.
9. **Test both pass and fail cases:** verify the processor executes, emits expected diagnostics, and handles generics, multiple rounds, and dependencies.
10. **Avoid unnecessary environmental dependencies:** avoid network I/O, non-deterministic timestamps, shared static state, or side effects outside `Filer`.

An annotation processor has permission to execute Java code inside the build tool's JVM. Enable processors and dependencies only from trusted sources; separating the processor path from the runtime classpath makes governing build-time code execution in CI much clearer.

## 12. Self-Check Questions

**Question 1.** How do `ProcessingEnvironment` and `RoundEnvironment` differ?

**Answer:** `ProcessingEnvironment` supplies tools and configuration to the processor across an **entire run**; `RoundEnvironment` exposes the state and elements of the **current round**.

**Question 2.** To check whether `GoodService implements Service`, should you compare type names or call an API?

**Answer:** Obtain `TypeMirror` from both `TypeElement`s and call `types.isAssignable(goodService.asType(), service.asType())`. Never compare strings or cast runtime `Class<?>`.

**Question 3.** To determine the return type of an inherited method on `Box<String>` after substituting `String` for the generic parameter, what should you use?

**Answer:** `Elements` to find the member and `Types.asMemberOf(...)` to inspect the method type **in the context of `DeclaredType Box<String>`**, rather than reading only the original declaration's return type.

**Question 4.** If `javac` compiles source annotated with `@VerifiedService` without running the processor, can you conclude the annotation is valid?

**Answer:** No. A Java annotation by itself does not trigger validation logic. You must configure the processor explicitly and test failure cases such as `BadService`.

**Question 5.** Does `getTypeElement("demo.Service") == null` always mean the source cannot exist?

**Answer:** No. The type might lack a dependency, not yet be generated in the current round, or be ambiguous across modules. Handle lookups according to compilation context.

**Remember:** `ProcessingEnvironment` is the **tool-level entry point**; `Elements` works with **Java declarations**; `Types` answers **semantic type questions**. Combine these three with `RoundEnvironment` and `Messager` to write type-safe annotation processors that report accurate diagnostics and run reliably on modern JDKs.

### Currently Applicable References

- [Oracle Java SE 26 — ProcessingEnvironment](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/ProcessingEnvironment.html): `getElementUtils`, `getTypeUtils`, `getMessager`, `getFiler`, options, and source version.
- [Oracle Java SE 26 — Elements](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/Elements.html): element lookups, members, package/module, and binary names.
- [Oracle Java SE 26 — Types](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/Types.html): assignability, subtyping, generics, and type erasure.
- [Oracle Java SE 26 — AbstractProcessor](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html): `init`, `process`, claiming annotations, and supported declarations.
- [Oracle Java SE 25 — javac tool reference](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): configuring and activating annotation processing under current mechanisms.
