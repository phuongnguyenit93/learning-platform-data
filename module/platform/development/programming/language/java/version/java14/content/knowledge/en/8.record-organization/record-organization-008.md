# Annotation Propagation Rules to Fields, Accessors, and Constructors of Java Records

> **Scope:** Lesson under **Java 14 → Record Organization**. Records were a preview feature in Java 14 and became official in **Java 16**. The content below is based on current Java Language Specification (JLS) rules; examples use **Java 17+** and do not require `--enable-preview`. The goal is to understand accurately how annotations on a **record component** can propagate to the **component field**, **accessor**, and **canonical constructor parameter**.

## 1. Why Can One Annotation on a Record Header Appear in Multiple Places?

Consider the record:

```java
record Person(String name, int age) {}
```

Each record component corresponds to several distinct constructs:

- **Record component**: `name` is described directly in the header, has its own metadata, and is read with `Class.getRecordComponents()`.
- **Component field**: the compiler implicitly declares a `private final String name` field; this is a field inside the record class, read with `getDeclaredField("name")`.
- **Accessor**: if not explicitly declared, the compiler generates a `public String name()` method to read the field, looked up with `getDeclaredMethod("name")`.
- **Canonical constructor**: takes parameters in the exact order of components; if not explicitly declared, the constructor is implicitly generated. Its `name` parameter has its own metadata.
- **Type use**: `String` is a type-use site capable of carrying type annotations, distinct from field or method declaration annotations.

Thus:

```text
record Person(@Marker String name, int age) {}
                |
                |  annotation written on component name
                |
                +--> RECORD_COMPONENT metadata (if @Target permits)
                +--> private final name field (if @Target permits FIELD)
                +--> implicitly generated name() accessor (if METHOD permitted)
                +--> derived canonical constructor parameter (if PARAMETER permitted)
                +--> String type at matching sites (if TYPE_USE permitted)
```

**Not every annotation is copied to every location.** Java follows the annotation type's `@Target`, the implicit/explicit status of the accessor and constructor, and separate rules for **declaration** annotations versus **type-use** annotations.

## 2. Two Controlling Metadata Annotations: `@Target` and `@Retention`

### 2.1. `@Target` Determines Where an Annotation Applies

In `java.lang.annotation.ElementType`, the key values for records include:

| Target | Meaning when annotation is written on a component header | Read via Reflection API |
| --- | --- | --- |
| `RECORD_COMPONENT` | Applies to the record component, with its own metadata | `RecordComponent.getAnnotation(...)` |
| `FIELD` | Propagates to the implicitly generated component field | `Field.getAnnotation(...)` |
| `METHOD` | Propagates to the **implicitly generated** accessor | `Method.getAnnotation(...)` |
| `PARAMETER` | Propagates to the derived formal parameter of the canonical constructor | `Parameter.getAnnotation(...)` |
| `TYPE_USE` | Attaches to the **type use** of the component, field, return type, or derived parameter type | `getAnnotatedType()`, `getAnnotatedReturnType()` |

You can design an annotation with multiple targets:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target({
    ElementType.RECORD_COMPONENT,
    ElementType.FIELD,
    ElementType.METHOD,
    ElementType.PARAMETER
})
@interface Trace {
    String value();
}

record Order(@Trace("header") String id) {}
```

In this example, `Trace` can appear on the component, field, implicit accessor, and implicit constructor parameter. **Explicitly declared members** have exceptions that will be explained in Sections 4–5.

An annotation targeting only `@Target(RECORD_COMPONENT)` is not automatically propagated to the field. Conversely, an annotation targeting only `@Target(FIELD)` can be placed in the component header to attach to the generated field, yet `RecordComponent.getAnnotation(...)` will not see it. These two metadata sites are **not identical**.

For an annotation without `@Target`, JLS applicability rules allow matching declaration contexts, though that does not mean it automatically applies to every type-use context. For a clear API, declare the exact `@Target` when designing the annotation.

### 2.2. `@Retention` Determines How Long Metadata Is Retained

| Retention | Meaning | Runtime reflection |
| --- | --- | --- |
| `RetentionPolicy.SOURCE` | Present in source code; compilers may use it while processing source | Not readable |
| `RetentionPolicy.CLASS` | Stored in the class file per retention rules; default if `@Retention` is omitted | Not readable via standard reflection |
| `RetentionPolicy.RUNTIME` | Metadata remains present at runtime on the annotated element | Readable via corresponding Reflection APIs |

**Combining both requirements:** `@Target(FIELD)` states that the annotation can attach to a field; for `Field.getAnnotation(...)` to read it at runtime, the annotation must also be retained with `@Retention(RUNTIME)`.

The compiler does not automatically trigger validation or mapping just because an annotation is present. Annotations are metadata only. A framework or custom code must explicitly read and act upon the metadata for any behavior to occur.

## 3. Propagation to the Component Field

JLS `8.10.3 specifies that every record component has an implicitly declared `private final`, non-`static` field. Component annotations applicable in a **field declaration context** or **type context** are attached to the corresponding field.

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.FIELD)
@interface StoredAs {
    String value();
}

record Account(@StoredAs("account_code") String code) {}
```

This is a standalone declaration example. The compiler-generated `code` field carries `@StoredAs("account_code")`. The annotation does not automatically appear on the `code()` accessor or constructor formal parameter if `@Target` lists only `FIELD`.

Do not redeclare an instance field with the same component name to "hold annotations". Records forbid declaring instance fields beyond those derived from the header. To control how an element is processed, choose the right annotation target and corresponding query mechanism.

## 4. Propagation to the Accessor: Implicit vs. Explicit Difference

### 4.1. Implicitly Generated Accessor

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface PublicView {}

record Profile(@PublicView String name) {}
```

Because `name()` is an implicitly generated accessor, the compiler attaches `@PublicView` to that method per `@Target(METHOD)`.

### 4.2. Explicitly Written Accessor

If you write the accessor yourself to normalize data, defensively copy an array, or customize retrieval:

```java
record Profile(@PublicView String name) {
    public String name() {
        return name.trim();
    }
}
```

In this variant, `@PublicView` on the component **is not automatically propagated to the explicit `name()` accessor**. If a framework reads method annotations, declare it directly:

```java
record Profile(@PublicView String name) {
    @PublicView
    public String name() {
        return name.trim();
    }
}
```

These three `Profile` declarations are **three independent illustrative versions**, not placed together in the same package for compilation.

**JLS `8.10.3 rule:** Implicit accessors receive applicable annotations from the component; explicit accessors do **not** receive automatic propagation. This does not remove annotations on the record component itself or on the component field.

Do not use `@Override` to express "overriding the default accessor" unless you are actually overriding a method from an interface or superclass. The implicitly generated method does not coexist once you declare an explicit accessor.

## 5. Propagation to the Canonical Constructor Parameter

A record has a canonical constructor tied to the component list in its header. Three declaration styles yield three annotation behaviors:

| Canonical constructor style | Formal parameters | `PARAMETER`-targeted annotation from header |
| --- | --- | --- |
| **Implicit** | Compiler generates the constructor and derived parameters | **Applied** |
| **Compact** | Author writes the body `RecordName { ... }`; parameter list is still derived by compiler | **Applied** |
| **Normal explicit** | Author explicitly writes `RecordName(Type name, ...)` | **Not automatically propagated** to the explicitly declared parameter |

### 5.1. Implicit Constructor

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.PARAMETER)
@interface ArgumentTag {}

record Query(@ArgumentTag String text) {}
```

The compiler generates canonical constructor `Query(String text)`. The `text` parameter receives `@ArgumentTag` because the `PARAMETER` target applies.

### 5.2. Compact Canonical Constructor

```java
record Query(@ArgumentTag String text) {
    Query {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("empty");
        }
        text = text.trim();
    }
}
```

A compact constructor does not write formal parameters in source code, yet per JLS `8.10.4.2` the compiler **derives them from the record header**. Applicable annotations still apply to the `text` formal parameter. When the compact constructor body finishes, the processed parameter values are assigned to the component fields.

### 5.3. Explicitly Written Normal Canonical Constructor

```java
record Query(@ArgumentTag String text) {
    Query(String text) {
        this.text = text;
    }
}
```

In this variant, `String text` inside the constructor is an **author-declared formal parameter**. The `@ArgumentTag` annotation on the record header **does not automatically appear** on that parameter.

If a processing tool needs metadata on the constructor parameter, annotate the explicit parameter directly:

```java
record Query(@ArgumentTag String text) {
    Query(@ArgumentTag String text) {
        this.text = text;
    }
}
```

The four `Query` snippets above are **independent** variants, not used simultaneously in a single file.

Header annotations targeting `FIELD` or `METHOD` can still appear on the field and implicit accessor even when a normal constructor is written explicitly. Do not assume that writing a custom constructor strips all annotations from the record.

**Constructor annotations and parameter annotations are two distinct things.** A `CONSTRUCTOR`-targeted annotation sits on the canonical constructor declaration itself; a `PARAMETER`-targeted annotation sits on a parameter. A record component annotation does not automatically become an annotation on the entire constructor.

## 6. Runnable Example: Checking All Four Locations via Reflection

The following program demonstrates propagation to component, field, accessor, and constructor parameter simultaneously, along with both explicit exceptions. Save as **`RecordAnnotationDemo.java`**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedElement;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.RecordComponent;

public class RecordAnnotationDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target({
        ElementType.RECORD_COMPONENT,
        ElementType.FIELD,
        ElementType.METHOD,
        ElementType.PARAMETER
    })
    @interface Mark {
        String value();
    }

    record Implicit(@Mark("header") String name) {}

    record Compact(@Mark("header") String name) {
        Compact {
            name = name.trim();
        }
    }

    record ExplicitAccessor(@Mark("header") String name) {
        public String name() {
            return name;
        }
    }

    record ExplicitConstructor(@Mark("header") String name) {
        ExplicitConstructor(String name) {
            this.name = name;
        }
    }

    record ExplicitBoth(@Mark("header") String name) {
        ExplicitBoth(@Mark("parameter") String name) {
            this.name = name;
        }

        @Mark("accessor")
        public String name() {
            return name;
        }
    }

    static String inspect(AnnotatedElement element) {
        Mark mark = element.getAnnotation(Mark.class);
        return mark == null ? "-" : mark.value();
    }

    static void print(String label, Class<?> clazz)
            throws ReflectiveOperationException {
        RecordComponent component = clazz.getRecordComponents()[0];
        Field field = clazz.getDeclaredField("name");
        Method accessor = clazz.getDeclaredMethod("name");
        Constructor<?> ctor = clazz.getDeclaredConstructor(String.class);

        System.out.println(label
                + ": component=" + inspect(component)
                + ", field=" + inspect(field)
                + ", accessor=" + inspect(accessor)
                + ", parameter=" + inspect(ctor.getParameters()[0]));
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        print("Implicit", Implicit.class);
        print("Compact", Compact.class);
        print("ExplicitAccessor", ExplicitAccessor.class);
        print("ExplicitConstructor", ExplicitConstructor.class);
        print("ExplicitBoth", ExplicitBoth.class);
    }
}
```

Compile and run with JDK 17+ supporting release 17:

```bash
javac --release 17 RecordAnnotationDemo.java
java RecordAnnotationDemo
```

**Stdout:**

```text
Implicit: component=header, field=header, accessor=header, parameter=header
Compact: component=header, field=header, accessor=header, parameter=header
ExplicitAccessor: component=header, field=header, accessor=-, parameter=header
ExplicitConstructor: component=header, field=header, accessor=header, parameter=-
ExplicitBoth: component=header, field=header, accessor=accessor, parameter=parameter
```

**Explanation:**

1. `Implicit`: The compiler declares both the method and constructor, so the annotation with matching targets applies in all four locations.
2. `Compact`: The compact constructor has an author-defined body, yet its formal parameter is still derived and therefore receives the annotation.
3. `ExplicitAccessor`: The explicitly written method **does not receive the annotation from the header**; the remaining positions are unaffected.
4. `ExplicitConstructor`: The explicitly written formal parameter **does not receive the annotation from the header**; the accessor remains implicit and keeps the annotation.
5. `ExplicitBoth`: We intentionally annotate the method and parameter with values **different from** the header. Reflection reads the annotation attached at each location without trying to synchronize the values.

`getDeclaredField` can query metadata of a `private` field without calling `setAccessible`, because the example does not read or write the field's value.

## 7. Separate Example: `RECORD_COMPONENT` Is Not `FIELD`

Save as **`SeparateTargetsDemo.java`**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

public class SeparateTargetsDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.RECORD_COMPONENT)
    @interface OnlyComponent {}

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.FIELD)
    @interface OnlyField {}

    record Sample(@OnlyComponent @OnlyField String code) {}

    public static void main(String[] args)
            throws ReflectiveOperationException {
        var component = Sample.class.getRecordComponents()[0];
        var field = Sample.class.getDeclaredField("code");
        var method = Sample.class.getDeclaredMethod("code");
        var param = Sample.class.getDeclaredConstructor(String.class)
                .getParameters()[0];

        System.out.println("component-on-component="
                + component.isAnnotationPresent(OnlyComponent.class));
        System.out.println("component-on-field="
                + field.isAnnotationPresent(OnlyComponent.class));
        System.out.println("field-on-component="
                + component.isAnnotationPresent(OnlyField.class));
        System.out.println("field-on-field="
                + field.isAnnotationPresent(OnlyField.class));
        System.out.println("field-on-accessor="
                + method.isAnnotationPresent(OnlyField.class));
        System.out.println("field-on-parameter="
                + param.isAnnotationPresent(OnlyField.class));
    }
}
```

```bash
javac --release 17 SeparateTargetsDemo.java
java SeparateTargetsDemo
```

**Stdout:**

```text
component-on-component=true
component-on-field=false
field-on-component=false
field-on-field=true
field-on-accessor=false
field-on-parameter=false
```

In this code, `@OnlyComponent` applies to the record component metadata; `@OnlyField` applies to the generated field. Placing both annotations together in the header **does not mix up their targets**.

## 8. `TYPE_USE`: Annotations Attached to Type Uses

`@Target(TYPE_USE)` is a case that must be separated from declaration annotations. Standalone declaration example:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface DisplayType {}

record Title(@DisplayType String value) {}
```

Here the annotation marks **the `String` type**, not merely a field or method declaration. To inspect annotated types, use:

```java
// The following statements are illustrated inside a method with
// throws ReflectiveOperationException where class Title is declared.
var component = Title.class.getRecordComponents()[0];
var field = Title.class.getDeclaredField("value");
var method = Title.class.getDeclaredMethod("value");
var parameter = Title.class.getDeclaredConstructor(String.class)
        .getParameters()[0];

var componentType = component.getAnnotatedType();
var fieldType = field.getAnnotatedType();
var accessorReturnType = method.getAnnotatedReturnType();
var constructorParameterType = parameter.getAnnotatedType();
```

Each `AnnotatedType` can be queried via `getAnnotation(DisplayType.class)`. Type annotations inside generic arguments or array dimensions may also require `AnnotatedParameterizedType`, `AnnotatedArrayType`, or corresponding APIs.

**Do not use `Method.getAnnotation(DisplayType.class)` as a substitute for `Method.getAnnotatedReturnType().getAnnotation(DisplayType.class)`:** those are two different metadata locations. If the accessor or normal canonical constructor is declared explicitly, inspect annotations on the **explicitly written return type/parameter type**; do not assume propagation from the header.

The name `@DisplayType` carries no built-in validation meaning. Type annotations only describe metadata; enforcing automatic data checks requires a dedicated processor or runtime implementation.

## 9. Application in Validation, JSON, Mappers, and Frameworks

Annotations on record components are commonly used by libraries to describe data constraints, field names, or conversion rules. However, **where an annotation appears** and **where a framework actually reads it** are two separate concerns.

A library might scan:

- `RecordComponent` to understand the header data structure.
- `Field` to retrieve mapping metadata from the internal field.
- `Method` to inspect accessor annotations.
- `Parameter` to obtain information used when instantiating objects via the canonical constructor.
- `AnnotatedType` to understand annotations on generic, container, return, or parameter types.

Hypothetical example:

```java
// Conceptual illustration; @SomeRule is provided by a specific library.
record Payload(@SomeRule String text) {}
```

You cannot conclude that `@SomeRule` definitely appears in all locations without checking its `@Target` and `@Retention` definitions. Nor can you conclude that a framework will automatically execute `@SomeRule` merely because the annotation is present. Read the documentation for the version in use and write integration tests.

**Two refactoring scenarios that frequently alter metadata:**

- A record uses an implicit accessor that carries a `METHOD` annotation from the header. When you add an explicit accessor to clone an array or normalize data, the `METHOD` metadata **is no longer automatically applied**. If a framework reads methods, consider annotating the explicit method directly.
- A record uses an implicit or compact canonical constructor carrying a `PARAMETER` annotation from the header. When you switch to an explicit normal canonical constructor to add custom logic, the annotation does not automatically propagate to the parameter you wrote. If a framework reads parameters, re-annotate that parameter directly.

**Do not guess from familiar annotation names** like `@NotNull`, `@JsonProperty`, or `@Column`; libraries may change targets, scanning rules, and metadata handling across versions. Inspect the **actual annotation definition and library version**.

## 10. Inspecting Annotations at Compile Time, in Class Files, and at Runtime

| Phase | Tool | Notes |
| --- | --- | --- |
| Source processing | `javac` annotation processor; `javax.lang.model.*` | Can process `SOURCE` annotations; metadata is interpreted per the compiler's element model rules. |
| Bytecode | `javap -v` or class-file inspection tools | Metadata may be stored per retention and target location; type annotations have dedicated attributes. |
| Runtime | `java.lang.reflect.*` | Reads only `RUNTIME`-retained annotations; must query the right element or annotated type. |
| Framework | Validator/serializer/mapper/ORM code | Which targets are read and what actions occur depend on framework configuration and version. |

You can run the following command after compiling the program in Section 6:

```bash
javap -v 'RecordAnnotationDemo$Implicit'
```

In Bash, the `$` in nested class names must be quoted or escaped so the shell does not expand it. `javap -v` outputs extensive details, including the `Record` attribute and annotation metadata on fields, methods, and parameters; do not treat the exact stdout format of this command as an application contract.

When runtime reflection reports an annotation is missing, check in order: **`@Retention` → `@Target` → implicit/explicit → right Reflection API → right running artifact version**. This is far more effective than blindly copying annotations everywhere without knowing the actual consumer.

## 11. Common Mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Assuming a component annotation always appears on field, accessor, and parameter | Target mismatches cause reflection to return `null` | Inspect `@Target` and each metadata location. |
| Equating `RECORD_COMPONENT` with `FIELD` | Wrong API queried, annotation missed | Use `RecordComponent` or `Field` as intended. |
| Assuming an explicit accessor still receives header annotations | Method metadata silently changes after refactoring | Annotate the explicit method itself if needed. |
| Assuming a normal canonical constructor receives `PARAMETER` annotations from header | Parameter validation framework misses the annotation | Annotate the explicit formal parameter directly. |
| Thinking compact constructors have no parameters | Overlooks derived constructor parameters | See JLS `8.10.4.2`; parameters are derived by the compiler. |
| Having `@Target` without `@Retention(RUNTIME)` | Runtime reflection cannot see the annotation | Verify retention and the source/bytecode/runtime consumer. |
| Calling `getAnnotation` on declarations for `TYPE_USE` | Fails to find type annotations | Use `getAnnotatedType` / `getAnnotatedReturnType`. |
| Seeing an annotation and assuming validation runs automatically | Objects can still contain invalid data | Run real behavior tests with the framework/processor. |
| Changing constructor/accessor and testing only logic | Metadata breaks even though code returns right values | Also test the metadata that libraries rely on. |
| Copying annotations without a source of truth | Duplicate annotations or inconsistent values | Establish one declaration site or verify consistency. |

## 12. Self-Check Exercises

**Exercise 1 — An annotation with two targets.**

```java
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.FIELD, ElementType.METHOD})
@interface Visible {}

record Item(@Visible String code) {}
```

**Answer:** The `code` field and implicit `code()` accessor carry `@Visible`. `RecordComponent` does not have this annotation under the `RECORD_COMPONENT` target, and the canonical constructor formal parameter does not have it under `PARAMETER`.

**Exercise 2 — What if the accessor is written explicitly?**

```java
record Item(@Visible String code) {
    public String code() {
        return code;
    }
}
```

**Answer:** The field still carries the annotation; the explicit accessor does not receive it automatically. For a `METHOD` annotation, place `@Visible` directly before the method. This is a separate variant of Exercise 1's example.

**Exercise 3 — Compact and normal constructors.**

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.PARAMETER)
@interface CheckedInput {}

record A(@CheckedInput String text) {
    A {
        text = text.trim();
    }
}

record B(@CheckedInput String text) {
    B(String text) {
        this.text = text.trim();
    }
}
```

**Answer:** `A`'s formal parameter is a derived parameter and carries `@CheckedInput`; normal canonical constructor `B`'s formal parameter is explicitly declared and therefore does not inherit it automatically. Place the annotation on `B(@CheckedInput String text)` if needed.

**Exercise 4 — `@Target(FIELD)`, yet a processor reads `RecordComponent`?**

**Answer:** `RecordComponent.getAnnotation` will not see an annotation restricted to `FIELD`. Either read `Field` or revise the annotation design to support `RECORD_COMPONENT` if that matches the contract.

**Exercise 5 — Why do `RetentionPolicy.CLASS` and `RetentionPolicy.RUNTIME` differ?**

**Answer:** `CLASS` retains the annotation in the class file without exposing it through core runtime reflection. `RUNTIME` allows reflection to inspect metadata on the annotated element. When an annotation "doesn't show up", check retention before concluding the compiler failed to propagate it.

**Exercise 6 — When is `TYPE_USE` needed?**

**Answer:** When an annotation describes a **type use** such as a type inside generic arguments or a return type, rather than a field/method declaration annotation. Query via `AnnotatedType`, rather than assuming `getAnnotation` on a declaration is equivalent.

## 13. Implementation Checklist

1. Identify the consumer: Java reflection, runtime framework, annotation processor, or bytecode tool.
2. Inspect the annotation definition: `@Target`, `@Retention`, and `TYPE_USE` vs. `RECORD_COMPONENT` targets.
3. Determine which members are compiler-generated vs. author-declared: implicit/explicit accessor, implicit/compact/normal constructor.
4. Read metadata from the exact element the consumer actually scans.
5. When customizing accessors/constructors, decide whether annotations must be repeated on the explicit declarations.
6. Add reflection checks and framework behavior tests when annotations drive business logic.
7. Build with the target release, such as `javac --release 17`; use a currently supported Java version in deployment.
8. After refactoring annotations or constructors/accessors, re-run checks because switching from implicit to explicit can alter metadata without changing signatures.

## 14. Official Sources

- [JLS Java SE 25 — `8.10 Record Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10): record component model, corresponding members, and annotation propagation rules.
- [JLS `8.10.3 Record Members](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.3): annotations on implicit fields and accessors; explicit accessors do not inherit component annotations.
- [JLS `8.10.4 Record Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.4): derived parameter list for canonical constructors.
- [JLS `8.10.4.1 Normal Canonical Constructors](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.4.1): explicit constructors with their own parameter declarations.
- [JLS `8.10.4.2 Compact Canonical Constructors](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.4.2): compact constructors and implicit parameters.
- [JLS `9.6.4.1 `@Target`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.4.1), [`9.6.4.2 `@Retention`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.4.2): annotation applicability and retention.
- [Java SE 25 Javadoc — `RecordComponent`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/RecordComponent.html): reflection for record components and annotated types.
- [Java SE 25 Javadoc — `ElementType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/ElementType.html): `RECORD_COMPONENT`, `FIELD`, `METHOD`, `PARAMETER`, `TYPE_USE`.
- [JEP 395 — Records](https://openjdk.org/jeps/395): finalized release of records; for current projects, rely on specifications and APIs of the stable release in use.

**Key takeaway:** Record annotation rules become clear once you separate **component metadata**, **field**, **accessor**, **constructor parameter**, and **type use**. `@Target` decides valid locations, `@Retention` decides observability, and **writing an explicit accessor or normal constructor** decides whether the compiler still propagates component annotations to those declarations.