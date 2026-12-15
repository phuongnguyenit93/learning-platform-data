# javax.lang.model and the Program Model in the Compiler

## 1. Why Does the Compiler Need a Separate Model of the Program?

When `javac` or a Java compilation tool processes source code, it must understand **declarations** (`class`, `record`, `interface`, method, field, type parameter, package, module...), **types** (primitive, array, generic, wildcard, declared type...), and **type relationships** (inheritance, assignability, generic parameter substitution). At that moment, the class being compiled **does not necessarily have a `.class` file or a `Class<?>` object in the JVM**.

Java SE provides **`javax.lang.model`** and its subpackages as a **standard semantic model** for tools such as annotation processors, code generators, compile-time validation, and Java declaration analysis.

Three core ideas:

1. **`Element` describes a declaration or program component**: declaration of a type, method, field, package, module, record component...
2. **`TypeMirror` describes a type**: `String`, `List<String>`, `T`, `int[]`, wildcard, method type... It is not `java.lang.Class<?>`.
3. **`Elements` and `Types` provide lookup and semantic computation operations**, while **`ProcessingEnvironment`** and **`RoundEnvironment`** allow an annotation processor to access the model in each compilation round.

Conceptual diagram:

~~~text
Java source code + classpath/module path
               |
               v
         Java Compiler
               |
         Semantic model
               |
       +-------+---------+
       |                 |
       v                 v
    Element          TypeMirror
 (declaration)         (type)
       |                 |
       v                 v
    Elements           Types
   (lookup)      (type relations)
       |                 |
       +-------+---------+
               |
               v
      Annotation processor
     diagnostic / codegen
               |
               v
        .class / resource
~~~

**`javax.lang.model` is not a full AST of every expression or statement.** It focuses on **declaration and type semantics**. If a tool needs to traverse every `if`, addition expression, `return` statement, or detailed syntactic position, the JDK compiler also provides the **Compiler Tree API** (`com.sun.source.tree`, `com.sun.source.util.Trees` in module `jdk.compiler`). That is a complementary model, not a replacement for `Element`/`TypeMirror`.

## 2. Package Map and Key Interfaces

| Package / module | Representative members | Role |
| --- | --- | --- |
| `javax.lang.model` | `SourceVersion`, `AnnotatedConstruct` | Language model capabilities and source versions |
| `javax.lang.model.element` | `Element`, `TypeElement`, `ExecutableElement`, `VariableElement`, `RecordComponentElement` | **Declared** elements |
| `javax.lang.model.type` | `TypeMirror`, `DeclaredType`, `ArrayType`, `TypeVariable`, `ExecutableType`, `ErrorType` | Java **types** understood by the compiler |
| `javax.lang.model.util` | `Elements`, `Types`, `ElementFilter`, visitors and scanners | Lookup, element traversal, type comparison, and type construction |
| `javax.annotation.processing` | `Processor`, `AbstractProcessor`, `ProcessingEnvironment`, `RoundEnvironment`, `Messager`, `Filer` | Annotation processing lifecycle and tools |
| `javax.tools` | `JavaCompiler`, `Diagnostic`, `JavaFileObject` | Invoking the compiler, managing files and diagnostics |
| **Module `java.compiler`** | The standard packages listed above | Java SE API, still actively supported today |

**Do not rename them to `jakarta.lang.model` or `jakarta.annotation.processing`.** Although many other Jakarta EE APIs have changed namespaces, the compiler APIs listed here still belong to **Java SE** with the `javax` prefix on Java 17+ and current releases.

### 2.1. From Declaration to Type

A declaration usually has **an `Element`** and can be represented as a **`TypeMirror`** when it needs to be used as a type:

~~~java
TypeElement type = elements.getTypeElement("java.util.List");
TypeMirror declaredForm = type.asType();
~~~

This is a **snippet inside a processor**, with the variable `elements` already obtained from `ProcessingEnvironment`. `TypeElement` describes the generic declaration `List<E>`; a `DeclaredType` such as `List<String>` is **a specific use of that declaration**.

Do not equate them:

- `TypeElement`: "With what type parameters, methods, and interfaces is `List` declared?"
- `DeclaredType`: "What type arguments does this specific type `List<String>` have?"
- `Class<?>`: "What is a class already loaded by the JVM at runtime?"

### 2.2. Distinguishing Homonyms: `ElementKind` and `TypeKind`

`Element#getKind()` classifies **declarations**, for example `CLASS`, `INTERFACE`, `RECORD`, `METHOD`, `FIELD`, `RECORD_COMPONENT`. `TypeMirror#getKind()` classifies **types**, for example `DECLARED`, `ARRAY`, `INT`, `TYPEVAR`, `WILDCARD`, `ERROR`.

A `TypeElement` for `record Student(...)` has `ElementKind.RECORD`, whereas `Student` used in a type expression is typically a `DeclaredType` with `TypeKind.DECLARED`. Seeing two different "kinds" is expected, because they answer two different questions.

## 3. The `Element` System: How a Program Is Organized by Declarations

Consider a standalone illustrative example:

~~~java
package example;

public class Box<T> {
    private T value;

    public Box(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }
}
~~~

At the model level:

- `PackageElement` represents `example`.
- `TypeElement` represents the declaration `Box<T>`.
- `TypeParameterElement` represents the type parameter `T`.
- `VariableElement` represents the field `value` and the constructor parameter `value`.
- `ExecutableElement` represents the constructor `Box(...)` and the method `get()`.
- `Element#getEnclosingElement()` from the field navigates back to the type containing the field; `TypeElement#getEnclosedElements()` retrieves the elements declared directly inside the type.

The program above is only the **subject of analysis**, not a standalone runnable example for this lesson. The complete processor example is in Section 7.

### 3.1. APIs of `Element` and `TypeElement`

| API | Purpose |
| --- | --- |
| `element.getKind()` | Distinguishes class, record, method, field, parameter... |
| `element.getSimpleName()` | Simple name of the declaration |
| `element.getEnclosingElement()` | Directly enclosing element (package, class, method...) |
| `element.getEnclosedElements()` | Elements declared directly inside |
| `element.getModifiers()` | Corresponding set of `Modifier` values |
| `element.asType()` | Type associated with the element |
| `element.getAnnotationMirrors()` | Annotation models present on the element |
| `type.getQualifiedName()` | Qualified name according to the language model |
| `type.getNestingKind()` | Top-level, member, local, or anonymous |
| `type.getTypeParameters()` | Declared generic parameters |
| `type.getSuperclass()`, `type.getInterfaces()` | Direct superclass and direct interfaces |
| `type.getRecordComponents()` | Record components of a record |
| `type.getPermittedSubclasses()` | Subtypes permitted by a `sealed` type |

With Java 17+, `record` and `sealed class/interface` are official language features. Therefore, **`ElementKind.RECORD`, `RecordComponentElement`, and `TypeElement.getPermittedSubclasses()` are current knowledge**, not edge cases reserved for internal APIs.

**Note:** `Element#getEnclosedElements()` refers to *direct* declarations, not all inherited methods. When inherited members are also needed, use `Elements.getAllMembers(TypeElement)`; when filtering groups of methods, fields, or record components, consider `ElementFilter`. Do not conclude that a class only has the methods listed by `getEnclosedElements()`.

### 3.2. Record Components Are Not Just Fields

In:

~~~java
public record Student(String name, int age) {}
~~~

`name` and `age` appear in `TypeElement.getRecordComponents()` as `RecordComponentElement`. The compiler also models elements related to the record's accessors, fields, and constructor; they have **distinct semantic roles**.

If you need to inspect record structure using the official API, traverse **`getRecordComponents()`** instead of inferring record components from all `FIELD` elements in `getEnclosedElements()`. The record component list preserves the order of components in the record header and carries the name and type of each component.

### 3.3. Qualified, Binary, and Module Names

A nested class can have:

~~~text
Qualified name:  example.Outer.Inner
Binary name:     example.Outer$Inner
~~~

`Elements.getBinaryName(TypeElement)` is used to obtain the binary name when mapping to a JVM class name or class file; avoid arbitrarily replacing `.` with `$`. Use `Elements.getPackageOf(element)` and `getModuleOf(element)` when you need the package or module scope.

In an application with multiple named modules, a type name may require module context to resolve uniquely. `Elements.getTypeElement(CharSequence)` may return `null` when the type does not exist or is not unique in the search scope; there are overloads/methods for a specific module or for all declarations sharing a name. Do not assume the compiler always operates in a single global classpath.

## 4. The `TypeMirror` System: Types Analyzed by the Compiler

`TypeMirror` is the root interface for the type model. Common kinds:

| Model | Case |
| --- | --- |
| `PrimitiveType` | `int`, `boolean`, `long`... |
| `ArrayType` | `String[]` or `T[]` |
| `DeclaredType` | `String`, `List<String>`, `Student` |
| `TypeVariable` | `T` in `Box<T>` or `<T> T method(...)` |
| `WildcardType` | `?`, `? extends Number`, `? super Integer` |
| `ExecutableType` | Method/constructor type, including parameters and return type |
| `IntersectionType` | Intersection type such as the bound `T extends A & B` |
| `UnionType` | Union type that can appear in multi-catch |
| `NoType` | Special types such as `void`, `none`, package/module |
| `NullType` | The null type in the model |
| `ErrorType` | Unresolved type in the compiler environment |

Many elements have `asType()`, but not every `TypeMirror` has a corresponding `TypeElement`. For example, `int` is a primitive, `List<String>[]` is an array, and a wildcard is only a component of a generic type. Therefore, do not cast every `TypeMirror` to `DeclaredType` or infer a `TypeElement` from every type.

### 4.1. Using `Types` to Ask the Right Semantic Questions

| Method | Question |
| --- | --- |
| `types.isSameType(a, b)` | Are the two types equivalent according to API rules? |
| `types.isSubtype(a, b)` | Is `a` a subtype of `b`? |
| `types.isAssignable(a, b)` | Is a value of type `a` assignable to a variable of type `b`? |
| `types.directSupertypes(t)` | Direct supertypes of the type |
| `types.erasure(t)` | What is the type after erasure? |
| `types.getDeclaredType(element, arguments...)` | Constructs a parameterized type such as `Box<String>` |
| `types.asElement(t)` | Gets the corresponding declaration element if the type kind supports it |
| `types.asMemberOf(containing, element)` | Views the type of a member **in the context of a containing type** |
| `types.boxedClass(primitive)`, `types.unboxedType(wrapper)` | Boxing and unboxing mappings |
| `types.getArrayType(component)` | Constructs an array type model |
| `types.isSubsignature(m1, m2)` | Checks the subsignature relation between two executable types |

**Do not use `a.toString().equals(b.toString())` or `a.equals(b)` as a substitute for `types.isSameType(a, b)`.** To check whether a candidate class implements an interface, use `types.isAssignable(candidate.asType(), contract.asType())` in the **direction from candidate to contract**. Reversing the direction can yield a different result.

`isAssignable` and `isSubtype` are not completely equivalent: assignment conversion may include conversions permitted beyond pure subtyping. When an argument to `isSameType` is a wildcard, the specification also has special behavior: it can return `false` even if the exact same wildcard is passed twice. Use the method that matches your application's question.

### 4.2. A Generic Declaration Differs from a Generic Application

Given the declaration:

~~~java
interface Box<T> {
    T get();
}
~~~

`TypeElement Box` indicates the generic declaration and parameter `T`. The model `Box<String>` is a `DeclaredType` with type argument `String`.

If you inspect `ExecutableElement#getReturnType()` of `get()` directly on the declaration `Box<T>`, you see a type involving `T`. When viewing that member **through `Box<String>`**, you need to use `Types.asMemberOf(boxOfString, getMethodElement)` to obtain an `ExecutableType` whose return type reflects the type argument substitution.

This matters when writing source generators, mapping/serialization libraries, dependency injection, or checking methods of generic subtypes. Simply reading the string `T` or calling `erasure` upfront discards necessary type information.

## 5. `Elements`: Utilities for Looking Up and Analyzing Declarations

`Elements` belongs to `javax.lang.model.util`; a processor obtains it via:

~~~java
Elements elements = processingEnv.getElementUtils();
~~~

This is a snippet inside an initialized processor. Some key APIs:

| Method | Result / notes |
| --- | --- |
| `getTypeElement("java.lang.String")` | `TypeElement` if present and resolvable |
| `getPackageElement("java.util")` | `PackageElement` if present |
| `getModuleElement("java.base")` | `ModuleElement` if present in the environment |
| `getAllTypeElements(name)` | Set of type declarations by name when considering multiple modules |
| `getBinaryName(type)` | Binary name of the type |
| `getPackageOf(element)` | Package containing the element |
| `getModuleOf(element)` | Module containing the element |
| `getAllMembers(type)` | Declared and inherited members |
| `getAllAnnotationMirrors(element)` | Annotation mirrors according to model rules, including applicable inherited annotations |
| `getElementValuesWithDefaults(mirror)` | Annotation values together with default values |
| `getDocComment(element)` | Documentation comment if available |

Do not store string names and rely on reflection to look up classes being compiled. `Elements.getTypeElement(...)` provides access to both sources currently being processed and dependencies in the compilation environment.

### 5.1. Annotations: Proxies, Mirrors, and Default Values

For simple annotations, `element.getAnnotation(Inspect.class)` or `round.getElementsAnnotatedWith(Inspect.class)` can be convenient. However, when an annotation has values of type `Class<?>`, module names, or types not yet loadable in the JVM running the processor, do not force every annotation attribute into a runtime object; this can trigger `MirroredTypeException` or `MirroredTypesException`.

To handle annotation metadata generally, use:

- `element.getAnnotationMirrors()` — set/list of `AnnotationMirror`.
- `annotationMirror.getAnnotationType()` — annotation type in the model.
- `annotationMirror.getElementValues()` — explicitly declared values.
- `elements.getElementValuesWithDefaults(annotationMirror)` — including default values.
- `AnnotationValue` and `AnnotationValueVisitor` — handling structured values.

This is why general-purpose source generators typically rely on the **mirror API** rather than attempting to load new classes with `Class.forName()`.

## 6. How Does Annotation Processing Connect This Model to the Compiler?

A processor is a Java program **running inside the build tool/compiler environment**, whereas `Element` and `TypeMirror` describe **the target program environment being compiled**. The two environments may use different classpaths/module paths.

Basic lifecycle:

~~~text
javac --release 17 ... -processor demo.ModelInspector
        |
        v
Processor.init(ProcessingEnvironment)
        |  getElementUtils() --> Elements
        |  getTypeUtils() ----> Types
        |  getMessager() -----> Messager
        |
        v
process(annotations, RoundEnvironment round)
        |  getElementsAnnotatedWith(...)
        |  Element -> TypeElement -> RecordComponentElement
        |  TypeElement.asType() -> TypeMirror
        |  Types.isAssignable(...)
        |
        +--> printMessage(NOTE / ERROR, ..., element)
        |
        v
Next round (if new source is generated) / final round
        |
        v
Compile .class if there is no ERROR
~~~

`ProcessingEnvironment` is the environment for the **processor session**, whereas `RoundEnvironment` changes per **round**. A processor must not assume there is only a single round. When a processor uses `Filer.createSourceFile(...)` to generate additional sources, the compiler may run a new round to analyze the newly generated sources and annotations on them.

Important rules:

- Extend `AbstractProcessor`; if overriding `init`, call `super.init(env)` before using `processingEnv`.
- Use `round.processingOver()` to detect the final round.
- If `round.errorRaised()` reports an error from a previous round, consider skipping artifact generation that depends on invalid sources.
- Use `Messager.printMessage(Diagnostic.Kind.ERROR, message, element)` so IDEs/CI can attach diagnostics to the relevant declaration.
- Do not cache `TypeMirror` or `Element` across **independent compilations**; the model belongs to a compilation environment, not an immutable global registry.
- Do not modify the AST or arbitrarily overwrite existing source files expecting the compiler to automatically refresh the model. When generating files, use `Filer` and follow the rule against creating duplicate files in a single processing run.

## 7. Runnable Java 17+ Example: Inspecting the Model of a `record`

This example uses a processor tasked with **reading the declaration model** without using reflection. It inspects `@Inspect` on a record and:

1. Obtains `Elements` and `Types` from `ProcessingEnvironment`.
2. Looks up `demo.Named` using `Elements.getTypeElement(...)`.
3. Iterates over annotated declarations in `RoundEnvironment`.
4. Checks `ElementKind.RECORD` before casting to `TypeElement`.
5. Retrieves **record components** using `TypeElement.getRecordComponents()`.
6. Retrieves the **binary name** using `Elements.getBinaryName(...)`.
7. Uses `Types.isAssignable(...)` to check whether the record can be used as a `Named`.
8. Emits `NOTE` for the model; if the contract fails, emits `ERROR`, causing compilation to fail.

Project structure:

~~~text
model-demo/
├── src/
│   └── demo/
│       ├── Inspect.java
│       ├── Named.java
│       ├── ModelInspector.java
│       ├── Student.java
│       └── Broken.java
└── build/          (created when running commands)
~~~

### 7.1. Processed Annotation: `src/demo/Inspect.java`

~~~java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface Inspect {}
~~~

`@Retention(SOURCE)` keeps the annotation during source processing; it does not need to be retained in the runtime class file. `@Target(TYPE)` allows marking types; the processor will additionally check `ElementKind.RECORD` to narrow permitted targets.

### 7.2. Contract: `src/demo/Named.java`

~~~java
package demo;

public interface Named {
    String label();
}
~~~

This is the interface that candidate records must implement. In the processor, we will look up the **`TypeElement`** describing `demo.Named`, without calling `Class.forName("demo.Named")`.

### 7.3. Processor: `src/demo/ModelInspector.java`

~~~java
package demo;

import java.util.Set;
import java.util.stream.Collectors;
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

@SupportedAnnotationTypes("demo.Inspect")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class ModelInspector extends AbstractProcessor {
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

        TypeElement contract = elements.getTypeElement("demo.Named");
        if (contract == null) {
            processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.ERROR, "Cannot resolve demo.Named");
            return true;
        }

        for (Element element :
                round.getElementsAnnotatedWith(Inspect.class)) {
            if (element.getKind() != ElementKind.RECORD) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR, "@Inspect requires a record",
                        element);
                continue;
            }

            TypeElement record = (TypeElement) element;
            String components = record.getRecordComponents().stream()
                    .map(component -> component.getSimpleName() + ":"
                            + component.asType())
                    .collect(Collectors.joining(", "));

            boolean assignable =
                    types.isAssignable(record.asType(), contract.asType());

            processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.NOTE,
                    "Model " + elements.getBinaryName(record)
                            + " kind=" + record.getKind()
                            + " components=[" + components + "]"
                            + " assignableToNamed=" + assignable,
                    record);

            if (!assignable) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "Record must implement demo.Named", record);
            }
        }
        return true;
    }
}
~~~

**How to read the code:**

- `elements` and `types` are **compiler utilities**, not instantiated with `new`.
- `elements.getTypeElement("demo.Named")` returns the model of the contract. If `null`, the processor reports a clear error instead of dereferencing `null`.
- `round.getElementsAnnotatedWith(Inspect.class)` retrieves declarations annotated in **this round**.
- `record.getRecordComponents()` returns the record's components in declaration order. Each component has `getSimpleName()` and `asType()`.
- `elements.getBinaryName(record)` returns `demo.Student` in this test. For nested types, the binary name may differ from the qualified name.
- `types.isAssignable(record.asType(), contract.asType())` asks whether a value of type `Student` can be assigned to a variable of type `Named`.
- `Messager` is used to emit messages from the compiler; `NOTE` does not fail compilation, while `ERROR` causes the build to fail.
- `return true` tells the compiler that the processor **claims** the processed annotation types; it does not mean every annotation is valid.

### 7.4. Valid Case: `src/demo/Student.java`

~~~java
package demo;

@Inspect
public record Student(String name, int age) implements Named {
    @Override
    public String label() {
        return name + ":" + age;
    }

    public static void main(String[] args) {
        System.out.println("Label: " + new Student("Lan", 21).label());
    }
}
~~~

This is a valid Java record from Java 16 onward, compatible with the Java 17+ requirement. The record components are `name:java.lang.String` and `age:int`, and `Student` implements `Named`.

### 7.5. Invalid Case for Testing: `src/demo/Broken.java`

~~~java
package demo;

@Inspect
public record Broken(String name) {}
~~~

`Broken` has the annotation and is a valid record, but **does not implement `Named`**. This is an intentional negative test: the Java program in this file is syntactically valid, while the processor rejects it because it violates an application-defined rule.

### 7.6. Compile and Run: Passing Test

From the `model-demo` directory, create the output directories on Linux/macOS:

~~~sh
mkdir -p build/processor build/classes
~~~

On Windows PowerShell, replace the directory creation command with:

~~~powershell
New-Item -ItemType Directory -Force build/processor,build/classes | Out-Null
~~~

Then, the following `javac`/`java` commands run identically on Windows, Linux, and macOS (each option uses a single directory path):

~~~sh
javac --release 17 -d build/processor src/demo/Inspect.java src/demo/ModelInspector.java
javac --release 17 -cp build/processor -processorpath build/processor -processor demo.ModelInspector -d build/classes src/demo/Named.java src/demo/Student.java
java -cp build/classes demo.Student
~~~

The order is mandatory: the processor and annotation must be compiled **first** so the compiler can load them when processing the source of `Student`. `-cp build/processor` lets the source being compiled see `@Inspect`. `-processorpath build/processor` lets the compiler see the processor code. `-processor demo.ModelInspector` **explicitly specifies which processor must run**; do not rely on implicit discovery on the classpath.

In the second `javac` step, the processor produces a `NOTE` diagnostic with the exact **message content**:

~~~text
Model demo.Student kind=RECORD components=[name:java.lang.String, age:int] assignableToNamed=true
~~~

The `javac` tool normally adds the file path, line number, `Note:` prefix, and caret when printing diagnostics to the terminal; IDEs or build tools may display them differently. Therefore, the line above is the **message portion of the diagnostic**, not a guarantee of byte-for-byte identical full console output.

After compilation, **exact stdout of the program**:

~~~text
Label: Lan:21
~~~

The result has been **compiled and run on JDK 24 with `--release 17`**.

### 7.7. Failure Test: Model Is Still Readable, Type Relationship Fails

Run separately:

~~~sh
javac --release 17 -cp build/processor -processorpath build/processor -processor demo.ModelInspector -d build/classes src/demo/Named.java src/demo/Broken.java
~~~

The command **must fail**, with a non-`0` exit code because the processor emits `ERROR`. The diagnostics contain the message text:

~~~text
Model demo.Broken kind=RECORD components=[name:java.lang.String] assignableToNamed=false
Record must implement demo.Named
~~~

`javac` may print `Note:` / `error:` prefixes, the file name, and the declaration location. Do not treat the two lines above as stdout of a `java` program: they are **diagnostic content during compilation**. It has been tested that this command terminates with failure as expected.

**Learning takeaway:** the processor sees `Broken` as a `TypeElement` and can analyze its `RecordComponentElement` even without ever loading `Broken.class` into the JVM. `Types` accurately determines that the `Broken` → `Named` relationship is invalid and emits a diagnostic before the code reaches production.

## 8. `javax.lang.model` and Reflection: Both Describe Types, at Different Times

| Aspect | Compiler model (`javax.lang.model`) | Reflection (`java.lang.reflect` / `Class<?>`) |
| --- | --- | --- |
| Timing | During compilation, annotation processing | Runtime, after the JVM can load the class |
| Type objects | `TypeElement`, `TypeMirror`, `DeclaredType` | `Class<?>`, `Type`, `ParameterizedType`... |
| Uncompiled source | **Can analyze** if in the compilation environment | Cannot use reflection on a class that is not yet loadable |
| Generics | Type information in the compilation context, can handle `ErrorType` and type inference | Generic metadata available at runtime according to class file format |
| Reading `SOURCE` annotations | Possible via source/model being processed | No: not retained in the class file |
| Type checking | `Types` uses Java language rules | Runtime type/reflective checks, does not replace the compiler |
| Error reporting | `Messager` + diagnostics and build failure | Exception/Error or runtime checks |

Do not build an annotation processor by calling `Class.forName(...)` on the name of a class currently being compiled. The compiler may know every member of the class in source while the JVM running the processor **cannot load it yet**.

Conversely, when an application only needs to inspect objects already existing at runtime, reflection may be more appropriate. The choice depends on **timing and goal**: compiler model for analysis/validation/generation at build time; reflection for working with classes/objects at runtime.

## 9. `javax.lang.model` and AST: Why Are There Two APIs?

The declaration and type model answers:

- "Is class `Student` a record?"
- "What components does the record have?"
- "Is `Student` assignable to `Named`?"
- "What type does this method return after substituting generic parameters?"
- "Which types are permitted by a sealed type to extend/implement it?"

An AST, or the **Compiler Tree API**, answers syntactic questions:

- "What `if`, `for` statements or expressions exist inside a method?"
- "On which line is an expression `a + b` located and what tree node is it?"
- "What is the order or structure of statements in the body?"

In modern JDKs, `com.sun.source.tree.Tree` and `com.sun.source.util.Trees` belong to an API provided by the JDK in **`jdk.compiler`**, but they are not a replacement for the Java SE `Element`/`TypeMirror` interfaces.

A processor that only needs to check annotations, record components, method signatures, generic relationships, or generate corresponding classes can usually do so with `javax.lang.model` without parsing ASTs. If you truly need method bodies or `TreePath` locations, use the appropriate syntax tree API and pay attention to the difference between an available source tree and a declaration loaded from `.class` (which may have no source tree).

## 10. Visitors, Scanners, and Element Filters

To traverse elements in bulk, package `javax.lang.model.util` provides `ElementVisitor`-based helpers, `ElementScanner`, `SimpleElementVisitor*`, `TypeVisitor`, `TypeScanner`, `SimpleTypeVisitor*`, and `ElementFilter`.

Example filtering **methods declared directly** in a type:

~~~java
import javax.lang.model.element.ExecutableElement;
import javax.lang.model.element.TypeElement;
import javax.lang.model.util.ElementFilter;

TypeElement type = elements.getTypeElement("demo.Student");
for (ExecutableElement method :
        ElementFilter.methodsIn(type.getEnclosedElements())) {
    System.out.println(method.getSimpleName());
}
~~~

This is an **illustrative snippet in a processor environment** with the variable `elements` already ready; it is not a standalone Java program, and `System.out` is not the recommended error-reporting mechanism in a processor. `ElementFilter.methodsIn(...)` filters those `ExecutableElement` items that are methods in the input collection; it does not automatically add inherited methods if the initial collection is `getEnclosedElements()`. To traverse inherited members as well, pass the collection from `elements.getAllMembers(type)`.

Visitors are useful when branching on `TypeMirror` or `Element` without writing long chains of `if instanceof`. When using version-suffixed base visitors, **choose a version that supports the element/type kinds your tool needs**. Avoid subclassing an older visitor and assuming it will handle records, modules, or future element kinds completely accurately. Java 17+-compatible code should be tested with `ElementKind.RECORD` and related new cases.

## 11. Advanced Scenarios Requiring Careful Handling

### 11.1. Unresolved Types: `ErrorType`

During multi-round compilation, a source may reference a type that another processor **will generate in a later round**. In that case, the compiler may represent the unresolved type as an `ErrorType` (having `TypeKind.ERROR`).

Do not cast an `ErrorType` to `DeclaredType` and assume all generic attributes are valid; nor assume the error will never be resolved. For processors depending on generated code, you need a strategy to wait for a later round or report a final error when processing cannot continue.

### 11.2. Named Modules and Lookup Scope

`Elements.getTypeElement("a.b.C")` may be insufficient when the same type name exists across multiple modules. When using JPMS, consider looking up via `ModuleElement`. The `javax.lang.model.*` packages still belong to module `java.compiler`; for a processor packaged as a named module:

~~~java
module example.processor {
    requires java.compiler;
    provides javax.annotation.processing.Processor
            with example.processor.ModelInspector;
}
~~~

This is an **illustration of `module-info.java` format** and does not match the `demo` package in the classpath example, so **do not drop it straight into the demo and expect it to run**. The module provider and actual package must match. For the example in Section 7, the simplest path is **classpath + `-processor`**.

### 11.3. Generics and Annotations on Types

Do not mix annotations on a **declaration** with annotations on a **type use**. `element.getAnnotationMirrors()` describes annotations on the element; a type can also carry annotations via `TypeMirror` / `AnnotatedConstruct`, depending on position (`@NonNull String`, type argument...). If you need to handle every position of type-use annotations, you must inspect the type's model properly, not just scan annotations on the class or field.

### 11.4. Source Level Rules and Current JDKs

`SourceVersion` describes the language version, whereas `--release 17` selects the compilation limits for Java 17 (appropriate language, bytecode, and APIs). A processor declaring `@SupportedSourceVersion(RELEASE_17)` matches the example. If a project moves to a newer JDK source level, update the processor and test the new models rather than implicitly assuming existing code covers every new feature.

Starting with JDK 23, annotation processing **is no longer automatically enabled simply because the compiler finds a processor on the classpath** without explicit processing configuration. Use `-processor` or configure the processor path/module path/`-proc:full` per the `javac` documentation. The demo uses `-processor demo.ModelInspector` and `-processorpath build/processor`, so it does not depend on this default change.

### 11.5. Do Not Treat String Names as a Semantic Contract

`Element.toString()` and `TypeMirror.toString()` are useful when displaying diagnostics, but to check subtyping, assignability, or generics you must call the appropriate `Types` APIs. When converting a class name to a binary name, use `Elements.getBinaryName(...)` instead of relying on the string printed from `TypeElement`.

### 11.6. Model Stability Across Multiple Rounds

`Element`, `TypeMirror`, and `Elements`/`Types` utilities are tied to a compilation environment. When a processor operates across multiple rounds, use the model in the state provided by the API in the current session; do not cache model objects for reuse across different jobs/builds. If you need to persist results, store them as explicit data (names/metadata) and re-resolve them in the new environment.

## 12. Common Mistakes and How to Fix Them

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Using `Class.forName` in a processor to read a source type | The type may not be compiled/loaded yet | Look up with `Elements.getTypeElement` |
| Comparing `TypeMirror.toString()` | Display only; does not replace type relations | Use `Types.isSameType`, `isAssignable`, `isSubtype` |
| Confusing `ElementKind.RECORD` with `TypeKind.DECLARED` | One is a declaration, the other is a type | Check at the appropriate model layer |
| Using `getEnclosedElements` expecting inherited methods | Only retrieves directly enclosed elements | Use `Elements.getAllMembers` when needed |
| Inspecting fields to infer record components | Record components have their own model | `TypeElement.getRecordComponents()` |
| Reversing arguments to `isAssignable` | Assignability is directional | `isAssignable(candidate, contract)` |
| Losing generics via premature `erasure` | Fails to distinguish type arguments | Use `getDeclaredType`, `asMemberOf` |
| Reading `getTypeElement` without checking `null` | May be missing or non-unique | Check dependencies/modules/rounds |
| Reporting errors via `System.out.println` | Does not attach diagnostics to source | `Messager.printMessage(ERROR, ..., element)` |
| Not enabling the processor on newer JDKs | The processor may not run | Explicit `-processor` and build tool configuration |
| Reusing stale mirrors/elements across compilations | Model depends on compiler session | Re-resolve in each session |
| Relying on internal compiler APIs for everything | Increases implementation coupling | Prefer standard `javax.lang.model` APIs |

## 13. Self-Check Questions

**Question 1:** How do `TypeElement` and `DeclaredType` differ?  
**Answer:** `TypeElement` is the **type declaration**, whereas `DeclaredType` is a **type use** of that declaration, which may carry type arguments such as `List<String>`.

**Question 2:** `Student` is a record, so is `ElementKind.RECORD` synonymous with `TypeKind.RECORD`?  
**Answer:** No. `ElementKind.RECORD` describes the declaration; the type `Student` can be described by a `DeclaredType` with `TypeKind.DECLARED`.

**Question 3:** If you want to verify `Student implements Named` inside a processor, what API should you use?  
**Answer:** Obtain both `TypeMirror` instances, then use `types.isAssignable(student.asType(), named.asType())`. You neither need nor should use reflection to load `Student`.

**Question 4:** Source `Box<T>.get()` returns `T`; when viewed from `Box<String>`, how do you get the concrete return type?  
**Answer:** Construct the `DeclaredType` corresponding to `Box<String>` and use `Types.asMemberOf(...)` to obtain the member's type in that context.

**Question 5:** Is `-processorpath` sufficient to ensure source code is checked on every JDK?  
**Answer:** It is one way to configure annotation processing; to make testing straightforward and explicit about which processor must run, also pass `-processor <FQN>` or explicit build tool configuration. The demo uses both.

**Question 6:** Can the compiler model inspect the body of a method down to individual expressions and statements?  
**Answer:** `javax.lang.model` primarily describes declarations and types; when you need the AST of a method body on `javac`, use the Compiler Tree API (`com.sun.source.tree` / `Trees`) for the corresponding source.

**Key takeaway:** Java's modern declaration model lives in **`javax.lang.model`**: `Element` represents declaration structure, `TypeMirror` represents types, `Elements` looks up declarations, and `Types` checks type semantics. These are the standard tools for writing annotation processors, especially with generics, records, sealed types, and modular environments; **do not replace them with reflection or string comparison**.

### Official Documentation

- [Java SE 26 — javax.lang.model](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/package-summary.html)
- [Java SE 26 — javax.lang.model.element](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/package-summary.html)
- [Java SE 26 — TypeElement](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/TypeElement.html)
- [Java SE 26 — TypeMirror](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/type/TypeMirror.html)
- [Java SE 26 — Elements](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/Elements.html)
- [Java SE 26 — Types](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/util/Types.html)
- [Java SE 26 — javac and annotation processing](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
