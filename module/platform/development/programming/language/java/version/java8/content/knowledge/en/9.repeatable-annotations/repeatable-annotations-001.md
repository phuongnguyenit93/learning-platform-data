# @Repeatable and Multiple Annotations of the Same Type in Java

## 1. Why does Java need repeatable annotations?

An annotation is metadata attached to program elements such as a class, method, field, parameter, or type use. Before repeatable annotations, if you wanted to attach multiple values of **the same annotation type** to a single element, you typically had to place them inside a container-style annotation:

~~~java
// Illustrative snippet using explicit container syntax:
@Roles({@Role("reader"), @Role("writer")})
class AccountService {}
~~~

Since **Java 8**, `@Repeatable` allows a more direct and convenient syntax:

~~~java
// Illustrative snippet, assuming Role is declared with @Repeatable(Roles.class):
@Role("reader")
@Role("writer")
class AccountService {}
~~~

The two forms are related: **repeatable annotations do not eliminate the container**. They use a valid **containing annotation type** (container annotation) to represent multiple annotations of the same type. The shorthand syntax lets each annotation express a separate intent, yet runtime reflection or bytecode-reading tools still need to understand the container.

Real-world use cases: a component supporting multiple authorization roles, multiple classification labels, multiple validation routes, or multiple independent configurations. Having multiple annotations of the same type **does not automatically** make the program enforce authorization, register routes, or run validators; the library or annotation-processing code must implement that logic.

This lesson focuses on `@Repeatable`, container structure, `@Target`/`@Retention` rules, how to inspect multiple annotations using Java reflection, single vs. multiple repetition cases, `@Inherited` inheritance, type-use, and common pitfalls. All of this knowledge still applies on modern JDKs.

## 2. The required pair: repeatable annotation and container

To create a repeatable `@Role` annotation, declare **two annotation types**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Roles.class)
@interface Role {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Roles {
    Role[] value();
}
~~~

This is an **illustrative annotation definition snippet**; it can be placed as top-level declarations in the same package (without needing `public`) or as nested types inside a class. Complete runnable examples appear in later sections.

### Meaning of each part

1. `@interface Role` declares the base annotation type that we want to write multiple times.
2. `@Repeatable(Roles.class)` declares **`Roles` as the container of `Role`**.
3. `@interface Roles` defines an element `value()` of type **`Role[]`**. This is a core requirement; you cannot arbitrarily replace it with `List<Role>` or `String[]`.
4. `@Target(ElementType.TYPE)` allows usage on class/interface/enum declarations and corresponding type declaration locations; it does **not** automatically allow usage on a method or any type-use.
5. `@Retention(RetentionPolicy.RUNTIME)` retains metadata for Java reflection at runtime. If used only for compile-time code analysis, you can choose another suitable retention policy.
6. Even though `@Repeatable` is on `Role`, **`Roles` remains an independent annotation type**, with its own `@Target` and `@Retention` that must satisfy compatibility constraints.

When a class has:

~~~java
@Role("reader")
@Role("writer")
class AccountService {}
~~~

the compiler can represent the repeated values through the `@Roles` container, similar to:

~~~java
@Roles({
    @Role("reader"),
    @Role("writer")
})
class AccountService {}
~~~

You should think of this as a **metadata storage and retrieval mechanism**, not as Java creating two implementation classes, two business proxies, or automatically invoking two methods.

## 3. `@Repeatable` does not mean the annotation is allowed everywhere

`@Repeatable` is a Java meta-annotation used on the **declaration of an annotation type**:

~~~java
@Repeatable(Tags.class)
@interface Tag {
    String value();
}
~~~

Do not write `@Repeatable` directly on a business class to "enable repetition for that class". `Tag` itself is marked as repeatable; from there, `@Tag` can appear multiple times on elements permitted by `@Target`.

Each annotation type has an **applicability scope**:

| Target | Example valid locations |
| --- | --- |
| `ElementType.TYPE` | Class, interface, or enum declaration |
| `ElementType.METHOD` | Method declaration |
| `ElementType.FIELD` | Field declaration |
| `ElementType.PARAMETER` | Formal parameter declaration |
| `ElementType.CONSTRUCTOR` | Constructor declaration |
| `ElementType.TYPE_USE` | Locations where a type is used: return type, generic argument, cast, parameter type, etc. |
| `ElementType.TYPE_PARAMETER` | Type parameter declaration, e.g., `<@Mark T>` |

Targets have different meanings: `TYPE` is a type declaration, which is not synonymous with `TYPE_USE` (a type-use location). If you want `@Role` to be repeatable on classes and methods, a sensible configuration is `@Target({ElementType.TYPE, ElementType.METHOD})` on **both the base annotation and the container**.

When designing a `Role`/`Roles` pair, the allowed targets of the container must be **compatible with** the targets of the repeatable annotation according to Java rules. The simplest approach is to give them the **same `@Target` set**. Do not arbitrarily narrow the container's target such that the compiler cannot store a group of annotations at a permitted location.

## 4. Rules for the container: not just a nice name

A valid container must satisfy specific Java constraints:

- Have an element named **`value`** returning an **array of the exact base annotation type**, e.g., `Role[] value();`.
- If the container declares other elements, those elements must have **default values**, so the compiler can synthesize the container for a group of repeated annotations without missing arguments.
- The `@Retention` policy of the container **must not be shorter** than the retention policy of the base annotation. When runtime reflection is needed, set **both** to `RUNTIME`.
- `@Target` must be valid and sufficiently compatible with the locations where the base annotation is used.
- If the base annotation uses `@Documented`, the container must also have `@Documented`.
- If the base annotation uses `@Inherited`, the container must also have `@Inherited`.

An **intentionally invalid** definition:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Roles.class)
@interface Role { String value(); }

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Roles {
    String[] value(); // Wrong: must be Role[], not String[].
}
~~~

This is a compile-time error example, not code to run. Fix it with `Role[] value();`.

### What if you want the container to have additional attributes?

For example:

~~~java
@interface Roles {
    Role[] value();
    String source() default "manual";
}
~~~

This snippet only illustrates that additional elements must have **`default`**; in real usage, you must declare full `@Retention`, `@Target`, and the `@Repeatable` link. Although valid in an appropriate design, extra metadata on the container can cause semantic differences between direct repetition and explicit container representation. Avoid adding unnecessary elements, or clearly document the rules for annotation consumers.

## 5. Complete runnable example 1: writing multiple `@Tag` annotations and reading via reflection

Create the file **RepeatableTagsDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.util.Arrays;

public class RepeatableTagsDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target({ElementType.TYPE, ElementType.METHOD})
    @Repeatable(Tags.class)
    @interface Tag {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target({ElementType.TYPE, ElementType.METHOD})
    @interface Tags {
        Tag[] value();
    }

    @Tag("fast")
    @Tag("safe")
    static final class Job {
        @Tag("audit")
        @Tag("idempotent")
        public void execute() {}
    }

    static String values(Tag[] tags) {
        String[] names = Arrays.stream(tags)
                .map(Tag::value)
                .toArray(String[]::new);
        return Arrays.toString(names);
    }

    public static void main(String[] args) throws Exception {
        Tag[] onClass = Job.class.getAnnotationsByType(Tag.class);
        Method method = Job.class.getDeclaredMethod("execute");
        Tag[] onMethod = method.getAnnotationsByType(Tag.class);

        System.out.println("class=" + values(onClass));
        System.out.println("method=" + values(onMethod));
        System.out.println("direct-tag=" +
                (Job.class.getAnnotation(Tag.class) != null));
        System.out.println("container=" +
                (Job.class.getAnnotation(Tags.class) != null));
        System.out.println("raw-count=" +
                Job.class.getDeclaredAnnotations().length);
    }
}
~~~

Compile and run with JDK 17+; the APIs used for repeatable annotations have existed since Java 8:

~~~bash
javac RepeatableTagsDemo.java
java RepeatableTagsDemo
~~~

**Exact stdout:**

~~~text
class=[fast, safe]
method=[audit, idempotent]
direct-tag=false
container=true
raw-count=1
~~~

Explanation:

1. `getAnnotationsByType(Tag.class)` retrieves **the `@Tag` annotations of the requested type**, including `@Tag` instances contained indirectly inside `@Tags`.
2. `getAnnotation(Tag.class)` **does not unwrap the container automatically**; with two `@Tag` annotations wrapped inside a `@Tags`, it returns `null`, so `direct-tag=false`.
3. `getAnnotation(Tags.class)` sees the runtime container; since there are two repeated `@Tag` annotations, `container=true`.
4. `getDeclaredAnnotations()` returns annotations declared directly on the class at the top level, without unwrapping `@Tags`. In this example there is only one container, so `raw-count=1`.
5. `Job.execute()` has its own group of `@Tag` annotations on the method. Annotations on the class are not automatically attached to this method.

Most importantly: **the `ByType` APIs are designed to handle repeatable annotations**. Do not call `getAnnotation(Tag.class)` and assume a class has no `@Tag` when the source code contains multiple `@Tag` annotations.

## 6. One annotation vs. multiple annotations: storage representation changes

Given `@Role` and `@Roles` definitions with runtime retention:

~~~java
@Role("solo")
class One {}

@Role("read")
@Role("write")
class Many {}

@Roles({@Role("admin"), @Role("internal")})
class Explicit {}
~~~

The three declarations above are **illustrative snippets** that can be assembled into the program in the next section.

Understand the three cases:

- **Only one `@Role`**: typically `@Role` is directly present; the compiler does not need to synthesize a container just to represent a single annotation.
- **Multiple `@Role`**: annotations of the same type are represented via the `@Roles` container at that location.
- **Writing `@Roles({...})` explicitly**: the container is directly present, holding the array of `@Role` instances inside.

In all three cases, you should use `getAnnotationsByType(Role.class)` when the goal is to **retrieve all roles**. This reduces coupling to whether the annotation group was written using repeated syntax or an explicit container.

### "One annotation" is about count, not value

Two identical annotations are still two declarations:

~~~java
@Role("reader")
@Role("reader")
class Duplicated {}
~~~

Java does not automatically deduplicate them just because their `value` is equal. If a framework wants to treat duplicate roles as a single item, it must handle deduplication according to its own rules. Reflection returns metadata matching the declared structure; it does not merge business values automatically.

## 7. Complete runnable example 2: direct, repeated, and explicit container

Create the file **RepeatableFormsDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Arrays;

public class RepeatableFormsDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    @Repeatable(Roles.class)
    @interface Role {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    @interface Roles {
        Role[] value();
    }

    @Role("solo")
    static class One {}

    @Role("read")
    @Role("write")
    static class Many {}

    @Roles({@Role("admin"), @Role("internal")})
    static class Explicit {}

    static String values(Class<?> type) {
        String[] names = Arrays.stream(
                type.getAnnotationsByType(Role.class)
        ).map(Role::value).toArray(String[]::new);
        return Arrays.toString(names);
    }

    static void show(String label, Class<?> type) {
        boolean direct = type.getAnnotation(Role.class) != null;
        boolean container = type.getAnnotation(Roles.class) != null;
        System.out.println(label + ": direct=" + direct
                + ", container=" + container
                + ", values=" + values(type));
    }

    public static void main(String[] args) {
        show("one", One.class);
        show("many", Many.class);
        show("explicit", Explicit.class);
    }
}
~~~

Compile and run:

~~~bash
javac RepeatableFormsDemo.java
java RepeatableFormsDemo
~~~

**Exact stdout:**

~~~text
one: direct=true, container=false, values=[solo]
many: direct=false, container=true, values=[read, write]
explicit: direct=false, container=true, values=[admin, internal]
~~~

Conclusions from the program:

- `getAnnotation(Role.class)` only looks for a single `Role` annotation according to the singular API; it **does not return elements inside a container** when multiple `Role` annotations are stored via `Roles`.
- `getAnnotation(Roles.class)` reads the container directly if present.
- `getAnnotationsByType(Role.class)` retrieves all `Role` instances across single-annotation, multi-annotation, and explicit-container cases.
- For a group of multiple annotations, the order in the value array reflects the declaration order in the example. Even so, in business logic you should not rely on annotation order in place of a clearly defined priority field if order truly carries processing semantics.

## 8. Comparing reflection APIs: not every API "unwraps" the container

The following Java reflection APIs are central:

| API | Returns | Unwraps repeatable container? | Considers `@Inherited` on classes? |
| --- | --- | --- | --- |
| `getAnnotation(Tag.class)` | `Tag` or `null` | Does not automatically unwrap multiple `Tag` instances | Yes, per direct/declared/inherited annotation rules |
| `getAnnotationsByType(Tag.class)` | `Tag[]` | **Yes** | Yes, if `@Inherited` policy applies |
| `getDeclaredAnnotation(Tag.class)` | `Tag` or `null` | Does not automatically unwrap container | No |
| `getDeclaredAnnotationsByType(Tag.class)` | `Tag[]` | **Yes** | Does not consider inherited annotations |
| `getAnnotations()` | `Annotation[]` | Does not automatically unwrap container | Yes, per general rules |
| `getDeclaredAnnotations()` | `Annotation[]` | Does not automatically unwrap container | No |

`Class`, `Method`, `Field`, and several other reflection objects expose these APIs through `AnnotatedElement`. Use `getAnnotationsByType` or `getDeclaredAnnotationsByType` for **repeatable annotations** when you want to read multiple logical values of the same type.

### "Directly present" vs. "indirectly present"

In the context of repeatable annotations:

- **Directly present**: an annotation of type `Tag` appears directly on the runtime element being inspected, such as a single `@Tag`.
- **Indirectly present**: a `Tags` container is directly present and `Tag` elements reside in `Tags.value()`.
- The `getAnnotationsByType(Tag.class)` API recognizes both forms according to reflection rules, and for classes can also consider inheritance when `@Inherited` conditions are met.
- The `getAnnotation(Tag.class)` API does not unwrap `Tags.value()` to return a first element. It does not pick an "arbitrary" `Tag` out of the repeated values.

If you need to iterate over values in a container manually, you can write:

~~~java
// Illustrative snippet:
Tags container = SomeClass.class.getAnnotation(Tags.class);
if (container != null) {
    for (Tag tag : container.value()) {
        System.out.println(tag.value());
    }
}
~~~

However, this approach does not automatically cover the case of a single direct `@Tag`. That is why using `getAnnotationsByType(Tag.class)` is usually the better choice.

## 9. `@Retention` determines whether annotations can be read at runtime

`@Repeatable` does not automatically keep an annotation around until runtime.

| Retention | What is available to runtime reflection? | When to use? |
| --- | --- | --- |
| `SOURCE` | Annotation not visible at runtime | Annotation processors / source-level checks |
| `CLASS` | Metadata may exist in the class file, but not reflected via standard runtime APIs | Appropriate bytecode / compile-time tools |
| `RUNTIME` | Reflection can read it when accessing the right element/location | Runtime configuration frameworks, introspection, test metadata |

When you want to use `getAnnotationsByType` in a running application, declare `@Retention(RUNTIME)` on both the repeatable annotation and the container.

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Repeatable(Tags.class)
@Target(ElementType.TYPE)
@interface Tag {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Tags {
    Tag[] value();
}
~~~

If either type violates retention compatibility rules, the compiler may report an error on the annotation definition. If both have only `CLASS` or `SOURCE`, not seeing values via runtime reflection is expected behavior per the contract, not "broken reflection".

### RUNTIME is not needed for every case

A source-code analysis tool can read annotations via compile-time annotation processing APIs with `SOURCE` retention if that satisfies its purpose. Do not raise retention "just to be safe": choose the level matching **who consumes the metadata**, when, and in what environment.

## 10. `@Inherited`: do subclasses receive repeatable annotations?

`@Inherited` is a meta-annotation that allows certain annotations on a **class declaration** to be found through the superclass relationship when reflecting on a subclass. It does **not** mean every method, field, or interface automatically inherits repeatable annotations.

If you want a repeatable annotation to support `@Inherited`, both the base annotation and the container must declare `@Inherited` according to Java rules:

~~~java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Labels.class)
@interface Label {
    String value();
}

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Labels {
    Label[] value();
}
~~~

This is an illustrative snippet; you need to import `java.lang.annotation.Inherited` and the other meta-annotations.

### Key inheritance principles

- If the subclass does **not** directly/indirectly declare the searched annotation type, `getAnnotationsByType(Label.class)` can find labels from the superclass when both `@Inherited` configuration and class relationship requirements are met.
- If the subclass has its **own annotation of the same type**, it typically **shadows** the inherited values: it does not automatically append all superclass labels into the subclass's label array.
- `getDeclaredAnnotationsByType(Label.class)` searches only the class being reflected upon and does not read the superclass.
- Superclass annotation inheritance is **different** from `implements` interface relationships: `@Inherited` does not automatically pull annotations from interfaces that a class implements.
- `@Inherited` does not act as a mechanism that copies metadata from an overridden method to an overriding method.

For authorization, auditing, or policy routing systems, do not assume inheritance/accumulation rules from the name `@Inherited` alone. The framework must specify whether it uses default reflection or walks superclasses/interfaces itself to combine policies.

## 11. Complete runnable example 3: `@Repeatable` combined with `@Inherited`

Create the file **InheritedRepeatableDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Arrays;

public class InheritedRepeatableDemo {

    @Inherited
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    @Repeatable(Labels.class)
    @interface Label {
        String value();
    }

    @Inherited
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    @interface Labels {
        Label[] value();
    }

    @Label("base-A")
    @Label("base-B")
    static class Base {}

    static class Child extends Base {}

    @Label("child")
    static class Own extends Base {}

    static String values(Label[] labels) {
        String[] result = Arrays.stream(labels)
                .map(Label::value)
                .toArray(String[]::new);
        return Arrays.toString(result);
    }

    public static void main(String[] args) {
        System.out.println("base=" +
                values(Base.class.getAnnotationsByType(Label.class)));

        System.out.println("child=" +
                values(Child.class.getAnnotationsByType(Label.class)));

        System.out.println("child-declared=" +
                values(Child.class.getDeclaredAnnotationsByType(Label.class)));

        System.out.println("own=" +
                values(Own.class.getAnnotationsByType(Label.class)));
    }
}
~~~

Compile and run on JDK 17+:

~~~bash
javac InheritedRepeatableDemo.java
java InheritedRepeatableDemo
~~~

**Exact stdout:**

~~~text
base=[base-A, base-B]
child=[base-A, base-B]
child-declared=[]
own=[child]
~~~

For `Child`, there is no `@Label` declared on the class itself, so `getAnnotationsByType` retrieves the inherited values from `Base`, while `getDeclaredAnnotationsByType` is empty. For `Own`, the class has its own `@Label("child")`, so the result from `getAnnotationsByType` is `[child]`, **not** automatically merged with `base-A` and `base-B`.

This difference easily causes bugs if a framework expects a policy that "accumulates all permissions/roles from all superclasses". To achieve accumulation, the framework must build its own rules and traverse the hierarchy if that is truly a requirement.

## 12. Repeating annotations on `TYPE_USE` and reflection via `AnnotatedType`

Java 8 supports annotations on **type-use locations**. Repeatable annotations can also have `@Target(TYPE_USE)`, allowing the same type use to be marked with multiple pieces of metadata.

For example:

~~~java
// Illustrative snippet:
@Mark("source")
@Mark("trusted")
String value;
~~~

Depending on placement and `@Target`, two `@Mark` annotations can mark the **type-use** on `String` rather than the field declaration. With return types and parameter types, this placement is clearer:

~~~java
// Illustrative snippet, @Mark has @Target(TYPE_USE):
public @Mark("return-a") @Mark("return-b") String read(
        @Mark("input-a") @Mark("input-b") String input
) {
    return input;
}
~~~

To retrieve annotations on the return type, use **`Method.getAnnotatedReturnType()`**. To read them on a parameter's type, use **`Method.getAnnotatedParameterTypes()`**; these two APIs return `AnnotatedType` objects, on which you can call `getAnnotationsByType(Mark.class)` to unwrap the container.

Do not confuse them with `Method.getAnnotation(...)` on the method declaration or `Parameter.getAnnotation(...)` on the parameter declaration. If an annotation only has `TYPE_USE`, it is not a declaration annotation of the method/parameter.

## 13. Complete runnable example 4: `@Repeatable` on return and parameter types

Create the file **RepeatableTypeUseDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Method;
import java.util.Arrays;

public class RepeatableTypeUseDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @Repeatable(Marks.class)
    @interface Mark {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @interface Marks {
        Mark[] value();
    }

    static final class Store {
        public @Mark("return-a") @Mark("return-b") String read(
                @Mark("input-a") @Mark("input-b") String input
        ) {
            return input;
        }
    }

    static String values(AnnotatedType type) {
        String[] result = Arrays.stream(
                type.getAnnotationsByType(Mark.class)
        ).map(Mark::value).toArray(String[]::new);
        return Arrays.toString(result);
    }

    public static void main(String[] args) throws Exception {
        Method method = Store.class.getDeclaredMethod(
                "read", String.class);

        System.out.println("return=" +
                values(method.getAnnotatedReturnType()));

        System.out.println("parameter=" +
                values(method.getAnnotatedParameterTypes()[0]));

        System.out.println("value=" +
                new Store().read("Java"));
    }
}
~~~

Compile and run with JDK 17+ (type-use and repeatable annotation features have been available since Java 8):

~~~bash
javac RepeatableTypeUseDemo.java
java RepeatableTypeUseDemo
~~~

**Exact stdout:**

~~~text
return=[return-a, return-b]
parameter=[input-a, input-b]
value=Java
~~~

`Mark` declares only `@Target(TYPE_USE)`. In the example, it marks two different type locations and can be repeated at **each location**. `getAnnotationsByType(Mark.class)` is a general API of `AnnotatedElement`, so it also works on the appropriate `AnnotatedType`.

### What if the type is inside a generic?

For example, `List<@Mark("checked") @Mark("normalized") String>` has annotations on the **type argument `String`**, not necessarily on the outer `List`. Reflection must navigate through `AnnotatedParameterizedType.getAnnotatedActualTypeArguments()`, then call `getAnnotationsByType(Mark.class)` on the corresponding argument. Do not inspect only the outer return type's annotations and conclude there is no `Mark`.

### What if an annotation has multiple targets?

An annotation allowed on both `TYPE_USE` and `PARAMETER` may appear in adjacent syntactic positions. Therefore, when you need to test metadata accurately on a **parameter declaration** versus a **parameter type**, distinguish `Method.getParameters()[i]` from `Method.getAnnotatedParameterTypes()[i]` and choose the appropriate API.

## 14. `@Repeatable` does not require multiple values

Marking an annotation repeatable means it is **allowed to repeat**, not **required to repeat**. Valid syntax:

~~~java
@Tag("only-one")
class A {}
~~~

and also:

~~~java
@Tag("first")
@Tag("second")
class B {}
~~~

When building a framework that reads metadata, test both forms. A system that only checks the container will miss the single direct annotation case. Conversely, a system that only calls `getAnnotation(Tag.class)` will miss the multi-annotation group.

### Should at least two values always be required?

Do not impose that constraint on `@Repeatable` itself. If business rules require at least two labels, **framework validation** should check the number of elements returned by `getAnnotationsByType` and report a clear configuration error.

### Annotation values are still restricted

An annotation member such as `String value()`, `int priority()`, `Class<?> handler()`, or an enum is metadata, not an arbitrary business method. You cannot make `value()` return `List<String>` merely to represent multiple roles more easily; valid annotation element types follow Java language rules. With repeatable annotations, the container already has `Role[] value()`, and Java supports writing `@Role` multiple times.

## 15. Repeatable annotations vs. annotation arrays: which to choose?

Two designs can both convey "multiple values" while serving slightly different goals:

**A. A single annotation containing an array of values:**

~~~java
@AllowedRoles({"reader", "writer"})
class Api {}
~~~

**B. Multiple annotations of the same type:**

~~~java
@Role("reader")
@Role("writer")
class Api {}
~~~

The snippets only illustrate usage; `@AllowedRoles`, `@Role`, and the container must be defined to run.

### Repeatable annotations excel when each element has its own structure

Suppose each role has `name`, `scope`, and `priority`; writing multiple `@Role(...)` annotations keeps entries separate, making them easy to add/remove, easy to read in diffs, and easy to evolve in the API.

~~~java
@Role(name = "reader", scope = "books", priority = 10)
@Role(name = "writer", scope = "reports", priority = 20)
class Api {}
~~~

When only a simple list of strings is needed and individual elements have no separate semantics, an annotation containing a `String` array may suffice. **Choose based on the metadata contract, not syntax trends.**

### Is priority ordering supported?

Reflection can return multiple annotations in the order they are contained. However, if **business priority** matters (e.g., which rule wins on conflict), specify it via a `priority` member, a stable order, or a documented algorithm. Do not assume that "the annotation written first will always run first" unless the framework guarantees it.

## 16. Common compile-time errors

### 16.1. Forgetting `@Repeatable`

~~~java
@interface Flag {
    String value();
}

@Flag("a")
@Flag("b")
class Broken {}
~~~

**Intentionally fails to compile**: `Flag` has not been marked repeatable, so it cannot be used multiple times of the same type on one element. Define the container and `@Repeatable(Container.class)` properly.

### 16.2. Container has the wrong type for member `value`

~~~java
@Repeatable(Flags.class)
@interface Flag {
    String value();
}

@interface Flags {
    String[] value(); // Wrong: must be Flag[].
}
~~~

**Intentionally fails to compile** because the container does not have `Flag[] value()`.

### 16.3. Container lacks a compatible `@Target`

If `Flag` is repeated on a method while container `Flags` is only allowed on classes, the compiler cannot validly represent the `Flag` group on the method. Keep targets compatible, ideally the same target set for both.

### 16.4. Container retention is shorter than the base annotation

If the base annotation has `RUNTIME` while the container has only `CLASS`, the repeatable container configuration is invalid. Use the same retention when values need to be read by reflection at runtime.

### 16.5. Inconsistent use of `@Inherited`

If `Flag` has `@Inherited` while container `Flags` does not, the repeatable definition fails the corresponding constraint. When class annotation inheritance is desired, declare it appropriately on **both**.

### 16.6. Confusing the container with the base annotation

Because `Flag` and `Flags` are two distinct annotation types, `getAnnotation(Flag.class)` is not guaranteed to return a `Flag` from `Flags.value()`. Call `getAnnotationsByType(Flag.class)` to read repeated instances.

### 16.7. Reading the annotation from the wrong element

`Class.getAnnotationsByType(...)` reads the class; `Method.getAnnotationsByType(...)` reads the method. If an annotation is on a **parameter's type**, read `Method.getAnnotatedParameterTypes()[i]`; it will not be found automatically via `Parameter.getAnnotation`.

## 17. Runtime nature: annotations do not execute logic on their own

For example:

~~~java
@Role("reader")
@Role("writer")
class ReportService {}
~~~

This syntax does **not** automatically have any of the following effects:

- Check whether the current account has reader/writer permissions.
- Decide between "reader AND writer" or "reader OR writer".
- Automatically register two HTTP routes, two jobs, or two listeners.
- Guarantee processing priority, uniqueness of values, or protection against misconfiguration.
- Automatically change policy when a class is loaded or an object is instantiated.

Those are the responsibility of the **annotation-consuming code/framework**. It must read `getAnnotationsByType(Role.class)`, define how to combine them, validate that values are legal, and execute tested behavior.

### Consumer boundary conditions

A good processor or runtime loader should handle:

1. **No annotations:** return an empty array and apply a clear default policy.
2. **One annotation:** readable even when there is no container.
3. **Multiple annotations:** unwrap the container with the right type.
4. **Duplicate values:** decide whether to preserve, reject, or deduplicate.
5. **Conflicting values:** report a configuration error or apply specified precedence.
6. **Missing annotations at runtime:** check `RetentionPolicy`, `Target`, how the class is loaded, and the right reflection object.
7. **Inheritance:** decide whether to read superclasses, merge policies, or ignore interfaces.
8. **Annotations on type-use:** navigate into the right `AnnotatedType`, especially generic elements.
9. **Version:** ensure the JDK/tools in use actually support repeatable annotation syntax (Java 8+) and the other APIs used in examples.

## 18. Designing maintainable repeatable APIs

When publishing a repeatable annotation for multiple modules to use, pay attention to:

**Name the container clearly.** `@Role`/`@Roles` and `@Tag`/`@Tags` are readable pairs. The container name should make sense even when users write it directly.

**Keep metadata and logic separate.** `@Role` describes data; enforcing permissions belongs to the authorization system's code. This allows testing rules without depending on a single reflection reading approach.

**Maintain API compatibility.** When changing `@Target`, `@Retention`, or element types of a published annotation, consider compiled code and consuming tools. Removing or renaming `value()` on the container is a breaking change.

**Set intentional fallback policies.** When `@Role` is absent, the system must know whether to deny by default or allow by default. Especially for security, do not turn the absence of an annotation into broad access without a contract.

**Verify reflection with runtime tests.** Every public API should have tests for single annotation, multiple annotations, explicit container, retention, and inheritance if applicable.

**Do not use repeatable for everything.** If the data is essentially an undifferentiated list of entries, an annotation holding an array may be simpler. If each entry has distinct configuration, repeatable usually reads better.

## 19. Minimum test matrix

| Scenario | Expected result when calling `getAnnotationsByType(T.class)` |
| --- | --- |
| No annotations | Empty array |
| One direct `@T` | One-element array |
| Two repeated `@T` | Two-element array |
| Explicit container with two `@T` | Two-element array |
| Two `@T` with the same value | Array still has two elements; not automatically deduplicated |
| `@T` with `SOURCE` retention read at runtime | Not visible |
| `@T` on method, read from Class | Not visible on Class |
| Repeated on return type, read via `Method.getAnnotation(T.class)` | Does not automatically see that type-use annotation |
| Subclass without declaration, superclass with proper `@Inherited` | Can receive inherited annotations |
| Subclass declaring same type itself, proper `@Inherited` | Result reflects subclass's annotations, not automatically appended to superclass's |
| Subclass only implements an annotated interface | Does not automatically inherit via `@Inherited` |
| Wrong container target/retention | Error when declaring or compiling the repeatable annotation |

For real frameworks, add tests for business policy branches: priority, duplicates, authorization, configuration errors, and behavior when annotations are not retained.

## 20. Practice exercises

**Exercise 1 — Declare a valid container.** Create `@Permission` with member `String action()`, repeatable via `@Permissions`. Allow usage on classes and methods, retaining metadata until runtime. Write two `@Permission(action = "...")` annotations on a class and read them with `getAnnotationsByType(Permission.class)`.

**Exercise 2 — Why do reflection results differ?** For a class with two `@Tag` annotations, compare `getAnnotation(Tag.class)`, `getAnnotation(Tags.class)`, `getAnnotationsByType(Tag.class)`, and `getDeclaredAnnotations()`. Explain when the container appears.

**Exercise 3 — One vs. multiple annotations.** Create three classes: one with a single `@Role`, one with three `@Role` annotations, and one using explicit `@Roles({...})`. Write a method using `getAnnotationsByType(Role.class)` to print the value array in all three cases.

**Exercise 4 — Ordering and duplicate values.** Declare two `@Rule(priority = 10)` annotations of the same type, then build a validator that rejects duplicate priorities according to your policy. Explain why `@Repeatable` does not prevent duplicates.

**Exercise 5 — Inheritance.** Declare `@Inherited` on both the base annotation and container. Place two annotations on a superclass, create a subclass with no declarations, and another subclass with its own annotation. Compare `getAnnotationsByType` and `getDeclaredAnnotationsByType`. Try repeating this with an interface and explain the difference.

**Exercise 6 — Type-use.** Create a repeatable `@Qualifier` with `@Target(TYPE_USE)` and `RUNTIME`. Use two `@Qualifier` annotations on a return type and two on a parameter type. Read both using `AnnotatedType.getAnnotationsByType`.

**Exercise 7 — Inspect definition errors.** Intentionally create a container with `String[] value()`, an invalid target, and shorter retention than the base annotation. Read the compiler messages and fix each error to obtain a valid annotation pair. Do not keep invalid code in the final program.

**Exercise 8 — Real system design.** A service declares multiple `@RetryPolicy` annotations with `exception`, `maxAttempts`, and `delay`. Explicitly define the rule selection order, overlap handling, `maxAttempts` limits, and avoidance of retrying non-idempotent operations. Annotations are only metadata; runtime code must execute with proper controls.

## 21. Code review checklist

- Is `@Repeatable(Container.class)` placed on the **base annotation type**?
- Does the container have exact **`OriginalAnnotation[] value()`**?
- If the container has other elements, do they have default values?
- Do both types have **compatible** `@Target` and `@Retention`?
- If `@Inherited` or `@Documented` is needed, does the container have the required matching meta-annotation?
- Does the consumer use `getAnnotationsByType` instead of only `getAnnotation` for repeatable cases?
- Have **0 / 1 / multiple** annotations of the same type and explicit containers been tested?
- If the annotation is on `TYPE_USE`, is the right `AnnotatedType` being read?
- Are policies for duplicates, conflicts, ordering, and inheritance clearly documented?
- Is there an actual framework/tool consuming the metadata, rather than assuming annotations do the work themselves?
- Does the target version support Java 8+ and the APIs used in the examples?

## 22. Summary

`@Repeatable` allows using **multiple annotations of the same type on a valid element**, but requires a **container annotation** whose `value()` returns an array of the exact base annotation, along with related `@Target`, `@Retention`, `@Inherited`, and `@Documented` constraints.

In runtime reflection, **`getAnnotationsByType(T.class)`** is the essential API for reading single annotations, repeated groups, and explicit containers completely. APIs that only read direct annotations such as `getAnnotation(T.class)` may not see `T` when multiple `T` instances are wrapped in a container.

Finally, **repeatable annotations are metadata, not automatic behavior**. You need clear processing policies for duplicates, ordering, inheritance, type-use locations, and invalid values. That approach continues to apply in modern Java.
