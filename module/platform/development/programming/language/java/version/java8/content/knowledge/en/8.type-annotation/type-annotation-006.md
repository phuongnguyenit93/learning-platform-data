# Type Annotations: Retention and Compile-Time vs. Runtime Visibility in Java

**Type annotations** allow attaching annotations to **where a type is used** (*type use*), not just on class, field, or method declarations. For example, an annotation can appear on a generic type argument in `List<@Checked String>`, on a method return type, on an array element or dimension, or on a type parameter declaration. This mechanism was standardized in Java 8, remains in use in modern Java, and is especially valuable for static analysis tools or libraries that need to store type metadata.

An annotation appearing in source code is **not automatically readable at runtime**. That depends first on the **retention policy** declared with `@Retention`, then on **where the annotation is placed** (target), and on the capabilities of the API used to read it.

Three retention policies in `java.lang.annotation.RetentionPolicy`:

1. **`SOURCE`**: present in source; not retained in the `.class` file.
2. **`CLASS`**: stored in `.class`, but not provided to **Java core reflection** at runtime. This is the default retention if `@Retention` is omitted.
3. **`RUNTIME`**: stored in `.class` and retrievable via **appropriate reflection APIs**, if the annotated position kind supports reflection.

Key point: "retained at runtime" **does not mean the JVM automatically enforces business rules** or that every annotation in every position has a reflection method to read it. This lesson clarifies each boundary for Java 17+ and modern JDKs.

## 1. Distinguishing Retention and Target: Two Independent Questions

Java provides two important meta-annotations:

- `@Target`: **where** the annotation is allowed to be placed.
- `@Retention`: **until which stage** the annotation is kept.

Example of a type-use annotation readable via reflection:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface RuntimeTypeNote {
    String value();
}
```

This is an **illustrative definition** without a `main` method. `ElementType.TYPE_USE` allows the annotation to appear in type-use positions, while `RetentionPolicy.RUNTIME` specifies metadata longevity.

Example of an annotation used only during compilation:

```java
@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.SOURCE)
@interface CompileTypeNote {
}
```

This is an illustration using the imports above. It can also be written on a type use, yet the Java compiler **does not store** that annotation in the class file after compilation.

**Mental table:**

| Question | Determining mechanism | Example |
| --- | --- | --- |
| Can it be placed on type argument `List<...>`? | `@Target(TYPE_USE)` | `List<@RuntimeTypeNote("element") String>` |
| Can it be placed on a method declaration? | `@Target(METHOD)` | `@Deprecated` on a method declaration |
| Can it be placed on a type parameter declaration? | `@Target(TYPE_PARAMETER)` or `TYPE_USE` scope per rules | `class Box<@Mark T>` |
| Does it remain in bytecode? | `@Retention` | `CLASS` and `RUNTIME` are kept in `.class` |
| Can core reflection see it? | `@Retention(RUNTIME)` **and appropriate API** | `Field.getAnnotatedType()` |
| Does the annotation check null on its own? | **Not determined by retention** | Needs a checker, framework, or checking code |

Some annotations apply to both declarations and type uses; the positions can look syntactically similar while their metadata meanings differ. Do not infer retention from where an annotation is placed.

## 2. RetentionPolicy.SOURCE: Exists Only at the Source Stage

`SOURCE` suits information meant for the compiler, annotation processors, or source-checking tools when you do not want that information stored in the binary artifact.

```java
@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.SOURCE)
@interface SourceOnly {
    String reason();
}

class Sample {
    java.util.List<@SourceOnly(reason = "review") String> names;
}
```

These are **illustrative definitions** requiring the annotation imports from the previous section. In source, `@SourceOnly` sits on the `String` type argument. An annotation processor or source analysis tool can read this information **during compilation** via the appropriate model API; when the compiler produces `.class`, that `SOURCE` annotation is not emitted.

### The compiler can see SOURCE, but that does not mean every tool handles it automatically

An annotation processor running during compilation has access to the source model per JSR 269, yet **being visible** does not mean the Java compiler has a default rule checking `reason` or rejecting code.

For concrete effect, you need:

1. An annotation processor or static analyzer configured to read the annotation;
2. Validation logic covering all positions to check;
3. Diagnostic error/warning rules implemented by the tool.

A plain annotation is only **metadata**. `@Retention(SOURCE)` does not mean "enable static type checking" for an arbitrary custom annotation.

### Can SOURCE be used for type-use annotations?

**Yes.** `@Target(TYPE_USE)` and `@Retention(SOURCE)` do not conflict. A specialized checker can observe type-use positions in source and report issues before running the program.

Limitation: the tool can only analyze information that the compiler/model/source reader actually exposes. Not every type-use position appears as **an `Element` annotated at declaration level**; sometimes you must traverse **`TypeMirror`** and its type arguments/bounds.

## 3. RetentionPolicy.CLASS: Present in .class, Absent from Core Reflection

`CLASS` suits metadata that must be kept in bytecode for binary analysis tools, compilers reading dependent libraries, bytecode transformers, or build tools to inspect.

```java
@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.CLASS)
@interface BinaryNote {
}

class BinarySample {
    java.util.List<@BinaryNote String> names;
}
```

This is an illustrative definition. The `@BinaryNote` annotation can be written into `.class` as a **type annotation attribute** not exposed via core reflection. `getAnnotatedType()` can still describe the `List<String>` structure, but it **will not return `BinaryNote`** on the type argument.

### CLASS is the default retention

If `@Retention` is omitted on an annotation type, Java uses **`RetentionPolicy.CLASS`** as specified by the JLS and `Retention` API. Example:

```java
@Target(ElementType.TYPE_USE)
@interface DefaultRetentionTag {
}
```

In this snippet, `DefaultRetentionTag` has `CLASS` retention, not `RUNTIME`. A common mistake is defining a custom annotation with only `@Target(TYPE_USE)` and expecting `field.getAnnotatedType().getAnnotation(...)` to return it. If runtime reflection is required, declare `@Retention(RUNTIME)` explicitly.

### "Not visible in reflection" does not mean absent from .class

Java class files use attributes describing type annotations, such as:

- `RuntimeVisibleTypeAnnotations`: for type annotations stored with `RUNTIME`.
- `RuntimeInvisibleTypeAnnotations`: can hold type annotations stored with `CLASS`.

The name *RuntimeInvisible* means **not retrievable via Java core reflection**, not that bytes are absent from the class file. A class-file reading tool can still query the appropriate attribute.

To inspect a file after compilation, you can run:

```bash
javac -g Example.java
javap -v -p Example
```

This is an **illustrative command**, usable only when a corresponding `Example.java` file exists; the filename in the standalone example at the end of the lesson is different. `javap -v` lets you view class-file metadata, though indices, constant pool entries, and attribute positions vary by compiler and code, so do not memorize specific slot numbers.

## 4. RetentionPolicy.RUNTIME: Metadata Retrievable via Reflection

With `RUNTIME`, annotations are stored in the class file and Java reflection can retrieve them **on supported elements/positions**. For type annotations, you usually must access **`AnnotatedType`**, not only traditional declaration-reflection methods.

```java
@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface RuntimeTag {
    String value();
}

class Registry {
    java.util.List<@RuntimeTag("element") String> items;
}
```

These illustrative definitions require `import java.lang.annotation.*;`. How to read the annotation on the **generic type argument**:

```java
java.lang.reflect.Field field =
        Registry.class.getDeclaredField("items");

java.lang.reflect.AnnotatedParameterizedType type =
        (java.lang.reflect.AnnotatedParameterizedType)
                field.getAnnotatedType();

java.lang.reflect.AnnotatedType elementType =
        type.getAnnotatedActualTypeArguments()[0];

RuntimeTag annotation = elementType.getAnnotation(RuntimeTag.class);
System.out.println(annotation.value()); // element
```

This is an **illustrative snippet in a context that can throw `NoSuchFieldException`**. `Field.getAnnotatedType()` describes the **field's type**, `AnnotatedParameterizedType` grants access to the type arguments, and `getAnnotation` on the argument type queries `@RuntimeTag("element")` properly.

### Why might Field.getAnnotation miss it?

```java
Field field = Registry.class.getDeclaredField("items");

// Annotation attaches to type argument String, not the field declaration.
System.out.println(field.getAnnotation(RuntimeTag.class)); // null
```

This illustrative snippet needs `java.lang.reflect.Field` and class `Registry` above. `Field.getAnnotation` asks "does this field declaration have that annotation?". Yet the metadata sits on **`String` inside `List`**; those are two different positions.

For annotations with only `@Target(TYPE_USE)`, methods accessing annotations on the **type** usually live on `getAnnotatedType()`/`AnnotatedType` subclasses. If you want an annotation on the field declaration itself, that is the **`FIELD`** context; do not arbitrarily use declaration APIs to read type-use annotations.

## 5. Three Retention Policies on the Same Type Use: Direct Comparison

Suppose three annotation types all allow only `TYPE_USE`:

```java
@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.SOURCE)
@interface SourceTag {}

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.CLASS)
@interface ClassTag {}

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface RuntimeTag {}
```

This is an **independent illustration of declarations**, not to be used simultaneously in the complete example file if another `RuntimeTag` name exists. When placed on a type argument, their retention levels differ:

| Characteristic | `SOURCE` | `CLASS` | `RUNTIME` |
| --- | --- | --- | --- |
| Present in source code | Yes | Yes | Yes |
| Compiler/source tooling can analyze during compilation | Yes | Yes | Yes |
| Stored in class file | No | Yes | Yes |
| Core reflection can read from supported type-use positions | No | No | Yes |
| Bytecode reader can inspect annotation after compile | No | Yes | Yes |
| JVM auto-enforces user-defined `@NonNull`/`@Readonly` rules | No | No | No |

The table describes **retention**, not a guarantee that every annotation processor automatically scans every type use. Nor does every type-use position have a corresponding Reflection API object; see the limits section below.

### When should you choose each policy?

- **`SOURCE`:** annotations intended solely for build-time checks or source analysis, without needing binary metadata.
- **`CLASS`:** class-file analysis/transformation tools need the information, while the application does not need Java core reflection to fetch the annotation.
- **`RUNTIME`:** a runtime library or tool needs to query a position supported by reflection, such as a field's type argument or a method's return type.

Do not pick `RUNTIME` "just to be safe" if no consumer needs metadata at runtime. It affects metadata size and creates a contract retaining annotations in artifacts; meanwhile `SOURCE` leaves no trace in class files, making it completely unusable for analyzing dependencies where **only compiled binaries exist**.

## 6. Declaration Annotations and Type-Use Annotations: Two Different Storage Locations

Consider a field declaration:

```java
@Target(ElementType.FIELD)
@Retention(RetentionPolicy.RUNTIME)
@interface FieldDescription {
    String value();
}

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface QualifiedType {
    String value();
}

class Customer {
    @FieldDescription("customer display name")
    java.util.List<@QualifiedType("nonempty-name") String> names;
}
```

This is an **illustration** requiring annotation imports. `@FieldDescription` attaches to the **declaration** of field `names`; `@QualifiedType` attaches to the **type argument** `String`.

Two different query paths:

```java
Field field = Customer.class.getDeclaredField("names");

FieldDescription declaration =
        field.getAnnotation(FieldDescription.class);

AnnotatedParameterizedType parameterized =
        (AnnotatedParameterizedType) field.getAnnotatedType();

QualifiedType argument =
        parameterized.getAnnotatedActualTypeArguments()[0]
                .getAnnotation(QualifiedType.class);
```

This illustrative snippet needs `import java.lang.reflect.*;` in a context handling `NoSuchFieldException`. You **cannot** just call `getAnnotations()` on `Field` and conclude "the field's type annotations do not exist"; in reality you may be querying the **wrong location**.

### TYPE_USE is not just "field annotations"

Type-use positions can include:

```java
List<@QualifiedType("argument") String> values;

@QualifiedType("result") String find() {
    return "Java";
}

String @QualifiedType("array-dimension") [] names;
```

These are **illustrative snippets** to place inside a class with `List` imported and `QualifiedType` defined as above. With `String @QualifiedType("array-dimension") []`, the annotation sits on the **array/array dimension**, not necessarily on the `String` component type. Java distinguishes the levels of an array type; read the corresponding `AnnotatedArrayType` structure instead of guessing the position.

## 7. Key Reflection APIs for Type Annotations

Java provides interfaces in `java.lang.reflect` to reflect annotated type structures:

| API | Role |
| --- | --- |
| `Field.getAnnotatedType()` | Declared type of the field, with retrievable runtime type annotations |
| `Method.getAnnotatedReturnType()` | Return type of the method |
| `Executable.getAnnotatedParameterTypes()` | Types of method/constructor parameters |
| `Executable.getAnnotatedExceptionTypes()` | Exception types in `throws` |
| `Executable.getAnnotatedReceiverType()` | Declared receiver type when present |
| `AnnotatedParameterizedType.getAnnotatedActualTypeArguments()` | Type arguments, e.g., `String` in `List<@Tag String>` |
| `AnnotatedArrayType.getAnnotatedGenericComponentType()` | Array component type; used when annotations are on elements or other dimensions |
| `AnnotatedWildcardType.getAnnotatedUpperBounds()` / `getAnnotatedLowerBounds()` | Annotated bounds of a wildcard |
| `AnnotatedTypeVariable.getAnnotatedBounds()` | Bounds of a type variable |
| `TypeVariable.getAnnotatedBounds()` | Annotated bounds in a type parameter declaration |

Do not confuse these methods with `getGenericType()` or `getGenericReturnType()`: generic methods reflect **type structure**, whereas `getAnnotatedType()` and related APIs allow querying **runtime type-use annotations**.

### Nested type argument example

```java
class Container {
    java.util.Map<String,
            java.util.List<@RuntimeTag("inner") Integer>> values;
}
```

This is an illustration assuming `RuntimeTag` has `@Target(TYPE_USE)`/`@Retention(RUNTIME)`. To read the `inner` annotation, traverse from field type `Map<..., ...>` to the second type argument `List<...>`, then to type argument `Integer`:

```java
AnnotatedParameterizedType mapType =
        (AnnotatedParameterizedType)
                Container.class.getDeclaredField("values")
                        .getAnnotatedType();

AnnotatedParameterizedType listType =
        (AnnotatedParameterizedType)
                mapType.getAnnotatedActualTypeArguments()[1];

RuntimeTag tag = listType.getAnnotatedActualTypeArguments()[0]
        .getAnnotation(RuntimeTag.class);
```

This illustration needs `java.lang.reflect.AnnotatedParameterizedType`, handling for `NoSuchFieldException`, and the `RuntimeTag` declaration. Needing to walk through **two generic levels** illustrates why reflection inspecting only the field declaration is insufficient.

## 8. Type Parameter Declarations and Annotated Bounds

There are two kinds of positions easily confused:

1. **Type parameter declaration** such as `class Box<@Mark T>`.
2. **Type in a type parameter bound** such as `class Box<T extends @Mark Number>`.

To specify an annotation strictly for the first position, use `ElementType.TYPE_PARAMETER`; for the type in the bound, use `ElementType.TYPE_USE`.

```java
@Target(ElementType.TYPE_PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
@interface ParameterMark {
}

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface BoundMark {
    String value();
}

class NumberBox<@ParameterMark T extends @BoundMark("positive-range") Number> {
}
```

These are **illustrative definitions** needing `import java.lang.annotation.*;`. Java core reflection provides matching read paths:

```java
java.lang.reflect.TypeVariable<?> typeVar =
        NumberBox.class.getTypeParameters()[0];

boolean marked = typeVar.isAnnotationPresent(ParameterMark.class);

BoundMark bound = typeVar.getAnnotatedBounds()[0]
        .getAnnotation(BoundMark.class);
```

This illustrative snippet uses the class/annotations above. `marked` is `true`, and `bound.value()` is `"positive-range"`. Even though both are annotated with `@...` syntax in source, they sit on **two different kinds of positions**.

**Note on semantics:** `@BoundMark("positive-range")` here is only metadata. The JVM does not automatically verify that every `Number` is positive. To enforce constraints, you must use an appropriate checker/framework or explicit validation code.

## 9. Limits of Runtime Reflection: Not Every TYPE_USE Is Reflected

This is one of the most misunderstood points about retention.

For example, you can place annotations on the type use of a local variable, a cast, or an object creation expression (when syntactically valid):

```java
void work() {
    @RuntimeTag("local") String text = "hello";
    Object result = (@RuntimeTag("cast") String) text;
    System.out.println(result);
}
```

This is an **illustrative method**, assuming `RuntimeTag` has `TYPE_USE` and `RUNTIME`.

Even when the compiler stores runtime type annotations at some positions in the **`Code` attribute** of the class file, **Java core reflection provides no general API to query type-use annotations on every local variable, cast, or expression** inside a method body. You cannot call `Method.getAnnotatedLocalVariableTypes()` because **no such API exists**.

To analyze these positions, you generally need:

- Source/AST tooling during compilation;
- Appropriate compiler model and plugin/compiler APIs;
- Bytecode readers inspecting `RuntimeVisibleTypeAnnotations`/`RuntimeInvisibleTypeAnnotations` at positions where they are actually stored.

Therefore, saying "with `RUNTIME`, reflection sees **everywhere**" is **false**. More accurately: "`RUNTIME` makes annotations eligible for **supported** reflection APIs to retrieve from runtime metadata."

### Reflection does not enforce validation rules

```java
@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface NonNullByConvention {}

class Example {
    @NonNullByConvention String name;
}
```

This is illustrative; the compiler does not automatically ensure `name` is non-null simply because the annotation is named `NonNullByConvention`. There is no default mechanism in Java SE requiring the JVM to reject `null` based on such a custom annotation. Nullness analysis tools and frameworks have their own semantics, depending on their configuration and rules.

## 10. Compile-Time Visibility: Annotation Processing API

**JSR 269** provides the annotation processing API still used in modern JDKs: `javax.annotation.processing`, `javax.lang.model.element`, `javax.lang.model.type`, and `javax.lang.model.util`. The `javax` prefix here is a standard Java SE package name, **not a sign of a deprecated API**.

During compilation, an annotation processor can traverse:

- **Element**: declarations of classes, methods, fields, type parameters, etc.
- **TypeMirror**: representations of types and type annotation positions.
- **AnnotationMirror**: annotation metadata represented in the compiler model.

Conceptual example traversing a field typed `List<@SourceTag String>`:

```java
// ILLUSTRATIVE SNIPPET inside an AnnotationProcessor / where VariableElement field exists.
TypeMirror fieldType = field.asType();

if (fieldType instanceof DeclaredType declared) {
    for (TypeMirror argument : declared.getTypeArguments()) {
        for (AnnotationMirror annotation :
                argument.getAnnotationMirrors()) {
            System.out.println(annotation.getAnnotationType());
        }
    }
}
```

This is **not a standalone program**; it requires imports from `javax.lang.model.*`, and variable `field` is a `VariableElement` received by the processor. When source declares a type-use annotation and the compiler model provides that position, this is the approach to read annotations **on type arguments**, even when the policy is `SOURCE`.

**Important warning:** `RoundEnvironment.getElementsAnnotatedWith(...)` finds **elements annotated per the model**, not an API guaranteed to return every **type-use annotation nested inside a generic type argument**. With `List<@Tag String>`, you must know how to descend into `TypeMirror`; scanning only declaration-level annotated elements can miss `TYPE_USE` positions.

### What about when the compiler reads a binary dependency?

When building code that depends on an already-compiled library:

- `SOURCE` annotations of that library are **no longer present** in `.class`, so binary-only tools cannot recover original source-only metadata.
- `CLASS` and `RUNTIME` annotations can be present in class files, in their corresponding attribute structures.
- Which tool can read them and how they are applied depends on the tool's API, compiler, build setup, and specific semantics.

Therefore, when designing an annotation used across a **binary module/library** boundary, consider whether consumers have source or only `.class`, and whether runtime reflection is truly needed or compile-time binary inspection suffices.

## 11. Type Annotations on Arrays: Placement Matters as Much as Retention

In Java, `[]` denotes an array type level, and annotations can appear on each level.

```java
String @RuntimeTag("array") [] names;
```

This is an illustrative field; the annotation on the **array level** is represented via `AnnotatedArrayType`. In code:

```java
java.lang.reflect.AnnotatedArrayType type =
        (java.lang.reflect.AnnotatedArrayType)
                SomeClass.class.getDeclaredField("names")
                        .getAnnotatedType();

RuntimeTag arrayAnnotation = type.getAnnotation(RuntimeTag.class);
```

This is an illustration requiring `SomeClass` to actually declare field `names`, handling `NoSuchFieldException`, and declaring `RuntimeTag`. When an annotation sits on the component type, accessing `type.getAnnotatedGenericComponentType()` is required instead of `type.getAnnotation(...)`.

For multidimensional arrays, placing annotations in `String @A [] @B []` distinguishes the **array levels**. Do not lump all annotations of an array into one flat list and lose track of which level each annotation attaches to.

### Primitive types can still be annotated

```java
@RuntimeTag("numeric") int score;
```

This is an illustrative field in a suitable class, with `RuntimeTag` targeting `TYPE_USE`. The annotation carries metadata on `int` where it is used as a type. However, runtime still treats `score` as `int` per the JVM type system; the annotation does not turn it into a new primitive type.

## 12. Bytecode and Retention: Inspecting with javap

Once a class is compiled, `javap -v` can help distinguish metadata stored in the class file from data exposed by Java reflection.

Example checking the complete example file at the end of the lesson:

```bash
javac TypeAnnotationVisibilityDemo.java
javap -v -p 'TypeAnnotationVisibilityDemo$Sample'
```

The second command above is written for **shells supporting single quotes** (such as Bash); in Windows PowerShell you can also pass the nested class name in single quotes. If using another tool/shell, quote `$` according to that shell's rules to avoid variable expansion.

When reading output, look for sections related to annotations on generic type arguments:

- `RuntimeVisibleTypeAnnotations`: type annotations with `RUNTIME` retention.
- `RuntimeInvisibleTypeAnnotations`: type annotations with `CLASS` retention.
- `SOURCE`: no such annotation metadata present in the class file.

**Do not equate `RuntimeInvisibleAnnotations` with `RuntimeInvisibleTypeAnnotations`.** The former describes certain declaration annotations; the latter describes type-use metadata and type target positions. Depending on annotation placement and target, a class file may contain different attribute types.

`javap -v` is for inspecting bytecode structure; constant pool indices and target representations in output depend on compiler version and should not be hardcoded as fixed expected test output.

## 13. Complete Java 17+ Program: SOURCE, CLASS, and RUNTIME

The program below defines three type-use annotations with different retentions, places them on **generic type arguments**, checks Java reflection, and also reads annotations on **return type**, **parameter type**, **array level**, **type parameter declaration**, and **type bound**.

Save the entire file as **TypeAnnotationVisibilityDemo.java**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedArrayType;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.TypeVariable;
import java.util.List;

public class TypeAnnotationVisibilityDemo {

    @Target(ElementType.TYPE_USE)
    @Retention(RetentionPolicy.SOURCE)
    @interface SourceType {}

    @Target(ElementType.TYPE_USE)
    @Retention(RetentionPolicy.CLASS)
    @interface ClassType {}

    @Target(ElementType.TYPE_USE)
    @Retention(RetentionPolicy.RUNTIME)
    @interface RuntimeType {
        String value();
    }

    @Target(ElementType.TYPE_PARAMETER)
    @Retention(RetentionPolicy.RUNTIME)
    @interface ParameterNote {}

    static final class Sample {
        List<@SourceType String> sourceValues = List.of("S");
        List<@ClassType String> classValues = List.of("C");
        List<@RuntimeType("element") String> runtimeValues =
                List.of("R");
        String @RuntimeType("array") [] arrayValues = {"A"};

        @RuntimeType("return") String echo(
                @RuntimeType("parameter") String input) {
            return input;
        }
    }

    static final class NumericBox<
            @ParameterNote T extends @RuntimeType("bound") Number> {}

    static AnnotatedType argumentType(String fieldName)
            throws ReflectiveOperationException {
        Field field = Sample.class.getDeclaredField(fieldName);
        AnnotatedParameterizedType annotated =
                (AnnotatedParameterizedType) field.getAnnotatedType();
        return annotated.getAnnotatedActualTypeArguments()[0];
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {

        boolean hasSource = argumentType("sourceValues")
                .isAnnotationPresent(SourceType.class);
        boolean hasClass = argumentType("classValues")
                .isAnnotationPresent(ClassType.class);

        RuntimeType runtime = argumentType("runtimeValues")
                .getAnnotation(RuntimeType.class);

        System.out.println("SOURCE via reflection: " + hasSource);
        System.out.println("CLASS via reflection: " + hasClass);
        System.out.println("RUNTIME type argument: " + runtime.value());

        Field runtimeField =
                Sample.class.getDeclaredField("runtimeValues");
        System.out.println("field declaration tag: " +
                (runtimeField.getAnnotation(RuntimeType.class) != null));

        Method echo = Sample.class.getDeclaredMethod(
                "echo", String.class);
        RuntimeType returnTag =
                echo.getAnnotatedReturnType()
                        .getAnnotation(RuntimeType.class);
        RuntimeType parameterTag =
                echo.getAnnotatedParameterTypes()[0]
                        .getAnnotation(RuntimeType.class);

        System.out.println("return type: " + returnTag.value());
        System.out.println("parameter type: " + parameterTag.value());

        Field arrayField =
                Sample.class.getDeclaredField("arrayValues");
        AnnotatedArrayType arrayType =
                (AnnotatedArrayType) arrayField.getAnnotatedType();
        System.out.println("array level: " +
                arrayType.getAnnotation(RuntimeType.class).value());

        TypeVariable<?> variable =
                NumericBox.class.getTypeParameters()[0];
        System.out.println("type parameter: " +
                variable.isAnnotationPresent(ParameterNote.class));

        RuntimeType boundTag =
                variable.getAnnotatedBounds()[0]
                        .getAnnotation(RuntimeType.class);
        System.out.println("type bound: " + boundTag.value());
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac TypeAnnotationVisibilityDemo.java
java TypeAnnotationVisibilityDemo
```

**Expected stdout, in the exact print order of the program:**

```text
SOURCE via reflection: false
CLASS via reflection: false
RUNTIME type argument: element
field declaration tag: false
return type: return
parameter type: parameter
array level: array
type parameter: true
type bound: bound
```

**Result explanation:**

1. `SOURCE via reflection: false` — the annotation exists only in source and is not stored in the class file.
2. `CLASS via reflection: false` — metadata resides in `.class`, yet Java core reflection does not expose that annotation.
3. `RUNTIME type argument: element` — `@RuntimeType("element")` sits on `String` in `List<String>` and is read via `AnnotatedParameterizedType`.
4. `field declaration tag: false` — the annotation attaches to the generic type argument, not the field declaration; `Field.getAnnotation(...)` queries the wrong position.
5. `return type: return` and `parameter type: parameter` — reflection provides separate APIs for the **annotated types** of method return and parameters.
6. `array level: array` — the annotation sits on the array level; the reflection path is `AnnotatedArrayType`.
7. `type parameter: true` — the annotation with `@Target(TYPE_PARAMETER)` is read via `TypeVariable`.
8. `type bound: bound` — the annotation targeting `TYPE_USE` sits on `Number` in the `extends` clause, queried via `getAnnotatedBounds()`.

**Accurate scope assessment:** The program demonstrates positions where **Java core reflection has corresponding APIs**; it does not attempt to reflect annotations on local variables/casts, where core reflection offers no general API. The lesson does not rely on removed legacy features and requires no external libraries.

## 14. Common Mistakes and How to Avoid Them

### Mistake 1: Not declaring @Retention while thinking the annotation exists at runtime

```java
@Target(ElementType.TYPE_USE)
@interface Tag {}
```

This is an illustrative definition. Default retention is `CLASS`, so `getAnnotation(Tag.class)` at runtime will not return annotations placed on type uses. If reflection needs to read it, add `@Retention(RetentionPolicy.RUNTIME)`.

### Mistake 2: Having @Retention(RUNTIME) without setting the right target

```java
@Target(ElementType.FIELD)
@Retention(RetentionPolicy.RUNTIME)
@interface FieldOnly {}

// WRONG: FIELD does not allow generic type argument positions.
// List<@FieldOnly String> values;
```

This is a commented-out invalid example requiring `import java.lang.annotation.*;`. **Retention does not expand the positions where an annotation is allowed to appear.** To attach to `String` in `List<String>`, the target must allow `TYPE_USE`.

### Mistake 3: Querying Field.getAnnotations instead of AnnotatedType

```java
// Annotation sits at: List<@RuntimeType("element") String>
// Wrong location read: field.getAnnotation(RuntimeType.class)
// Right location read: ((AnnotatedParameterizedType) field.getAnnotatedType())
//                 .getAnnotatedActualTypeArguments()[0]
//                 .getAnnotation(RuntimeType.class)
```

This is an **illustration of query logic** requiring `field` and the annotation to be declared before use. Java does not flatten all type-use annotations into the field declaration's annotation list.

### Mistake 4: Thinking RUNTIME retention means every local variable can be reflected

Java can store type annotations in method-body metadata, yet core reflection has no method listing every annotation on casts or local variables. If tooling needs those positions, use compiler/AST APIs or a bytecode scanner rather than relying on `Field`/`Method.getAnnotations()`.

### Mistake 5: Confusing CLASS with an unstored annotation

`CLASS` means the annotation **is retained** in the binary file, though **absent from core reflection**. When an annotation does not show up via reflection, do not immediately conclude the compiler deleted it; inspect `.class` with an appropriate tool.

### Mistake 6: Thinking an annotation name defines its semantics

`@NonNull`, `@Readonly`, or `@ThreadSafe` in a library derive meaning from the **rules of that library and its tooling**. Java SE does not automatically turn every similarly named annotation into a runtime constraint or a non-null type system. For critical data, validation and tests must still be explicit or handled by a configured framework.

### Mistake 7: Thinking SOURCE annotations cannot be read during compilation

False. Source retention **is not written to the class file**, yet during the active compilation, source tools/processors can read source metadata using the appropriate model API. Disappearance occurs when reusing data **from binary artifacts alone**, not when the parser reads source.

### Mistake 8: Misunderstanding positions in generics, arrays, and type parameters

`List<@Tag String>`, `String @Tag []`, `class Box<@Tag T>`, and `class Box<T extends @Tag Number>` are distinct positions. Pick `TYPE_USE`, `TYPE_PARAMETER`, and the corresponding reflection API based on what you actually want to describe, not merely because the annotation appears "near a type name".

### Mistake 9: Changing a library's retention arbitrarily

Once an annotation is part of a library contract, changing from `RUNTIME` down to `CLASS` or `SOURCE` can break reflection-based frameworks by removing metadata. Changing from `SOURCE` up to `RUNTIME` can alter binary contents and consumer expectations. Evaluate compatibility through builds/tests and downstream tools before changing retention.

## 15. Practical Process to Choose the Right Retention

When defining a type annotation for a project or library, answer in sequence:

1. **Who is the consumer?** Compiler plugin, static analyzer, annotation processor, bytecode tool, or runtime framework?
2. **When does the consumer run?** On source being compiled, dependency class files, class loading, or runtime?
3. **Where does the annotation attach?** Declaration (`FIELD`/`METHOD`/`TYPE`), type use (`TYPE_USE`), type parameter declaration (`TYPE_PARAMETER`), or multiple positions?
4. **Does metadata need to cross the source → class file boundary?** No → `SOURCE` may work. Yes → `CLASS` or `RUNTIME` is required.
5. **Is real Java reflection needed?** Yes → `RUNTIME` and verify that the corresponding API **can read that position**.
6. **If only reading binaries without core reflection?** `CLASS` may suffice, often avoiding keeping metadata for unnecessary reflection targets.
7. **If the annotation expresses a rule?** Which tool enforces it, how is it configured, and at what stage are errors/warnings reported?
8. **Test on both sides:** a compile-time test/processor when needed; a reflection test on compiled classes when needed at runtime; if using `CLASS`, add bytecode inspection.

### Situation-based selection examples

| Need | Typically suitable retention | Reason |
| --- | --- | --- |
| Annotation assisting source analysis within one build | `SOURCE` | Does not need to be stored in artifacts |
| Tool analyzing class files of dependent libraries | `CLASS` | Metadata exists in binaries |
| Runtime framework reading generic type arguments on fields | `RUNTIME` | Uses `AnnotatedParameterizedType` |
| Runtime tool reading method return types | `RUNTIME` | Uses `Method.getAnnotatedReturnType()` |
| Placing an annotation on a local variable and wanting reflection to read it | **Not solved by retention alone** | Core reflection has no matching API |
| Wanting only static non-null checking | Depends on static checker | Choose policy per compiler/checker and library usage |
| Wanting runtime input validation | Retention is not enough | Requires runtime validation logic/framework that can read metadata |

Do not choose a policy simply because the annotation is named `Check`, `Valid`, or `Nonnull`. The name determines neither lifetime nor enforcement behavior.

## 16. Practice Exercises with Guided Answers

**Exercise 1 — Comparing three policies.** Define three annotations targeting `TYPE_USE` with `SOURCE`, `CLASS`, and `RUNTIME`, placed respectively on the three `String` type arguments of `List<String>`. Which policy can appear via core reflection? **Answer:** only `RUNTIME`, when queried at the right position via `AnnotatedParameterizedType`.

**Exercise 2 — Default retention.** If `@interface SourceMark {}` is defined without `@Retention`, what is the default policy? **Answer:** `CLASS`, not `SOURCE` or `RUNTIME`.

**Exercise 3 — Declaration vs. type use.** Given field `List<@Tag String> values` with `Tag` targeting `TYPE_USE` and `RUNTIME` retention, why does `Field.getAnnotation(Tag.class)` fail to find the annotation on the type argument? **Answer:** the field declaration differs from the type argument position; use `field.getAnnotatedType()` and navigate to `getAnnotatedActualTypeArguments()[0]`.

**Exercise 4 — Nested generics.** Given `Map<String,List<@Tag Integer>>`, in what order do you use `AnnotatedParameterizedType` to read `Tag`? **Answer:** `Map` field type → second type argument `List` → first type argument `Integer`.

**Exercise 5 — Annotated bounds.** `class Box<@ParamNote T extends @BoundNote Number>`. Which API reads `ParamNote`? Which API reads `BoundNote`? **Answer:** `TypeVariable.getAnnotation(ParamNote.class)` and `TypeVariable.getAnnotatedBounds()[0].getAnnotation(BoundNote.class)`.

**Exercise 6 — Local variable.** A local type use has `RUNTIME` retention, yet `Method.getAnnotations()` does not see it. Is there a contradiction? **Answer:** no; a method declaration differs from a local variable type use, and core reflection has no API listing every type use in a body.

**Exercise 7 — Annotation processor.** A tool only calls `getElementsAnnotatedWith(TypeTag.class)` and reports no `List<@TypeTag String>` sites. What should be checked? **Answer:** the processor may be skipping type uses inside `TypeMirror`; you must traverse the type/type-argument model with `getAnnotationMirrors()` as appropriate.

**Exercise 8 — Binary dependency.** A library ships only a compiled JAR. A consumer needs to analyze type-use annotations from class files without needing runtime reflection. Which retention should be considered? **Answer:** binary metadata must at least be kept; `CLASS` is typically suitable depending on tooling. `SOURCE` will leave no annotation in the JAR.

## 17. Key Takeaways to Remember

- `@Target` determines **where an annotation may be placed**; `@Retention` determines **until which stage metadata persists**. Two independent properties.
- `SOURCE`: only in source, readable by suitable compiler/source tooling, **not** saved into `.class`.
- `CLASS`: saved into `.class`, **not** visible via Java core reflection; **default** if `@Retention` is absent.
- `RUNTIME`: saved into `.class` and readable via reflection **at positions with supporting APIs**.
- For type-use annotations, use `AnnotatedType` kinds and methods such as `Field.getAnnotatedType()`, `Method.getAnnotatedReturnType()`, `getAnnotatedActualTypeArguments()`, and `TypeVariable.getAnnotatedBounds()`.
- Declaration annotations and type-use annotations do not share the same metadata storage location.
- `@Retention(RUNTIME)` does not automatically create semantics like non-null, does not let reflection inspect every local variable or cast, and does not run validation automatically.
- When designing an annotation for a library, clearly determine the **consumer, usage timing, metadata location, source/binary boundary, and testing strategy**.

### Official documentation

- [Java SE 25 — RetentionPolicy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/RetentionPolicy.html)
- [Java SE 25 — Retention](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html)
- [Java SE 25 — ElementType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/ElementType.html)
- [Java SE 25 — AnnotatedType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedType.html)
- [Java SE 25 — AnnotatedParameterizedType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedParameterizedType.html)
- [Java SE 25 — TypeVariable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/TypeVariable.html)
- [Java Language Specification `9.6.4.2 — Retention](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.4.2)
- [Java Language Specification `9.7.4 — Where Annotations May Appear](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7.4)