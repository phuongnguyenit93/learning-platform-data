# Distinguishing Declared Elements from Element Types in the Java Language Model

## 1. Why Must We Distinguish Them?

When writing an annotation processor or a Java analysis tool using the standard `javax.lang.model` API, a common mistake is assuming that **"the declared element"** and **"the element's type"** are the same object. In reality, Java separates two layers of information:

- **`Element` (declared element):** represents a program construct such as a package, module, class, interface, record, method, constructor, field, parameter, or type parameter. You ask: *"Where is it declared, what is its name, what kind of declaration is it, what modifiers does it have, and what members does it contain?"*
- **`TypeMirror` (type):** represents a Java type, such as `int`, `String`, `List<String>`, `T`, `String[]`, `? extends Number`, or the signature type of a method. You ask: *"What type is it, is it parameterized, is it compatible with another type, and in what context is it used?"*

An element is not a runtime `java.lang.reflect.*` object. Both `Element` and `TypeMirror` belong to the **compile-time model**; they do not require the target class to have been loaded as a `Class<?>` in the application's JVM. This is crucial when processing sources being compiled, classes from dependencies, generics, elements generated through annotation processing, or classes without bytecode yet.

**Principle:** Use the declaration to read the name, kind, modifiers, members, and annotations attached to the **declaration**; use the type to read generic arguments, return/variable types, assignability/subtyping, and annotations attached to a **type use**. The two models are related, but not interchangeable.

## 2. Quick Comparison Table

| Question | Primary API | Example result |
| --- | --- | --- |
| "Is this a field declaration or a method declaration?" | `Element.getKind()` → `ElementKind` | `FIELD`, `METHOD` |
| "Which class is declared?" | `TypeElement`, `getQualifiedName()` | `demo.Box` |
| "What type does field `items` have?" | `VariableElement.asType()` → `TypeMirror` | `java.util.List<java.lang.String>` |
| "Is this a declared type with generic args?" | `TypeMirror.getKind()` → `TypeKind`, `DeclaredType` | `DECLARED`, args `String` |
| "Which class defines `Box<String>` and `Box<Integer>`?" | `DeclaredType.asElement()` or `Types.asElement(...)` | Same `TypeElement` for `demo.Box` |
| "Are two types actually the same type?" | `Types.isSameType(t1, t2)` | `false` for `Box<String>` and `Box<Integer>` |
| "A method is declared to return `T`; what does it return on `Box<String>`?" | `Types.asMemberOf(DeclaredType, Element)` | `java.lang.String` |
| "What type signature does a method/constructor have?" | `ExecutableElement.asType()` → `ExecutableType` | `EXECUTABLE` |
| "What type does the method return?" | `ExecutableElement.getReturnType()` | `String`, `void`, `T`, ... |
| "What is the name of a type parameter declaration?" | `TypeParameterElement`, `getSimpleName()` | `T` |
| "What kind of type is the type parameter's type?" | `TypeParameterElement.asType()` → `TypeVariable` | `TYPEVAR` |

Notice two **different** enums: `ElementKind` describes the *declaration kind*; `TypeKind` describes the *type kind*. `ElementKind.METHOD` and `TypeKind.EXECUTABLE` are not interchangeable names.

## 3. Generic Example: One Declaration, Many Types

Consider an **illustrative** source snippet, not standalone unless placed in an appropriate file:

~~~java
package demo;

class Box<T> {
    T get() {
        return null;
    }
}

class Example {
    Box<String> textBox;
    Box<Integer> numberBox;
}
~~~

In the compiler model:

- The `TypeElement` of `demo.Box` represents the **single declaration** `class Box<T>`. It can be looked up via `Elements.getTypeElement("demo.Box")`.
- `boxElement.asType()` typically yields the **prototypical type** `demo.Box<T>`. For a generic declaration, the API returns a type with the **type variables** corresponding to its formal parameters, rather than arbitrarily choosing `String` or `Integer`.
- The `VariableElement` of `textBox` is the **field declaration**. `textBox.asType()` represents the type **used at the field**: `demo.Box<java.lang.String>`.
- The `VariableElement` of `numberBox` is a **different field declaration** and carries the type `demo.Box<java.lang.Integer>`.
- Both field types share the same **declaration** `demo.Box`, yet have **different type arguments**. Therefore, you must not infer `Types.isSameType(...) == true` merely because `Types.asElement(...)` points to the same `TypeElement`.

This can be visualized as:

~~~text
DECLARATION (Element):
TypeElement: demo.Box<T>                 (one definition)
    └── TypeParameterElement: T

USE SITE (TypeMirror):
field textBox   → DeclaredType: Box<String>
field numberBox → DeclaredType: Box<Integer>
    └── each DeclaredType links back to TypeElement: demo.Box

Types.asElement(Box<String>) == Types.asElement(Box<Integer>)  → same declaration
Types.isSameType(Box<String>, Box<Integer>)                    → false
~~~

`TypeMirror` represents **structured types**, including type arguments, arrays, wildcards, primitive types, and type variables; not just class names. Do not use `toString()` or compare the name `Box` as a type compatibility check.

### Difference Between `TypeElement` and `DeclaredType`

The Java documentation draws a clear distinction: `TypeElement` represents a class/interface declaration; `DeclaredType` represents **a usage of that declaration** (which may be a raw type or a generic instantiation). One `TypeElement` can correspond to many `DeclaredType`s.

A field can link back to its declaration via:

~~~java
TypeMirror fieldType = field.asType();
if (fieldType.getKind() == TypeKind.DECLARED) {
    DeclaredType declared = (DeclaredType) fieldType;
    TypeElement declaration = (TypeElement) declared.asElement();
    List<? extends TypeMirror> args = declared.getTypeArguments();
    // declaration: root class/interface; args: actual type arguments.
}
~~~

This is a **snippet used inside a processor** where `field` is a `VariableElement`; it requires importing `List`, `DeclaredType`, `TypeKind`. Cast to `DeclaredType` only after verifying the appropriate kind. For fields of type `int`, `String[]`, or `T`, this direct conversion branch does not apply.

## 4. `asType()` Does Not Have the Same Concrete Meaning on Every `Element`

`Element.asType()` is a common bridge, but the returned type varies by element subtype:

| Element | Typical `ElementKind` | `asType()` |
| --- | --- | --- |
| `TypeElement` for class/interface/record | `CLASS`, `INTERFACE`, `RECORD` | Declared class/interface type; for generics, the **prototypical** type such as `Box<T>` |
| `VariableElement` for field | `FIELD` | Declared type of the field, e.g., `List<String>` or `int` |
| `VariableElement` for parameter | `PARAMETER` | Parameter type, e.g., `int` |
| `TypeParameterElement` | `TYPE_PARAMETER` | `TypeVariable`, `TypeKind.TYPEVAR` |
| `ExecutableElement` for method | `METHOD` | `ExecutableType`, containing parameter/return/throws types... |
| `ExecutableElement` for constructor | `CONSTRUCTOR` | `ExecutableType` for the constructor signature |
| `RecordComponentElement` | `RECORD_COMPONENT` | Type of the record component |
| `PackageElement` / `ModuleElement` | `PACKAGE` / `MODULE` | `NoType` pseudo-types with the corresponding kind |

**Important pitfall:**

~~~java
ExecutableElement method = /* method element inside processor */;

TypeMirror signature = method.asType();       // ExecutableType, kind EXECUTABLE
TypeMirror returnType = method.getReturnType(); // Return type, e.g., String
List<? extends VariableElement> params = method.getParameters();
~~~

This is **illustrative code**, not a standalone compiled file. If you need the signature with parameters/throws, you can cast `signature` to `ExecutableType` after verifying its kind; or call `getParameters()` and `getReturnType()` to inspect the declaration.

Do not interpret `method.asType()` as the "return type". For a method returning `void`, `getReturnType()` has kind `VOID`; for constructors, the API defines a different convention for `getReturnType()`, so check the specific subtype/contract instead of extrapolating from ordinary methods.

## 5. Moving Between Declarations and Types with `Elements` and `Types`

### `Elements`: Working with Declarations

`ProcessingEnvironment.getElementUtils()` provides the `Elements` utility, such as:

- `getTypeElement("java.util.List")`: looks up the **declaration** of a type by its fully qualified name (or `null` if not found in context).
- `getPackageElement(...)`, `getModuleElement(...)`: looks up package/module declarations.
- `getAllMembers(TypeElement)`: inspects inherited members as well (unlike `getEnclosedElements()`, which lists only direct members inside the declaration).
- `overrides(...)`, `hides(...)`: analyzes relationships between **member declarations** in the appropriate context.

`Element.getSimpleName()` and `Element.getEnclosingElement()` give the name and lexical parent of a declaration. `TypeElement.getQualifiedName()` is usually suitable when generating source code or describing a class in diagnostics. Do not use `String.valueOf(element)` as a structural representation of all attributes.

### `Types`: Working with Types

`ProcessingEnvironment.getTypeUtils()` provides `Types`, including:

- `isSameType(t1, t2)`: checks whether two types are the same in the Java type model.
- `isAssignable(from, to)`: whether one type is assignable to another.
- `isSubtype(sub, sup)`: subtype relationship.
- `erasure(type)`: erases type parameters when an algorithm needs the erased type; **do not** apply erasure if the goal is to distinguish generic arguments.
- `getDeclaredType(typeElement, typeArgs...)`: constructs a generic type use from a declaration and concrete arguments.
- `asMemberOf(containingDeclaredType, memberElement)`: obtains a member's type **when viewed through a parameterized containing type**.
- `asElement(typeMirror)`: converts type kinds that have a corresponding declaration back into an `Element`.

Do not treat `TypeMirror.equals` or `==` as your primary type comparison. The API does not guarantee that a type is always represented by the same `TypeMirror` object. Use `Types.isSameType(...)`, keeping in mind that wildcards have special rules; `Types.isSameType(wildcard, wildcard)` can return `false` per the API contract.

### `Types.asElement` Does Not Always Return an Element

`Types.asElement(TypeMirror)` supports types that have a corresponding element, such as `DeclaredType`, `TypeVariable`, and pseudo-types for packages/modules. It may return **`null`** for primitive types, array types, executable types, `void`, wildcards, the null type, or `NONE`. Do not write:

~~~java
TypeElement name = (TypeElement) processingEnv.getTypeUtils()
        .asElement(variable.asType());
~~~

and assume it always succeeds. This is an **erroneous illustrative snippet**: for a field `int count`, `Types.asElement` returns `null`; for `T`, the element (if any) is a `TypeParameterElement`, not a `TypeElement`.

The proper way is to branch on `TypeKind` before casting to the appropriate subtype:

~~~java
TypeMirror type = variable.asType();

switch (type.getKind()) {
    case DECLARED -> {
        DeclaredType declared = (DeclaredType) type;
        TypeElement element = (TypeElement) declared.asElement();
        // Process class/interface declaration and type arguments.
    }
    case ARRAY -> {
        ArrayType array = (ArrayType) type;
        TypeMirror component = array.getComponentType();
        // Continue inspecting componentType; the array itself has no TypeElement.
    }
    case INT, BOOLEAN, LONG, DOUBLE -> {
        // Primitive types: no corresponding TypeElement.
    }
    default -> {
        // TYPEVAR, WILDCARD, ERROR, ... require separate handling.
    }
}
~~~

This is **illustrative code inside a processor** where `variable` is a `VariableElement`, requiring imports `ArrayType`, `DeclaredType`, `TypeElement`, `TypeMirror`. This switch intentionally shows only some primitive cases; a real processor must handle all applicable kinds (such as `BYTE`, `SHORT`, `CHAR`, `FLOAT`) or use a visitor.

## 6. Generics in Context: Why Does `Types.asMemberOf()` Matter?

Returning to the class:

~~~java
class Box<T> {
    T get() { return null; }
}
Box<String> textBox;
~~~

This is illustrative source. There is **one `ExecutableElement`** for the declaration of method `get()` in class `Box<T>`. If you read `getElement.getReturnType()` on the declaration, the result is the type variable `T` (`TYPEVAR`).

However, when viewing method `get()` as a member of `Box<String>`, the return type in the type system must be `String`, not the abstract letter `T`. `Types.asMemberOf` performs this exact substitution:

~~~java
Types types = processingEnv.getTypeUtils();
DeclaredType boxString = (DeclaredType) textBox.asType();
ExecutableElement getMethod = /* method get() declared in Box<T> */;

TypeMirror declaredReturn = getMethod.getReturnType(); // T
ExecutableType specializedMethod =
        (ExecutableType) types.asMemberOf(boxString, getMethod);
TypeMirror actualReturn = specializedMethod.getReturnType(); // java.lang.String
~~~

This is an **illustrative snippet inside a processor**, not a standalone file. If you only read `getReturnType()` on the declaration without taking context into account, an annotation processor may generate methods with the wrong types or validate generic instantiations incorrectly.

Related approaches that have **different jobs**:

- `TypeElement.asType()` → prototype of `Box<T>`.
- `VariableElement.asType()` on field `textBox` → type `Box<String>`.
- `ExecutableElement.getReturnType()` of `Box.get` → `T` at the declaration.
- `Types.asMemberOf(Box<String>, Box.get)` → an `ExecutableType` whose return type is `String` in that context.
- `Types.erasure(Box<String>)` → erased form, **losing** the type argument; not used to verify the difference between `Box<String>` and `Box<Integer>`.

## 7. Complete Java 17+ Program: Observing `Element` and `TypeMirror`

To verify this, the following program runs an **annotation processor directly through the Java Compiler API**. It does not need a separate processor JAR: `main` creates a `JavaCompiler.CompilationTask`, calls `setProcessors(...)`, and supplies the source string via `SimpleJavaFileObject`.

The source to analyze contains `Box<T>`, two fields using different generic instantiations, and a method `label` with an `int` parameter. The processor observes `ElementKind`, `TypeKind`, `Types.asElement`, `Types.isSameType`, and `Types.asMemberOf`. Because `-proc:only` is used, the example focuses on **annotation processing** rather than emitting `.class` output for `demo.Order`.

Create **`ElementVsTypeDemo.java`** with the **full** content:

~~~java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import javax.annotation.processing.*;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.*;
import javax.lang.model.type.*;
import javax.lang.model.util.ElementFilter;
import javax.lang.model.util.Types;
import javax.tools.*;

public final class ElementVsTypeDemo {
    static final class Source extends SimpleJavaFileObject {
        Source() { super(URI.create("string:///demo/Order.java"), Kind.SOURCE); }
        @Override public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return """
                    package demo;
                    class Box<T> { T get() { return null; } }
                    @Deprecated
                    public final class Order {
                        private Box<String> textBox;
                        private Box<Integer> numberBox;
                        public String label(int count) { return "ok"; }
                    }
                    """;
        }
    }

    @SupportedAnnotationTypes("*")
    @SupportedSourceVersion(SourceVersion.RELEASE_17)
    public static final class InspectProcessor extends AbstractProcessor {
        final List<String> lines = new ArrayList<>();
        @Override public boolean process(Set<? extends TypeElement> annotations,
                                         RoundEnvironment round) {
            if (round.processingOver() || !lines.isEmpty()) return false;
            TypeElement box = processingEnv.getElementUtils().getTypeElement("demo.Box");
            TypeElement order = processingEnv.getElementUtils().getTypeElement("demo.Order");
            if (box == null || order == null) return false;
            VariableElement textBox = ElementFilter.fieldsIn(order.getEnclosedElements())
                    .stream().filter(e -> e.getSimpleName().contentEquals("textBox"))
                    .findFirst().orElseThrow();
            VariableElement numberBox = ElementFilter.fieldsIn(order.getEnclosedElements())
                    .stream().filter(e -> e.getSimpleName().contentEquals("numberBox"))
                    .findFirst().orElseThrow();
            ExecutableElement label = ElementFilter.methodsIn(order.getEnclosedElements())
                    .stream().filter(e -> e.getSimpleName().contentEquals("label"))
                    .findFirst().orElseThrow();
            ExecutableElement get = ElementFilter.methodsIn(box.getEnclosedElements())
                    .stream().filter(e -> e.getSimpleName().contentEquals("get"))
                    .findFirst().orElseThrow();
            Types types = processingEnv.getTypeUtils();
            TypeMirror textType = textBox.asType();
            TypeMirror numberType = numberBox.asType();
            DeclaredType textDeclared = (DeclaredType) textType;
            ExecutableType getInTextBox = (ExecutableType) types.asMemberOf(textDeclared, get);

            lines.add("box element: " + box.getQualifiedName() + " / " + box.getKind());
            lines.add("box asType: " + box.asType() + " / " + box.asType().getKind());
            lines.add("type parameter: " + box.getTypeParameters().get(0).getSimpleName()
                    + " / " + box.getTypeParameters().get(0).getKind());
            lines.add("type parameter asType: " + box.getTypeParameters().get(0).asType().getKind());
            lines.add("field element: " + textBox.getSimpleName() + " / " + textBox.getKind());
            lines.add("field type: " + textType + " / " + textType.getKind());
            lines.add("field type argument: " + textDeclared.getTypeArguments().get(0));
            lines.add("other field type: " + numberType);
            lines.add("same declaration: "
                    + types.asElement(textType).equals(types.asElement(numberType)));
            lines.add("same full type: " + types.isSameType(textType, numberType));
            lines.add("get declared return: " + get.getReturnType()
                    + " / " + get.getReturnType().getKind());
            lines.add("get in Box<String>: " + getInTextBox.getReturnType()
                    + " / " + getInTextBox.getReturnType().getKind());
            lines.add("method element: " + label.getSimpleName() + " / " + label.getKind());
            lines.add("method asType kind: " + label.asType().getKind());
            lines.add("method return: " + label.getReturnType()
                    + " / " + label.getReturnType().getKind());
            VariableElement count = label.getParameters().get(0);
            lines.add("parameter: " + count.getSimpleName()
                    + " / " + count.getKind() + " / " + count.asType().getKind());
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) throw new IllegalStateException("JDK compiler required");
        InspectProcessor inspector = new InspectProcessor();
        DiagnosticCollector<JavaFileObject> diagnostics = new DiagnosticCollector<>();
        try (StandardJavaFileManager fm = compiler.getStandardFileManager(
                diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {
            JavaCompiler.CompilationTask task = compiler.getTask(
                    null, fm, diagnostics,
                    List.of("--release", "17", "-proc:only"), null, List.of(new Source()));
            task.setProcessors(List.of(inspector));
            boolean ok = Boolean.TRUE.equals(task.call());
            System.out.println("task success: " + ok);
            for (String line : inspector.lines) System.out.println(line);
            if (!ok || inspector.lines.isEmpty())
                throw new IllegalStateException(diagnostics.getDiagnostics().toString());
        }
    }
}
~~~

With JDK **17+** having a compiler, run from the directory containing the file:

~~~bash
javac --release 17 ElementVsTypeDemo.java
java ElementVsTypeDemo
~~~

**Exact stdout** of the example (verified on OpenJDK 24 with `--release 17`):

~~~text
task success: true
box element: demo.Box / CLASS
box asType: demo.Box<T> / DECLARED
type parameter: T / TYPE_PARAMETER
type parameter asType: TYPEVAR
field element: textBox / FIELD
field type: demo.Box<java.lang.String> / DECLARED
field type argument: java.lang.String
other field type: demo.Box<java.lang.Integer>
same declaration: true
same full type: false
get declared return: T / TYPEVAR
get in Box<String>: java.lang.String / DECLARED
method element: label / METHOD
method asType kind: EXECUTABLE
method return: java.lang.String / DECLARED
parameter: count / PARAMETER / INT
~~~

### Explanation of Results by Group

1. `box element: demo.Box / CLASS` is the class **declaration**. `box asType: demo.Box<T> / DECLARED` is the prototypical type of the generic class, not `Box<String>`.
2. `T / TYPE_PARAMETER` belongs to **ElementKind**, whereas `TYPEVAR` is the **TypeKind** of the corresponding type.
3. `textBox / FIELD` represents the field declaration; `demo.Box<java.lang.String> / DECLARED` represents that field's type. `String` is inside `getTypeArguments()` of the `DeclaredType`.
4. Both fields holding `Box<String>` and `Box<Integer>` point to the declaration `demo.Box`; `Types.isSameType` still returns `false` because their type arguments differ.
5. `get declared return: T / TYPEVAR` is for the method on the `Box<T>` declaration. `get in Box<String>: java.lang.String / DECLARED` illustrates the `T → String` substitution performed by `Types.asMemberOf`.
6. `label` is an element of kind `METHOD`, yet `label.asType()` is an `ExecutableType` of kind `EXECUTABLE`, while `label.getReturnType()` is `String` with kind `DECLARED`.
7. `count` is a `PARAMETER` element with primitive type `int`, kind `INT`. For primitives, `Types.asElement(count.asType())` has no corresponding `TypeElement` class.

`@Deprecated` in the source serves as an annotation ensuring the annotation processing round has explicit work; it is **not** a requirement to use deprecated APIs. The demo only observes the model and does not use legacy Java components. `InspectProcessor` is passed directly via `setProcessors` so it does not rely on service discovery on the processor path.

## 8. Declaration Annotations vs. Type-Use Annotations

Both `Element` and `TypeMirror` implement `AnnotatedConstruct`, yet **annotations applied to a declaration** and **annotations applied to a type use** can reside at different locations. When analyzing:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;
import java.util.List;

@Target(ElementType.FIELD)
@interface IndexedField {}

@Target(ElementType.TYPE_USE)
@interface NonNullUse {}

class Example {
    @IndexedField
    List<@NonNullUse String> values;
}
~~~

This is a **separate illustrative snippet**, not added to the Section 7 demo file. For the `VariableElement` of `values`, `@IndexedField` belongs to the field declaration, whereas `@NonNullUse` sits on the **type argument** `String` inside `List<...>`. A processor wanting to detect `@NonNullUse` must inspect `DeclaredType.getTypeArguments()` and type-use annotations on the appropriate `TypeMirror`, rather than only reading `field.getAnnotationMirrors()` and assuming it has seen every annotation in the type signature.

Depending on an annotation's target and syntactic position, an annotation may apply to the declaration, the type use, or both. Rely on `@Target` and the location model instead of treating `getAnnotationMirrors()` on an arbitrary object as the complete answer. For nested types, arrays, or wildcards, walk the type structure (e.g., with `TypeVisitor`) to find annotations at the proper level.

## 9. Scope and Common Mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Using `TypeElement` to represent `Box<String>` | Loses the `String` argument | Keep `DeclaredType` and `getTypeArguments()` |
| Calling `element.asType()` and immediately casting to `DeclaredType` | Fails for methods, primitives, arrays, type variables, ... | Check `TypeKind`/subtype before casting |
| Treating `method.asType()` as the return type | Gets `ExecutableType` instead of `String`/`T` | Use `getReturnType()` or `ExecutableType.getReturnType()` |
| Using generic declaration's `getReturnType()` in every context | Fails to substitute `T` → `String` | Use `Types.asMemberOf(...)` when inspecting a member on a parameterized receiver |
| Calling `Types.asElement(intType)` and treating the result as a class | `null` or bad cast | `int` is a `PrimitiveType`, with no `TypeElement` |
| Comparing `TypeMirror` with `==`, `equals`, or `toString()` | Incorrect/non-portable comparison | `Types.isSameType`, `isAssignable`, `isSubtype` |
| Calling `Types.erasure` and then comparing generic types | Loses type arguments | Compare full types first; erase only when the algorithm requires it |
| Thinking `getEnclosedElements()` includes all inherited members | Misses members from superclasses/interfaces | `Elements.getAllMembers(...)` when inheritance matters |
| Using reflection `Class<?>` to analyze uncompiled source | Cannot load declarations lacking bytecode | Use `Element`/`TypeMirror` inside an `AnnotationProcessor` |
| Reading annotations from the field `Element` and ignoring type args | Misses type-use annotations | Traverse the corresponding `TypeMirror` |
| Keeping `Element`/`TypeMirror` in long-lived caches across builds | Relies on objects tied to a compilation/processor context | Use only within current processing scope; store stable identifiers/metadata if needed |
| Treating a missing type immediately as a complete `DeclaredType` | Hits `ErrorType` in rounds where generated sources are not present yet | Detect `TypeKind.ERROR`, report/defer processing appropriately |

### Do Not Confuse Compile-Time Types with Runtime Classes

- `java.lang.Class<?>` describes a loaded runtime class; it does not retain all generic arguments at every **use site** such as `Box<String>` vs. `Box<Integer>`.
- `TypeMirror` describes Java types in the compiler model, not runtime objects of the compiled program; do not try to instantiate or cast from `TypeMirror` to `Class<?>`.
- `Element` describes declarations existing in sources or on the classpath/module path visible to the compiler. Lookup behavior and availability depend on the compilation environment; do not treat it as a runtime reflection API.

### Choosing `Visitor` When Traversing Multiple Kinds

In general-purpose tools, `ElementVisitor` and `TypeVisitor` help handle subtypes with differing structures. Rather than writing unchecked cast chains, check `getKind()`, use `ElementFilter` when you already have an element list, or use a visitor/`SimpleTypeVisitor` when handling many `TypeKind`s. When encountering `ErrorType` (unresolved symbol), `WildcardType`, `ArrayType`, `IntersectionType`, `UnionType`, or `ExecutableType`, traversal must reflect each kind's specific structure.

## 10. Practical Workflow When Writing an Annotation Processor

1. **Start from declarations:** `RoundEnvironment.getElementsAnnotatedWith(...)`, `Elements.getTypeElement(...)`, `TypeElement.getEnclosedElements()`, or `Elements.getAllMembers(...)`. Check `ElementKind` to know which declaration kind you are handling.
2. **Step into types where needed:** for fields/parameters → `VariableElement.asType()`; for methods → `ExecutableElement.getReturnType()` and `getParameters()`; for generic receivers → `Types.asMemberOf(...)`.
3. **Preserve type structure:** on `DeclaredType`, read type arguments; on `ArrayType`, read component type; on `TypeVariable`, read bounds; on `ExecutableType`, read parameters/return/throws.
4. **Compare using `Types`:** `isSameType`, `isAssignable`, `isSubtype` according to your exact question. Do not compare simple names or misuse erasure.
5. **Separate annotation locations:** declaration annotations on `Element`; type-use annotations on the `TypeMirror` at the proper level.
6. **Emit diagnostics or generate code from the verified model:** use `Messager`/`Filer` of the annotation processor; specifically handle unresolved types and multiple processing rounds.
7. **Do not retain model objects past compilation:** if build caching is needed, store appropriate metadata (qualified names, output mappings, input fingerprints, etc.) rather than holding compiler-managed model objects.

## 11. Self-Check

1. **Does the `TypeElement` for `List` separately represent `List<String>` and `List<Integer>`?** No. It is the declaration; each parameterized usage is a distinct `DeclaredType`.
2. **Where do `ElementKind.FIELD` and `TypeKind.DECLARED` differ?** The first is a declaration kind; the second is the type kind of a usage.
3. **What kind of type is `TypeParameterElement.asType()` for `T`?** `TypeVariable`, `TypeKind.TYPEVAR`.
4. **Why can `ExecutableElement.asType()` not replace `getReturnType()`?** Because it returns an `ExecutableType` for the entire signature, not just the return type.
5. **If method `Box<T>.get()` returns `T`, what is the result when inspecting `Box<String>`?** Using `Types.asMemberOf(...)` yields `String` as the return type.
6. **Does `Types.asElement(type)` always return a `TypeElement`?** No. Some kinds return `null`; `TypeVariable` can point to a `TypeParameterElement`.
7. **Do `Box<String>` and `Box<Integer>` share the same declaration? Are they the same type?** Same `Box` declaration; different full types.
8. **To get all methods including inherited methods, is `getEnclosedElements()` alone enough?** No; consider `Elements.getAllMembers(...)`.
9. **How do you read `@NonNullUse` placed on `String` in `List<@NonNullUse String>`?** Inspect the type argument on the `DeclaredType` and annotations on that `TypeMirror`.
10. **Should you use `TypeMirror.equals()` to check generic type equality?** No; use `Types.isSameType` with the appropriate context/type kind.

## 12. Official Documentation Still Applicable

- [Java SE 25 — `Element`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/element/Element.html), [`ElementKind`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/element/ElementKind.html): definitions of declarations and kinds.
- [Java SE 25 — `TypeElement`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/element/TypeElement.html): clear distinction between class declarations and declared types, prototype `Box<T>`.
- [Java SE 25 — `TypeMirror`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/type/TypeMirror.html), [`TypeKind`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/type/TypeKind.html): the type model and kinds.
- [Java SE 25 — `DeclaredType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/type/DeclaredType.html), [`ExecutableType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/type/ExecutableType.html): generic instantiations and method/constructor types.
- [Java SE 25 — `ExecutableElement`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/element/ExecutableElement.html), [`VariableElement`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/element/VariableElement.html): reading members, methods, and return/parameter types.
- [Java SE 25 — `Elements`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/util/Elements.html), [`Types`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/util/Types.html): declaration utilities, `asElement`, `isSameType`, and `asMemberOf`.
- [Java SE 25 — `ProcessingEnvironment`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/ProcessingEnvironment.html), [`RoundEnvironment`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html): contexts used in annotation processors.

**Remember three distinct questions:** "*Which declaration am I examining?*" → `Element`. "*Which type is used here?*" → `TypeMirror`. "*What is the relationship between two types or a member in a generic context?*" → `Types`. Distinguishing these three layers keeps annotation processors accurate, especially with generics and types across declaration/use positions.