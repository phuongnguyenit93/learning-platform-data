# Reading Generic Types and Annotations of Parameters in Java

A Java parameter can carry multiple layers of metadata: its runtime type after *type erasure*, its generic signature from source, annotations on the **parameter declaration**, annotations on the **used type**, and its parameter name if saved by the compiler. Java Reflection provides different APIs for each layer. Reading the wrong layer easily causes mapping frameworks, validators, or API analysis tools to misinterpret the contract.

Since Java 8, `java.lang.reflect.Parameter` combined with `Type` and `AnnotatedType` lets you query this structure. This lesson focuses on techniques that remain relevant in Java 17+ and modern JDKs.

## 1. Purpose-Driven API Map

| Information to Read | API | Meaning |
| --- | --- | --- |
| Method/constructor parameters | `Executable.getParameters()` | Array of `Parameter` objects |
| Parameter count | `Executable.getParameterCount()` | Number of elements in the reflected signature |
| Runtime type | `Parameter.getType()` | `Class<?>` after erasure |
| Declared generic type | `Parameter.getParameterizedType()` | `Type`, retaining available generic information |
| Annotation on *parameter declaration* | `Parameter.getAnnotation(...)` | Annotation targeting `PARAMETER` |
| Annotation on *parameter's type* | `Parameter.getAnnotatedType()` | `AnnotatedType` and nested nodes |
| Parameter name | `Parameter.getName()` and `isNamePresent()` | Depends on build metadata |
| Generic signature by method | `Executable.getGenericParameterTypes()` | `Type[]` |
| Annotated types by method | `Executable.getAnnotatedParameterTypes()` | `AnnotatedType[]` |
| Declaration annotations by method | `Executable.getParameterAnnotations()` | Two-dimensional array `Annotation[][]` |

Most importantly: `getType()`, `getParameterizedType()`, and `getAnnotatedType()` are not three ways to write the same lookup. They answer three separate questions.

### Guiding Example

```java
void save(
        @InputName("customers")
        List<@TypeTag("element") String> customers) {}
```

This is an **illustrative snippet**, assuming `@InputName` targets `PARAMETER` and `@TypeTag` targets `TYPE_USE`, both with `RUNTIME` retention.

- `getType()` of the parameter returns `List.class`.
- `getParameterizedType()` describes `List<String>`.
- `getAnnotation(InputName.class)` reads the `"customers"` metadata from the declaration.
- `getAnnotatedType()` navigates to `@TypeTag` on **`String`** inside `List`.
- `getName()` reflects the source name `customers` only if the compiler saved the corresponding name info.

## 2. Selecting the Right Method or Constructor

Use erased parameter classes to look up a specific overload:

```java
Method method = Service.class.getDeclaredMethod(
        "save", List.class, int.class);

Parameter[] params = method.getParameters();
```

This is an **illustrative snippet**, requiring imports of `java.lang.reflect.Method`, `Parameter`, and a `Service` class with a matching signature. If source declares `save(List<String>, int)`, reflection looks it up using `List.class`, not `List<String>.class`, because Java has no class literal for a full parameterized type.

- `getDeclaredMethod` searches methods declared directly on the class/interface, including non-public ones, without searching inherited methods automatically.
- `getMethod` searches matching public methods, which can include inherited public methods.
- `getDeclaredMethods()` does not guarantee the order of its returned array: **do not pick overloads by an arbitrary index**.

For a constructor:

```java
Constructor<?> constructor =
        Service.class.getDeclaredConstructor(String.class);
Parameter[] ctorParams = constructor.getParameters();
```

This is an illustrative snippet requiring `java.lang.reflect.Constructor` and an existing constructor. `Method` and `Constructor` both extend `Executable`, so they share many metadata APIs.

## 3. `getType()`: What Is Erasure?

Suppose:

```java
void collect(List<String> names, Map<String, Integer> values) {}
```

`getType()` returns `List.class` and `Map.class`, respectively. Java generics are primarily checked at compile time; there is no distinct runtime class for `List<String>` separate from `List<Integer>`.

| Declaration | `getType()` |
| --- | --- |
| `String text` | `String.class` |
| `int count` | `int.class` |
| `List<String> list` | `List.class` |
| `Map<String,Integer> map` | `Map.class` |
| `String[] tags` | `String[].class` |
| `T value`, with `T extends Number` | `Number.class` |
| `T value`, with no explicit bound | `Object.class` |

Using `getType()` to build lookup signatures or inspect raw classes is appropriate. However, if you need to know that the `List` element type is `String`, do not stop at `getType() == List.class`. Inspect the generic signature.

## 4. `getParameterizedType()`: The `Type` Structure

`Parameter.getParameterizedType()` returns a `java.lang.reflect.Type`. To inspect `List<String>`:

```java
Type type = parameter.getParameterizedType();
if (type instanceof ParameterizedType p) {
    Type raw = p.getRawType();
    Type[] args = p.getActualTypeArguments();
}
```

This is an illustrative snippet requiring imports for `Type` and `ParameterizedType`. Pattern matching for `instanceof` has been finalized since Java 16. When `type` is `List<String>`, `raw` represents `List` and `args[0]` is `String.class`.

### `Type` Subtypes You Must Handle

| Kind | Declaration Example | Key APIs |
| --- | --- | --- |
| `Class<?>` | `String`, `int`, raw `List` | `Class` |
| `ParameterizedType` | `List<String>` | `getRawType`, `getActualTypeArguments` |
| `TypeVariable` | `T` in `<T extends Number>` | `getName`, `getBounds` |
| `WildcardType` | `? extends Number`, `? super Integer` | `getUpperBounds`, `getLowerBounds` |
| `GenericArrayType` | `T[]` | `getGenericComponentType` |

For example, `Map<String,List<Integer>>` has type arguments `String` and `List<Integer>`; the second type argument is itself a `ParameterizedType`. To reach `Integer`, you must traverse **two levels**.

### Wildcards

```java
void process(List<? extends Number> input) {}
```

The type argument of `List` is a `WildcardType`; its upper bound `Number` is obtained via `getUpperBounds()`. For `? super Integer`, the lower bounds contain `Integer`. Do not treat a wildcard as the concrete class of every runtime element.

### `TypeVariable` and Multiple Bounds

```java
static <T extends Number & Comparable<T>>
void compare(T input) {}
```

`getParameterizedType()` of `input` represents the type variable `T`; `getType()` is `Number.class` because erasure uses the first bound. `getBounds()` describes `Number` and `Comparable<T>`. Reflection reads the **declaration**, and does not know whether a specific call inferred `T=Integer`.

### `GenericArrayType`

```java
static <T> void load(T[] items) {}
```

The generic type of `items` may be `GenericArrayType`, while the erased runtime type is `Object[].class`. Do not cast every `Type` to `Class` or `ParameterizedType`: either cast can throw `ClassCastException`.

## 5. `@Target(PARAMETER)`: Declaration Annotations

An annotation describing **a parameter in an API contract**:

```java
import java.lang.annotation.*;

@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
@interface InputName {
    String value();
}
```

Usage:

```java
void register(@InputName("customer-id") String id) {}
```

To read it, retrieve the corresponding `Parameter` and call:

```java
InputName info = parameter.getAnnotation(InputName.class);
System.out.println(info.value()); // customer-id
```

These snippets are illustrative and belong in the same scope. `@InputName` targets only `PARAMETER`, so it cannot be placed on `String` **inside** `List<String>`; to annotate a type argument, you need an annotation permitted on `TYPE_USE`.

`Parameter.getAnnotations()` returns declaration annotations visible to runtime reflection. If an annotation type is repeatable, use `getAnnotationsByType(MyAnnotation.class)` so multiple entries stored via a container are not missed.

## 6. `@Target(TYPE_USE)`: Type Annotations

Type-use annotations can be placed on multiple nodes of a type, including generic elements or array dimensions:

```java
@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface TypeTag {
    String value();
}
```

Different positions:

```java
void inspect(
        @TypeTag("top") String title,
        List<@TypeTag("element") String> names,
        List<? extends @TypeTag("bound") Number> amounts,
        String @TypeTag("array") [] tags) {}
```

This is an illustrative declaration requiring `List`. The four `@TypeTag` annotations have different positional meanings:

1. `top` belongs to the `String` type of `title`.
2. `element` belongs to the `String` type argument of `List`.
3. `bound` belongs to `Number` in the wildcard's upper bound.
4. `array` belongs to the `String[]` array level.

Do not call `Parameter.getAnnotations()` and conclude that type-use annotations do not exist. Go through `getAnnotatedType()`. If an annotation targets only `TYPE_USE`, `parameter.getAnnotation(TypeTag.class)` on the **declaration** typically returns `null`, even when `parameter.getAnnotatedType().getAnnotation(TypeTag.class)` returns an annotation on the top-level type.

## 7. Reading Generic Annotations with `AnnotatedParameterizedType`

For `List<@TypeTag("element") String>`:

```java
AnnotatedParameterizedType listType =
        (AnnotatedParameterizedType) parameter.getAnnotatedType();

AnnotatedType elementType =
        listType.getAnnotatedActualTypeArguments()[0];

TypeTag tag = elementType.getAnnotation(TypeTag.class);
System.out.println(tag.value()); // element
```

This is an illustrative snippet with a `Parameter` from a matching signature, requiring imports from `java.lang.reflect`.

- `getAnnotatedType()` on the `List` node may have no **direct** annotation.
- `getAnnotatedActualTypeArguments()[0]` is the annotated `String` node.
- `elementType.getType()` can return `String.class`, while `getAnnotation` queries annotations on that node.

**Do not flatten the metadata tree:** `@Tag List<String>` differs from `List<@Tag String>`. A validation framework can use annotations on the collection and on the element for two distinct policies.

### Nested Generics

```java
void update(Map<String, List<@TypeTag("inner") Integer>> values) {}
```

This is an illustration requiring `Map` and `List`. Navigation path:

```text
Map<String, List<@TypeTag Integer>>
  -> argument[1]: List<@TypeTag Integer>
      -> argument[0]: @TypeTag Integer
```

Access code:

```java
AnnotatedParameterizedType mapType =
        (AnnotatedParameterizedType) parameter.getAnnotatedType();
AnnotatedParameterizedType listType =
        (AnnotatedParameterizedType)
                mapType.getAnnotatedActualTypeArguments()[1];
TypeTag inner = listType.getAnnotatedActualTypeArguments()[0]
        .getAnnotation(TypeTag.class);
```

This is an illustrative snippet; `inner.value()` is `"inner"`. Use structured reflection interfaces rather than splitting `getTypeName()` strings by commas or angle brackets.

## 8. Wildcard Bounds and Annotated Arrays

### Annotation on an Upper Bound

```java
void scores(List<? extends @TypeTag("upper") Number> values) {}
```

To reach the `Number` node:

```java
AnnotatedParameterizedType outer =
        (AnnotatedParameterizedType) parameter.getAnnotatedType();
AnnotatedWildcardType wildcard =
        (AnnotatedWildcardType)
                outer.getAnnotatedActualTypeArguments()[0];
AnnotatedType upper = wildcard.getAnnotatedUpperBounds()[0];
TypeTag tag = upper.getAnnotation(TypeTag.class);
```

This illustrative snippet uses `java.lang.reflect.AnnotatedWildcardType`. `tag.value()` is `"upper"`. For `? super @TypeTag("lower") Integer`, access the lower bound with `getAnnotatedLowerBounds()`. Do not confuse wildcard bounds with type-variable bounds (`<T extends Number>`); they have different reflection structures.

### Annotation on an Array Dimension

```java
void send(String @TypeTag("array") [] names) {}
```

To read it:

```java
AnnotatedArrayType arrayType =
        (AnnotatedArrayType) parameter.getAnnotatedType();
TypeTag tag = arrayType.getAnnotation(TypeTag.class);
```

This is an illustrative snippet requiring `java.lang.reflect.AnnotatedArrayType`. If the annotation is placed on the **`String` component**, use `arrayType.getAnnotatedGenericComponentType()` and query annotations on that component. For multi-dimensional arrays, traverse each level.

`AnnotatedArrayType` differs from `GenericArrayType`: the first represents annotations on an array type tree; the second belongs to the `Type` hierarchy and describes a generic component.

## 9. Reading Annotated Bounds of a Type Variable

Generic method example:

```java
static <T extends @TypeTag("numeric") Number & Comparable<T>>
void evaluate(T input) {}
```

`@TypeTag("numeric")` is on the **`Number` bound**. To read it:

```java
TypeVariable<?> variable = (TypeVariable<?>)
        parameter.getParameterizedType();
AnnotatedType bound = variable.getAnnotatedBounds()[0];
TypeTag tag = bound.getAnnotation(TypeTag.class);
```

This is an illustrative snippet. `tag.value()` is `"numeric"`. `getType()` of `input` is `Number.class` after erasure; `getParameterizedType()` remains the `TypeVariable` named `T`.

For the `Comparable<T>` bound, `getAnnotatedBounds()[1]` is a parameterized type node whose actual type arguments can be traversed further if needed. A type variable can have recursive bounds such as `T extends Comparable<T>`; general-purpose metadata crawlers should track visited nodes or limit recursion depth to avoid infinite loops.

## 10. Retention: Why Do Annotations Fail to Appear?

| Retention policy | Present in source | Present in class file | Readable by core reflection? |
| --- | --- | --- | --- |
| `SOURCE` | Yes | No | No |
| `CLASS` | Yes | Yes | No |
| `RUNTIME` | Yes | Yes | Yes, where the API supports the location |

If **`@Retention` is omitted**, an annotation defaults to `RetentionPolicy.CLASS`. Thus, `@Target(TYPE_USE)` alone is insufficient to read the annotation via `getAnnotatedType().getAnnotation(...)` at runtime.

`SOURCE` can still be processed at compile time by annotation processors or source analyzers. `CLASS` can be read from `.class` files by bytecode tools. `RUNTIME` allows Java core reflection to query supported locations; however, it **does not automatically perform validation** or allow reflection to read arbitrary local-variable annotations inside method bodies.

For example, Java SE does not automatically turn a user-defined `@NonNull` into a null-forbidding check. To enforce it, you need an explicitly configured checker, framework, or validation code.

## 11. Parameter Names and `javac -parameters`

The source name `customerId` is only reliably reflected when the compiler stores the appropriate parameter metadata. Use:

```bash
javac -parameters ParameterMetadataDemo.java
```

`Parameter.isNamePresent()` reports whether the real name was recorded; if missing, `getName()` may return a synthesized name such as `arg0`. Never use `arg0` as a JSON/HTTP key or rely on parameter names without verifying the build.

`-parameters` **does not** control generic type erasure or annotation retention. Likewise, `javac -g` is for debugging information and does not directly replace the `-parameters` contract for `java.lang.reflect.Parameter`.

A framework needing stable logical names can prefer an explicit annotation `@InputName("customer-id")` and fall back to the source parameter name only when `isNamePresent()` is `true`.

### Compiler-Generated Parameters

`Parameter` provides `isImplicit()`, `isSynthetic()`, `isVarArgs()`, and `getModifiers()`. Some constructors of inner classes or compiler-generated code contain parameters that do not map cleanly to the source parameters a programmer sees. Do not always assume index `0` is the first business parameter in every constructor.

## 12. Method Overrides Do Not Automatically Inherit Parameter Annotations

Suppose a parent method has `@InputName` on a parameter, and a subclass overrides the method without repeating the annotation. Java has no default mechanism that automatically propagates a parent method's parameter annotations to the overriding method's parameters.

For frameworks requiring metadata inheritance, define an explicit policy: whether to prefer declarations on the subclass or look up superclasses/interfaces, how to merge multiple annotations, and how to handle conflicts. Do not confuse `@Inherited` with automatic propagation of parameter annotations across method overrides; `@Inherited` primarily applies to class-level annotations.

## 13. Complete Java 17+ Program

This program declares annotations and methods, then inspects these locations:

- `@ParamLabel` on a parameter declaration;
- `@TypeTag` on a generic argument, wildcard upper bound, array level, and top-level parameter type;
- `@ClassOnly` with `CLASS` retention;
- parameter name saved by `-parameters`;
- generic method `T extends Number & Comparable<T>` with an annotated bound.

Save as **`ParameterMetadataDemo.java`**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedArrayType;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.AnnotatedWildcardType;
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;
import java.lang.reflect.TypeVariable;
import java.util.List;

public class ParameterMetadataDemo {

    @Target(ElementType.PARAMETER)
    @Retention(RetentionPolicy.RUNTIME)
    @interface ParamLabel {
        String value();
    }

    @Target(ElementType.TYPE_USE)
    @Retention(RetentionPolicy.RUNTIME)
    @interface TypeTag {
        String value();
    }

    @Target(ElementType.TYPE_USE)
    @Retention(RetentionPolicy.CLASS)
    @interface ClassOnly {}

    static void inspect(
            @ParamLabel("names")
            List<@TypeTag("element") String> names,
            List<? extends @TypeTag("upper") Number> numbers,
            String @TypeTag("array") [] tags,
            @TypeTag("title") String title,
            @ClassOnly String hidden) {}

    static <T extends @TypeTag("numeric") Number & Comparable<T>>
    void constrained(T item) {}

    public static void main(String[] args) throws Exception {
        Method method = ParameterMetadataDemo.class.getDeclaredMethod(
                "inspect", List.class, List.class, String[].class,
                String.class, String.class);

        Parameter[] parameters = method.getParameters();
        System.out.println("count=" + parameters.length);
        System.out.println("name=" + parameters[0].getName());
        System.out.println("namePresent=" +
                parameters[0].isNamePresent());
        System.out.println("erased=" +
                parameters[0].getType().getSimpleName());
        System.out.println("generic=" +
                parameters[0].getParameterizedType().getTypeName());
        System.out.println("declaration=" +
                parameters[0].getAnnotation(ParamLabel.class).value());

        AnnotatedParameterizedType first =
                (AnnotatedParameterizedType)
                        parameters[0].getAnnotatedType();
        System.out.println("argument=" +
                first.getAnnotatedActualTypeArguments()[0]
                        .getAnnotation(TypeTag.class).value());

        AnnotatedParameterizedType second =
                (AnnotatedParameterizedType)
                        parameters[1].getAnnotatedType();
        AnnotatedWildcardType wildcard =
                (AnnotatedWildcardType)
                        second.getAnnotatedActualTypeArguments()[0];
        System.out.println("upper=" +
                wildcard.getAnnotatedUpperBounds()[0]
                        .getAnnotation(TypeTag.class).value());

        AnnotatedArrayType array =
                (AnnotatedArrayType) parameters[2].getAnnotatedType();
        System.out.println("array=" +
                array.getAnnotation(TypeTag.class).value());

        AnnotatedType title = parameters[3].getAnnotatedType();
        System.out.println("top=" +
                title.getAnnotation(TypeTag.class).value());
        System.out.println("typeUseOnDeclaration=" +
                (parameters[3].getAnnotation(TypeTag.class) != null));
        System.out.println("classPolicyVisible=" +
                (parameters[4].getAnnotatedType()
                        .getAnnotation(ClassOnly.class) != null));

        Method constrained =
                ParameterMetadataDemo.class.getDeclaredMethod(
                        "constrained", Number.class);
        Parameter genericParameter = constrained.getParameters()[0];
        TypeVariable<?> variable = (TypeVariable<?>)
                genericParameter.getParameterizedType();
        System.out.println("variable=" + variable.getName());
        System.out.println("variableErasure=" +
                genericParameter.getType().getSimpleName());
        System.out.println("variableBound=" +
                variable.getAnnotatedBounds()[0]
                        .getAnnotation(TypeTag.class).value());
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac -parameters ParameterMetadataDemo.java
java ParameterMetadataDemo
```

**Stdout when running the exact command above:**

```text
count=5
name=names
namePresent=true
erased=List
generic=java.util.List<java.lang.String>
declaration=names
argument=element
upper=upper
array=array
top=title
typeUseOnDeclaration=false
classPolicyVisible=false
variable=T
variableErasure=Number
variableBound=numeric
```

Explanation: `List.class` is erasure, yet `getParameterizedType()` preserves `List<String>`. `@ParamLabel` on the declaration is retrieved with `Parameter.getAnnotation`; the `@TypeTag` annotations reside on different nodes of the `AnnotatedType` tree. Annotations with `CLASS` retention do not appear in Java core reflection. For the generic method, `getParameterizedType()` returns the `TypeVariable` named `T`, while `getType()` is the erasure `Number.class`. The two lines regarding `name` depend on the `-parameters` flag; omitting the flag does not guarantee the same output.

## 14. Designing a General Metadata Reader

When parameter types are unknown beforehand, build a traversal layer rather than hard-coded casts:

```java
static String kind(java.lang.reflect.Type type) {
    if (type instanceof Class<?>) return "Class";
    if (type instanceof java.lang.reflect.ParameterizedType)
        return "ParameterizedType";
    if (type instanceof java.lang.reflect.TypeVariable<?>)
        return "TypeVariable";
    if (type instanceof java.lang.reflect.WildcardType)
        return "WildcardType";
    if (type instanceof java.lang.reflect.GenericArrayType)
        return "GenericArrayType";
    return "Unknown";
}
```

This is an **illustrative method**. For annotation metadata, write dedicated branches for `AnnotatedParameterizedType`, `AnnotatedWildcardType`, `AnnotatedArrayType`, and `AnnotatedTypeVariable`; traverse children rather than only counting annotations on the parent node. Protect against recursive bounds such as `T extends Comparable<T>`.

In a schema framework, separate three layers: **metadata extraction** (reflection), **domain interpretation** (rules and errors), and **enforcement** (validation or mapping). An annotation does not enforce policies simply by being named `NotNull` or `Range`.

### Generic Signatures Can Fail on External Classes

When working with heterogeneous class files, reflecting generic signatures can throw `GenericSignatureFormatError`, `TypeNotPresentException`, or `MalformedParameterizedTypeException` if metadata is invalid or a type is missing. Tools should report errors with method, parameter index, and original signature context rather than treating every error as invalid application data.

## 15. Common Mistakes

| Assumption / Practice | Problem | Fix |
| --- | --- | --- |
| `getType()` gives `List<String>` | Only returns raw/erased `List` | `getParameterizedType()` |
| Casting every `Type` to `Class` | `TypeVariable`, wildcard, and generic array are not `Class` | Check `instanceof` |
| `getAnnotations()` finds `List<@Tag String>` | Annotation is on the type argument, not the declaration | Traverse `getAnnotatedType()` |
| Omitting `@Retention` and expecting reflection | Defaults to `CLASS` | Specify `RUNTIME` when needed |
| `-parameters` preserves runtime annotations | Names and retention are two separate mechanisms | Configure each mechanism |
| `-g` is the same as `-parameters` | Debug info does not guarantee `Parameter.getName` | Use `-parameters` |
| Picking overloads by index from `getDeclaredMethods()` | Ordering is not guaranteed | Select by name + erased signature |
| Runtime knows generic `T` for every call | Erasure does not retain per-invocation type arguments | Inspect bounds and declaration contracts |
| Annotations on a parent method automatically apply to overrides | No such default inheritance exists | Define an explicit hierarchy policy |
| `TYPE_USE` annotations only sit on the root node | Metadata can live inside generics, wildcards, arrays | Traverse every level |
| `RUNTIME` annotations self-validate | Annotations are only metadata | Use a dedicated checker/validator |

## 16. Framework Implementation Checklist

1. Have you resolved the exact `Executable` and overload using its erased signature?
2. Does `getParameterCount()` include implicit/synthetic parameters that need handling?
3. Are real parameter names required? If so, is the build using `-parameters` and is `isNamePresent()` true?
4. Is the current `Type` a `Class`, `ParameterizedType`, `TypeVariable`, `WildcardType`, or `GenericArrayType`?
5. Are you traversing all nested generic type arguments?
6. Have you distinguished `PARAMETER` declaration annotations from `TYPE_USE` annotations?
7. With `AnnotatedType`, is the annotation on the top-level type, an element, a wildcard bound, or an array level?
8. Is the retention `RUNTIME` if the tool reads via reflection?
9. Are multiple bounds and recursive type variables handled?
10. Does the framework clearly define annotation semantics/validation and error reporting?
11. Have you tested the same method with `-parameters` enabled and disabled?
12. Have you tested generic, wildcard, and array metadata, plus a `CLASS`-retained annotation invisible to reflection?

## 17. Exercises and Guided Answers

**Exercise 1.** Parameter `Map<String,Integer>`: how do `getType()` and `getParameterizedType()` differ? **Answer:** `Map.class` versus a `ParameterizedType` with two type arguments.

**Exercise 2.** For `List<@TypeTag String>`, which API retrieves the annotation on `String`? **Answer:** `getAnnotatedType()` → `AnnotatedParameterizedType` → argument index 0 → `getAnnotation`.

**Exercise 3.** For `List<? extends @TypeTag Number>`, is the annotation on the wildcard or the upper bound? **Answer:** on `Number` in the upper bound; use `getAnnotatedUpperBounds()`.

**Exercise 4.** For `String @TypeTag []` and `@TypeTag String[]`, is the query path the same? **Answer:** no; examine the array level vs. component level in `AnnotatedArrayType`.

**Exercise 5.** For `<T extends Number & Comparable<T>> void use(T value)`, what is `getType()`? **Answer:** `Number.class` due to erasure of the first bound, while the generic view remains `TypeVariable` `T`.

**Exercise 6.** If `getName()` prints `arg0`, should it be used as a JSON field name? **Answer:** no; check `isNamePresent()` or declare explicit logical name metadata.

**Exercise 7.** Why can an `@Retention(CLASS)` annotation appear in the class file while `getAnnotation` returns `null`? **Answer:** core reflection only exposes annotations with `RUNTIME` retention at supported locations.

**Exercise 8.** Can you declare two overloads `accept(List<String>)` and `accept(List<Integer>)`? **Answer:** no; erasure makes both signatures use `List`.

**Exercise 9.** What can a tool traversing `T extends Comparable<T>` recursively without a visited set run into? **Answer:** repeating bound structure; track visited nodes or cap recursion depth.

## 18. Conclusion

Four concepts must be kept distinct:

- **Erasure:** `Parameter.getType()` returns the runtime `Class`.
- **Generic declaration:** `Parameter.getParameterizedType()` returns a `Type` tree.
- **Parameter declaration annotations:** `Parameter.getAnnotation(...)` reads annotations on the parameter itself.
- **Type-use annotations:** `Parameter.getAnnotatedType()` and `AnnotatedType` subtypes read annotations on types, generic arguments, wildcard bounds, and array levels.

All of these are **declaration metadata**; they neither guarantee the exact runtime elements of an unchecked collection nor automatically enforce validation. When building general-purpose tools, always verify node types before casting, target the exact annotation location, and write tests with complex signatures.

### API and Specification References

- [Java SE 25: Parameter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Parameter.html)
- [Java SE 25: Executable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Executable.html)
- [Java SE 25: ParameterizedType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/ParameterizedType.html)
- [Java SE 25: AnnotatedType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedType.html)
- [Java SE 25: AnnotatedParameterizedType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedParameterizedType.html)
- [Java SE 25: AnnotatedWildcardType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedWildcardType.html)
- [JLS `4.6`: Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6)
- [JLS `9.7.4`: Annotation locations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7.4)