# TYPE_USE and TYPE_PARAMETER in Java Type Annotations

## Learning Objectives

Since Java 8, the annotation system supports **type annotations**: annotations can be placed not only on class, method, or variable declarations, but also on **positions where a type is used**. The two most important constants of the `java.lang.annotation.ElementType` enum when studying this topic are **`TYPE_USE`** and **`TYPE_PARAMETER`**. Both remain standard features of modern Java.

After this lesson, you will be able to:

- Distinguish a **type parameter declaration** from a **type use**.
- Write `@Target(ElementType.TYPE_PARAMETER)` and `@Target(ElementType.TYPE_USE)` accurately, and understand when to combine them.
- Annotate types in generic type arguments, return types, method parameter types, arrays, wildcards, bounds, casts, and other valid positions.
- Understand how `@Retention` affects annotation storage and reading via reflection.
- Use `TypeVariable`, `AnnotatedType`, `AnnotatedParameterizedType`, `getAnnotatedBounds()`, and the corresponding reflection APIs.
- Recognize the difference between **type metadata** and a **behavioral contract actually checked by tooling**.
- Avoid common mistakes involving `@Target`, imports, Java generics, nullability, and confusing declaration annotations with type-use annotations.

**Key takeaway:** The Java compiler checks whether an annotation appears at a **position allowed by `@Target`**. However, merely writing an annotation named `@NonNull` or `@Positive` **does not automatically make `javac` check every null or negative value**. To enforce business or advanced type rules, you need tooling or analysis code that actually understands that annotation.

## 1. Review of Annotations and the @Target Meta-Annotation

An annotation in Java is metadata attached to a part of a program. You declare an annotation type with `@interface` and can control where it is allowed to be used:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.TYPE_PARAMETER)
@interface ParameterMarker {
}
~~~

`@Target` is a **meta-annotation**: an annotation applied to **another annotation type itself**. Its value specifies the syntactic positions where `@ParameterMarker` is permitted to appear.

`ElementType` has many constants such as `TYPE`, `METHOD`, `FIELD`, `PARAMETER`, `LOCAL_VARIABLE`, `ANNOTATION_TYPE`, `CONSTRUCTOR`, `TYPE_USE`, `TYPE_PARAMETER`, and more. They do not mean the same thing. Specifically:

- `TYPE` refers to a **declaration** of a class/interface/enum/record or corresponding type declaration.
- `PARAMETER` refers to a **value parameter declaration** of a method/constructor, such as `String name` in `void send(String name)`.
- `TYPE_PARAMETER` refers to a **generic type parameter declaration** such as `<T>`, `<E>`, `<K,V>`.
- `TYPE_USE` refers to a **type use position**, such as the `String` element in `List<String>` or the `String` return type of a method.

Do not infer that `ElementType.PARAMETER` and `ElementType.TYPE_PARAMETER` are two names for the same position. **A value parameter** and **a generic type parameter** are two different concepts.

## 2. TYPE_PARAMETER: Marking a Type Parameter *Declaration*

Example:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.TYPE_PARAMETER)
@interface TypeParameterInfo {
    String value();
}

class Repository<@TypeParameterInfo("record-type") T> {
    private T current;

    T get() {
        return current;
    }
}
~~~

`@TypeParameterInfo` appears at the **declaration of `T`** in `Repository<...>`. It does **not** mark the concrete data type passed for `T` later.

When creating:

~~~java
Repository<String> names = new Repository<>();
Repository<Integer> ids = new Repository<>();
~~~

the type arguments `String` and `Integer` are **type use positions**. An annotation whose target is only `TYPE_PARAMETER` cannot be arbitrarily placed on them.

The following snippet is an **intentional compile-time error**:

~~~java
// Invalid because @TypeParameterInfo only targets TYPE_PARAMETER:
// Repository<@TypeParameterInfo("string") String> bad;
~~~

### TYPE_PARAMETER also applies to generic methods

~~~java
class Algorithms {
    static <@TypeParameterInfo("element") T> T identity(T value) {
        return value;
    }
}
~~~

`<T>` declares the type parameter of the `identity` method itself, so it matches `TYPE_PARAMETER`. This is a **declaration**, not the type argument assigned to `T` in a call such as `Algorithms.<String>identity("hi")`.

**Practical meaning:** metadata on a type parameter declaration can express intent or convention constraints about an API's **type parameter**. It does not turn a generic type into a runtime-reified generic: `Repository<String>` and `Repository<Integer>` still follow Java's **type erasure**.

## 3. TYPE_USE: Marking a Type *Use* Position

Example definition:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.TYPE_USE)
@interface UseInfo {
    String value();
}
~~~

`@UseInfo` can appear wherever a type is **used** in contexts permitted by the language:

~~~java
java.util.List<@UseInfo("element") String> names;

@UseInfo("return") String getName() {
    return "Java";
}

void print(@UseInfo("parameter-type") String text) {
    System.out.println(text);
}
~~~

The examples above **must be placed inside an appropriate class or interface**, not as a standalone Java file. The keyword `TYPE_USE` does not say the annotation "is for every variable declaration"; rather, it says it marks the **type** written at that position.

### Common TYPE_USE positions

| Position | Example | What the annotation attaches to |
| --- | --- | --- |
| Generic element type | `List<@UseInfo("element") String>` | The `String` type used as a type argument |
| Return type | `@UseInfo("return") String read()` | The `String` type of the result |
| Value parameter type | `void save(@UseInfo("value") String s)` | The `String` type of `s` |
| Field type | `@UseInfo("field-type") String name;` | The type of the field |
| Type parameter bound | `<T extends @UseInfo("bound") Number>` | The `Number` type used as a bound |
| Type in a cast | `(@UseInfo("cast") String) value` | The target type of the cast |
| Type in `throws` | `throws @UseInfo("exception") IOException` | The declared exception type |
| Array dimension | `String @UseInfo("array") [] names` | The array type at the marked dimension |
| Wildcard/bound | `List<? extends @UseInfo("upper") Number>` | The bound type of the wildcard |
| Type created by `new` | `new @UseInfo("created") StringBuilder()` | The type used in the object creation expression |

These are **syntactic examples** in an appropriate Java context; some forms may require a valid enclosing method/block to form a complete program. Annotations do not replace built-in type checking: `String` must still be used where `String` is accepted, and `IOException` must still follow checked-exception rules.

### Annotation placement in arrays matters

Consider:

~~~java
@UseInfo("component") String[] first;

String @UseInfo("array") [] second;
~~~

The two annotations do not represent the same structural position:

- `@UseInfo("component") String[]` annotates the **element type `String`**.
- `String @UseInfo("array") []` annotates the **array type at the marked dimension**.

For multidimensional arrays, where an annotation is placed around each `[]` determines which level of the array type is marked. If a tool analyzing type-use annotations needs accurate information, it must inspect the **annotated type structure**, rather than just reading a character string and ignoring the position of `[]`.

## 4. How Do TYPE_PARAMETER and TYPE_USE Differ?

Direct comparison:

| Criterion | `TYPE_PARAMETER` | `TYPE_USE` |
| --- | --- | --- |
| Primary target | Type parameter declaration (`T`) | Type use position |
| Basic example | `class Box<@Mark T>` | `List<@Mark String>` |
| Generic method | `<@Mark T> T get()` | `@Mark String get()` or argument type |
| Type argument `String` in `Box<String>` | No | Yes |
| Bound `Number` of `T extends Number` | Not a separate `TYPE_PARAMETER` target | Yes |
| Typical reflection | `TypeVariable.getAnnotation(...)` | `AnnotatedType` and its subtypes |
| Checks nullability automatically? | No | No |
| Status in current Java | Still supported | Still supported |

A subtle point in the JLS: **`TYPE_USE` also covers contexts related to type parameter declarations**. Thus an annotation targeting `TYPE_USE` can be used at a type parameter declaration position under the corresponding rules; `TYPE_PARAMETER` is the way to express a **specialized target** when the annotation is intended solely for type parameter declarations.

Do not conclude that `TYPE_PARAMETER` automatically allows placing an annotation on `List<@Mark String>` — that position requires `TYPE_USE`.

### Definition allowing both targets

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target({
    ElementType.TYPE_USE,
    ElementType.TYPE_PARAMETER
})
@interface TypeMark {
    String value() default "";
}
~~~

Using one annotation name across multiple kinds of positions can be convenient when a tool understands both **generic declarations** and **type uses**. However, simply adding both values to `@Target` **does not define any validation algorithm**. Whether the annotation's semantics are identical across every position is the responsibility of the specification/tool consuming that annotation.

## 5. Contrast Example: Type Parameter and Type Argument in the Same Program

Suppose we define:

~~~java
@Target(ElementType.TYPE_PARAMETER)
@interface GenericTag {
}

@Target(ElementType.TYPE_USE)
@interface UseTag {
}
~~~

Then:

~~~java
class Box<@GenericTag T> {
    java.util.List<@UseTag String> labels;
}
~~~

`@GenericTag` marks **`T` at the declaration** of `Box`. `@UseTag` marks **`String` at the actual type argument** of `List`. On the same generic type, choosing the target matters greatly:

~~~java
// Invalid: GenericTag cannot target a type argument.
// Box<@GenericTag String> wrong;
~~~

A class can use both forms because they serve different metadata needs. The actual type of `labels` remains `List<String>`; the marker does not turn it into a new collection kind inherently understood by Java generics.

## 6. @Retention: Does the Annotation Persist at Runtime?

`@Target` says **where it may be placed**; `@Retention` says **how long metadata is kept**:

| Retention | Characteristics | Readable via standard reflection at runtime? |
| --- | --- | --- |
| `RetentionPolicy.SOURCE` | Annotation needed only in source, not kept in the class file | No |
| `RetentionPolicy.CLASS` | Written into the class file, but not required to be available via runtime reflection | No, via standard reflection APIs |
| `RetentionPolicy.RUNTIME` | Metadata is retained and accessible via reflection through the appropriate APIs | Yes, if queried at the right position |

If you **do not** declare `@Retention`, the default is **`RetentionPolicy.CLASS`**, **not** `RUNTIME` or `SOURCE`.

Example:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface RuntimeTypeTag {
    String value();
}
~~~

Note: `RUNTIME` only allows metadata to be **present and read through the appropriate API**. It does not make a program run validation by itself, nor is there any mechanism forcing an arbitrary library to interpret the meaning of `RuntimeTypeTag`.

### When to choose which retention?

- If it only serves source analysis or a compile-time tool, you can choose `SOURCE` when the tool does not need the class file.
- A bytecode/class-file processing tool can leverage `CLASS` in suitable contexts.
- If **directly reading the annotation via Java reflection at runtime**, you need `RUNTIME` and the appropriate reflection APIs.

Do not choose `RUNTIME` out of habit: this decision belongs to the contract between the **annotation definer**, the **annotation consumer**, and where metadata must reside.

## 7. Reflection: Reading TYPE_PARAMETER Differs from TYPE_USE

Java reflection provides several distinct APIs:

- `Class.getTypeParameters()`, `Method.getTypeParameters()`, and `Constructor.getTypeParameters()` return **`TypeVariable<?>`** objects describing the **declaration** of type parameters.
- `TypeVariable` implements `AnnotatedElement`, so `getAnnotation(...)` / `getAnnotations()` can return annotations **directly on the type parameter declaration** when retention allows.
- `TypeVariable.getAnnotatedBounds()` returns **`AnnotatedType`** objects describing the **bound types** — those are type-use positions, not the `T` declaration itself.
- `Field.getAnnotatedType()` reads the **declared type of a field**, including available type-use annotations.
- `Method.getAnnotatedReturnType()` reads the **annotated return type**; `Method.getAnnotatedParameterTypes()` reads the types of parameters.
- For a generic type like `List<@Tag String>`, `AnnotatedParameterizedType.getAnnotatedActualTypeArguments()` drills down to the **annotation of the `String` type argument**.
- For arrays or wildcards, there are `AnnotatedArrayType` and `AnnotatedWildcardType` subtypes to traverse nested structures.

Do not confuse:

~~~java
field.getAnnotation(RuntimeTypeTag.class);
~~~

with:

~~~java
field.getAnnotatedType().getAnnotation(RuntimeTypeTag.class);
~~~

If `RuntimeTypeTag` targets **only `TYPE_USE`**, metadata on the **field's type** is queried via `getAnnotatedType()`, rather than automatically residing in the **declaration annotations** of the field itself.

Similarly:

~~~java
method.getParameterAnnotations();
~~~

is used for declaration annotations on **value parameters**; when you want to inspect annotations on the **type of a parameter**, use:

~~~java
method.getAnnotatedParameterTypes();
~~~

The two sets of information should not be equated merely because source code places an annotation next to the type name.

## 8. Standalone Java 17+ Program: TYPE_PARAMETER, TYPE_USE, and Reflection

Create the file **`TypeUseAndParameterDemo.java`** with the following full content:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.TypeVariable;
import java.util.List;

public class TypeUseAndParameterDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_PARAMETER)
    @interface ParameterMark {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @interface UseMark {
        String value();
    }

    static class Box<
            @ParameterMark("declaration") T
                    extends @UseMark("number-bound") Number> {

        List<@UseMark("string-element") String> labels =
                List.of("Java");

        @UseMark("return-value")
        String decorate(@UseMark("input-value") String input) {
            return "<" + input + ">";
        }
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {

        TypeVariable<?> variable =
                Box.class.getTypeParameters()[0];

        System.out.println("type-parameter=" + variable.getName());

        ParameterMark declared =
                variable.getAnnotation(ParameterMark.class);
        System.out.println("parameter-annotation=" + declared.value());

        AnnotatedType bound = variable.getAnnotatedBounds()[0];
        UseMark boundMark = bound.getAnnotation(UseMark.class);
        System.out.println("bound-annotation=" + boundMark.value());

        Field labelsField = Box.class.getDeclaredField("labels");
        AnnotatedParameterizedType fieldType =
                (AnnotatedParameterizedType)
                        labelsField.getAnnotatedType();

        AnnotatedType elementType =
                fieldType.getAnnotatedActualTypeArguments()[0];

        UseMark elementMark =
                elementType.getAnnotation(UseMark.class);
        System.out.println("element-annotation=" + elementMark.value());

        Method method =
                Box.class.getDeclaredMethod("decorate", String.class);

        UseMark resultMark =
                method.getAnnotatedReturnType()
                        .getAnnotation(UseMark.class);

        UseMark inputMark =
                method.getAnnotatedParameterTypes()[0]
                        .getAnnotation(UseMark.class);

        System.out.println("return-annotation=" + resultMark.value());
        System.out.println("input-annotation=" + inputMark.value());

        Box<Integer> box = new Box<>();
        System.out.println("result=" + box.decorate("Java"));
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac --release 17 TypeUseAndParameterDemo.java
java TypeUseAndParameterDemo
~~~

**Expected exact stdout:**

~~~text
type-parameter=T
parameter-annotation=declaration
bound-annotation=number-bound
element-annotation=string-element
return-annotation=return-value
input-annotation=input-value
result=<Java>
~~~

### Why does each line appear?

1. `Box` declares a type variable named `T`; `variable.getName()` returns `"T"`.
2. `@ParameterMark("declaration")` is placed on the **declaration of `T`**, so `TypeVariable.getAnnotation(ParameterMark.class)` returns that annotation.
3. `@UseMark("number-bound")` is placed on the **bound type `Number`**, so `getAnnotatedBounds()[0]` finds the exact type-use annotation.
4. `List<@UseMark("string-element") String>` contains the annotation on the **type argument**. You must go from `Field.getAnnotatedType()` through `AnnotatedParameterizedType` and take the first annotated argument.
5. `@UseMark("return-value") String` is an **annotated return type**; `getAnnotatedReturnType()` provides that data.
6. `@UseMark("input-value") String` is an **annotated parameter type**; `getAnnotatedParameterTypes()[0]` retrieves the exact position.
7. `box.decorate("Java")` still executes as a normal Java method; the `"<Java>"` result comes from the **code inside the method**, not from the marker annotation altering the data itself.

**Why is `RUNTIME` needed?** If the two annotations only had the default `CLASS` retention, the `getAnnotation(...)` calls in this program would not retrieve the markers via standard runtime reflection, yielding `null` and potentially throwing a `NullPointerException` when calling `value()`.

**Why is `List.of` used?** That is simply a way to create an example list; `List.of` was introduced in Java 9. If compiling at the Java 8 level, replace it with a compatible collection factory. `TYPE_USE` and `TYPE_PARAMETER` themselves are features from Java 8, though they do not require running on an old Java 8 runtime.

## 9. One Annotation for Both TYPE_USE and TYPE_PARAMETER

If you want one annotation usable on both type parameter declarations and type uses, you can explicitly declare both targets:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target({
        ElementType.TYPE_USE,
        ElementType.TYPE_PARAMETER
})
@interface Label {
    String value();
}
~~~

A generic class can then use it as:

~~~java
class Container<@Label("formal-T") T> {
    java.util.List<@Label("actual-String") String> labels;
}
~~~

- `"formal-T"` marks the **declaration of `T`**.
- `"actual-String"` marks the **`String` type used as a type argument**.

This is **illustrative code** requiring valid imports and class scope. Depending on the tool's goal, it may be better to define **two distinct annotations** so the two meanings are not conflated. Combining targets is beneficial when both positions genuinely share the same metadata contract.

## 10. TYPE_USE in Generics and Wildcards

Type annotations are often most meaningful when attached to **a smaller piece inside a generic type**, not just on the outer collection name.

Example:

~~~java
java.util.Map<
        @UseInfo("key") String,
        java.util.List<@UseInfo("value") Integer>
> index;
~~~

Here:

- `@UseInfo("key")` marks the **key type `String`**.
- `@UseInfo("value")` marks the **element type `Integer`** of the list in the value position.
- The annotation does not automatically restrict keys to non-empty strings or values to positive numbers — that must be a rule defined by a tool/contract.

With wildcards:

~~~java
java.util.List<? extends @UseInfo("bound") Number> source;
~~~

`@UseInfo("bound")` is placed on the **upper-bound type `Number`**. Reflection can use `AnnotatedWildcardType.getAnnotatedUpperBounds()` when querying the wildcard/bound structure.

### Type argument vs. type parameter

~~~java
class Holder<T> {
}

// Declaration T is a type parameter.
// In Holder<@UseInfo String>, String is a type argument.
Holder<@UseInfo("argument") String> holder;
~~~

If an annotation only targets `TYPE_PARAMETER`, it cannot be carried over to the `String` position; to mark a type argument, `TYPE_USE` is required.

## 11. TYPE_USE on Array Types: Placement Determines Structure

Example in a class:

~~~java
@UseInfo("component") String[] names;

String @UseInfo("array") [] otherNames;

String @UseInfo("outer-array") []
       @UseInfo("inner-array") [] matrix;
~~~

Explanation:

- `names` marks the **component type `String`**.
- `otherNames` marks the **array type**.
- `matrix` has two dimensions, each of which can carry distinct metadata.

When reading via reflection, `AnnotatedArrayType` provides `getAnnotatedGenericComponentType()` to step into the component type. For multidimensional arrays, placing annotations at each level can carry different domain meanings, such as constraints on each row or on each element; the compiler does not interpret those meanings on its own.

## 12. TYPE_USE on Casts and extends/implements

Type-use annotations also appear in positions outside field declarations:

~~~java
Object raw = "Java";

String text = (@UseInfo("cast-type") String) raw;
~~~

The annotation marks the **target type of the cast**. The compiler still checks whether the cast is valid under Java rules; the annotation does not turn an invalid cast into a valid one.

In inheritance declarations:

~~~java
interface Named {
    String name();
}

class Person implements @UseInfo("contract") Named {
    public String name() {
        return "Lan";
    }
}
~~~

`@UseInfo("contract")` marks the **interface type `Named` used in `implements`**, not a declaration annotation on the `Person` class itself. Java provides the `Class.getAnnotatedInterfaces()` API to query type uses in the superinterfaces list when retention is `RUNTIME`.

**Do not confuse:** `@Target(ElementType.TYPE)` applies to class/interface declarations; to annotate a **type in `extends`/`implements`**, you need `TYPE_USE`.

## 13. TYPE_PARAMETER Is Not a Regular Method Parameter Type

Consider two distinct declarations:

~~~java
@Target(ElementType.PARAMETER)
@interface ValueParameterTag {
}

@Target(ElementType.TYPE_PARAMETER)
@interface GenericParameterTag {
}
~~~

Usage:

~~~java
class Examples {
    static <@GenericParameterTag T> void consume(
            @ValueParameterTag T value) {
    }
}
~~~

- `@GenericParameterTag` stands at the **declaration of type parameter `T`**.
- `@ValueParameterTag` stands at the **declaration of formal value parameter `value`**.

If you want to annotate the **type** `T` of `value` rather than the parameter declaration itself, use an annotation targeting `TYPE_USE` at the corresponding type position.

This point often causes confusion when frameworks process annotations on parameter declarations while type-system analysis tools process annotations **on the parameter's data type**. The two pieces of data can be stored and read through different reflection APIs.

## 14. Does Java Automatically Check @NonNull or @Positive?

Suppose you write on your own:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.TYPE_USE)
@interface NonNull {
}
~~~

And then:

~~~java
@NonNull String value = null;
~~~

**In Java SE, defining a marker named `NonNull` yourself does not automatically cause the line above to fail compilation.** `@Target` only allows the annotation in type-use positions. For the annotation to actually describe and check non-nullness, you also need a **contract and tooling** capable of understanding that annotation, such as an appropriate static analysis/type-checking tool, or explicitly written runtime checks.

### Distinguishing three layers of responsibility

| Mechanism | What does it guarantee? |
| --- | --- |
| `@Target(TYPE_USE/TYPE_PARAMETER)` | Which syntactic positions the annotation can appear in |
| `@Retention(SOURCE/CLASS/RUNTIME)` | Until which phase the metadata is retained |
| Checker/processor/framework/runtime logic | Whether the domain-specific meaning of the annotation is checked or interpreted |

An annotation named `@Positive` does not automatically forbid negative numbers. An annotation `@NonNull` does not automatically block `null`. Even an annotation with `RUNTIME` retention is just metadata until an application or tool actually reads and applies the rule.

### Do not assume every library shares the same @NonNull

There are many different nullness annotation ecosystems/standards and analysis tools. When a project uses a specific library, check:

- Does the library's annotation target `TYPE_USE` or `PARAMETER`/`FIELD`?
- What is its retention?
- Which build tool, IDE, or static checker actually processes it?
- Does it mark the **reference value**, **type argument**, **collection element**, or another contract?
- Is an annotation from one package understood with the same meaning by a different checker?

Do not assign standard semantics to an annotation name solely from its spelling. A framework that only analyzes declaration annotations may not automatically read every annotated generic type position, and vice versa.

## 15. Type Erasure and Reflection: Limits to Remember

Generic type information and type annotations are different concepts:

- Java generics primarily use **type erasure**: at runtime, the JVM does not create a separate `Class` for `List<String>` and `List<Integer>`.
- Runtime reflection can still read **certain generic signatures and type-use annotation metadata at declared positions** when the class file contains them and the API provides the necessary structure.
- By default, you cannot inspect an `new ArrayList<String>()` object to deduce the exact **`String` type argument from the object at runtime**.
- With a `Field labels` declared as `List<@Mark String>`, reflection obtains information from the **field's declaration**, not by inspecting what elements it holds at runtime.
- `@Retention(RUNTIME)` does not make generics reified; it only retains annotation metadata for the corresponding context.

If you need to store or verify type information at runtime, design APIs that pass `Class<T>`, a type token, or an appropriate schema representation **when truly needed**, rather than expecting `TYPE_USE` to retain every type argument for every object.

## 16. Common Mistakes

1. **Using `TYPE_PARAMETER` for `List<@Mark String>`.** That is a type argument and requires `TYPE_USE`.
2. **Confusing `PARAMETER` with `TYPE_PARAMETER`.** `PARAMETER` is a formal value parameter; `TYPE_PARAMETER` is a `<T>` declaration.
3. **Confusing `TYPE` with `TYPE_USE`.** `TYPE` does not automatically allow annotating every type use.
4. **Omitting `@Retention(RUNTIME)` and trying to use reflection.** The default retention is `CLASS`.
5. **Reading annotations on the field declaration instead of the annotated field type.** For `TYPE_USE`, inspect `field.getAnnotatedType()`.
6. **Inspecting only raw `ParameterizedType` and skipping `AnnotatedParameterizedType`.** To read annotations on `List<@Mark String>`, you must step into the annotated type argument.
7. **Forgetting that bounds have their own annotations.** `<T extends @Mark Number>` marks `Number`, not the `T` declaration.
8. **Assuming an annotation named `NonNull` makes the Java SE compiler check null.** That is false without a mechanism that understands the annotation.
9. **Assuming `RUNTIME` performs automatic validation.** It only enables retaining and accessing metadata at runtime.
10. **Thinking an annotation changes the generic type.** `List<@Mark String>` under baseline Java generics is still `List<String>`; interpreting the marker belongs to a checker system if one exists.
11. **Placing annotations in the wrong place for array dimensions.** `@Mark String[]` and `String @Mark []` annotate two different structural positions.
12. **Overlooking the baseline API.** `TYPE_USE`/`TYPE_PARAMETER` date from Java 8, whereas `List.of` in the JDK 17 example dates from Java 9.
13. **Relying on an outdated, unmaintained annotation library.** Use annotations and checkers that are actively maintained by the project, well-documented in semantics, and suited to the target compiler/JDK.
14. **Not testing reflection.** If a runtime program depends on annotation metadata, add tests verifying that the annotation still exists after compilation/packaging and is queried via the correct annotated type path.

## 17. Practice Exercises

**Exercise 1 — Identifying targets.** Given `class Box<T>`, distinguish `T` in the declaration of `Box` from `String` in `Box<String>`. Which annotation requires `TYPE_PARAMETER` and which requires `TYPE_USE` if targeting each position specifically?

**Exercise 2 — Type parameter of a generic method.** Write an annotation targeting `TYPE_PARAMETER`, place it in `static <@Marker T> T identity(T x)`, and explain why that marker cannot be used in `List<@Marker String>`.

**Exercise 3 — Type argument of a nested generic.** Given `Map<String,List<Integer>>`, use an annotation targeting `TYPE_USE` to mark `String` and `Integer` separately. Show the path through `AnnotatedParameterizedType` to read the annotation on the nested `Integer`.

**Exercise 4 — Retention.** Change `@Retention(RUNTIME)` in the `TypeUseAndParameterDemo` example to `@Retention(CLASS)`. Predict the outcome when invoking reflection and explain why you cannot proceed to call `value()` on a `null` annotation.

**Exercise 5 — Reflection.** Find in `TypeUseAndParameterDemo` which calls read:
- The annotation on the declaration of type parameter `T`.
- The annotation on the bound `Number`.
- The annotation on the generic type argument `String`.
- The annotations on the return type and parameter type.

**Exercise 6 — Array types.** Write `@UseInfo String[]` and `String @UseInfo []`. Do the two annotations attach to the same structural type or different positions? To read metadata on the array dimension, which reflection interface should you start from?

**Exercise 7 — No automatic rule enforcement.** Create a `@NonNull` marker targeting `TYPE_USE`. Write `@NonNull String value = null;`. Why does the standard Java compiler still allow the code to compile? What kind of tool would you use to check its intended meaning?

**Exercise 8 — Bounds.** Mark the `Number` type in `<T extends Number>` with `@UseInfo`. Explain why this annotation is not synonymous with marking `T` using `TYPE_PARAMETER`.

**Exercise 9 — Real-world API.** An event-publishing library has a method `void publish(List<String> events)`. If you want to mark **each element** as non-null, should the annotation position be `List<@NonNull String>` or `@NonNull List<String>`? When are both needed? Note that the exact meaning depends on the tool interpreting the annotation.

## 18. Core Summary

- **`ElementType.TYPE_PARAMETER`** is the specialized target for **type parameter declarations**: `class Box<@Mark T>` or `<@Mark T> T method(...)`.
- **`ElementType.TYPE_USE`** is for **type use positions**, such as `List<@Mark String>`, return types, parameter types, bounds, wildcards, casts, array dimensions, and `extends`/`implements`.
- **`TYPE_USE` also includes type-parameter declaration contexts per the JLS**, whereas `TYPE_PARAMETER` expresses a narrower intent; they are not two constants that can be unconditionally swapped in every context.
- **`@Target` controls where it can be placed**; **`@Retention` controls how long metadata is kept**. Default retention is `CLASS`; `RUNTIME` is needed to query via standard reflection.
- **`TypeVariable`** is the starting point for reading metadata on a type parameter declaration; **`AnnotatedType` and its subtypes** support reading metadata on each part of a used type.
- **Annotations do not automatically check nullability/validation** and do not replace Java type checking, generic bounds, or runtime validation.
- **Type erasure still exists**. Type annotations and annotated generic signatures can be observed at appropriate declaration positions, but they do not make every `List<String>` a fully reified runtime type.
- These are features **still used in current Java**; when joining a project, verify the JDK baseline, the actual annotation/checker library, and the tools processing it.

## 19. Official References and Further Reading

1. **Java Language Specification, `9.6.4.1 @Target and `9.7.4 Where Annotations May Appear**: https://docs.oracle.com/javase/specs/jls/se17/html/jls-9.html
2. **Java Language Specification, `4.11 Where Types Are Used**: https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.11
3. **Java SE 17, `java.lang.annotation.ElementType`**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/annotation/ElementType.html
4. **Java SE 17, `java.lang.annotation.Target`**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/annotation/Target.html
5. **Java SE 17, `java.lang.annotation.Retention` and `RetentionPolicy`**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/annotation/Retention.html
6. **Java SE 17, `java.lang.reflect.TypeVariable`**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/TypeVariable.html
7. **Java SE 17, `java.lang.reflect.AnnotatedType`**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedType.html
8. **Java SE 17, `java.lang.reflect.AnnotatedParameterizedType`**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedParameterizedType.html
9. **Java SE 17, `java.lang.reflect.AnnotatedArrayType`**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedArrayType.html
10. **Java SE 17, `java.lang.reflect.AnnotatedWildcardType`**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedWildcardType.html

When working with type annotations beyond learning examples, rely on the **JLS/Javadoc of the target Java version** and the documentation of the **tool actually reading the annotation**. Correct `@Target` and `@Retention` are prerequisites for metadata to land in the right place, while the meaning and reliability of contract checking still depend on the system consuming it.