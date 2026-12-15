# Annotations on Return Types, Parameters, and `throws` in Java

## 1. Getting It Right: Declaration Annotations vs. Type-Use Annotations

Java 8 extended annotations to place metadata on **where a type is used** (*type-use annotation*, often associated with JSR 308), not only on a class, method, field, or parameter as a **declaration**. This distinction is especially notable in three places: **return types**, **parameter types**, and **exception types in `throws` clauses**.

For example, a method can describe three separate type positions:

~~~java
// Illustrative snippet, assuming @TypeMark has @Target(TYPE_USE):
public @TypeMark String read(
        @TypeMark String key
) throws @TypeMark java.io.IOException {
    return key;
}
~~~

These annotations sit on the **types** `String`, `String`, and `IOException`; they are not automatically synonymous with "method annotation", "parameter declaration annotation", or "exception-handling annotation".

An annotation declaration can restrict where it may be used via `@Target`:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.TYPE_USE)
@interface TypeMark {}
~~~

`ElementType.TYPE_USE` allows using `@TypeMark` on type-use positions, including return types, parameter types, and exception types in `throws`. This feature has existed since Java 8 and remains in use in modern Java.

**Lesson objectives:** read annotation positions accurately, design suitable `@Target`/`@Retention`, retrieve metadata properly with reflection when needed, and understand clearly that annotations **do not automatically guarantee** null safety, value validation, or exception handling. The lesson includes standalone runnable Java 17+ programs; illustrative snippets missing surrounding context are explicitly noted.

## 2. Three Places to Put Type-Use Annotations in a Method Signature

Suppose we define:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface Slot {
    String value();
}
~~~

Example signature:

~~~java
// Illustrative snippet, placed inside a class with IOException imported:
public @Slot("return-type") String load(
        @Slot("parameter-type") String key
) throws @Slot("throws-type") java.io.IOException {
    return key;
}
~~~

| Position | Syntax | What is marked |
| --- | --- | --- |
| Return type | `@Slot("return-type") String` | The use of type `String` as the return type |
| Parameter type | `@Slot("parameter-type") String key` | The use of type `String` for parameter `key` |
| Type in `throws` | `throws @Slot("throws-type") IOException` | The use of the declared exception type `IOException` |
| Whole method declaration | `@Target(METHOD)` and annotation on method | The method declaration itself, not necessarily the return type |
| Parameter declaration | `@Target(PARAMETER)` before parameter | The parameter declaration itself, not necessarily the parameter's type |

What must be distinguished is that **similar syntactic placement does not guarantee the same metadata target**. For example, `@Audit` before the return type name can be a **method declaration** annotation when `@Audit` is restricted by `ElementType.METHOD`; whereas `@Slot` restricted by `TYPE_USE` is an annotation on the return type.

### What about `void`?

`void` is not a value type with instances. A type-use annotation **does not apply to `void` as a return type** by writing `@Slot void`; do not recommend writing `@NonNull void`. If you need to mark a **`void`-returning method** for business purposes, use an annotation with `@Target(METHOD)` on the method declaration.

Example of the right intent:

~~~java
@Target(ElementType.METHOD)
@interface Audited {}
~~~

~~~java
// Illustrative snippet:
@Audited
public void refresh() { }
~~~

### What about primitive types?

A type-use annotation can attach to a primitive type such as `int`:

~~~java
// Illustrative snippet:
public @Slot("result-int") int count(
        @Slot("input-int") int value
) {
    return value;
}
~~~

However, an annotation named `NonNull` on `int` has almost no meaning regarding nullability, because primitive `int` cannot hold `null`. **Being syntactically permitted** and **being meaningful as a contract** are two separate questions.

## 3. `@Target`: Choosing the Right Annotation Target

`@Target` is a meta-annotation from `java.lang.annotation`. The directly relevant constants include:

- `ElementType.TYPE_USE`: **type-use** positions, including return types, parameter types, exception types in `throws`, type arguments, array components/dimensions, casts, etc., depending on syntactic context.
- `ElementType.METHOD`: **method declaration**. Annotations for APIs, auditing, mapping, or method-level markers.
- `ElementType.PARAMETER`: **formal parameter declaration**. Metadata for frameworks handling binding, validation, or dependency injection on parameters.
- `ElementType.TYPE_PARAMETER`: **type parameter declaration** such as `<T>`, not to be equated with the type argument `String` in `List<String>`.

An annotation can have multiple targets:

~~~java
@Target({ElementType.PARAMETER, ElementType.TYPE_USE})
@interface CheckedValue {}
~~~

However, that can make interpreting the annotation at a parameter position harder: the same syntactic position can relate to both declaration-level and type-use-level metadata. When you want clear separation for demonstration or testing, create **two distinct annotations with clear targets** and read them using the matching reflection APIs.

### The annotation name does not decide its target

There is no default Java rule that an annotation named `@NonNull` is automatically a type-use annotation, or that an annotation named `@RequestParam` is automatically a parameter declaration annotation. **Each annotation type's `@Target` definition** determines where it is valid. If an annotation does not declare `@Target`, do not guess that it can appear on every type-use position: verify the target set Java permits for that annotation type.

### `@TYPE_USE` is not a standalone keyword

Write `@Target(ElementType.TYPE_USE)` in the **annotation type definition**; at usage sites write only the annotation name such as `@Slot`, not `@TYPE_USE String`. `TYPE_USE` is an enum constant of `ElementType`.

## 4. `@Retention`: How Long Does an Annotation Persist?

When defining an annotation, `@Retention` selects how long metadata is retained:

| Policy | Meaning | Readable via runtime reflection? |
| --- | --- | --- |
| `RetentionPolicy.SOURCE` | Present only in source for tools/processors to analyze; not written to the class file | No |
| `RetentionPolicy.CLASS` | Can be stored in the class file, not required to be retained for runtime reflection | No via ordinary Java reflection |
| `RetentionPolicy.RUNTIME` | Retained through runtime | Yes, at the appropriate reflection position and API |

If `@Retention` is omitted, the default is `CLASS`. When using `Method.getAnnotatedReturnType()`, `getAnnotatedParameterTypes()`, and `getAnnotatedExceptionTypes()` to retrieve annotation values at runtime, custom examples typically must declare:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface Role {
    String value();
}
~~~

**No validation magic:** `RUNTIME` makes metadata accessible via reflection; it does **not** check for `null` automatically, enforce constraints in the JVM, or transform exceptions into another form. Checking behavior must come from application code, an annotation processor, a static analyzer, a framework, or another mechanism that specifically understands that annotation.

## 5. Standalone Example 1: Separating Method, Parameter, and Type-Use Annotations

Create the file **AnnotationPlacementDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;

public class AnnotationPlacementDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Operation {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.PARAMETER)
    @interface ParameterInfo {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @interface TypeInfo {
        String value();
    }

    static final class Handler {
        @Operation("api")
        public @TypeInfo("return") String handle(
                @ParameterInfo("request")
                @TypeInfo("argument") String text
        ) throws @TypeInfo("exception") IllegalArgumentException {
            return text == null ? "" : text.strip();
        }
    }

    public static void main(String[] args) throws Exception {
        Method method =
                Handler.class.getDeclaredMethod("handle", String.class);

        Operation operation = method.getAnnotation(Operation.class);
        ParameterInfo parameter = method
                .getParameters()[0]
                .getAnnotation(ParameterInfo.class);

        TypeInfo returnType = method
                .getAnnotatedReturnType()
                .getAnnotation(TypeInfo.class);

        TypeInfo argumentType = method
                .getAnnotatedParameterTypes()[0]
                .getAnnotation(TypeInfo.class);

        TypeInfo exceptionType = method
                .getAnnotatedExceptionTypes()[0]
                .getAnnotation(TypeInfo.class);

        System.out.println("method=" + operation.value());
        System.out.println("parameter=" + parameter.value());
        System.out.println("return=" + returnType.value());
        System.out.println("argument=" + argumentType.value());
        System.out.println("throws=" + exceptionType.value());
        System.out.println("result=" + new Handler().handle(" Java "));
    }
}
~~~

Compile and run on JDK 17+:

~~~bash
javac AnnotationPlacementDemo.java
java AnnotationPlacementDemo
~~~

**Expected exact stdout:**

~~~text
method=api
parameter=request
return=return
argument=argument
throws=exception
result=Java
~~~

### Why are annotations retrieved via two different paths?

1. `method.getAnnotation(Operation.class)` reads the annotation **of the method declaration**. `@Operation` has `@Target(METHOD)`.
2. `method.getParameters()[0].getAnnotation(ParameterInfo.class)` reads the annotation **of the parameter declaration**. `@ParameterInfo` has `@Target(PARAMETER)`.
3. `method.getAnnotatedReturnType()` returns the `AnnotatedType` for the **return type**. `getAnnotation(TypeInfo.class)` on that object reads `@TypeInfo("return")`.
4. `method.getAnnotatedParameterTypes()[0]` returns the `AnnotatedType` for the **first parameter's type**, distinct from the `Parameter` object describing the declaration.
5. `method.getAnnotatedExceptionTypes()[0]` returns the `AnnotatedType` for the **exception type in the `throws` list**.
6. `getDeclaredMethod("handle", String.class)` looks up the method by name and **erased parameter types**. Annotations on the return type or `throws` do not alter this lookup signature.

All three `@TypeInfo` annotations are of the same annotation type, yet they sit on **three different type-use positions**; each position holds its own value.

### Why does `text.strip()` still work?

`String.strip()` was added in Java 11 and remains in use in JDK 17+. It trims whitespace characters according to `Character.isWhitespace`. The annotation markers do not alter the `strip()` operation; that is explicit logic written in the method.

## 6. Reflection APIs to Remember

In `java.lang.reflect.Method`:

~~~java
AnnotatedType returnType = method.getAnnotatedReturnType();

AnnotatedType[] parameterTypes =
        method.getAnnotatedParameterTypes();

AnnotatedType[] exceptionTypes =
        method.getAnnotatedExceptionTypes();
~~~

These are illustrative snippets requiring `import java.lang.reflect.AnnotatedType` and a `method` variable. These three APIs directly reflect the **type-use** positions studied here. These API names have existed since Java 8.

| API | Meaning | Do not confuse with |
| --- | --- | --- |
| `Method.getAnnotatedReturnType()` | `AnnotatedType` of the return type | `Method.getAnnotations()` on the method declaration |
| `Method.getAnnotatedParameterTypes()` | `AnnotatedType` per parameter type | `Method.getParameterAnnotations()` for parameter declaration annotations |
| `Method.getAnnotatedExceptionTypes()` | `AnnotatedType` per declared exception type | `Method.getExceptionTypes()`, which only returns exception `Class` objects |
| `Method.getGenericReturnType()` | `Type` of the return type with generic info | Not an API for retrieving `TYPE_USE` annotations |
| `Method.getGenericParameterTypes()` | `Type[]` of parameter types | Not `AnnotatedType[]` |
| `Method.getGenericExceptionTypes()` | `Type[]` of throws types | Does not contain full annotation positions |
| `Parameter.getAnnotatedType()` | `AnnotatedType` of a parameter | Differs from annotations on the `Parameter` declaration itself |

With `getAnnotatedReturnType()`, code should check whether the annotation exists before calling `.value()`. The runnable example in Section 5 knows beforehand that the method carries each annotation, whereas a general reflection utility cannot assume every method has that annotation.

### Parameter and `throws` ordering

Each element in the `getAnnotatedParameterTypes()` array corresponds **positionally** to a parameter. `getAnnotatedExceptionTypes()` corresponds to the types in the declared `throws` clause. If a method declares no exceptions, the exception types array is empty.

Do not infer that a method can *only* throw the exception types listed in `throws`. Java allows undeclared runtime exceptions; errors from code or libraries can occur outside the list. An annotation on a `throws` type is **not** a mechanism for catching or controlling exceptions.

## 7. Annotations on Generic Return Types: Two Layers of Metadata

When a return type is generic, annotations on the **enclosing type** and on the **type argument** are two independent positions:

~~~java
// Illustrative snippet:
public @Role("container") java.util.List<
        @Role("element") String
> names() {
    return java.util.List.of("Java");
}
~~~

The snippet uses `@Role` with `@Target(TYPE_USE)`. Here:

- `@Role("container")` belongs to the type use `List<...>` **at the outermost layer**.
- `@Role("element")` belongs to the type use `String` **as the type argument** of `List`.
- `Method.getAnnotatedReturnType()` returns metadata on the overall return type.
- To access metadata of the inner `String`, verify that the object is an `AnnotatedParameterizedType`, then call `getAnnotatedActualTypeArguments()`.

Do not call `getAnnotations()` on the method declaration expecting to see both. Also do not assume reading `method.getReturnType()` (`Class<?>`) is enough, because generic type arguments and type-use annotations are not represented that way.

## 8. Standalone Example 2: Generic Return, Parameter, and `throws`

Create the file **AnnotatedGenericDemo.java**:

~~~java
import java.io.IOException;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Method;
import java.util.List;

public class AnnotatedGenericDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @interface Role {
        String value();
    }

    static final class Repository {
        public @Role("container") List<
                @Role("element") String
        > find(@Role("parameter") String key)
                throws @Role("exception") IOException {
            if (key == null) {
                throw new IOException("missing key");
            }
            return List.of(key.strip());
        }
    }

    static String label(AnnotatedType type) {
        Role role = type.getAnnotation(Role.class);
        return role == null ? "(none)" : role.value();
    }

    public static void main(String[] args) throws Exception {
        Method method =
                Repository.class.getDeclaredMethod("find", String.class);

        AnnotatedType result = method.getAnnotatedReturnType();
        AnnotatedParameterizedType generic =
                (AnnotatedParameterizedType) result;

        AnnotatedType element =
                generic.getAnnotatedActualTypeArguments()[0];

        System.out.println("container=" + label(result));
        System.out.println("element=" + label(element));
        System.out.println("parameter=" +
                label(method.getAnnotatedParameterTypes()[0]));
        System.out.println("throws=" +
                label(method.getAnnotatedExceptionTypes()[0]));

        System.out.println("data=" +
                new Repository().find(" Java ").get(0));
    }
}
~~~

Compile and run on JDK 17+ (`List.of` from Java 9, `String.strip` from Java 11):

~~~bash
javac AnnotatedGenericDemo.java
java AnnotatedGenericDemo
~~~

**Exact stdout:**

~~~text
container=container
element=element
parameter=parameter
throws=exception
data=Java
~~~

Here `getAnnotatedReturnType()` returns an object matching `AnnotatedParameterizedType` because the return type is `List<String>`. The cast is valid in this specific example; in a framework inspecting methods with varying return types, **check `instanceof AnnotatedParameterizedType`** before casting.

`List<@Role String>` does not mean elements of the `List` will automatically be checked by `List.of`. The annotation records metadata on the **type use**, while element-constraint logic requires tooling or code that understands that contract.

### A `throws` clause can have multiple exception types

~~~java
// Illustrative snippet:
void execute() throws @Role("io") IOException,
        @Role("state") IllegalStateException {
}
~~~

These are **two type-use positions** in the `throws` list. Reflecting via `getAnnotatedExceptionTypes()` yields corresponding elements; there is no "single shared throws annotation" that automatically applies across the entire list. Place annotations on each type the contract needs to describe.

## 9. Type-Use Annotations on Arrays and Deeper Generics

Type-use annotations can be placed at multiple levels of a type, not only on the first type name. For instance, a single signature can include:

~~~java
// Illustrative snippet:
java.util.Map<
        @Role("key") String,
        java.util.List<@Role("item") Integer>
> index;
~~~

`@Role("key")` sits on the `String` type argument, whereas `@Role("item")` sits on the `Integer` type argument at a deeper nested level. These are **not** two annotations on the field declaration itself.

When using reflection, you can traverse the `AnnotatedType` tree:

~~~text
AnnotatedType (Map<String,List<Integer>>)
  -> AnnotatedParameterizedType
       -> argument 0: AnnotatedType(String, Role=key)
       -> argument 1: AnnotatedParameterizedType(List<Integer>)
            -> argument 0: AnnotatedType(Integer, Role=item)
~~~

For arrays, Java syntax also permits annotations on each **array type level** and on the element type. Illustrative example:

~~~java
// Illustrative snippet, assuming @Role only has TYPE_USE:
@Role("element") String @Role("array") [] values;
~~~

Placing the annotation before `String` vs. before `[]` represents **two different positions**. When you need to read full array metadata via reflection, inspect `AnnotatedArrayType` and component types rather than just calling `getAnnotatedReturnType().getAnnotations()` at the outermost layer.

**Practice:** when a type is complex, draw the type tree first and mark annotations on each node; this reduces the risk of mistaking whether it attaches to a container, element, or array dimension.

## 10. Annotations on Exception Types Do Not Alter `throws` Mechanics

Example:

~~~java
// Illustrative snippet:
public void save() throws @Role("retryable") IOException {
    throw new IOException("temporary failure");
}
~~~

What **is true**:

- `throws IOException` is part of the declared checked-exception contract checked by the compiler under Java rules.
- `@Role("retryable")` is a type-use annotation on the use of `IOException` in `throws`.
- If `@Role` has suitable retention, a runtime tool can read the annotation from `getAnnotatedExceptionTypes()`.

What **does not happen automatically**:

- Java does not automatically retry when seeing the word `retryable`.
- Java does not automatically convert `IOException` into an unchecked exception.
- `catch` does not automatically treat this annotation as a criterion for categorizing exceptions.
- The annotation does not guarantee that this exception will actually occur, or that all other errors are eliminated.
- It does not alter `catch` ordering, multi-catch, or JVM exception propagation mechanics.

If you want an application to use that metadata to drive a retry policy, you must implement a **dedicated mechanism** with tests; simply placing an annotation on the exception type is not enough. In real systems, retries also depend on idempotency, backoff timing, operation kind, and failure cause, and cannot be naively inferred from an annotation name.

### `throws` declarations on lambdas and interfaces

A lambda targeted to `Function<T,R>` cannot let an unhandled checked `IOException` escape from the SAM `apply` because `Function.apply` does not declare `throws IOException`. Adding type-use annotations to return/parameter/throws types on another method **does not change** the checked-exception constraint of a functional descriptor.

When a callback API can throw checked exceptions, choose an interface with a matching `throws` contract or handle errors deliberately. Do not treat annotations as a way to "bypass" the compiler.

## 11. Annotations Are Not Self-Verified Type Qualifiers in Java

Even if named `@NonNull`, `@Range`, `@ReadOnly`, or `@Secure`, the standard Java compiler does not automatically add corresponding checking rules simply because a custom annotation exists.

Example definition:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface NonNull {}
~~~

And method:

~~~java
// Illustrative snippet:
@NonNull String echo(@NonNull String value) {
    return value;
}
~~~

**With only this custom annotation**, the method can still be called with `null` and can still return `null`. The Java language does not automatically throw an exception or enforce a `@NonNull` contract at runtime simply because the annotation is present.

Similarly:

~~~java
// Illustrative snippet, with no automatic validator:
@NonNull String result = null;
~~~

The assignment above is not rejected by standard Java because of that custom annotation alone. Only a static analysis tool or type checker **that understands that specific annotation type** can warn/error under its configured rules. When runtime boundary protection is needed, continue using checks such as `Objects.requireNonNull`, domain checks, and proper error handling.

### There is no single standard `@NonNull` enforced by Java SE

Projects can use different annotations from libraries or frameworks. Do not assume an `@NonNull` on the classpath shares the same contract as `@NonNull` from another library; `@Target`, `@Retention`, analysis tools, and null handling can all differ. When maintaining code, check the **actual import and annotation definition**.

## 12. Standalone Example 3: Marking Is Not Validation

Create the file **TypeUseNotValidationDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Objects;

public class TypeUseNotValidationDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @interface NonNull {}

    static final class UnsafeService {
        @NonNull String echo(@NonNull String text) {
            return text;
        }
    }

    static final class SafeService {
        @NonNull String echo(@NonNull String text) {
            return Objects.requireNonNull(text, "text");
        }
    }

    public static void main(String[] args) {
        UnsafeService unsafe = new UnsafeService();
        SafeService safe = new SafeService();

        System.out.println(unsafe.echo(null) == null);

        try {
            safe.echo(null);
        } catch (NullPointerException ex) {
            System.out.println("safe rejected null");
        }

        System.out.println(safe.echo("Java"));
    }
}
~~~

Compile and run on JDK 17+ (the core syntax has been around since Java 8):

~~~bash
javac TypeUseNotValidationDemo.java
java TypeUseNotValidationDemo
~~~

**Exact stdout:**

~~~text
true
safe rejected null
Java
~~~

Key takeaway: both methods have the **exact same `@NonNull` metadata on their return type and parameter type**, yet only `SafeService.echo` actually checks for null in code. The annotation is not a security mechanism, validation, or standalone null-safety guarantee.

In projects with a configured annotation processor or type checker, the build *may produce additional static-analysis warnings or errors*. This example demonstrates the behavior of **standard Java with custom annotations** and assumes no integrated framework.

## 13. Choosing the Right Target for the Use Case

### 13.1. Method-declaration-level metadata

If you need to attach an operation ID, authorization requirement, endpoint route, or audit flag to **an entire method**, define an annotation with `@Target(ElementType.METHOD)` and read it with `method.getAnnotation(...)`.

~~~java
@Target(ElementType.METHOD)
@interface Audited {}
~~~

~~~java
// Illustrative snippet:
@Audited
public String read(String id) {
    return id;
}
~~~

`@Audited` does not verify user roles on its own; a framework or execution code handles that function. And with only `@Target(METHOD)`, it is not an annotation attached to the returned `String` type.

### 13.2. Parameter-declaration-level metadata

If you need to specify a parameter name in request binding or a configuration rule at the formal parameter level, `@Target(PARAMETER)` describes the **declared parameter**:

~~~java
@Target(ElementType.PARAMETER)
@interface RequestField {
    String value();
}
~~~

~~~java
// Illustrative snippet:
public String load(@RequestField("id") String input) {
    return input;
}
~~~

`@RequestField("id")` here is declaration metadata for `input`; it is not a `TYPE_USE` annotation on every occurrence of `String`. A framework may support this annotation under its own contract, rather than Java automatically binding arguments by the name `id`.

### 13.3. Metadata intended for a type checker

If the goal is to express nullability or immutability of **a type-use position**, especially where types appear in returns, parameters, generic elements, or `throws` types, `TYPE_USE` fits structurally. However, a type-use annotation has practical value only when there is a **convention + tooling** that understands its semantics. For nullability, keep libraries and analysis tools consistent.

An annotation can carry both `TYPE_USE` and a corresponding declaration target if framework design requires it, but document the meaning at each position and test with reflection/actual tooling to prevent misunderstandings.

## 14. Edge Cases When Using Reflection

### 14.1. Annotation absent at the read position

~~~java
TypeInfo info = method.getAnnotatedReturnType()
        .getAnnotation(TypeInfo.class);
~~~

`info` can be **null**, for instance if the method does not attach `@TypeInfo` to the return type, or the annotation lacks runtime retention. Do not call `info.value()` without checking first. A safe helper:

~~~java
// Illustrative snippet:
static String nameOrNone(java.lang.reflect.AnnotatedType type) {
    TypeInfo info = type.getAnnotation(TypeInfo.class);
    return info == null ? "(none)" : info.value();
}
~~~

### 14.2. Annotation on a generic element rather than the outer type

`List<@Role("element") String>` has the type-use annotation **on the argument** rather than on the outer `List` itself. `getAnnotatedReturnType().getAnnotation(Role.class)` can return null even though the `String` element type is marked. You must descend into `AnnotatedParameterizedType.getAnnotatedActualTypeArguments()`.

### 14.3. Annotation on an array component or dimension

With `String @Role []` and `@Role String[]`, the type-use position can differ. If you only read outer annotations and skip `AnnotatedArrayType.getAnnotatedGenericComponentType()`, you can miss component-level metadata. Test with real examples rather than guessing positions from annotation names.

### 14.4. `getDeclaredMethod` must locate the right method

Overloaded methods with the same name but different erased parameter types can carry different annotations. A reflection lookup by name alone without matching parameter types is insufficient. `getDeclaredMethod("find", String.class)` selects the method taking one `String` argument, not an overload taking `Integer`.

When working with generic/bridge methods, synthetic methods, and inherited APIs, identify the exact `Method` object and framework contract. Do not take annotations from one method and assume they are automatically copied onto every overload/override.

### 14.5. Annotations are not automatically inherited across overrides

`@Inherited` has specific behavior only for annotations on **class declarations**, not a general mechanism for inheriting method, parameter, or type-use annotations across overrides. When a class overrides a method, do not assume runtime reflection on the new method will yield the same type-use annotations as the parent method. If a framework needs a metadata inheritance policy, it must explicitly search related declarations.

### 14.6. Retention does not turn annotations into durable data structures for every tool

`RUNTIME` is suitable for applications using reflection, whereas if an annotation serves only a compile-time checker, runtime retention may be unnecessary. Choose the policy according to the **metadata consumer**, rather than defaulting every annotation to `RUNTIME`.

## 15. `throws` Annotations and the Checked/Unchecked Exception Boundary

A method can declare:

~~~java
// Illustrative snippet:
void download() throws @Role("network") java.io.IOException,
        @Role("interrupted") InterruptedException {
    // ...
}
~~~

`IOException` and `InterruptedException` are ordinary checked exceptions. Metadata on each **type-use in `throws`** does not remove the obligation to handle or declare exceptions under Java rules.

Conversely, `IllegalArgumentException` is an unchecked exception; it can be declared in `throws`, and even annotated as a type-use, yet callers are not forced to catch it solely because of that clause:

~~~java
// Illustrative snippet:
void validate() throws @Role("bad-input") IllegalArgumentException {
    throw new IllegalArgumentException("invalid");
}
~~~

An annotation on `IllegalArgumentException` does not turn an unchecked exception into a checked one. **The nature of the exception class** and Java's rules determine handling requirements, not the word `Role`.

### `throws` cannot annotate every error path from a method

Because `throws` lists *declared exception types*, unlisted runtime errors have no corresponding slot in `getAnnotatedExceptionTypes()`. Looking solely at `throws` metadata to build a list of "all possible errors" is inaccurate.

In application code, combine exception contracts, input validation, and appropriate resource handling (such as try-with-resources). Annotations add information; they do not replace these techniques.

## 16. Common Mistakes

| Misconception / Error | Why it is wrong | Fix |
| --- | --- | --- |
| `@Target(METHOD)` and `@Target(TYPE_USE)` are the same thing | One marks a declaration; the other marks a type position | Choose target according to the metadata to describe |
| Placing an annotation before return type always annotates the method | Syntactic position may represent `TYPE_USE` | Check the `@Target` definition and use the matching reflection API |
| A parameter has an annotation, so its type is definitely annotated | `PARAMETER` and `TYPE_USE` are different targets | Use `Parameter.getAnnotation` vs. `getAnnotatedParameterTypes` |
| `throws @Role IOException` makes the program auto-retry | Annotations do not execute retry policies | Design and test retry logic separately |
| `@NonNull` annotation blocks null on its own | Java does not auto-interpret arbitrary annotation semantics | Configure a checker and/or add runtime checks |
| Forgetting `@Retention(RUNTIME)` while expecting reflection to see it | `CLASS`/`SOURCE` are not exposed via standard runtime reflection | Choose retention matching your needs |
| `getReturnType()` reflects all generic annotations | Only returns raw return `Class` | Use `AnnotatedType` and traverse generic nodes |
| Treating `List<@Role String>` the same as `@Role List<String>` | Outer type position differs from element type | Distinguish container and type argument |
| Not checking `getAnnotation` result for null | Can cause NPE when annotation is absent | Check for null or use a helper |
| Assuming method annotations copy automatically on override | There is no general inheritance rule | Inspect the right method declaration and framework policy |
| Using `@Role` on `void` as a nullable value | `void` has no object return | Use a `METHOD` annotation to mark the method |
| Not distinguishing checked vs. unchecked exceptions | Annotations in `throws` do not determine exception kind | Rely on exception hierarchy and actual contracts |

## 17. Practice Exercises

**Exercise 1 — Classifying positions.** Given an annotation `@Mark` with `@Target(TYPE_USE)`, mark the return type, parameter type, and two exception types in `throws` of a method `read(String)`. Explain how many distinct type-use positions exist and why they do not form a single method-level annotation.

**Exercise 2 — Declaration vs. type-use.** Define `@Trace` with `@Target(METHOD)`, `@ParamName` with `@Target(PARAMETER)`, and `@ValidatedType` with `@Target(TYPE_USE)`. Place all three properly on a method. Use reflection to read the three annotations along their three respective paths.

**Exercise 3 — Retention.** Change `@Retention(RUNTIME)` on `@Role` to `SOURCE`, then observe whether reading via `getAnnotatedReturnType().getAnnotation(Role.class)` returns an object or null. Explain why this does not mean the annotation "does not exist in source".

**Exercise 4 — Generic metadata.** Write a method returning `Map<@Role("key") String, List<@Role("value") Integer>>` and use `AnnotatedParameterizedType` to descend into both type arguments. State which type checks/casts are needed to reach the deeply nested annotation.

**Exercise 5 — Annotation does not guarantee null safety.** Write a method accepting `@NonNull String` that returns the argument without checking. Try passing `null` on standard Java with a custom annotation. Then add `Objects.requireNonNull` and compare behaviors.

**Exercise 6 — Annotated `throws`.** Define a `load()` method with `throws @Role("io") IOException, @Role("state") IllegalStateException`, then print the `Role` annotations using `getAnnotatedExceptionTypes()`. Compare with `getExceptionTypes()` and explain why all runtime exceptions cannot be inferred from `throws` metadata alone.

**Exercise 7 — Contract design.** An API returns `List<String>`, takes a user ID, and can throw `IOException`. Decide which requirements should be method-level annotations, which belong on return type/element type/parameter type/throws type, and which must be enforced by the application or type checker. Write tests with null input, an empty list, real exceptions, and reflection metadata.

## 18. Checklist Before Using Type-Use Annotations in a Project

- **Target goal:** does the metadata belong to a *method/parameter declaration* or a *type-use position*?
- **Target:** have `TYPE_USE`, `METHOD`, or `PARAMETER` been declared accurately for the need?
- **Retention:** is runtime reflection required? Is `RUNTIME` used in the right places?
- **Return:** is the annotation on the outer return type or an inner type argument?
- **Parameter:** are you reading `getAnnotatedParameterTypes()` when type annotations are truly needed?
- **Throws:** have you annotated each exception type individually and read `getAnnotatedExceptionTypes()` correctly?
- **Semantics:** is there tooling that understands the annotation, or is it metadata only?
- **Nullability:** is there real runtime enforcement or a static checker rather than just naming an annotation `@NonNull`?
- **Version:** do the Java 17+ examples use APIs such as `String.strip`/`List.of` matching the project's compatibility level?
- **Testing:** have you tested absent annotations, non-`RUNTIME` retention, nested generic types, and overloads/overrides where needed?

## 19. Summary

- `@Target(ElementType.TYPE_USE)` allows attaching annotations to **types being used**: return types, parameter types, and individual exception types in `throws`. This capability dates from Java 8 and remains in use today.
- Distinguish **declaration annotations** (`METHOD`, `PARAMETER`) from **type-use annotations** (`TYPE_USE`). They may look adjacent in syntax yet are read via different reflection APIs.
- With runtime retention, use `Method.getAnnotatedReturnType()`, `getAnnotatedParameterTypes()`, and `getAnnotatedExceptionTypes()`. For generic type arguments and arrays, descend into the `AnnotatedType` tree using the appropriate subtypes.
- Annotations **do not automatically** check null, validate values, or handle exceptions. A contract takes real effect only when code, a framework, or tooling understands and enforces/verifies it.
- Sustainable annotation design starts from a clear purpose, correct placement, appropriate retention, and both compile-time and runtime tests.