# Element, TypeElement, ExecutableElement, and VariableElement in the Java Declaration Model

## 1. Goal: Reading Java Declarations at Compile Time

Annotation processors and Java analysis tools often need to inspect classes, methods, fields, or parameters before the source **has been compiled into bytecode**. Reflection (`java.lang.reflect`) operates on loaded classes and therefore cannot replace the compiler's declaration model.

The JDK provides the **Java Language Model API** in module `java.compiler`, consisting of:
- `javax.lang.model.element`: describes **declarations** in source/classfile/module, such as packages, classes, methods, parameters, fields, annotations, and type parameters.
- `javax.lang.model.type`: describes the **data types** of those declarations and type usages, such as `int`, `String`, `List<String>`, arrays, type variables, or wildcards.
- `javax.lang.model.util`: provides `Elements`, `Types`, and `ElementFilter` to search, compare, and filter model objects.
- `javax.annotation.processing`: provides `AbstractProcessor`, `RoundEnvironment`, and `ProcessingEnvironment` so processors can discover and handle the model across rounds.

Four primary interfaces:

| Interface | Description | Example |
| --- | --- | --- |
| `Element` | Root interface representing a **declared element** | A class, field, method, parameter, package. |
| `TypeElement` | Type declaration of a class/interface/enum/annotation/record | `class Box<T>`, `interface Service`, `record Point`. |
| `ExecutableElement` | Declaration of a method/constructor or modeled executable declaration | `get()`, `Box(T value)`. |
| `VariableElement` | Declaration of a field, parameter, enum constant, or applicable variable kind | `private T value`, parameter `U input`. |

Remember two principles: **Element describes where something is declared**, whereas **TypeMirror describes the type**; and all `TypeElement`/`ExecutableElement`/`VariableElement` instances are `Element`s, though not every `Element` belongs to those three groups.

## 2. Example Mapping Source to the Model

Consider Java 17+ source code:

```java
package demo;

public class Box<T> {
    private final T value;

    public Box(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }

    public <U> U echo(U input) {
        return input;
    }
}
```

The compiler represents it as:
- `Box` is a **`TypeElement`**, `getKind() == ElementKind.CLASS`.
- `value` (field) is a **`VariableElement`**, `getKind() == ElementKind.FIELD`.
- `Box(T value)` is an **`ExecutableElement`**, `getKind() == ElementKind.CONSTRUCTOR`.
- `get` and `echo` are **`ExecutableElement`s**, `getKind() == ElementKind.METHOD`.
- `value` (constructor parameter) and `input` (method parameter) are both **`VariableElement`s**, `getKind() == ElementKind.PARAMETER`, distinct from the field with the same name.
- `T` and `U` are **declared by `TypeParameterElement`**; when used as the type of a field, parameter, or return type, they are represented as a `TypeMirror` of type variable kind, **not a `TypeElement`**.

Summary diagram:

```text
                        Element
                           |
          +----------------+----------------+
          |                |                |
      TypeElement     ExecutableElement  VariableElement
          |                |                |
     class/interface   method/constructor field/parameter
     enum/record       annotation member   enum constant
          |
     getEnclosedElements()
          |
    direct declarations

Other Elements: PackageElement, ModuleElement,
TypeParameterElement, RecordComponentElement ...
```

**Common pitfall:** if a processor retrieves an `Element` from `RoundEnvironment.getElementsAnnotatedWith(...)` and casts it to `TypeElement` without checking its kind, it will fail when the annotation is placed on a method or field.

## 3. Element: Common Interface for All Declarations

`Element` provides foundational operations:

| API | Result and usage |
| --- | --- |
| `getKind()` | `ElementKind` classifying the declaration. Should be checked before casting. |
| `getSimpleName()` | Simple name; not unique across the entire project. |
| `getEnclosingElement()` | Directly enclosing element: a parameter belongs to a method; a field belongs to a class. |
| `getEnclosedElements()` | Declarations enclosed within the element, **not all inherited members**. |
| `getModifiers()` | Modifiers such as `PUBLIC`, `PRIVATE`, `STATIC`, `FINAL`... |
| `getAnnotationMirrors()` | Annotation mirrors matching the model. |
| `asType()` | Corresponding `TypeMirror`, not a `TypeElement`. |
| `accept(visitor, data)` | Dispatches via `ElementVisitor`. |

**`ElementKind`** is a reliable classification tool:

| `ElementKind` | Model interface | Typical source |
| --- | --- | --- |
| `CLASS` | `TypeElement` | `class Foo {}` |
| `INTERFACE` | `TypeElement` | `interface Foo {}` |
| `ENUM` | `TypeElement` | `enum Mode { A }` |
| `ANNOTATION_TYPE` | `TypeElement` | `@interface Check {}` |
| `RECORD` | `TypeElement` | `record Point(int x) {}` |
| `METHOD` | `ExecutableElement` | `String name()` |
| `CONSTRUCTOR` | `ExecutableElement` | `Foo(int x)` |
| `FIELD` | `VariableElement` | `private int count;` |
| `PARAMETER` | `VariableElement` | `void run(int x)` |
| `ENUM_CONSTANT` | `VariableElement` | `Mode.A` |
| `TYPE_PARAMETER` | `TypeParameterElement` | `T` in `class Box<T>` |
| `RECORD_COMPONENT` | `RecordComponentElement` | `int x` in record `Point` |
| `PACKAGE` | `PackageElement` | `package demo;` |
| `MODULE` | `ModuleElement` | `module app { ... }` |

These are common kinds, not an exhaustive list. The modern model also includes variable and initializer kinds depending on context. For Java 17+-compatible code, do not overlook `RECORD` and `RECORD_COMPONENT`.

A safe type-checking snippet:

```java
Element element = /* provided by compiler/processor */;

if (element instanceof TypeElement type) {
    System.out.println(type.getQualifiedName());
} else if (element.getKind() == ElementKind.METHOD) {
    ExecutableElement method = (ExecutableElement) element;
    System.out.println(method.getReturnType());
}
```

This is a snippet inside a method with `javax.lang.model.element.*` imported. Using `instanceof TypeElement` covers class, interface, enum, record, and annotation types, not just `CLASS`.

## 4. TypeElement: Declared Class/Interface/Enum/Record/Annotation

`TypeElement` extends `Element` and is used to inspect a type declaration.

Key methods:
- `getQualifiedName()`: qualified name of a top-level/member type according to the model, e.g., `demo.Box`; do not assume local/anonymous types have a non-empty qualified name.
- `getSimpleName()`: simple name such as `Box`.
- `getNestingKind()`: `TOP_LEVEL`, `MEMBER`, `LOCAL`, `ANONYMOUS`.
- `getTypeParameters()`: list of `TypeParameterElement` for generic types, e.g., `T` in `Box<T>`.
- `getSuperclass()`: `TypeMirror` of the direct superclass when applicable.
- `getInterfaces()`: `TypeMirror`s of directly declared interfaces.
- `getEnclosedElements()`: directly declared fields, constructors, methods, nested classes...
- `getRecordComponents()`: record components (`RecordComponentElement`), for record types.
- `getPermittedSubclasses()`: `TypeMirror`s of permitted types in a sealed hierarchy, when applicable.

Example:

```java
package demo;

public sealed interface Shape permits Circle, Square {}

final class Circle implements Shape {}

final class Square implements Shape {}
```

All three types are `TypeElement`s; `Shape.getKind()` is `INTERFACE`, and `Shape.getPermittedSubclasses()` provides the corresponding type information (as `TypeMirror`), **not a `List<TypeElement>`** to cast directly.

### 4.1. Simple Name, Qualified Name, and Binary Name

Given a nested type declaration:

```java
package demo;

public class Outer {
    public static class Inner {}
}
```

`Inner` is a `TypeElement` with:
- Simple name: `Inner`.
- Qualified name: `demo.Outer.Inner`.
- Binary name typically used by bytecode/class loaders: `demo.Outer$Inner`.

If you need the binary name, use `Elements.getBinaryName(TypeElement)` instead of manually modifying the qualified name string. This is especially important for nested/local types or when generating resource/class names.

### 4.2. Direct Members vs. Inherited Members

`getEnclosedElements()` reflects only declarations nested directly inside the type. For example, a class has `getName()` but inherits `toString()` from `Object`: do not expect `getEnclosedElements()` of the class to include the `Object.toString()` declaration. If your problem requires inherited members according to the model, use `Elements.getAllMembers(type)`.

## 5. ExecutableElement: Method and Constructor Signatures

`ExecutableElement` represents method/constructor declarations and other executable declarations supported by the language model.

| API | Meaning |
| --- | --- |
| `getParameters()` | `List<? extends VariableElement>` of parameters. |
| `getReturnType()` | `TypeMirror` of the return type. |
| `getThrownTypes()` | `TypeMirror`s of exception types in `throws`. |
| `getTypeParameters()` | `TypeParameterElement`s of a generic method/constructor. |
| `isVarArgs()` | Whether varargs (`...`) is declared. |
| `getDefaultValue()` | Default `AnnotationValue` of an annotation type member, if any. |
| `getReceiverType()` | Receiver type in applicable contexts. |
| `asType()` | `TypeMirror` of the executable, usually an `ExecutableType`. |

Generic method example:

```java
public <N extends Number> int convert(N input)
        throws IllegalArgumentException {
    return input.intValue();
}
```

Here `convert` is an `ExecutableElement`, `getReturnType()` represents the primitive `int`, `getParameters()` contains one `VariableElement` `input`, `getTypeParameters()` contains one `TypeParameterElement` `N`, and `getThrownTypes()` contains the `IllegalArgumentException` type.

A constructor has kind `CONSTRUCTOR` even though it is also an `ExecutableElement`. Do not infer its kind merely by comparing `getSimpleName()` to the class name; use `getKind()`. For an annotation type method:

```java
@interface Label {
    String value() default "ok";
}
```

`value()` is a method-like executable declaration, and `getDefaultValue()` returns the `AnnotationValue` model for `"ok"`. It is not a field named `value`.

**Model limitation:** `ExecutableElement` describes the signature, annotations, and modifiers, **not the AST of every statement inside the method body**. Analyzing statements/expressions requires an appropriate parser/compiler tree API.

## 6. VariableElement: Fields, Parameters, and Enum Constants

Common kinds of `VariableElement`:
- `FIELD`: field declared in a class/interface.
- `PARAMETER`: method/constructor parameter.
- `ENUM_CONSTANT`: enum constant.
- `LOCAL_VARIABLE`, `EXCEPTION_PARAMETER`, `RESOURCE_VARIABLE`, and other cases that may be represented by the language model in appropriate contexts.

Commonly used:
- `getSimpleName()` to read the declaration name.
- `asType()` to read the **`TypeMirror` of its type**.
- `getModifiers()` to read visibility/final/static... attributes.
- `getEnclosingElement()` to determine the class or executable containing the variable.
- `getConstantValue()` when the compile-time constant value is needed (if eligible), otherwise returning `null`.

Example:

```java
public class Config {
    public static final int MAX = 12;
    public final int current;

    public Config(int current) {
        this.current = current;
    }
}
```

`MAX` is a `VariableElement` `FIELD` whose `getConstantValue()` returns an `Integer` with value 12. The field `current` is also a `FIELD` but is not a compile-time constant, so `getConstantValue()` returns null even though it is `final`. The constructor parameter `current` is a **different** `VariableElement` `PARAMETER` from the field, despite having the same name.

Do not use `getConstantValue() == null` to conclude that a variable "has not been assigned a value": null here reflects the *compile-time constant* condition, not definite assignment analysis.

### RecordComponentElement Differs from VariableElement

`record Point(int x, int y) {}` is a `TypeElement` of kind `RECORD`. The two components `x` and `y` are modeled as **`RecordComponentElement`** (obtained via `TypeElement.getRecordComponents()`), not directly as `VariableElement`. The compiler also models fields and accessors associated with the record, but a validator for record components must handle this distinct declaration kind properly.

## 7. Complete Java 17+ Example: Compiler and Processor Reading the Model

The following program requires no external libraries. It creates the source for `demo.Box<T>` in memory, instructs `JavaCompiler` to run an annotation processor, and prints the name/kind/type of the declarations.

### 7.1. File ElementModelDemo.java

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.stream.Collectors;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.ExecutableElement;
import javax.lang.model.element.TypeElement;
import javax.lang.model.element.VariableElement;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public final class ElementModelDemo {
    @SupportedAnnotationTypes("*")
    @SupportedSourceVersion(SourceVersion.RELEASE_17)
    public static final class Inspector extends AbstractProcessor {
        private static String params(ExecutableElement e) {
            return e.getParameters().isEmpty()
                    ? "-"
                    : e.getParameters().stream()
                            .map(p -> p.asType().toString())
                            .collect(Collectors.joining(","));
        }

        @Override
        public boolean process(
                Set<? extends TypeElement> annotations,
                RoundEnvironment round) {

            if (round.processingOver()) {
                return false;
            }

            for (Element root : round.getRootElements()) {
                if (root.getKind() != ElementKind.CLASS) {
                    continue;
                }
                TypeElement type = (TypeElement) root;

                System.out.println("type=" + type.getQualifiedName()
                        + " kind=" + type.getKind());
                System.out.println("typeParams="
                        + type.getTypeParameters().stream()
                                .map(p -> p.getSimpleName().toString())
                                .collect(Collectors.joining(",")));

                List<String> lines = new ArrayList<>();
                for (Element child : type.getEnclosedElements()) {
                    if (child.getKind() == ElementKind.FIELD) {
                        VariableElement field = (VariableElement) child;
                        lines.add("field=" + field.getSimpleName()
                                + " type=" + field.asType());

                    } else if (child.getKind()
                            == ElementKind.CONSTRUCTOR) {
                        ExecutableElement constructor =
                                (ExecutableElement) child;
                        lines.add("constructor params="
                                + params(constructor));

                    } else if (child.getKind() == ElementKind.METHOD) {
                        ExecutableElement method =
                                (ExecutableElement) child;

                        String typeParams =
                                method.getTypeParameters().isEmpty()
                                ? "-"
                                : method.getTypeParameters().stream()
                                        .map(p -> p.getSimpleName().toString())
                                        .collect(Collectors.joining(","));

                        lines.add("method=" + method.getSimpleName()
                                + " return=" + method.getReturnType()
                                + " params=" + params(method)
                                + " typeParams=" + typeParams);
                    }
                }

                Collections.sort(lines);
                lines.forEach(System.out::println);
            }
            return false;
        }
    }

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "Use a JDK containing jdk.compiler");
        }

        String code = """
                package demo;
                public class Box<T> {
                    private final T value;
                    public Box(T value) {
                        this.value = value;
                    }
                    public T get() {
                        return value;
                    }
                    public <U> U echo(U input) {
                        return input;
                    }
                }
                """;

        JavaFileObject source = new SimpleJavaFileObject(
                URI.create("string:///demo/Box.java"),
                JavaFileObject.Kind.SOURCE) {
            @Override
            public CharSequence getCharContent(
                    boolean ignoreEncodingErrors) {
                return code;
            }
        };

        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();

        try (StandardJavaFileManager manager =
                     compiler.getStandardFileManager(
                             diagnostics, Locale.ROOT,
                             StandardCharsets.UTF_8)) {

            JavaCompiler.CompilationTask task = compiler.getTask(
                    null, manager, diagnostics,
                    List.of("--release", "17", "-proc:only"),
                    null, List.of(source));

            task.setProcessors(List.of(new Inspector()));
            boolean success = Boolean.TRUE.equals(task.call());
            System.out.println("success=" + success);

            long errors = diagnostics.getDiagnostics().stream()
                    .filter(d -> d.getKind() == Diagnostic.Kind.ERROR)
                    .count();
            System.out.println("errors=" + errors);
        }
    }
}
```

### 7.2. Run and Output

Save `ElementModelDemo.java` as UTF-8, using JDK 17 or later:

```bash
javac ElementModelDemo.java
java ElementModelDemo
```

Exact stdout with the `javac` used in testing:

```text
type=demo.Box kind=CLASS
typeParams=T
constructor params=T
field=value type=T
method=echo return=U params=U typeParams=U
method=get return=T params=- typeParams=-
success=true
errors=0
```

Explanation:
1. `TypeElement.getQualifiedName()` gives `demo.Box` and kind `CLASS`.
2. `TypeElement.getTypeParameters()` contains the declaration `T`.
3. The constructor and two methods are identified as `ExecutableElement`; each parameter via `VariableElement.asType()`.
4. Field `value` is a `VariableElement` of type `T`.
5. `echo` has its own type parameter `U`, used for the return and parameter types.
6. `-proc:only` runs the annotation processor without generating class output for `demo.Box`. The code explicitly registers the processor with `setProcessors`, without relying on automatic SPI discovery.
7. The member lines are sorted before printing. This is a controlled output example; with other compilers/models, details of synthesized members or `TypeMirror.toString()` strings may differ.

Variations for deeper study: try adding `private int count`, a method `void reset()`, or a generic method with `throws`, then observe how `getEnclosedElements()` and `ExecutableElement.getThrownTypes()` change.

## 8. ElementFilter Helps Handle Fields/Methods/Constructors Safely

In a real processor, `ElementFilter` is more convenient than repeating multiple `if` checks and manual casts:

```java
void inspect(TypeElement type) {
    for (VariableElement field :
            ElementFilter.fieldsIn(type.getEnclosedElements())) {
        System.out.println("field: " + field.getSimpleName());
    }

    for (ExecutableElement method :
            ElementFilter.methodsIn(type.getEnclosedElements())) {
        System.out.println("method: " + method.getSimpleName());
    }

    for (ExecutableElement constructor :
            ElementFilter.constructorsIn(type.getEnclosedElements())) {
        System.out.println("constructor params: "
                + constructor.getParameters().size());
    }
}
```

This is a **snippet inside a class that imports `ElementFilter`, `TypeElement`, `VariableElement`, and `ExecutableElement`**. These filter methods only classify *the provided elements*; they do not automatically pull in inherited members. If you need inherited members, call `Elements.getAllMembers(type)` first and then filter.

## 9. Element and TypeMirror: Do Not Confuse Declarations with Used Types

Example class:

```java
class Holder {
    java.util.List<String> items;
}
```

The field `items` is a `VariableElement`; `items.asType()` returns a `TypeMirror` representing `List<String>`. From there, if the kind is a declared type:

```java
TypeMirror mirror = field.asType();

if (mirror.getKind() == TypeKind.DECLARED) {
    DeclaredType declared = (DeclaredType) mirror;
    Element declaration = declared.asElement();

    if (declaration instanceof TypeElement type) {
        System.out.println(type.getQualifiedName());
    }
}
```

This is a snippet inside an annotation processor with an appropriate `field` variable and imports `TypeMirror`, `TypeKind`, `DeclaredType`, `Element`, `TypeElement`. When `field` has type `java.util.List<String>`, the declaration of `List` has the name `java.util.List`; the type arguments must be read from `DeclaredType.getTypeArguments()` and do not appear in `TypeElement.getQualifiedName()`.

Two central utilities:
- `ProcessingEnvironment.getElementUtils()` returns `Elements`, which provides `getTypeElement(...)`, `getBinaryName(...)`, `getAllMembers(...)`, and many other operations.
- `ProcessingEnvironment.getTypeUtils()` returns `Types`, which provides `isSameType(...)`, `isAssignable(...)`, `isSubtype(...)`, `erasure(...)`, and other type operations.

Do not compare types primarily via `mirror.toString()`; for accurate generic/subtype analysis, use the `Types` API.

## 10. Generics: TypeParameterElement Differs from TypeElement

In `class Box<T>`, `T` does not represent an independent class declaration like `Box`. It is a **`TypeParameterElement`**. When `T` appears in `private T value`, the field's type is a `TypeVariable` (a `TypeMirror`).

In `public <U> U echo(U input)`:
- `ExecutableElement.getTypeParameters()` tells where the type parameter `U` is declared.
- `ExecutableElement.getReturnType()` represents the type usage of `U` in the return type.
- `ExecutableElement.getParameters().get(0).asType()` represents the type usage of `U` in the parameter.

When writing rules to check generic methods, distinguish **where the type parameter is declared** from **where it is used**; reading only `getSimpleName()` or `getReturnType().toString()` is insufficient for checking deep generic bounds.

## 11. Annotation Processing and RoundEnvironment

An annotation can be attached to a type, method, field, or parameter depending on `@Target`. A processor uses `RoundEnvironment` to locate them:

```java
@Override
public boolean process(
        Set<? extends TypeElement> annotations,
        RoundEnvironment round) {

    if (round.processingOver()) {
        return false;
    }

    for (TypeElement annotation : annotations) {
        for (Element element :
                round.getElementsAnnotatedWith(annotation)) {
            if (element.getKind() == ElementKind.METHOD) {
                ExecutableElement method =
                        (ExecutableElement) element;
                // Validate method signature.
            }
        }
    }

    return false;
}
```

This is a processor snippet with a properly scoped `@SupportedAnnotationTypes`. Do not use reflection `Class.getAnnotation(...)` to find annotations in uncompiled source: the compiler model runs **before runtime**.

When reporting an error attached to a declaration, use:

```java
processingEnv.getMessager().printMessage(
        Diagnostic.Kind.ERROR,
        "Invalid method signature",
        element);
```

This snippet requires `element` from the current round. `Element` only provides a location hint; the compiler/IDE may not be able to pinpoint exact source coordinates for an element obtained from a compiled dependency.

**Lifecycle:** an annotation processor may run for multiple rounds when generating new sources via `Filer`. Do not retain `Element` or `TypeMirror` across different compilation tasks or in long-lived static caches; if you need to store metadata, copy names/kinds/signatures explicitly.

## 12. Records and Sealed Types: Two Reasons Not to Skip the Modern Model

**Records**: `record UserId(String value) {}` is a `TypeElement` with kind `RECORD` and `getRecordComponents()`. A record component is not a `VariableElement`; to analyze annotations on components, use `RecordComponentElement` appropriately.

**Sealed types**: `sealed interface Shape permits Circle, Square` is still a `TypeElement` with kind `INTERFACE`. `getPermittedSubclasses()` returns `TypeMirror`s of permitted types. When writing a processor that analyzes hierarchies, do not read only `getInterfaces()` and assume any subtype can exist arbitrarily.

**Nested classes**: `Outer.Inner` is a `TypeElement` with `getNestingKind() == MEMBER`; do not use the simple string `Inner` as a unique key and do not infer the binary name manually from the qualified name.

**Annotation types**: `@interface Config { int timeout() default 5; }` has kind `ANNOTATION_TYPE`; member `timeout()` is an executable element and `getDefaultValue()` can carry an `AnnotationValue`.

**Enums**: constant `Mode.FAST` is a `VariableElement` of kind `ENUM_CONSTANT`, not an ordinary `FIELD` when classified by `ElementKind`.

## 13. Scope of the Model Compared to Reflection and AST

| Aspect | Language Model API | Java reflection | AST/parser |
| --- | --- | --- | --- |
| Source of information | Compiler model of source, generated source, dependencies | Loaded runtime class/metadata | Source syntax tree |
| Class/method/field declarations | Yes | Yes | Yes |
| Source not yet compiled to class | Yes | Not directly | Yes |
| Generic signatures/annotations | Yes | Yes, at applicable runtime metadata level | Yes |
| Statements/expressions of method body | Not a general function of `Element` | No | Yes, depending on parser/compiler tree API |
| Suitability for annotation processors | Very suitable | Not a replacement | Only when detailed syntax analysis is needed |

Therefore, a processor checking a method's signature should use `ExecutableElement`; a tool wanting to analyze individual method calls inside the body needs an appropriate AST/tool. Do not reconstruct syntax using regex on an `Element`'s name and modifiers.

## 14. Typical Mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Casting every `Element` to `TypeElement` | Elements also include methods, fields, parameters... | Use `getKind()` or `instanceof`, `ElementFilter`. |
| Casting `variable.asType()` to `TypeElement` | `asType()` returns a `TypeMirror` | Check `TypeKind`, use `DeclaredType.asElement()` when appropriate. |
| Thinking `getEnclosedElements()` includes inherited members | It only returns direct declarations | `Elements.getAllMembers(type)` when needed. |
| Confusing constructors with methods | Both are `ExecutableElement` | Distinguish `ElementKind.CONSTRUCTOR`/`METHOD`. |
| Confusing type parameters with classes | `T`/`U` are `TypeParameterElement` | Use the proper declaration/`TypeVariable`. |
| Forgetting record components | `RECORD_COMPONENT` is not `FIELD` | Use `getRecordComponents()`. |
| Comparing types as text | Insufficient for generics/assignability | Use `Types.isSameType`/`isAssignable`. |
| Using `getSimpleName()` as a global key | Many types share the same simple name | Use qualified/binary names appropriately. |
| Using reflection to read uncompiled source | Runtime class does not exist yet | Use the compiler model. |
| Caching `Element` across compilations | Objects are tied to the old environment | Store separate metadata, do not store model objects. |
| Processor runs multiple rounds and reports duplicates | Not accounting for `round.processingOver()`/new sources | Design per-round handling and state. |
| Runtime missing the compiler | `ToolProvider.getSystemJavaCompiler()` may be null | Use a JDK/runtime image containing `jdk.compiler`. |

## 15. Knowledge Check

**Question 1.** In `public class Foo { int x; void run(int n) {} }`, which interfaces do `Foo`, `x`, `run`, and `n` belong to?

**Answer:** `Foo` is a `TypeElement`; `x` is a `VariableElement` `FIELD`; `run` is an `ExecutableElement` `METHOD`; `n` is a `VariableElement` `PARAMETER`.

**Question 2.** Do `TypeElement.getTypeParameters()` and `TypeElement.getInterfaces()` return the same kind of object?

**Answer:** No. `getTypeParameters()` returns `TypeParameterElement` declarations; `getInterfaces()` returns `TypeMirror`s of the interfaces.

**Question 3.** In `record Point(int x, int y) {}`, is `x` a `VariableElement FIELD`?

**Answer:** Record component `x` is represented by `RecordComponentElement`. There are associated fields/accessors, but a record component should not be confused with a field.

**Question 4.** To find inherited methods of a class, is `methodsIn(type.getEnclosedElements())` alone enough?

**Answer:** No. It only filters direct declarations. When inherited members are also needed, use `Elements.getAllMembers(type)` and then filter as needed.

**Question 5.** The compiler gives a field of type `List<String>`. How do you get the name `java.util.List` and the generic argument?

**Answer:** Inspect `field.asType()` as a `DeclaredType` if its kind matches; `declared.asElement()` gives the `List` declaration, and `getTypeArguments()` gives `String`.

**Question 6.** When a processor only knows an `Element`, how do you safely determine that it is a method?

**Answer:** Check `element.getKind() == ElementKind.METHOD` before casting to `ExecutableElement`, or use `ElementFilter.methodsIn(...)` on an appropriate collection.

## 16. Checklist and Official Documentation

Short checklist:
- `Element` = declaration; `TypeMirror` = type.
- `TypeElement` = class/interface/enum/annotation/record.
- `ExecutableElement` = method/constructor; parameters are `VariableElement`.
- `VariableElement` = field/parameter/enum constant; do not confuse with `RecordComponentElement`.
- Check `ElementKind` before casting; use `ElementFilter` when iterating over multiple elements.
- `getEnclosedElements()` gives direct declarations only; `getAllMembers()` is appropriate for inherited members.
- `getTypeParameters()` differs from `getReturnType()`/`asType()`; a generic declaration differs from a type usage.
- Use `Elements`/`Types` instead of relying on imprecise name/type strings.
- Focus on the compile-time model; do not try to use reflection or AST when unnecessary.
- Verify against the project's actual JDK/toolchain; Java 17+ supports models for records and sealed types.

Standard documentation:
- [Java SE 17 — Element](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/lang/model/element/Element.html)
- [Java SE 17 — ElementKind](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/lang/model/element/ElementKind.html)
- [Java SE 17 — TypeElement](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/lang/model/element/TypeElement.html)
- [Java SE 17 — ExecutableElement](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/lang/model/element/ExecutableElement.html)
- [Java SE 17 — VariableElement](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/lang/model/element/VariableElement.html)
- [Java SE 17 — RecordComponentElement](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/lang/model/element/RecordComponentElement.html)
- [Java SE 17 — TypeMirror](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/lang/model/type/TypeMirror.html)
- [Java SE 17 — ElementFilter](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/lang/model/util/ElementFilter.html)
- [Java SE 17 — Elements](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/lang/model/util/Elements.html)
- [Java SE 17 — Types](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/lang/model/util/Types.html)
- [Java SE 17 — JavaCompiler](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/JavaCompiler.html)
