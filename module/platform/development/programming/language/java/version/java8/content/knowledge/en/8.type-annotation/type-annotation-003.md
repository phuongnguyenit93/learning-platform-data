# Type Annotations in Generic Arguments, Arrays, and Casts (Java 8 → Modern Java)

## 1. Objectives and Core Mindset

Since Java 8, Java supports **type-use annotations**: placing an annotation on **a use of a data type** rather than attaching an annotation only to a class, method, or field declaration. Three positions that are very easy to confuse yet practically valuable are:

1. **Generic type arguments:** `List<@Label String>`, `Map<String, List<@Label Integer>>`, or bounds in wildcards.
2. **Arrays and each array dimension:** `String @Label []`; with multidimensional arrays, an annotation before each `[]` pair can describe a **different array type level**.
3. **Cast expressions:** `(@Label String) value`, where the annotation applies to the target type of the cast.

These rules remain in the current Java Language Specification and are not legacy syntax. However, the most important point is: **the Java compiler/JVM does not by default infer nullness, security, or validation policies from an arbitrary type annotation**. An annotation is metadata that a static checking tool, annotation processor, library/framework, or reflection code can interpret according to its **own contract**.

After this lesson, you will know how to declare `@Target(ElementType.TYPE_USE)`, place annotations at the right type level, compare `TYPE_USE` and `TYPE_PARAMETER`, use reflection to read metadata retained at runtime, understand the limits of type erasure/casts, and write tests for these positions.

The examples only use features that **still apply on modern vendor-maintained JDKs**. The example code uses original Java 8 syntax and is compatible with that language level; it can be compiled on a newer JDK with `javac --release 8` if the compiler supports it. Running an old JDK 8 is not required.

## 2. Declaring a Valid Annotation for Type Positions

An annotation used at a type-use position must have an appropriate target:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface Label {
    String value();
}
~~~

- `@Target(ElementType.TYPE_USE)` allows the annotation on **type uses**, including generic arguments, array components/dimensions, and cast types.
- `@Retention(RetentionPolicy.RUNTIME)` preserves the annotation so supporting reflection APIs can read metadata at runtime **at positions represented by reflection**. This does not mean every position such as casts/local expressions can be traversed directly by core reflection.
- If only a build tool needs to analyze bytecode without Java reflection, `RetentionPolicy.CLASS` may suffice; if only a source-processing tool needs it, `SOURCE` may be suitable.
- `String value();` is an element of the annotation: `@Label("name")` is shorthand for `@Label(value = "name")`.
- An annotation with `@Target(ElementType.METHOD)` solely for method declarations will **not** be valid when written as `List<@Marker String>`.

**How does `TYPE_USE` differ from `TYPE_PARAMETER`?** `TYPE_PARAMETER` targets the **declaration of a type parameter**, for example:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.TYPE_PARAMETER)
@interface TypeVariableNote {
}

class Holder<@TypeVariableNote T> {
}
~~~

Meanwhile, `List<@Label String>` does not declare a type variable `T` at all: it uses `String` as a **type argument** in a parameterized type. To write an annotation here, `TYPE_USE` is the right target. `TYPE_USE` has broad scope and can apply at type parameter declaration positions under Java's rules; however, `TYPE_PARAMETER` alone is **not sufficient** for all type-use positions.

### Declaration annotations and type annotations are not identical

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.FIELD)
@interface ColumnInfo {
}

@Target(ElementType.TYPE_USE)
@interface TypeNote {
}

// Inside a class:
@ColumnInfo
@TypeNote
String value;
~~~

`@ColumnInfo` attaches to the **declaration of the field**; `@TypeNote` describes the **type use `String`** in the field declaration. Because syntactic positions can overlap, you must look at **`@Target`** to understand what the annotation applies to. `Field.getDeclaredAnnotations()` and `Field.getAnnotatedType()` are not equivalent APIs.

Do not name an annotation `@NonNull` and expect `javac` to forbid null automatically. To enforce nullness at compile time, choose a tool/library with a specific annotation contract and analysis configuration; to check at runtime, use explicit validation/preconditions.

## 3. Type Annotations in Generic Type Arguments

### 3.1. Annotation placement matters

~~~java
import java.util.List;
import java.util.Map;

// With @Label already declared:
List<@Label("element") String> names;

Map<@Label("key") String,
    @Label("value-list") List<@Label("item") Integer>> catalog;
~~~

Structural explanation:

- `@Label("element")` applies to the use of `String` as the type argument of `List`.
- `@Label("key")` applies to `String` as the key type of `Map`.
- `@Label("value-list")` applies to the entire `List<Integer>` type in the value position of `Map`, whereas `@Label("item")` applies specifically to `Integer` in the **inner type argument**.
- The order and position of annotations have meaning: the label on `List<Integer>` differs from the label on `Integer`.

You can visualize the type tree:

~~~text
Map
├── String                        @Label("key")
└── List<Integer>                 @Label("value-list")
    └── Integer                   @Label("item")
~~~

A type annotation describes a **position in the type tree**, not a direct annotation on each element object currently held in the collection. A `List<@Label String>` does not make the JVM walk through the list and validate string contents at runtime.

### 3.2. Wildcard bounds and generic methods

A `TYPE_USE` annotation can also apply to a bound type:

~~~java
import java.util.List;

List<? extends @Label("bound") Number> measurements;
~~~

Here the annotation attaches to `Number`, which is the **upper bound of the wildcard**. It does not turn the wildcard into a new concrete type, does not change variance rules, and does not relax generic type-checking limits.

Example with a generic method:

~~~java
import java.util.List;

static <T> List<@Label("result-item") T> echo(List<T> input) {
    return input;
}
~~~

This is an **illustrative method declaration**, not a standalone Java file. The annotation in `List<@Label T>` attaches to the **type use of T** in the return value, not to the `<T>` declaration site. To attach directly to the type parameter declaration, write `<@TypeVariableNote T>` with an annotation carrying the appropriate target.

### 3.3. Erasure: type annotations do not change default runtime checks

~~~java
List<@Label("a") String> a;
List<@Label("b") String> b;
~~~

Both type arguments above are `String` in the standard generic system. Different labels **do not turn them into two different Java types** under the standard compiler; these annotations are meant for tooling. Java generic **type erasure** still applies; you do not get runtime checking of each element just by writing `@Label`.

You cannot use `instanceof List<@Label String>` as a deep check for generic arguments; a non-reifiable parameterized generic type like `List<String>` cannot be checked that way. If you need to ensure elements satisfy a business constraint, use validation or a configured type-checking tool.

## 4. Annotations on Arrays: Distinguishing Elements and Each Dimension

Arrays are where `TYPE_USE` syntax is easiest to misread. Under JLS `9.7.4` and `10.1`, an annotation can appear **before the element type** or **before the square brackets** of an array dimension:

~~~java
@Label("element") String[] words;
String @Label("array") [] words2;
~~~

The two declarations **do not carry the same metadata position**:

- `@Label("element") String[]`: annotation on `String`, i.e., the **element type**.
- `String @Label("array") []`: annotation on the **array type** denoted by that `[]` pair.

### 4.1. Two-dimensional arrays and traversing from outside to inside

~~~java
@Label("leaf") String @Label("outer") [] @Label("inner") [] matrix;
~~~

Structure:

~~~text
String[][]                            @Label("outer")  (outer array)
└── String[]                         @Label("inner")  (component array)
    └── String                       @Label("leaf")   (element type)
~~~

Remember the rule: with two `[]` pairs, the annotation before the **first pair** is at the outermost array level; the annotation before the **second pair** is at the component array level. The annotation written before `String` describes the element type. Spaces between the type and `[]` also help express the position clearly.

Why care? A nullness or ownership checking tool might want to distinguish **whether the outer array can be null**, **whether the inner arrays can be null**, and **whether elements can be null**. These concrete meanings **are decided by the tool**, not inherently provided by the annotation name alone.

### 4.2. Generic arguments containing an array type

~~~java
import java.util.List;

List<String @Label("array-argument") []> rows;
List<@Label("element") String[]> items;
~~~

The first marks the **array type `String[]`** used as the generic argument; the second marks the **`String` element type** of the array inside the type argument. When reading code, do not lump them together as the same annotation "on List"; they are at two distinct positions in the type tree.

### 4.3. Using array annotations does not allocate data

~~~java
String @Label("array") [] values; // Only declares the variable; no array created yet.
values = new String[] {"A", "B"};
~~~

An annotation does not allocate the array, set new default values, or change lifetime or mutability. The Java language still applies its normal rules regarding `null`, indices, covariance, and `ArrayStoreException`.

## 5. Annotations on the Target Type of a Cast

A type annotation can be placed **inside the parentheses of a cast**:

~~~java
Object raw = "Java";
String name = (@Label("cast-target") String) raw;
System.out.println(name);  // Java
~~~

`@Label("cast-target")` describes the **type use `String` of the cast expression**. Regarding ordinary Java casting:

- The cast is still checked by the compiler/JVM according to **Java type relationships**, not the `"cast-target"` string.
- If `raw` holds an `Integer`, casting to `String` still throws `ClassCastException`.
- If `raw == null`, casting to reference type `String` yields `null`; an annotation whose name suggests nullness **does not automatically turn a cast into a null check**.
- Type annotations at casts can be recorded in classfile metadata when retention allows, for bytecode analysis tools to use. However, core reflection `java.lang.reflect` **has no API to list every cast expression inside a method body** the way `Field.getAnnotatedType()` works for field declarations.

This is a major difference between type annotations **at easily reflected declarations** (fields, method returns/parameters, etc.) and **at expression positions** (casts).

### Note: an "annotated cast" is not a "validated cast"

~~~java
Object source = Integer.valueOf(42);

// Java still throws ClassCastException when executing this statement:
// String text = (@Label("must-be-string") String) source;
~~~

A checker can use the annotation to report an error or warning before execution if properly integrated. Without a checker, `@Label` is only metadata and does not interfere with cast execution.

## 6. Complete Program: Generic Argument, Array, and Cast + Reflection

Create the file **`TypeUseLocationsDemo.java`** with UTF-8 encoding. The example uses no external libraries and has deterministic output; it uses a `Tag` annotation with `RUNTIME` retention to read metadata on fields. The cast still executes under ordinary Java rules.

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedArrayType;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Field;
import java.util.List;
import java.util.Locale;

public class TypeUseLocationsDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    public @interface Tag {
        String value();
    }

    static final class Sample {
        List<@Tag("argument") String> labels;

        @Tag("leaf") String @Tag("outer") [] @Tag("inner") [] grid;
    }

    static String tagOf(AnnotatedType type) {
        Tag tag = type.getAnnotation(Tag.class);
        return tag == null ? "-" : tag.value();
    }

    public static void main(String[] args) throws Exception {
        Field labels = Sample.class.getDeclaredField("labels");
        AnnotatedParameterizedType listType =
            (AnnotatedParameterizedType) labels.getAnnotatedType();

        AnnotatedType argument =
            listType.getAnnotatedActualTypeArguments()[0];
        System.out.println("generic: " + tagOf(argument));

        Field grid = Sample.class.getDeclaredField("grid");
        AnnotatedArrayType outer =
            (AnnotatedArrayType) grid.getAnnotatedType();
        AnnotatedArrayType inner =
            (AnnotatedArrayType) outer.getAnnotatedGenericComponentType();
        AnnotatedType leaf = inner.getAnnotatedGenericComponentType();

        System.out.println("array: "
            + tagOf(outer) + "/" + tagOf(inner) + "/" + tagOf(leaf));

        Object source = "Java";
        String castValue = (@Tag("cast") String) source;
        System.out.println("cast: " + castValue.toUpperCase(Locale.ROOT));

        try {
            Object wrong = Integer.valueOf(42);
            String invalid = (@Tag("cast") String) wrong;
            System.out.println(invalid);
        } catch (ClassCastException expected) {
            System.out.println("cast error: ClassCastException");
        }
    }
}
~~~

Compile with a modern JDK supporting `--release 8`:

~~~text
javac --release 8 -encoding UTF-8 TypeUseLocationsDemo.java
java TypeUseLocationsDemo
~~~

If a project only targets a specific newer JDK level, use `--release <supported_version>` or the project's official build configuration; do not force every new project to target Java 8 bytecode.

**Exact stdout, four lines:**

~~~text
generic: argument
array: outer/inner/leaf
cast: JAVA
cast error: ClassCastException
~~~

**Result breakdown:**

1. Field `labels` has type `List<@Tag("argument") String>`. `Field.getAnnotatedType()` returns an `AnnotatedParameterizedType`; `getAnnotatedActualTypeArguments()[0]` points to the annotated use of `String` and reads `Tag("argument")`.
2. Field `grid` is a two-dimensional array. The outer `AnnotatedArrayType` holds annotation `outer`; stepping once via `getAnnotatedGenericComponentType()` retrieves the inner array holding `inner`; the next step retrieves `String` holding `leaf`.
3. Cast `(@Tag("cast") String) source` succeeds because the actual object is a `String`. `toUpperCase(Locale.ROOT)` produces a stable `"JAVA"` result independent of the runner's locale.
4. `wrong` is an `Integer`, so casting to `String` throws `ClassCastException`. The `@Tag("cast")` annotation creates no exemption or special runtime validation.

**Why can the program read annotations on fields?** Because of `@Retention(RUNTIME)` and because reflection provides `AnnotatedType`, `AnnotatedParameterizedType`, and `AnnotatedArrayType`. This does **not** mean you can use those methods to query annotations of every executed cast expression.

## 7. Reading Metadata Accurately with Reflection

### 7.1. Do not mistakenly use an API that drops type structure

~~~java
// Given Field labels as in the complete example:
java.lang.reflect.Type generic = labels.getGenericType();
java.lang.reflect.AnnotatedType annotated = labels.getAnnotatedType();
~~~

- `getGenericType()` returns a `Type` descriptor, useful for analyzing parameterized types, but it is **not the API that directly returns annotations for each type use**.
- `getAnnotatedType()` returns an `AnnotatedType`, the starting point for reading annotations and descending into the type's components.
- For `List<String>`, cast appropriately to `AnnotatedParameterizedType` and use `getAnnotatedActualTypeArguments()`.
- For arrays, descend level by level via `AnnotatedArrayType.getAnnotatedGenericComponentType()`; an annotation on the outer dimension **does not automatically substitute for** an annotation on the element type.

In general introspection code, do not cast every `AnnotatedType` to `AnnotatedParameterizedType`; check `instanceof` first and handle `AnnotatedArrayType`, `AnnotatedWildcardType`, and `AnnotatedTypeVariable` as appropriate.

### 7.2. Wildcards and type variables require separate branches

When encountering `List<? extends @Tag Number>`, the reflection path goes through `AnnotatedWildcardType`, then to the annotated upper bounds. If an annotation is on the declaration of a generic type parameter, `TypeVariable.getAnnotations()`/`getAnnotatedBounds()` serve a different role from reading an actual type argument on a field or return type.

Do not write a custom parser by splitting the string from `Type.getTypeName()`: the display string cannot replace the metadata tree and `type_path` locations in bytecode.

### 7.3. Retention and accessibility

| Retention | Where does it remain? | Readable by core reflection when the type use is supported? |
| --- | --- | --- |
| `SOURCE` | During source processing | No |
| `CLASS` | Metadata in the classfile | No, normally not exposed by reflection |
| `RUNTIME` | Corresponding runtime metadata | Yes, for positions with appropriate reflection APIs such as annotated field/return/parameter types |

Annotations on expressions such as **casts** can be encoded in classfile annotation structures, yet that **does not mean** calling `Class.getAnnotations()` or `Field.getAnnotations()` will list them. To analyze expression-level metadata, choose an appropriate compiler/bytecode tool (annotation processing, AST tools, the class-file API, or actively maintained bytecode libraries) and test it on your target JDK.

## 8. Annotations and Business Rule Enforcement

A type-use annotation named `@NonNull`, `@ReadOnly`, or `@Sensitive` may have **tool-defined meaning**, but Java SE does not automatically bind these names to null blocking or authorization checks. Three levels must be distinguished:

1. **Valid syntax:** the compiler accepts the annotation position because of `@Target(TYPE_USE)` and language rules.
2. **Metadata exists:** retention determines whether the annotation remains in source/classfile/runtime at the corresponding level.
3. **Rule enforced:** occurs only if you have configured a checker/framework or written validation code that uses the annotation per its contract.

For example, with a custom annotation `@Label("non-null")`, the statement below is still accepted by the standard Java compiler:

~~~java
@Label("non-null") String name = null;
~~~

This does **not** prove the annotation is "useless"; it may be part of a static-analysis system. However, null safety cannot be guaranteed solely by the annotation's name.

If you need a runtime check using built-in APIs:

~~~java
String safeName = java.util.Objects.requireNonNull(name, "name");
~~~

`Objects.requireNonNull` actually throws `NullPointerException` when `name` is null. It is independent of any custom type-use annotation and easy to test. With external checker libraries, follow the exact version, scope, build plugin, and actively maintained rule set; do not treat non-standardized annotation names as if they were a built-in part of Java.

## 9. Common Mistakes in Generics, Arrays, and Casts

### Mistake 1 — Using the wrong `@Target`

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.METHOD)
@interface MethodOnly {
}

// Does not compile:
// java.util.List<@MethodOnly String> wrong;
~~~

`MethodOnly` is restricted to method declarations and cannot attach to a generic argument. Add `ElementType.TYPE_USE` if the annotation is truly designed for type positions and fits the contract.

### Mistake 2 — Confusing `@Label String[]` with `String @Label []`

~~~java
@Label("element") String[] a;
String @Label("array") [] b;
~~~

Both may compile, but the annotations target **two different type-use positions**. If a library/checker expects the annotation at the array reference level, writing it before `String` instead of before `[]` can make the checker interpret it differently. Test placement via reflection as in Section 6, rather than merely checking that some annotation exists.

### Mistake 3 — Using Field's `getDeclaredAnnotations()` to read nested type-uses

~~~java
// For field List<@Tag String>:
java.lang.annotation.Annotation[] declared =
    Sample.class.getDeclaredField("labels").getDeclaredAnnotations();
~~~

This method returns **declaration annotations on the field**, not all annotations nested on `String` inside `List`. Use `getAnnotatedType()` and traverse `AnnotatedParameterizedType`.

### Mistake 4 — Assuming a cast annotation prevents ClassCastException

~~~java
Object value = Integer.valueOf(10);
// String s = (@Label("string") String) value; // Runtime ClassCastException.
~~~

Annotations do not convert an object to `String` and do not disable JVM cast rules. If data conversion is needed, use proper conversion APIs or type validation.

### Mistake 5 — Thinking type-use annotations change type erasure

The two expressions `List<@Label("one") String>` and `List<@Label("two") String>` do not create two different runtime classes. Annotation metadata and generic types are two separate aspects. Runtime element-type checks inside collections must be designed explicitly if actually needed.

### Mistake 6 — Expecting to see cast/local annotations via Field reflection

Only declarations and paths represented by the reflection API can be read directly that way. Casts belong to expressions inside method bodies: they require compiler/bytecode analysis tools, not `Field.getAnnotatedType()`.

### Mistake 7 — Reading array levels incorrectly

With `String @A [] @B []`, `@A` attaches to the outer array and `@B` attaches to the component array. If reflection code only calls `getAnnotation(A.class)` on the leaf component type, the result can be null even though the annotation was properly stored on the outer dimension.

### Mistake 8 — Equating type-use annotations with validation being "enabled"

A project may contain hundreds of `@NonNull` annotations while the static checker is not even running in CI. In that case, the annotations only carry metadata/documentation and provide no safety guarantee. Define and test the *tooling* as well, not just syntax checks.

## 10. Testing Annotations at Each Position in CI

A minimal test suite for a custom type-use annotation library should include:

| Check | Evidence |
| --- | --- |
| Type argument compilation | `List<@Tag String>`, nested generic arguments, and wildcard bounds all compile |
| Array level compilation | `@Tag String @Tag [] @Tag [][]` parses properly at each level |
| Cast compilation | `(@Tag String) raw` compiles and preserves `ClassCastException` rules |
| Negative compile test | An annotation lacking `TYPE_USE` is rejected by the compiler at a type-use |
| Runtime reflection test | `getAnnotatedActualTypeArguments()` and `getAnnotatedGenericComponentType()` return the right tags |
| Retention test | `RUNTIME` is readable; `SOURCE`/`CLASS` are not misused via core reflection |
| Tooling test | The checker is genuinely enabled, inspects the right type path, and fails the build on violations |
| Runtime behavior test | Null/cast/array still follow Java rules when annotations have no additional checker |

**Good practice:** Across experimental compilers or different checker versions, test **both expected successes and expected failures**. Do not rely on exact error message phrasing (which can vary by locale/JDK); instead verify the exit code and key diagnostics.

If an application uses code generation, serialization, or bytecode transformation, add integration tests to confirm whether those tools **preserve or interpret annotations on generic arguments and array dimensions** properly. Do not implicitly assume every library serializes `AnnotatedType` the same way.

### Code review checklist

- [ ] Annotation is declared with the right `@Target`, retention, and semantically documented meaning.
- [ ] Type arguments are in the right position, including nested generics/wildcards where relevant.
- [ ] Placing an annotation before `String` vs. before `[]` is an **intentional** choice, not a shift caused by a style formatter.
- [ ] Cast annotations are not mistaken for runtime validation.
- [ ] Reflection code uses the right `AnnotatedType` subtype and does not miss array levels.
- [ ] Null prevention / security checking behavior has explicit tests and enforcement tooling, not just annotation names.
- [ ] Runtime/toolchain is actively maintained; target Java version is verified with real builds and tests.
- [ ] Negative tests are clearly separated from runnable programs so they do not break the main build.

## 11. Practice Exercises and Guided Answers

**Exercise 1 — Generic argument:** Define `@Tag` as in Section 6 and declare `List<@Tag("name") String> names;`. Use reflection to obtain the annotated actual type argument and print `name`. Explain why `Field.getDeclaredAnnotations()` does not return that nested annotation.

**Exercise 2 — Nested generic:** Declare `Map<String, List<@Tag("count") Integer>> data;`. Draw the type tree and trace the reflection path to `Integer`. Answer: go through the outer `AnnotatedParameterizedType` of `Map`, take argument 1 which is `List<Integer>`, then call `getAnnotatedActualTypeArguments()[0]` on the nested parameterized type to obtain `Tag("count")`.

**Exercise 3 — One-dimensional array:** Compare `@Tag("element") String[]` and `String @Tag("array") []`. Use `AnnotatedArrayType` to inspect annotations at the root and component. Answer: label `array` is on the root array; `element` is on the `String` component.

**Exercise 4 — Two-dimensional array:** Create `@Tag("leaf") String @Tag("first") [] @Tag("second") [] matrix;`. Traverse from outer to leaf; expect `first/second/leaf`. State why these are not three different field annotations.

**Exercise 5 — Cast:** With `Object source = "ok"`, perform `(@Tag("cast") String) source`; then change `source` to `Integer.valueOf(1)`. Predict that the latter case still throws `ClassCastException`.

**Exercise 6 — Wrong target:** Define an annotation with only `@Target(METHOD)` and place it in `List<@YourAnnotation String>`. Expect the compiler to reject it; fix it using `TYPE_USE` where appropriate.

**Exercise 7 — Retention:** Change `@Tag` from `RUNTIME` to `CLASS` and rerun the reflection test. Observe that metadata is no longer returned by `AnnotatedType.getAnnotation(Tag.class)`; explain why the classfile can still contain metadata for other tools.

**Exercise 8 — Nullness contract:** Write `@Tag("nonnull") String value = null;` and observe that the standard compiler reports no error for that label alone. Add `Objects.requireNonNull` or a configured checker; describe the new valid evidence.

**Exercise 9 — Reflection utility:** Write a helper `String show(AnnotatedType type)` that reads `@Tag` when present, then write a visitor handling `AnnotatedArrayType` and `AnnotatedParameterizedType`. Use data from the program in Section 6 and verify stable output strings.

**Exercise 10 — Library review:** You plan to publish an annotation for generic arguments in an API. Build a matrix covering target/retention/tooling/backward compatibility and identify who is responsible for enforcing semantics, at source or runtime.

**Success criteria:** You write the syntax correctly for all three positions; distinguish element type annotations from array dimensions and type arguments from type parameter declarations; explain why annotations do not self-enforce validation; read metadata accurately via reflection; and run `TypeUseLocationsDemo.java` with its four lines of stdout.

## 12. Official Documentation Applicable to Modern JDKs

- **JLS Java SE 27, `9.7.4 — Where Annotations May Appear:** https://docs.oracle.com/javase/specs/jls/se27/html/jls-9.html#jls-9.7.4
- **JLS Java SE 27, `4.11 — Where Types Are Used:** https://docs.oracle.com/javase/specs/jls/se27/html/jls-4.html#jls-4.11
- **JLS Java SE 27, `10.1 — Array Types:** https://docs.oracle.com/javase/specs/jls/se27/html/jls-10.html#jls-10.1
- **JLS Java SE 27, `15.16 — Cast Expressions:** https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html#jls-15.16
- **Java SE 27, java.lang.reflect AnnotatedType/AnnotatedArrayType/AnnotatedParameterizedType:** https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/package-summary.html
- **Java SE specifications index:** https://docs.oracle.com/javase/specs/

Java SE 27 documentation is referenced to verify current language rules and APIs; the `TYPE_USE` and `AnnotatedType` syntax examples have been supported since Java 8. Even when checking code for Java 8 compatibility, when building new applications use a JDK version and analysis tools that **still receive security updates** as required by your project.

**Remember:** `List<@Tag String>`, `String @Tag []`, and `(@Tag String) source` all attach annotations to **type uses**, but in three very different structural positions. Place annotations at the right position, configure a tool to interpret them, and verify runtime/compile-time behavior with tests instead of assuming annotations automatically alter Java behavior.