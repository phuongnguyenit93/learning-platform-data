# Direct, Contained, and Inherited Annotations in Java

## 1. Why does reflection return different results for the same annotation?

When working with annotations in Java, especially **repeatable annotations** (`@Repeatable`) introduced in Java 8, the question "Does this class have the `@Rule` annotation?" does not have a single answer without specifying **which rule we want to read by**.

A `@Rule` annotation can be:

1. **Declared directly** on the element under inspection, e.g., `@Rule("a") class A {}`.
2. **Contained inside a containing annotation (container)**, e.g., two `@Rule` annotations represented by the compiler through `@Rules({ ... })`.
3. **Found via inheritance from a superclass** if it is a **class declaration** annotation, marked `@Inherited`, and meets Java reflection conditions.

These three situations have distinct terms in Java documentation: *directly present*, *indirectly present*, *present*, and *associated*. Understanding them explains why `getAnnotation(Rule.class)`, `getAnnotationsByType(Rule.class)`, `getDeclaredAnnotation(Rule.class)`, and `getDeclaredAnnotationsByType(Rule.class)` can return different results without it **being a compiler bug**.

Example:

~~~java
// Illustrative snippet: @Rule repeatable via @Rules, RUNTIME retention.
@Rule("read")
@Rule("write")
class DocumentService {}
~~~

When calling `getAnnotation(Rule.class)`, the result may be `null` because `Rule` itself is not directly at the outermost reflection level; instead, a `Rules` container holds two `Rule` elements. Calling `getAnnotationsByType(Rule.class)` retrieves **both `Rule` instances**.

Conversely:

~~~java
// Illustrative snippet:
@Rule("read")
class ReadService {}
~~~

With exactly one direct `@Rule`, `getAnnotation(Rule.class)` can return that annotation itself. Therefore, do not infer from `null` returned by `getAnnotation` that no logical annotation of type `Rule` exists.

**Lesson objective:** accurately understand annotation presence levels, the APIs to read them, container and inheritance rules, and common pitfalls when building scanners, annotation processors, or frameworks.

## 2. Defining a valid repeatable annotation and container

A minimal example with runtime retention:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Rules.class)
@interface Rule {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Rules {
    Rule[] value();
}
~~~

This is a **definition snippet**; it can be placed in a package or nested inside a class in a complete program.

The mechanism includes:

- `@Repeatable(Rules.class)` on the **base annotation type `Rule`** allows writing multiple `@Rule` annotations on the same permitted element.
- `Rules` is the **container annotation type**. Its `value()` element must return exact **`Rule[]`**.
- `@Retention(RUNTIME)` on both types retains metadata for reflection.
- `@Target(TYPE)` allows usage on type declarations; it does not implicitly allow usage on methods or generic type arguments.
- When writing two `@Rule` annotations at the same location, the compiler has a *repeatable annotation container* mechanism to represent the group. Reflection distinguishes the **container annotation** from the `Rule` instances inside it.

A program can choose to write directly:

~~~java
@Rule("read")
@Rule("write")
class A {}
~~~

Or write the container explicitly:

~~~java
@Rules({@Rule("read"), @Rule("write")})
class B {}
~~~

Both can be read using `getAnnotationsByType(Rule.class)`, yet that does **not** mean every reflection API returns the same structure. This is why we must distinguish the base annotation from the containing annotation.

## 3. Four presence concepts in Java reflection

The `AnnotatedElement` specification distinguishes the following relationships for an element `E` and annotation type `T`.

### 3.1. Directly present

`T` is **directly present** on `E` when `E` has a direct runtime annotation of exact type `T`. For example, if `@Rule("read")` is the sole annotation:

~~~java
@Rule("read")
class A {}
~~~

then `Rule` is directly present on `A`. Typically both `A.class.getDeclaredAnnotation(Rule.class)` and `A.class.getAnnotation(Rule.class)` find it.

### 3.2. Indirectly present (via container)

`T` is **indirectly present** on `E` when a containing annotation `TC` is directly present on `E`, `TC` is the container declared by `T`'s `@Repeatable(TC.class)`, and `TC.value()` holds annotations of type `T`.

~~~java
@Rule("read")
@Rule("write")
class B {}
~~~

In the case of two repeated annotations, the `Rules` container is typically directly present on `B`, while the `Rule` instances are **indirectly** present through `Rules.value()`.

`B.class.getAnnotation(Rules.class)` sees the container; `B.class.getAnnotation(Rule.class)` does not unwrap the container to return an arbitrary element.

### 3.3. Present (for single-annotation queries)

For `T`, the **present** relation includes `T` being directly present or the applicable **inherited** case from a superclass if `E` is a class and `T` has `@Inherited`. The `present` concept underpins `getAnnotation(T.class)`, and does not include unwrapping containers to retrieve all `T` instances.

For example, if a subclass declares no `@Rule`, the superclass has one direct `@Rule`, and `Rule` is marked `@Inherited`: `Child.class.getAnnotation(Rule.class)` can find the parent's `Rule`. However, when the superclass has **two `@Rule` annotations indirectly contained**, `getAnnotation(Rule.class)` does not turn that container into a single `Rule`.

### 3.4. Associated (for multi-annotation queries)

`T` is **associated** with `E` if:

1. `T` is directly or indirectly present on `E`; or
2. `T` is neither directly **nor indirectly** present on `E`, `E` is a class, `T` has `@Inherited`, and there are `T` values associated with the superclass.

`getAnnotationsByType(T.class)` expresses this need: retrieve **multiple** annotations of the same type, unwrap containers, and handle inheritance when conditions permit.

**Important rule:** if a subclass has **at least one `T` of its own**, directly or indirectly, `T` instances from the superclass are not automatically added to the `getAnnotationsByType(T.class)` array. This is annotation-type-level *shadowing/replacement*, not an automatic merge mechanism.

## 4. Reflection API selection table by goal

| API on `AnnotatedElement` | Reads direct annotations | Unwraps repeatable container | Considers class inheritance with `@Inherited` |
| --- | --- | --- | --- |
| `getDeclaredAnnotation(T.class)` | Yes | No | No |
| `getDeclaredAnnotationsByType(T.class)` | Yes | Yes | No |
| `getAnnotation(T.class)` | Yes | No | Yes, per *present* rules |
| `getAnnotationsByType(T.class)` | Yes | Yes | Yes, per *associated* rules |
| `getDeclaredAnnotations()` | Lists each direct runtime annotation | Does not unwrap automatically | No |
| `getAnnotations()` | Lists runtime annotations per API rules | Does not unwrap containers automatically | May include inherited annotations |

Note: a container type such as `@Rules` is **a separate annotation type**. When calling `getAnnotation(Rules.class)`, you are asking about the `Rules` container, not about individual `Rule` instances.

For programs needing all logical `@Rule` values of a class, `getAnnotationsByType(Rule.class)` is usually the right API to use. For programs needing **the exact annotations declared on the current class**, ignoring parents, use `getDeclaredAnnotationsByType(Rule.class)`.

If you need to distinguish the actual storage format (one direct `@Rule` vs. a container), use `getDeclaredAnnotation(Rule.class)` and `getDeclaredAnnotation(Rules.class)` per type; do not try to guess from the length of a flattened array.

## 5. Complete runnable example 1 — direct, indirect, explicit container

Create the file **DirectContainedDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Arrays;

public class DirectContainedDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    @Repeatable(Tags.class)
    @interface Tag {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    @interface Tags {
        Tag[] value();
    }

    @Tag("solo")
    static class One {}

    @Tag("alpha")
    @Tag("beta")
    static class Many {}

    @Tags({@Tag("manual-a"), @Tag("manual-b")})
    static class Manual {}

    static class Empty {}

    static String names(Tag[] annotations) {
        String[] values = Arrays.stream(annotations)
                .map(Tag::value)
                .toArray(String[]::new);
        return Arrays.toString(values);
    }

    static void show(String label, Class<?> type) {
        Tag direct = type.getDeclaredAnnotation(Tag.class);
        Tags container = type.getDeclaredAnnotation(Tags.class);
        Tag single = type.getAnnotation(Tag.class);
        Tag[] all = type.getAnnotationsByType(Tag.class);
        Tag[] declared = type.getDeclaredAnnotationsByType(Tag.class);

        System.out.println(label
                + " direct=" + (direct != null)
                + " container=" + (container != null)
                + " single=" + (single != null)
                + " all=" + names(all)
                + " declared=" + names(declared)
                + " raw=" + type.getDeclaredAnnotations().length);
    }

    public static void main(String[] args) {
        show("one", One.class);
        show("many", Many.class);
        show("manual", Manual.class);
        show("empty", Empty.class);
    }
}
~~~

Compile/run with JDK 17+; the main APIs and syntax belong to Java 8:

~~~bash
javac DirectContainedDemo.java
java DirectContainedDemo
~~~

**Exact stdout:**

~~~text
one direct=true container=false single=true all=[solo] declared=[solo] raw=1
many direct=false container=true single=false all=[alpha, beta] declared=[alpha, beta] raw=1
manual direct=false container=true single=false all=[manual-a, manual-b] declared=[manual-a, manual-b] raw=1
empty direct=false container=false single=false all=[] declared=[] raw=0
~~~

Explanation:

1. `One` has a direct `@Tag`; both singular and multi-annotation queries see it. `getDeclaredAnnotations()` contains one annotation.
2. `Many` writes two `@Tag` annotations, so the `@Tags` container is represented; the singular `Tag` query does not unwrap it, whereas both `ByType` APIs return two values.
3. `Manual` has an explicit `@Tags`; the `ByType` result matches the repeated group, even though the source syntax differs.
4. `Empty` has no annotations, so both `ByType` queries return an empty array, not null.
5. `raw=1` on `Many` and `Manual` counts **one container**, not each annotation inside it.

There is no `@Inherited` here, so `getAnnotationsByType` and `getDeclaredAnnotationsByType` match for the classes in the example. Differences appear in inheritance scenarios.

## 6. Do not confuse "base annotation not seen" with "no data"

A scanner written only as:

~~~java
// Illustrative snippet:
Tag tag = type.getAnnotation(Tag.class);
if (tag == null) {
    System.out.println("No tags");
}
~~~

can report inaccurately if the class carries **multiple `@Tag` annotations**. Therefore, a scanner intending to read logical tags should use:

~~~java
// Illustrative snippet:
Tag[] tags = type.getAnnotationsByType(Tag.class);
if (tags.length == 0) {
    System.out.println("No tags");
}
~~~

`getAnnotationsByType` handles repeatable annotations and containers per Java rules automatically. Do not read `@Tags` separately while ignoring single `@Tag`, or read single `@Tag` while ignoring containers.

### When is reading the container explicitly needed?

If a framework has **extra metadata on the container** (beyond `Tag[] value()`), or needs to describe exact bytecode structure, it may need to query the container separately. However, business APIs needing just "the tags" should be written against the **normalized `Tag[]` array** to avoid handling two cases with two error-prone branches.

### How are duplicate values handled?

~~~java
// Illustrative snippet:
@Tag("fast")
@Tag("fast")
class RepeatedValue {}
~~~

Java allows two annotations of the same type with equal contents when the type is repeatable. `getAnnotationsByType(Tag.class)` returns two elements; it **does not automatically deduplicate**. If the application wants to deduplicate or reject duplicates, write custom handling rules.

## 7. `@Inherited` has special semantics only in class hierarchies

The `@Inherited` meta-annotation allows Java reflection to inspect **class declaration** annotations along **superclass** inheritance relationships. It does not automatically propagate annotations across every relationship in Java.

To set up a repeatable annotation supporting inheritance, both the base annotation type and the container must declare `@Inherited` per the rules:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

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

If `@Label` has `@Inherited` while `@Labels` lacks `@Inherited`, the container definition violates repeatable annotation consistency requirements. The examples in later sections use both.

### `@Inherited` is not "copying the annotation"

When a subclass does not declare an annotation of the same type, `getAnnotationsByType(Label.class)` can locate metadata from the superclass. However, the annotation is not **copied into the subclass's own declarations**. Therefore, `Child.class.getDeclaredAnnotationsByType(Label.class)` still returns an empty array.

This is the difference between **being reflected on lookup** and **being declared on the element**. Use `getDeclared...` APIs when you only want metadata supplied by the current owner.

## 8. Replacement rule: subclasses with their own annotations do not automatically accumulate with parents

Suppose a superclass has:

~~~java
@Label("base-a")
@Label("base-b")
class Base {}
~~~

and there are subclasses:

~~~java
class Child extends Base {}

@Label("own")
class Own extends Base {}

@Label("first")
@Label("second")
class OwnMany extends Base {}
~~~

These snippets are illustrative code using the `@Inherited` definition of `Label`.

Expected results when calling `getAnnotationsByType(Label.class)`:

| Class | Annotations of same type on current class | Values via ByType |
| --- | --- | --- |
| `Base` | Two `Label` via container | `[base-a, base-b]` |
| `Child` | None | `[base-a, base-b]` via inheritance |
| `Own` | One own `Label` | `[own]` |
| `OwnMany` | Two own `Label` | `[first, second]` |

Reason: the **associated** rule walks up to the superclass only if no `Label` is found directly **or indirectly** on the class under inspection itself. When the subclass already has one or more `Label` annotations of its own, it does **not** automatically append the parent class's annotations.

**Important for frameworks:** if the business goal is to aggregate all permissions, routes, or policies from **all** ancestors, `getAnnotationsByType` alone does not guarantee such accumulation. The framework must traverse the hierarchy itself and apply defined conflict/priority rules.

## 9. Complete runnable example 2 — inheritance and annotation shadowing

Create the file **InheritedLabelsDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Arrays;

public class InheritedLabelsDemo {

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

    @Label("base-a")
    @Label("base-b")
    static class Base {}

    static class Child extends Base {}

    @Label("own")
    static class Own extends Base {}

    @Label("first")
    @Label("second")
    static class OwnMany extends Base {}

    static String names(Label[] labels) {
        String[] values = Arrays.stream(labels)
                .map(Label::value)
                .toArray(String[]::new);
        return Arrays.toString(values);
    }

    static void show(String name, Class<?> type) {
        System.out.println(name + " all="
                + names(type.getAnnotationsByType(Label.class))
                + " declared="
                + names(type.getDeclaredAnnotationsByType(Label.class))
                + " single="
                + (type.getAnnotation(Label.class) != null));
    }

    public static void main(String[] args) {
        show("base", Base.class);
        show("child", Child.class);
        show("own", Own.class);
        show("own-many", OwnMany.class);
    }
}
~~~

Run with JDK 17+:

~~~bash
javac InheritedLabelsDemo.java
java InheritedLabelsDemo
~~~

**Exact stdout:**

~~~text
base all=[base-a, base-b] declared=[base-a, base-b] single=false
child all=[base-a, base-b] declared=[] single=false
own all=[own] declared=[own] single=true
own-many all=[first, second] declared=[first, second] single=false
~~~

Explanation:

- `Base` has two indirect annotations via `Labels`; `getAnnotation(Label.class)` does not unwrap the container, so `single=false`.
- `Child` declares no `Label`; `getAnnotationsByType` inherits two values, while `getDeclaredAnnotationsByType` is empty. `getAnnotation(Label.class)` does not turn a parent container into a direct `Label`, so it remains `false`.
- `Own` has one direct `Label`, so both single and multi APIs find its own annotation. The two labels from `Base` are not automatically added to `all`.
- `OwnMany` has its own container holding two annotations, so `getAnnotation(Label.class)` does not return a single `Label`; `getAnnotationsByType` returns `OwnMany`'s two annotations.

### A subtlety: base annotation and container are two distinct types

When a subclass directly has one `@Label`, it has provided `Label`-type metadata for `getAnnotationsByType(Label.class)` queries. However, if `Labels` also has `@Inherited`, a **separate query for the container type** like `getAnnotation(Labels.class)` may still find the container from the superclass when the subclass does not declare a container itself. Therefore, do not mix the `getAnnotationsByType(Label.class)` array with an inherited `Labels.class` lookup and **add them manually**, as that risks double counting or breaking shadowing semantics.

A good rule for consumers is to pick **one canonical reading path** for the goal, then handle business semantics explicitly.

## 10. Complete runnable example 3 — class annotations do not automatically spread to interfaces/methods

`@Inherited` has a narrow scope: it applies only to **a class's superclass chain**. It does not automatically transmit annotations from implemented interfaces, nor copy metadata from an overridden method to an overriding method.

Create the file **InheritanceBoundaryDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.util.Arrays;

public class InheritanceBoundaryDemo {

    @Inherited
    @Retention(RetentionPolicy.RUNTIME)
    @Target({ElementType.TYPE, ElementType.METHOD})
    @Repeatable(Marks.class)
    @interface Mark {
        String value();
    }

    @Inherited
    @Retention(RetentionPolicy.RUNTIME)
    @Target({ElementType.TYPE, ElementType.METHOD})
    @interface Marks {
        Mark[] value();
    }

    @Mark("interface")
    interface Contract {}

    static class ContractImpl implements Contract {}

    static class Parent {
        @Mark("method")
        public void work() {}
    }

    static class Child extends Parent {
        @Override
        public void work() {}
    }

    static String values(Mark[] marks) {
        String[] names = Arrays.stream(marks)
                .map(Mark::value)
                .toArray(String[]::new);
        return Arrays.toString(names);
    }

    public static void main(String[] args) throws Exception {
        System.out.println("interface=" +
                values(Contract.class.getAnnotationsByType(Mark.class)));

        System.out.println("implementation=" +
                values(ContractImpl.class.getAnnotationsByType(Mark.class)));

        Method parent = Parent.class.getDeclaredMethod("work");
        Method child = Child.class.getDeclaredMethod("work");

        System.out.println("parent-method=" +
                values(parent.getAnnotationsByType(Mark.class)));

        System.out.println("child-method=" +
                values(child.getAnnotationsByType(Mark.class)));
    }
}
~~~

Compile/run:

~~~bash
javac InheritanceBoundaryDemo.java
java InheritanceBoundaryDemo
~~~

**Exact stdout:**

~~~text
interface=[interface]
implementation=[]
parent-method=[method]
child-method=[]
~~~

The output shows:

1. `Contract` is annotated directly, so reading from `Contract.class` itself sees it.
2. `ContractImpl` only `implements Contract` and has no superclass declaration chain carrying `Mark`; `@Inherited` does not automatically propagate across interfaces.
3. `Parent.work()` is annotated, yet `Child.work()` **overrides** the method without `@Mark`; reflection on the child's `Method` does not automatically inherit `@Mark` from the parent method.
4. If `Child` **does not override** `work`, calling `Child.class.getMethod("work")` may return the `Method` object declared in `Parent` and see the **parent method's** annotation. That is **different** from the annotation being copied onto an overriding method in the subclass.

This is why you should not mechanically apply "subclasses inherit annotations" to interfaces, fields, parameters, constructors, or methods. If a framework wants to support such rules, it must trace relationships itself and define how metadata is merged.

## 11. Difference between `getAnnotations()` and `getAnnotationsByType()`

Suppose:

~~~java
@Rule("read")
@Rule("write")
class DocumentService {}
~~~

When an annotation is repeated, the direct runtime annotation set at the element level may consist of **one `@Rules` container**. Therefore:

~~~java
DocumentService.class.getDeclaredAnnotations();
~~~

returns the direct annotations *by the type present on the class*, without expanding `@Rules.value()` into individual `@Rule` instances. Meanwhile:

~~~java
DocumentService.class.getDeclaredAnnotationsByType(Rule.class);
~~~

can return the `[Rule("read"), Rule("write")]` array with the container unwrapped.

For `getAnnotations()`, inheritance logic may add `@Inherited` annotations, yet this API still does not replace `getAnnotationsByType` when the goal is to retrieve all annotations of a repeatable type.

### Why shouldn't you use `getAnnotations().length` to count rules?

The count here is **the number of annotations at the level returned by the API**, which may include containers, annotations of other types, and inherited annotations. It does not equate to the number of business rules. Count with:

~~~java
int count =
        DocumentService.class.getAnnotationsByType(Rule.class).length;
~~~

if the exact goal is the number of `Rule` annotations associated with that class per associated rules. If you want **only self-declared rules**, replace it with `getDeclaredAnnotationsByType(Rule.class).length`.

## 12. When to use `getDeclared...` to avoid unintended inheritance?

In systems with plugins, schedulers, routes, or access control, automatically inheriting policies can be either intentional or a bug. Two options:

- **Only configuration directly on the class:** `getDeclaredAnnotationsByType(Policy.class)`.
- **Configuration per Java inheritance:** `getAnnotationsByType(Policy.class)` with proper `@Inherited` on the annotation type.

Illustrative snippet:

~~~java
Policy[] explicit =
        target.getDeclaredAnnotationsByType(Policy.class);
Policy[] effective =
        target.getAnnotationsByType(Policy.class);
~~~

`explicit` serves to display "what the developer attached right here", while `effective` serves to ask "which policies Java reflection finds per associated rules".

For policies affecting security or cost, do not rely solely on API names. Document: whether inheritance is allowed; whether shadowing prioritizes subclasses; whether accumulation occurs across multiple superclasses or interfaces; and how duplicate values and conflicts are handled.

### By default `@Inherited` does not apply unless declared

If you only define:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Policies.class)
@interface Policy {
    String value();
}
~~~

then `Policy` is **not** inherited via `@Inherited` merely because it is repeatable. Repeatable and inheritable are two independent capabilities that must be defined separately and accurately on the container as well.

## 13. `@Target`, `@Retention`, `@Inherited`, and `@Documented` rules for containers

A container used by `@Repeatable` must satisfy Java's validity constraints; for example:

~~~java
@java.lang.annotation.Documented
@java.lang.annotation.Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Labels.class)
@interface Label {
    String value();
}

@java.lang.annotation.Documented
@java.lang.annotation.Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Labels {
    Label[] value();
}
~~~

This is an illustrative snippet. Points to verify:

- The container has **`Label[] value()`**; do not use `String[] value()`, `List<Label>`, or an incorrect type.
- Other elements of the container must have defaults so a container can be synthesized when repeatable annotations are used.
- The container's retention **must not be shorter** than the base annotation's retention; for runtime reflection to work, use `RUNTIME` for both.
- The container's `@Target` must be valid/compatible with where the base annotation is allowed to repeat. Using the same target set is an easy-to-understand choice.
- If the base annotation has `@Inherited`, the container must also have `@Inherited`.
- If the base annotation has `@Documented`, the container must also have `@Documented`.

If `@Label` is permitted only on `TYPE`, do not place it on a parameter or return type thinking `@Repeatable` expands scope automatically. `@Repeatable` changes only **how many times the same type can be used on a valid element**, not its target.

## 14. Type-use annotations: you must read the right `AnnotatedType` object

Java 8 allows type-use annotations to attach to **a type being used** (e.g., return type, parameter type, generic type argument) instead of attaching to the method or parameter declaration.

Suppose:

~~~java
// Illustrative snippet, @Mark has @Target(TYPE_USE), @Repeatable(Marks.class):
public @Mark("return-a") @Mark("return-b") String read(
        @Mark("input-a") @Mark("input-b") String input) {
    return input;
}
~~~

The two `Mark` annotations before the returned `String` attach to the **return type**; the two `Mark` annotations before `String input` attach to the **parameter type**. Read them via:

~~~java
// Illustrative snippet:
Method method = ...;
Mark[] returns = method.getAnnotatedReturnType()
        .getAnnotationsByType(Mark.class);
Mark[] inputs = method.getAnnotatedParameterTypes()[0]
        .getAnnotationsByType(Mark.class);
~~~

Do not confuse these with `method.getAnnotation(Mark.class)` (method declaration) or `method.getParameters()[0].getAnnotation(Mark.class)` (parameter declaration). If `Mark` only has `TYPE_USE`, the two declaration paths do not represent the location you want.

### For generic type arguments

In `List<@Mark("a") @Mark("b") String>`, both annotations are on the **type argument `String`**, not on the outer `List`. Reflection must inspect `AnnotatedParameterizedType` and obtain `getAnnotatedActualTypeArguments()` before calling `getAnnotationsByType` on the appropriate node.

Similarly, array types have component/dimension levels; annotations at nested levels must be read via `AnnotatedArrayType`. Checking only the outer `AnnotatedType` is insufficient to claim the entire type tree has no annotations.

## 15. Complete runnable example 4 — repeated type-use annotations and direct queries

Create the file **TypeUsePresenceDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Method;
import java.util.Arrays;

public class TypeUsePresenceDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @Repeatable(Details.class)
    @interface Detail {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @interface Details {
        Detail[] value();
    }

    static final class Api {
        public @Detail("result-a") @Detail("result-b") String echo(
                @Detail("input-a") @Detail("input-b") String input) {
            return input;
        }
    }

    static String values(AnnotatedType type) {
        String[] values = Arrays.stream(
                type.getAnnotationsByType(Detail.class))
                .map(Detail::value)
                .toArray(String[]::new);
        return Arrays.toString(values);
    }

    public static void main(String[] args) throws Exception {
        Method m = Api.class.getDeclaredMethod("echo", String.class);
        AnnotatedType result = m.getAnnotatedReturnType();
        AnnotatedType argument = m.getAnnotatedParameterTypes()[0];

        System.out.println("return=" + values(result));
        System.out.println("parameter=" + values(argument));
        System.out.println("method-single=" +
                (m.getAnnotation(Detail.class) != null));
        System.out.println("result=" + new Api().echo("Java"));
    }
}
~~~

Run with JDK 17+ (repeatable/type-use annotation features have existed since Java 8):

~~~bash
javac TypeUsePresenceDemo.java
java TypeUsePresenceDemo
~~~

**Exact stdout:**

~~~text
return=[result-a, result-b]
parameter=[input-a, input-b]
method-single=false
result=Java
~~~

The result `method-single=false` does not prove the return type lacks annotations: it only says that the **method declaration** has no `Detail` annotation retrieved by that API. Metadata on the return/parameter types is read from the right `AnnotatedType` objects.

Type-use annotations do not automatically add null-checks, safe casts, or validation. They only provide metadata; enforcing a contract requires logic, a checker, or a framework that understands the specific annotation type being used.

## 16. Ordering, duplicates, and merge rules in applications

`getAnnotationsByType(T.class)` returns an array of matching annotations. However, Java itself does not interpret the business semantics of each annotation:

- **Ordering:** if a framework processes annotations sequentially, it must specify whether that order establishes priority. Do not rely on order accidentally when rules conflict.
- **Duplicate values:** two `@Rule("read")` instances are two valid annotations of the same type if repeatable. Java does not deduplicate by `value()` automatically.
- **Conflicts:** `@Role("allow")` and `@Role("deny")` do not automatically carry combination semantics; the framework must decide OR/AND/deny-wins or report an error.
- **Inheritance:** by default Java reflection has a replacement rule: a subclass with its own annotation of the same type blocks the `ByType` lookup path to the parent; it does not merge automatically.
- **Absence:** an empty array does not mean "allow all" or "deny all" by default. An explicit policy is needed.
- **Container:** avoid double counting by both calling `getAnnotationsByType` and iterating manually over `Container.value()`.
- **Dynamic metadata:** runtime annotations live in class metadata; changing business configuration after deployment requires a separate configuration mechanism rather than assuming annotations mutate themselves.

### Example of a controlled hierarchy aggregation policy

If business requirements demand **accumulating policies declared on each parent class** instead of using built-in `@Inherited` rules, you can walk each class:

~~~java
// Illustrative snippet:
List<Rule> aggregate = new ArrayList<>();
for (Class<?> current = target;
        current != null && current != Object.class;
        current = current.getSuperclass()) {
    aggregate.addAll(Arrays.asList(
            current.getDeclaredAnnotationsByType(Rule.class)));
}
~~~

This snippet requires importing `List`, `ArrayList`, `Arrays`, a `target` variable, and a defined `Rule` annotation. It **actively** collects declared annotations walking from subclass up to superclasses. This is **not** the default behavior of `getAnnotationsByType`. You must add clear definitions for precedence, duplicates, interfaces, overridden methods, and security policy handling before applying it in practice.

### Safety with security metadata

If annotations serve authorization, strictly handle missing policies and configuration-reading errors. Never "see annotations yet fail to unwrap the container properly" and default to allowing access. Design with fail-closed protection at API boundaries, with tests covering multiple inheritance levels and subclasses with their own annotations.

## 17. Common errors and how to fix them

| Error / misconception | Why it is wrong | How to fix |
| --- | --- | --- |
| `getAnnotation(T.class) == null` means there is no `T` | `T` may be indirectly inside a container | Use `getAnnotationsByType(T.class)` |
| `getAnnotations().length` equals the count of repeated rules | The API does not unwrap containers | Count the `ByType` array |
| A subclass must have its own declaration because `getAnnotationsByType` sees an annotation | Inheritance is not copying declarations | Compare with `getDeclaredAnnotationsByType` |
| Having `@Inherited` always merges parent and child | The `associated` rule has shadowing | Traverse the hierarchy yourself if merging is needed |
| Annotations on an interface automatically appear on an `implements` class | `@Inherited` does not work that way | Read interfaces separately if the contract requires it |
| Parent method annotations automatically copy to overriding methods | `@Inherited` does not apply that way to methods | Select the right method declaration; the framework defines custom rules |
| Seeing `@Tag` on subclass and manually adding parent's container via reflection | Risks double counting or breaking shadowing | Use one canonical `ByType` path |
| Not seeing `@Rule` at runtime and thinking it is missing from source | Retention may be `CLASS`/`SOURCE` | Choose `RUNTIME` if runtime reflection is needed |
| Container has `String[] value()` | Fails repeatable `T[] value()` requirement | Use exact base annotation type |
| Placing `TYPE_USE` and reading with declaration APIs | Wrong metadata target object | Read `AnnotatedType` at the right level |
| Assuming annotations automatically enforce validation/nullability | Annotations do not run code themselves | Use a checker/framework or runtime checks |
| Failing to test single `@T` case | Can miss direct annotations when only reading containers | Test 0/1/many/explicit container |

## 18. Essential test matrix

| Metadata input | Query | Expected result |
| --- | --- | --- |
| No `@T` | `getAnnotationsByType(T.class)` | Empty array |
| One direct `@T` | `getAnnotation(T.class)` | Finds `T` |
| Two repeated `@T` | `getAnnotation(T.class)` | Does not unwrap container; typically null without separate inheritance |
| Two repeated `@T` | `getAnnotationsByType(T.class)` | Two elements |
| Explicit container with two `@T` | `getDeclaredAnnotationsByType(T.class)` | Two elements |
| Subclass without declaration, `T` has `@Inherited` | `getAnnotationsByType(T.class)` | `T` instances from superclass |
| That same subclass | `getDeclaredAnnotationsByType(T.class)` | Empty array |
| Subclass declaring one own `@T` | `getAnnotationsByType(T.class)` | Only subclass's `T` |
| Subclass declaring two own `@T` | `getAnnotationsByType(T.class)` | Subclass's two elements |
| Class only implements interface with `@T` | `getAnnotationsByType(T.class)` | Does not automatically inherit via interface |
| Overriding method without annotation | Query `Method` of override | Does not automatically inherit method annotation |
| Two `TYPE_USE` on return type | `getAnnotatedReturnType().getAnnotationsByType(T.class)` | Two elements if target/retention match |

In applications, add tests for boundary cases: annotations with duplicate `value`, conflicts when subclasses introduce new configs, containers with elements besides `value`, and loaders missing annotations due to insufficient retention.

## 19. Practice exercises

**Exercise 1 — Distinguish four relationships.** Define a repeatable `@Marker` via `@Markers` with `@Inherited`. Give class A one `@Marker`, class B two `@Marker` annotations, and class C extending B with no declarations. For each class, identify whether `Marker` is directly present, indirectly present, present, or associated. Compare `getAnnotation` and `getAnnotationsByType`.

**Exercise 2 — Explicit container.** Create class `Manual` with `@Markers({@Marker("x"), @Marker("y")})` instead of two separate annotations. Compare `getDeclaredAnnotations().length`, `getDeclaredAnnotation(Marker.class)`, `getDeclaredAnnotation(Markers.class)`, and `getDeclaredAnnotationsByType(Marker.class)`.

**Exercise 3 — Shadowing.** Superclass has `@Marker("base-1")`, `@Marker("base-2")`; subclass has `@Marker("child")`. Use `getAnnotationsByType` to prove only `child` is seen. Write a custom utility using `getDeclaredAnnotationsByType` walking the superclass chain to build an accumulated list, specifying precedence on duplicate values.

**Exercise 4 — Boundaries of `@Inherited`.** Place repeatable annotations on an interface and a method. Create an implementation and an overriding method. Explain why `@Inherited` does not automatically propagate those annotations to the new locations. Write reflection tests.

**Exercise 5 — Retention and target.** Give the base annotation `RUNTIME` and the container `CLASS`; predict the declaration error. Fix the meta-annotations, then use reflection to read multiple annotations; try switching both to `CLASS` and observe the runtime result.

**Exercise 6 — TYPE_USE.** Write a repeatable `@Qualifier` using `TYPE_USE`, place two `@Qualifier` annotations on a return type and two on a parameter type. Query both with `AnnotatedType.getAnnotationsByType`; contrast with `Method.getAnnotation`.

**Exercise 7 — Framework design.** Build a `@Route` scanner across multiple classes. Decide upfront: read only current declarations or inherit, support interface annotations, resolve duplicate routes, and prioritize subclasses. Write tests for 0/1/many routes and explicit containers.

**Exercise 8 — Analyze a misreading bug.** A system calls `getAnnotation(Permission.class)` to decide whether to enforce permission checks. When a developer adds a second `@Permission`, the system suddenly reads no rules and skips checks. Explain the risk, switch to `getAnnotationsByType`, and design safe default behavior for empty arrays or configuration errors.

## 20. Checklist for annotation consumer designers

- Does the target annotation type have `@Repeatable`? Which type is the container?
- Do the base/container pair have compatible `value()`, `@Target`, and `@Retention`?
- Is `@Inherited` required? If so, are both base and container consistent?
- Does the query need **a single annotation**, **all logical annotations**, or **exact annotations declared on the element**?
- Are you using `getAnnotation` to guess the count of repeated elements?
- Are you accidentally double counting the container and the unwrapped annotations?
- Does superclass shadowing match business requirements?
- Are annotations on interfaces, methods, fields, parameters, or `TYPE_USE` read from the right object?
- Does retention permit runtime reflection to read the metadata?
- When annotations are absent, duplicated, or conflicting, are fallback policies safe and tested?
- Have you tested 0/1/many annotations, explicit containers, unannotated subclasses, and subclasses with their own annotations?

## 21. Summary

- **Directly present** means an annotation of type `T` sits directly on the element. **Indirectly present** means a container holding multiple `T` instances sits directly on the element.
- **Present** is the relation used for single-annotation queries via `getAnnotation(T.class)`; **associated** is the relation used for multi-annotation queries via `getAnnotationsByType(T.class)`, including container unwrapping and valid inheritance.
- `getDeclaredAnnotationsByType(T.class)` retrieves multiple `T` instances declared on the element **without** inheritance; `getAnnotationsByType(T.class)` can inherit from superclasses if `@Inherited` applies.
- For repeatable annotations, a subclass declaring one or more `T` instances of its own **does not automatically merge** `T` from superclasses in the `ByType` array. `@Inherited` does not automatically propagate metadata across interfaces or method overrides.
- When building scanners or frameworks, pick the API matching the intended semantics, distinguish the base annotation from the container, and establish explicit policies for ordering, duplicates, conflicts, absence, and security scenarios.
