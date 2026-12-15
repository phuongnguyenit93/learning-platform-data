# TypeMirror, DeclaredType, TypeVariable, and WildcardType in the Java Declaration Model

`javax.lang.model` is the standard API for **describing Java declarations and data types at compile time**, commonly used in annotation processors, code generators, static analysis, and source processing tools. The four interfaces **`TypeMirror`, `DeclaredType`, `TypeVariable`, and `WildcardType`** enable programs to understand types such as `List<String>`, `T extends Number`, and `List<? super Integer>` **without loading classes via reflection**.

These APIs have existed since Java 6, reside in module `java.compiler`, and **remain supported in Java 17+ as well as current JDKs**. The examples below use a Java 17-compatible annotation processor and operate on real type models from `javac`.

**Goal:** distinguish *a declaration* from *a type usage*, accurately read generic parameters and bounds, understand wildcards/capture, and use `Types` to compare types with proper semantics.

## 1. Why Must TypeMirror Exist?

Example:

```java
// Illustrative code, not a standalone program:
class Holder<T extends Number> {
    java.util.List<String> names;
    java.util.List<? extends Number> numbers;
    T value;
}
```

While the compiler processes this snippet, it needs to know:

- Which class **declaration** is `Holder`? What type parameters does it have?
- `names` has type **`List<String>`**, not merely `List`.
- `numbers` contains a **wildcard `? extends Number`**; that is not a developer-named type variable.
- `value` has type **`T`**, with upper bound `Number`; `T` is not `Number`, nor is it an independently loadable runtime class.
- Two usages of the same `List` declaration can have different type arguments.

The API reflects these aspects in two groups:

| Group | Represents | Answers the question |
| --- | --- | --- |
| **Element model** | `Element`, `TypeElement`, `TypeParameterElement`, `VariableElement`, `ExecutableElement` | "Which declaration, what name, where is it located, what members/annotations does it have?" |
| **Type model** | `TypeMirror` and its subtypes, paired with `Types` | "With what type arguments and bounds is the expression/variable/type used?" |

For example, the `TypeElement` of `java.util.List` represents the **List interface declaration**; the `DeclaredType` of `List<String>` represents **a usage of List with the argument String**. Two `DeclaredType` instances for `List<String>` and `List<Integer>` can return **the same `TypeElement`** from `asElement()`, yet have different `getTypeArguments()` lists.

**Do not confuse with reflection:** `java.lang.reflect.Type` and `Class<?>` operate from a runtime perspective; `javax.lang.model.type.TypeMirror` is a compile-time model that can also describe newly compiling sources or types that cannot be loaded via `Class.forName(...)`.

## 2. `TypeMirror`: Root Interface of Types

`TypeMirror` is the base interface for types in the Java language model. A type object provides:

- `getKind()` → a `TypeKind` value identifying the kind of type;
- `accept(TypeVisitor<R,P>, P)` → uses a visitor to analyze by kind in a structured way;
- `getAnnotationMirrors()` → annotations on the **type use**, if any;
- `toString()` → a representation useful for debugging, **should not be used as a formal type parser**.

`TypeMirror` is not a Java supertype that exposes `getTypeArguments()` for every case: only `DeclaredType` has that method. To read bounds of a type variable or wildcard, branch on `TypeKind` or use a visitor.

### Important `TypeKind` Values

| `TypeKind` | Source form / situation | Appropriate interface |
| --- | --- | --- |
| `DECLARED` | `String`, `List<String>`, `Map<K,V>`, raw class/interface | `DeclaredType` |
| `TYPEVAR` | `T`, `E`, type variable created by wildcard capture | `TypeVariable` |
| `WILDCARD` | `?`, `? extends Number`, `? super Integer` | `WildcardType` |
| `ARRAY` | `int[]`, `String[]`, `T[]` | `ArrayType` |
| `INT`, `BOOLEAN`, etc. | Primitive types | `PrimitiveType` |
| `VOID` | Return type `void` | `NoType` |
| `NULL` | The null type | `NullType` |
| `EXECUTABLE` | Method/constructor signature type | `ExecutableType` |
| `INTERSECTION` | Intersection bounds, e.g., `Number & Comparable<T>` | `IntersectionType` |
| `UNION` | Multi-catch such as `IOException \| SQLException` | `UnionType` |
| `ERROR` | Class/interface type that cannot be resolved at compile time | `ErrorType` |
| `NONE` | Pseudo-type when no applicable type exists | `NoType` |

`TypeKind.ERROR` is noteworthy: an unresolved symbol can still appear in the model. When analyzing broken source code, **do not assume every reported type is a valid `DECLARED` type**.

### How to Branch

```java
// Illustrative snippet, mirror is an existing TypeMirror:
switch (mirror.getKind()) {
    case DECLARED -> {
        DeclaredType declared = (DeclaredType) mirror;
        // Read declared.getTypeArguments().
    }
    case TYPEVAR -> {
        TypeVariable variable = (TypeVariable) mirror;
        // Read variable.getUpperBound().
    }
    case WILDCARD -> {
        WildcardType wildcard = (WildcardType) mirror;
        // Read extends/super bound (may be null).
    }
    default -> {
        // Handle ARRAY, ERROR, primitives, etc.
    }
}
```

This is a **processing snippet requiring `import javax.lang.model.type.*`**, not a standalone program. You can replace `switch` with `TypeVisitor` and `mirror.accept(...)` when building an analyzer for many type kinds. `TypeMirror` documentation recommends using `getKind()` or a visitor; relying solely on `instanceof` is not always a good choice because an implementation may have a single object implement multiple subinterfaces.

## 3. `DeclaredType`: Class/Interface Type When Used

`DeclaredType extends ReferenceType` describes a class or interface type, including:

- Plain types: `java.lang.String`, `java.lang.Number`;
- Parameterized types: `java.util.List<java.lang.String>`;
- Raw generic types: `java.util.List` without explicit type arguments;
- Nested member types carrying generic arguments.

Key methods:

| Method | Result | Notes |
| --- | --- | --- |
| `asElement()` | `Element` corresponding to the class/interface declaration | Can be cast to `TypeElement` after checking context. |
| `getTypeArguments()` | List of **actual type arguments** of this usage | May be `DeclaredType`, `TypeVariable`, `WildcardType`, or other valid forms. |
| `getEnclosingType()` | Enclosing instance type of an inner class, or `NoType` of kind `NONE` | Does not imply every nested class has an enclosing instance. |
| `getKind()` | `DECLARED` for normal declared types | `ErrorType` has kind `ERROR`, requiring special care. |

Example:

```java
// Java source snippet to illustrate generic structure:
java.util.Map<String, java.util.List<Integer>> nested;
```

The type model can be visualized as:

```text
DeclaredType: java.util.Map<java.lang.String,java.util.List<java.lang.Integer>>
  asElement()             -> TypeElement java.util.Map
  getTypeArguments()[0]   -> DeclaredType java.lang.String
  getTypeArguments()[1]   -> DeclaredType java.util.List<java.lang.Integer>
                              getTypeArguments()[0] -> DeclaredType java.lang.Integer
```

For `List<String>`, `getTypeArguments().get(0)` is type `String`; for `List<? extends Number>`, the first element is a `WildcardType`, **not `Number`**. To understand argument types, you must check the kind of each argument.

### Raw Types vs. Non-Generic Types

An empty type argument list **is not enough to conclude a type is raw**. Both `String` (which declares no generic parameters) and `List` (a raw use of a generic interface) can have an empty list. You must cross-check `TypeElement.getTypeParameters()` of the corresponding declaration and the enclosing type context.

Do not call `getTypeArguments().get(0)` without checking the list size. A nested `DeclaredType` also returns only the arguments of the **innermost type**, without automatically merging arguments from the outer type.

### From Declared Use Back to Declaration

```java
// Snippet integrated in an annotation processor:
DeclaredType declared = (DeclaredType) variableElement.asType();
TypeElement declaration = (TypeElement) declared.asElement();

String qualifiedName = declaration.getQualifiedName().toString();
List<? extends TypeMirror> actualArguments = declared.getTypeArguments();
```

Here `variableElement` is a `VariableElement` of class/interface type; verify `getKind() == DECLARED` before casting. If code only needs the structured type name, use `TypeElement.getQualifiedName()` instead of slicing strings from `DeclaredType.toString()`.

## 4. `TypeVariable`: Type Variables `T`, `E`, or Capture Variables

`TypeVariable extends ReferenceType` describes **type variables**, typically generic parameters declared by a class, interface, method, or constructor.

Example:

```java
// Illustrative source:
class Sample<T extends Number & Comparable<T>> {
    T value;
}
```

- `T` is a **type variable**; `value.asType().getKind() == TYPEVAR`.
- `TypeVariable.getUpperBound()` returns the upper bound of `T`.
- In this example there are **two bounds**, so the upper bound has `TypeKind.INTERSECTION`, representing `Number & Comparable<T>`.
- `TypeVariable.getLowerBound()` for a normally declared type parameter returns `NullType` (`TypeKind.NULL`), not Java `null`.
- `TypeVariable.asElement()` points to the element corresponding to the type variable; for an explicitly declared `T`, that is a type parameter element.

### `TypeVariable` vs. `TypeParameterElement`

Two distinct abstractions:

| API | Represents |
| --- | --- |
| `TypeParameterElement` | The named type parameter declaration (e.g., `T`), which class/method it belongs to, and its declared bounds. |
| `TypeVariable` | The type used by a variable or generic signature; has upper/lower bounds and may result from capture conversion. |

Obtaining `TypeVariable` from the declaration element:

```java
// Snippet used inside a processor that already has TypeElement sample:
TypeParameterElement typeParameter = sample.getTypeParameters().get(0);
TypeVariable variable = (TypeVariable) typeParameter.asType();

TypeMirror upper = variable.getUpperBound();
TypeMirror lower = variable.getLowerBound();
```

Remember to import `TypeParameterElement`, `TypeMirror`, and `TypeVariable`. For `T` without an explicit upper bound, the compiler uses `Object` as the upper bound. With multiple bounds, the result is an `IntersectionType`; you can read `((IntersectionType) upper).getBounds()`. The lower bound is normally `NullType`, though a **captured type variable** may have a meaningful lower bound.

### Do Not Equate `T` with Its Bound

From `T extends Number`, you must not conclude that `T` is `Number`. `T` represents some unknown type bounded by `Number`. When checking codegen/assignment, use `Types.isAssignable` and `isSubtype` as appropriate, rather than comparing the `toString()` names of the two types.

## 5. `WildcardType`: Question Marks in Generic Type Arguments

`WildcardType` describes wildcard arguments, for example:

```java
// Illustrative source:
java.util.List<?> any;
java.util.List<? extends Number> producer;
java.util.List<? super Integer> consumer;
```

Key methods:

- `getExtendsBound()`: returns the **explicitly declared upper bound** in `? extends ...`, or Java **`null`** if none.
- `getSuperBound()`: returns the **explicitly declared lower bound** in `? super ...`, or Java **`null`** if none.
- `getKind() == TypeKind.WILDCARD`.

Analysis table:

| Wildcard | `getExtendsBound()` | `getSuperBound()` |
| --- | --- | --- |
| `?` | `null` | `null` |
| `? extends Number` | `Number` (TypeMirror) | `null` |
| `? super Integer` | `null` | `Integer` (TypeMirror) |

At most one kind of bound is declared for a wildcard. Note that **`null` in this API does not mean `NullType`**. It indicates the absence of an explicit bound. Meanwhile, `TypeVariable.getLowerBound()` for an ordinary `T` is **a `TypeMirror` with kind `NULL`**, completely distinct from a Java `null` reference.

### Wildcards Are Not Type Variables

- `List<T>`: argument `T` is a `TypeVariable`.
- `List<? extends Number>`: argument is a `WildcardType` with bound `Number`.
- After **capture conversion** (`Types.capture(...)`), the compiler may represent a wildcard with a fresh *captured type variable* to resolve type checks. Then, the argument in the captured type can have `TypeKind.TYPEVAR`. Do not call the original uncaptured wildcard a type variable.

`? extends Number` typically suits a data source read as `Number`; `? super Integer` typically suits a consumer receiving `Integer` values. The PECS (*Producer Extends, Consumer Super*) guideline helps when designing generic APIs, while an analyzer must read `getExtendsBound` / `getSuperBound` accurately rather than guessing roles from field names.

## 6. Complete Java 17+ Example: Exploring All Four Type Kinds with an Annotation Processor

This example uses `javac` to run a processor on a class annotated with `@InspectTypes`. The processor reads fields of `List<String>`, wildcard bounds, type variable `T`, and nested type arguments, then uses `Types` for comparisons.

The practice code has **three files** under the structure:

```text
type-model-demo/
  src/
    demo/
      InspectTypes.java
      Sample.java
    tool/
      TypeModelProcessor.java
  build/                   (created when running commands)
    processor/
    classes/
```

### 6.1. Marker Annotation

**`src/demo/InspectTypes.java`**

```java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface InspectTypes {}
```

The annotation needs to be in the source so the processor can see it at compile time; runtime retention is unnecessary if the application does not read the annotation via reflection.

### 6.2. Class with Generic Samples

**`src/demo/Sample.java`**

```java
package demo;

import java.util.List;
import java.util.Map;

@InspectTypes
public class Sample<T extends Number & Comparable<T>> {
    List<String> names;
    List<? extends Number> producer;
    List<? super Integer> consumer;
    List<?> unknown;
    T value;
    Map<String, List<Integer>> nested;
}
```

This is valid source code. No `main` is needed because its role is **input to the processor**, not a runtime executable. The fields are declared to observe the type model, without runtime operations or generic errors.

### 6.3. Processor Reading the Structure

**`src/tool/TypeModelProcessor.java`**

```java
package tool;

import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.TypeElement;
import javax.lang.model.element.VariableElement;
import javax.lang.model.type.DeclaredType;
import javax.lang.model.type.TypeKind;
import javax.lang.model.type.TypeMirror;
import javax.lang.model.type.TypeVariable;
import javax.lang.model.type.WildcardType;
import javax.lang.model.util.Types;
import javax.tools.Diagnostic;

@SupportedAnnotationTypes("demo.InspectTypes")
public final class TypeModelProcessor extends AbstractProcessor {
    @Override
    public SourceVersion getSupportedSourceVersion() {
        return SourceVersion.latestSupported();
    }

    private static VariableElement field(TypeElement owner, String name) {
        for (Element element : owner.getEnclosedElements()) {
            if (element.getKind() == ElementKind.FIELD
                    && element.getSimpleName().contentEquals(name)) {
                return (VariableElement) element;
            }
        }
        throw new IllegalArgumentException("No field: " + name);
    }

    private void report(String value) {
        processingEnv.getMessager().printMessage(Diagnostic.Kind.NOTE, value);
    }

    @Override
    public boolean process(Set<? extends TypeElement> annos,
                           RoundEnvironment round) {
        if (round.processingOver()) return false;

        TypeElement mark = processingEnv.getElementUtils()
                .getTypeElement("demo.InspectTypes");
        if (mark == null) return false;

        for (Element element : round.getElementsAnnotatedWith(mark)) {
            TypeElement sample = (TypeElement) element;
            Types types = processingEnv.getTypeUtils();

            DeclaredType names =
                    (DeclaredType) field(sample, "names").asType();
            DeclaredType producer =
                    (DeclaredType) field(sample, "producer").asType();
            DeclaredType consumer =
                    (DeclaredType) field(sample, "consumer").asType();
            DeclaredType unknown =
                    (DeclaredType) field(sample, "unknown").asType();

            TypeVariable t = (TypeVariable)
                    sample.getTypeParameters().get(0).asType();
            WildcardType ext = (WildcardType)
                    producer.getTypeArguments().get(0);
            WildcardType sup = (WildcardType)
                    consumer.getTypeArguments().get(0);
            WildcardType any = (WildcardType)
                    unknown.getTypeArguments().get(0);

            DeclaredType captured =
                    (DeclaredType) types.capture(producer);
            TypeMirror capturedArg = captured.getTypeArguments().get(0);

            report("owner=" + sample.getQualifiedName());
            report("names.kind=" + names.getKind());
            report("names.declaration=" +
                    ((TypeElement) names.asElement()).getQualifiedName());
            report("names.arg.kind=" +
                    names.getTypeArguments().get(0).getKind());
            report("T.kind=" + t.getKind());
            report("T.upper.kind=" + t.getUpperBound().getKind());
            report("T.lower.kind=" + t.getLowerBound().getKind());
            report("producer.arg.kind=" + ext.getKind());
            report("producer.extends=" + ext.getExtendsBound());
            report("producer.superAbsent=" + (ext.getSuperBound() == null));
            report("consumer.super=" + sup.getSuperBound());
            report("consumer.extendsAbsent=" + (sup.getExtendsBound() == null));
            report("unknown.hasBounds=" +
                    (any.getExtendsBound() != null ||
                     any.getSuperBound() != null));
            report("names.assignableToUnknown=" +
                    types.isAssignable(names, unknown));
            report("names.sameAsUnknown=" +
                    types.isSameType(names, unknown));
            report("erasure.names=" + types.erasure(names));
            report("captured.arg.kind=" + capturedArg.getKind());
            report("value.kind=" +
                    field(sample, "value").asType().getKind());
            report("nested.args=" +
                    ((DeclaredType) field(sample, "nested").asType())
                            .getTypeArguments().size());
        }
        return true;
    }
}
```

**Explanation:**

1. `@SupportedAnnotationTypes` informs the compiler that the processor accepts `demo.InspectTypes`. `getSupportedSourceVersion()` returns the source version supported by the runtime compiler; the build command uses `--release 17` to target Java 17 source.
2. `RoundEnvironment.getElementsAnnotatedWith(...)` locates the type to analyze. `TypeElement` represents the declaration `demo.Sample`.
3. `field(...)` finds a `VariableElement` by field name; `VariableElement.asType()` returns a `TypeMirror`.
4. `names` is a `DeclaredType`, `names.asElement()` points to the `java.util.List` declaration, and `names.getTypeArguments()` yields `String`.
5. `Sample<T ...>` has `TypeVariable T`, whose upper bound is `INTERSECTION` and lower bound is `NULL`.
6. `producer`/`consumer`/`unknown` are all `DeclaredType`s of `List`, but their first argument is `? extends Number`, `? super Integer`, and `?` respectively, with kind `WILDCARD`.
7. `Types.capture(producer)` models capture conversion; the new argument becomes `TYPEVAR`, no longer the original wildcard.
8. `isAssignable(names, unknown)` is true: a `List<String>` can be assigned to a `List<?>` variable. `isSameType(names, unknown)` is false: the two types are not identical.
9. `Messager` is used instead of printing directly to stdout in the processor. The `Note: ...` lines are displayed by the compiler tool, not as output from the `Sample` program.

### 6.4. Compile and Processor Activation Commands

From the `type-model-demo` directory:

```bash
mkdir -p build/processor build/classes
javac --release 17 -d build/processor src/tool/TypeModelProcessor.java
javac --release 17 -proc:only -processorpath build/processor -processor tool.TypeModelProcessor -d build/classes src/demo/InspectTypes.java src/demo/Sample.java
```

PowerShell equivalent:

```powershell
New-Item -ItemType Directory -Force build/processor,build/classes | Out-Null
javac --release 17 -d build/processor src/tool/TypeModelProcessor.java
javac --release 17 -proc:only -processorpath build/processor -processor tool.TypeModelProcessor -d build/classes src/demo/InspectTypes.java src/demo/Sample.java
```

The first command builds the processor class. The second runs **annotation processing only** via `-proc:only` (without generating normal class output). `-processor` and `-processorpath` select the processor explicitly, so it continues to work under `javac`'s security policy in JDK 23+.

**Compiler diagnostics verified with `javac` JDK 24:**

```text
Note: owner=demo.Sample
Note: names.kind=DECLARED
Note: names.declaration=java.util.List
Note: names.arg.kind=DECLARED
Note: T.kind=TYPEVAR
Note: T.upper.kind=INTERSECTION
Note: T.lower.kind=NULL
Note: producer.arg.kind=WILDCARD
Note: producer.extends=java.lang.Number
Note: producer.superAbsent=true
Note: consumer.super=java.lang.Integer
Note: consumer.extendsAbsent=true
Note: unknown.hasBounds=false
Note: names.assignableToUnknown=true
Note: names.sameAsUnknown=false
Note: erasure.names=java.util.List
Note: captured.arg.kind=TYPEVAR
Note: value.kind=TYPEVAR
Note: nested.args=2
```

These are **compiler diagnostics** (typically on stderr) and should not be called stdout of the `Sample` program. The diagnostic wording is generated by `report(...)`, so this text was verified in the specific test environment; other environments may use different prefixes and formatting.

## 7. Traversing Nested Generic Structures

A `DeclaredType` provides only **its own actual type arguments**. For example, field `nested` in `Sample` has two arguments:

1. `String` — kind `DECLARED`;
2. `List<Integer>` — kind `DECLARED`, containing an argument `Integer` inside.

To analyze a generic tree, traverse recursively rather than inspecting only `getTypeArguments().get(0)`:

```text
Map<String, List<Integer>>
  DeclaredType Map
    ├── DeclaredType String
    └── DeclaredType List
          └── DeclaredType Integer
```

For every argument, read `getKind()` to decide:

- `DECLARED`: descend into `getTypeArguments()` if needed;
- `WILDCARD`: inspect explicit bounds (which may be null);
- `TYPEVAR`: inspect element/bounds while avoiding infinite loops on `T extends Comparable<T>`;
- `ARRAY`: read the component type via `ArrayType.getComponentType()`;
- `ERROR`: report the unresolved type clearly and avoid further inference on an untrusted model.

### Why Must Cycles Be Controlled?

Bounds can be **self-referential**:

```java
// Illustrative source snippet:
class Chain<T extends Comparable<T>> {}
```

Naively traversing `T` → upper `Comparable<T>` → argument `T` → upper `Comparable<T>` will loop infinitely. When writing an analyzer/generator, maintain a visited stack or depth limit and distinguish a reference to the same type parameter from expanding the type's contents.

## 8. `Types`: Comparing Types by Java Semantics

`javax.lang.model.util.Types` is a utility API provided by `processingEnv.getTypeUtils()` to analyze semantic relationships between `TypeMirror`s. It is a **mandatory companion** when working seriously with generic types.

| Method | Purpose |
| --- | --- |
| `isSameType(t1, t2)` | Checks whether two mirrors represent the same type according to model rules. |
| `isSubtype(t1, t2)` | Checks the subtype relation. |
| `isAssignable(t1, t2)` | Checks whether a value of type `t1` can be assigned to a variable of type `t2`. |
| `erasure(t)` | Returns the type after applying type erasure. |
| `capture(t)` | Applies capture conversion to wildcards per Java rules. |
| `directSupertypes(t)` | Returns direct supertypes, with appropriate substitution of actual type arguments. |
| `getDeclaredType(typeElement, typeArgs...)` | Constructs a declared type from a declaration and actual type arguments. |
| `getWildcardType(extendsBound, superBound)` | Constructs a wildcard with an upper or lower bound. |
| `asMemberOf(containingType, memberElement)` | Determines a member's type when viewed through a parameterized containing type. |
| `isSubsignature(methodA, methodB)` | Compares executable subsignature relationships when applicable. |

Do not use `type1 == type2` or `type1.equals(type2)` to decide if two types are **semantically equivalent**. `TypeMirror.equals` is ordinary object equality; there is no guarantee that mirror objects are singletons or that `equals` matches `Types.isSameType`.

### 8.1. Same Type, Subtype, and Assignable Are Three Different Questions

Example of `List<String>` and `List<?>`:

```java
// Integration snippet, names is DeclaredType List<String>,
// unknown is DeclaredType List<?>; types is Types.
boolean assignable = types.isAssignable(names, unknown); // true
boolean exactlySame = types.isSameType(names, unknown);   // false
```

Do not mistake `List<String>` for a subtype of `List<Object>`. Java generics are generally **invariant**: `String extends Object` does not imply `List<String> extends List<Object>`.

Assignability also depends on Java conversion rules (such as boxing/unboxing in applicable contexts), so do not assume `isSubtype` and `isAssignable` always yield the same result.

### 8.2. Matching Erasures Do Not Mean Identical Generic Arguments

`Types.erasure(List<String>)` and `Types.erasure(List<Integer>)` both produce raw type `List`. That **does not prove** the two original types are the same.

```java
// Illustrative snippet using types and names in a processor:
TypeMirror rawList = types.erasure(names);
System.out.println(rawList); // With javac: java.util.List
```

`erasure` is useful when checking signatures and relating to the representation after generic type erasure, but generic arguments must be preserved when the goal is compile-time API validation.

### 8.3. Capture Conversion

The model `List<? extends Number>` has a `WILDCARD` argument. When `Types.capture(...)` is applied, the compiler creates an internal type variable representing an unknown but bounded type:

```java
// Illustrative snippet:
DeclaredType captured =
        (DeclaredType) types.capture(producer);
TypeMirror argument = captured.getTypeArguments().get(0);
boolean isCapturedVariable =
        argument.getKind() == TypeKind.TYPEVAR;
```

The result `isCapturedVariable` is `true` in the tested example. The internal name of a captured variable may be rendered differently by compilers; **do not parse `capture#...` strings** to build logic.

### 8.4. Constructing Parameterized Types via `Types.getDeclaredType`

Given a `TypeElement` for `java.util.List` and a `TypeMirror` for `java.lang.String`, you can construct `List<String>`:

```java
// Integration snippet inside an annotation processor:
Types types = processingEnv.getTypeUtils();
TypeElement listElement = processingEnv.getElementUtils()
        .getTypeElement("java.util.List");
TypeElement stringElement = processingEnv.getElementUtils()
        .getTypeElement("java.lang.String");

DeclaredType listOfString =
        types.getDeclaredType(listElement, stringElement.asType());
```

This is a **code snippet** requiring imports `Types`, `TypeElement`, and `DeclaredType`, as well as null handling if a type name cannot be found. `getDeclaredType` validates the count/types of type arguments; it does not generate classes or compile code.

Similarly:

```java
// Can be placed in a processor that already has Types types and TypeMirror numberType:
WildcardType covariant = types.getWildcardType(numberType, null);
WildcardType contravariant = types.getWildcardType(null, numberType);
WildcardType any = types.getWildcardType(null, null);
```

`getWildcardType` allows **either an upper bound, a lower bound, or neither**, but does not accept both simultaneously. Use only appropriate reference types as bounds.

### 8.5. `asMemberOf` and Generic Parameter Substitution

Suppose:

```java
// Illustrative source:
class Box<T> {
    T value;
}
Box<String> box;
```

The field declaration `value` has type `T` in `Box<T>`. Yet when viewed through `Box<String>`, that field's type is `String`. `Types.asMemberOf(DeclaredType containing, Element member)` performs this substitution. If you only call `member.asType()` without the `Box<String>` context, you will still see `T`.

Applications: validating mappers, serializers, binding generators, or propagating method signatures through generic inheritance. When analyzing a method, you sometimes need the member's type in a **concrete declared receiver type**, not just the original type on the declaration.

## 9. Limitations and Special Cases

### 9.1. Broken Source: `ErrorType`

If the compiler cannot resolve a type name, `TypeMirror.getKind()` may return `ERROR`. `ErrorType` belongs to the declared/reference type hierarchy, but usually indicates an incomplete model. A good annotation processor should:

1. Detect `ERROR` before assuming a fully resolved class.
2. Defer processing to an appropriate later round if the type will be generated by another code generator, without unconditionally assuming the error will vanish.
3. Emit a helpful diagnostic when it cannot proceed, instead of crashing due to a bad cast or missing classpath.

### 9.2. Intersections and Multiple Bounds

`<T extends Number & Comparable<T>>` has an upper bound of type `INTERSECTION`, not a single `DeclaredType Number`. Read each bound via `IntersectionType.getBounds()` when full constraint analysis is genuinely needed. Use `TypeVisitor` or branch on kind so this type kind is not missed.

### 9.3. Annotated Type Uses

Java supports **type-use annotations**. `TypeMirror` extends `AnnotatedConstruct`, so `getAnnotationMirrors()` can reflect annotations on a type use such as `@NonNull String` (depending on the annotation and how the compiler provides the model). Do not confuse annotations on a **declaration element** with annotations on a **type occurrence**; the two positions can carry different meanings for an analyzer.

### 9.4. Limitations of `toString()`

`toString()` helps with debugging, but is not a serialized type format with a stable grammar contract for applications. To build accurate output: take names from `TypeElement`, type arguments from `DeclaredType`, bounds from `TypeVariable`/`WildcardType`, and then format according to your API definition.

### 9.5. Validity Timing and Scope

`TypeMirror`/`Element` belong to the model of a specific compilation/processing environment. Do not cache them in global statics or store them across multiple compilation invocations to reuse as stable runtime objects. When long-term metadata storage is needed, convert them into DTOs of type names, argument lists, and appropriate constraints.

## 10. Annotation Processing in Current JDKs

Using an annotation processor in the examples does not mean `TypeMirror` interfaces are only for annotations: other compiler tools use the model as well. However, annotation processing is easy to practice with because `ProcessingEnvironment` immediately provides:

```java
Types types = processingEnv.getTypeUtils();
Elements elements = processingEnv.getElementUtils();
```

This is an integration snippet inside a processor, importing `javax.lang.model.util.Types` and `Elements`.

Starting in **JDK 23**, `javac` does not run annotation processors by default without explicit processing configuration. With modern tooling, **specify processors explicitly** (`-processor`, processor path/module path, or the corresponding build tool configuration) to avoid relying on incidental classpath behavior. The Section 6 example uses `-proc:only` and `-processor tool.TypeModelProcessor`, making the intent to run the processor explicit.

IDEs/build tools may manage annotation processing themselves. If a processor is not invoked, do not conclude `TypeMirror` is obsolete; check the toolchain, plugin configuration, processor discovery, and source version.

**Difference from runtime reflection:** an analyzer using `TypeMirror` does not require user source classes to already be compiled to bytecode and should not try to call `Class.forName(...)` on a class the user just submitted that has not been compiled yet.

## 11. Common Errors and How to Avoid Them

| Error | Why it is wrong | How to avoid |
| --- | --- | --- |
| Casting every `TypeMirror` to `DeclaredType` | Primitives, arrays, wildcards, type variables, errors... have different kinds. | Use `getKind()`/visitor before casting. |
| Thinking `TypeElement` is `List<String>` | The element describes the `List` declaration, not every usage. | Use `DeclaredType` and `getTypeArguments()`. |
| Using `toString().split("<")` to parse generics | Nested generics, annotations, wildcards, and implementation details break naive parsers. | Traverse the type model by kind/arguments/bounds. |
| Comparing with `==` or `equals` for same type | Object equality is not equivalent to semantic type equality. | Use `Types.isSameType`. |
| Assuming `List<String>` is a `List<Object>` | Generic invariance is misunderstood. | Use `Types.isAssignable` and wildcard bounds in context. |
| Mistaking `? extends X` for `X` | The original argument is a `WildcardType`, not `DeclaredType X`. | Read `getExtendsBound()`; consider `Types.capture` when needed. |
| Confusing unbounded `?` with `TypeVariable.getLowerBound()` | An unbounded wildcard returns Java `null`; a type variable lower bound is usually `NullType`. | Distinguish a null reference from `TypeKind.NULL`. |
| Ignoring `INTERSECTION` | A type variable can have multiple upper bounds. | Use `IntersectionType.getBounds()`. |
| Traversing `T extends Comparable<T>` infinitely | The type graph has a cycle due to F-bounded polymorphism. | Track a visited stack or depth limit. |
| Storing `mirror.toString()` as a long-lived ID | String rendering is not a durable API identity. | Read `TypeElement.getQualifiedName()` and argument structure. |
| Treating raw `List` as non-generic | Both raw types and non-generic classes can return empty args. | Cross-check declaration type parameters. |
| Ignoring `ErrorType` | The model may be missing classpath entries or unresolved source. | Handle `TypeKind.ERROR` before making inferences. |
| Processor not running on JDK 23+ | Processor is not explicitly configured. | Specify `-processor`/processor path or build tool config. |
| Calling `Class.forName()` to access a class being compiled | The class may not exist on the runtime classpath yet. | Use `Elements` and `Types` via the compile-time model. |
| Calling only `member.asType()` on a generic member | Loses substitution for the receiver type. | Use `Types.asMemberOf(...)` when context is needed. |

## 12. Checklist for Processor/Analyzer Authors

1. Determine whether you are working with a **declaration** (`Element`) or a **type use** (`TypeMirror`).
2. Obtain the kind via `getKind()`; do not cast on assumption.
3. For `DECLARED`, obtain the declaration via `asElement()` and actual arguments via `getTypeArguments()`.
4. For `TYPEVAR`, read upper/lower bounds; inspect `INTERSECTION` if there are multiple bounds.
5. For `WILDCARD`, check that `getExtendsBound()`/`getSuperBound()` may be null.
6. Traverse nested arguments with cycle guards, especially F-bounded type variables.
7. Use `Types.isSameType/isAssignable/isSubtype` for the exact question; do not compare strings.
8. Use `erasure` only when you genuinely want to discard generic information; do not accidentally lose needed details.
9. Use `Types.capture` when analyzing capture conversion; do not confuse the captured type with the original wildcard.
10. Check `ERROR`, `NONE`, `ARRAY`, and `INTERSECTION` before casting.
11. When analyzing a generic member through `Box<String>`, consider `Types.asMemberOf`.
12. Pin the Java source release/toolchain and activate annotation processors explicitly in current builds.
13. Write unit/integration tests covering `List<String>`, `List<?>`, `? extends`, `? super`, intersection bounds, and raw types.
14. Convert model results into structured data when long-term persistence is needed; do not retain compiler model objects across builds.

## 13. Practice Exercises

**Exercise 1 — Add a raw type.** Add a field `List raw;` to `Sample`, then report `getTypeArguments().size()` for `raw` and `names`. Why does an empty argument list not prove the declaration is non-generic?

**Exercise 2 — Traverse nested generics.** From the `nested` field, retrieve the second argument `List<Integer>` and print the inner argument `Integer` at the next level. Do not parse the `toString()` string.

**Exercise 3 — Bounds.** Change `T extends Number & Comparable<T>` to `T extends Number` and rerun the processor. Predict `T.upper.kind` and explain the change.

**Exercise 4 — Wildcards.** Print `getExtendsBound()` and `getSuperBound()` for the three fields `producer`, `consumer`, and `unknown`; compare the null/bound results.

**Exercise 5 — Capture.** Compare `getKind()` of the argument in `producer` before and after `types.capture(producer)`; explain why a captured variable can have a bound even though the wildcard has no declared name.

**Exercise 6 — Type relations.** Construct `List<String>` and `List<Integer>` using `getDeclaredType`, then compare `isSameType`, `isAssignable`, and `erasure`. Do not infer equivalence from matching erasures.

## 14. Self-Check Questions

**Question 1.** What is the difference between `TypeElement` and `DeclaredType`?

**Answer:** `TypeElement` represents a type declaration such as `List`; `DeclaredType` represents a usage of a type, such as `List<String>`, along with actual arguments and an enclosing type when applicable.

**Question 2.** What argument kind does `List<? extends Number>` have? What kind is the bound itself?

**Answer:** The argument is `WILDCARD`. `getExtendsBound()` returns the `TypeMirror` of `Number`, typically `DECLARED`.

**Question 3.** What is `getUpperBound().getKind()` for `T extends Number & Comparable<T>`?

**Answer:** `INTERSECTION`, because the upper bound consists of multiple constraints. For a normally declared `T`, `getLowerBound().getKind()` is `NULL`.

**Question 4.** Why does `WildcardType.getSuperBound() == null` differ from `TypeVariable.getLowerBound().getKind() == NULL`?

**Answer:** The former means **no lower bound was declared** (a Java null reference); the latter is **a TypeMirror** representing the null type.

**Question 5.** Does `Types.erasure(List<String>)` matching `Types.erasure(List<Integer>)` prove they are the same type?

**Answer:** No. Generic arguments are removed during erasure; use `Types.isSameType` on the original types to check semantics.

**Question 6.** When is `Types.asMemberOf` needed?

**Answer:** When you must know a member's type after substituting generic type parameters in a specific containing type, e.g., field `T value` of `Box<T>` when viewed through `Box<String>`.

**Question 7.** Can `TypeMirror` be stored as a key across compilations and compared using `equals`?

**Answer:** It should not be. Mirrors belong to a compilation/model environment; semantic comparisons should use `Types` within the relevant environment, and long-lived data should be normalized into independent structures.

## 15. Applicable Official Documentation

- [TypeMirror — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/type/TypeMirror.html) — root interface, `TypeKind`, visitor, semantic comparison notes.
- [DeclaredType — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/type/DeclaredType.html) — class/interface type, actual arguments, and enclosing type.
- [TypeVariable — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/type/TypeVariable.html) — upper/lower bounds and capture conversion.
- [WildcardType — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/type/WildcardType.html) — wildcard `?`, `extends`, `super`.
- [TypeKind — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/type/TypeKind.html) — current kinds.
- [Types — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/util/Types.html) — comparison, capture, erasure, substitution, and construction utilities.
- [TypeElement — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/element/TypeElement.html) — class/interface declaration model.
- [Javac command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release`, `-processor`, `-proc:only`.

**Key takeaway:** `TypeMirror` is the foundation of the compile-time type model; **`DeclaredType`** represents a class/interface use with actual arguments; **`TypeVariable`** represents a type variable and its bounds; **`WildcardType`** represents `?` with optional upper/lower bounds. To compare or transform these types reliably, use **`Types`**, not `toString()`, object equality, or runtime reflection.
