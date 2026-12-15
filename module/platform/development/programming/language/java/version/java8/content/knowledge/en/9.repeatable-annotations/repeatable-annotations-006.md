# Repeatable Annotations on Declarations or Type-Use Locations in Java

Since **Java 8**, Java has supported two closely coordinated features: **repeatable annotations** (`@Repeatable` — allowing multiple annotations of the same type at one location) and **type annotations** (`@Target(ElementType.TYPE_USE)` — allowing annotations to attach to a type where it is used in code). What is easy to confuse is that an annotation can describe **a declaration** or describe **a data type at its point of use** (*type use*). An annotation type can support **both**, yet those are not identical metadata locations.

Two different cases:

```java
@Audit("reviewed")
@Audit("logged")
public String title() {
    return "Java";
}
```

In this example, assume `@Audit` has `@Target(ElementType.METHOD)`. Both annotations mark the **method declaration** `title()`.

```java
public @TypeMark("non-null") @TypeMark("display") String title() {
    return "Java";
}
```

Here, assume `@TypeMark` has `@Target(ElementType.TYPE_USE)`. Both annotations attach to the **return type `String`**, not the method declaration itself under the `METHOD` target.

Both have two repeated annotations, yet metadata-reading tools must query the **right location**:

- Method declaration: `Method.getDeclaredAnnotationsByType(Audit.class)`.
- Method return type: `Method.getAnnotatedReturnType().getAnnotationsByType(TypeMark.class)`.

This lesson explains the syntax, the boundary between the two context groups, `@Target` rules for repeatable annotations and containers, how to read via reflection, interactions with fields/parameters/generics/arrays, common pitfalls, and a runnable program for JDK 17+.

> **Current scope:** `@Repeatable`, `TYPE_USE`, `AnnotatedType`, and the `...AnnotationsByType` reflection APIs were introduced in Java 8 and remain part of modern Java SE. No legacy frameworks or APIs are needed to use them. Annotations only carry metadata; enforcement or business processing depends on the tool consuming that metadata.

## 1. Two annotation contexts to distinguish

### 1.1. Declaration annotation: describing a declared entity

A **declaration annotation** speaks about an element declared in the program. Common targets:

| `ElementType` | Typical declaration location | Example metadata meaning |
| --- | --- | --- |
| `TYPE` | Class, interface, enum, record declaration | Status label of a type |
| `METHOD` | Method declaration | Logging, routing, method processing convention |
| `FIELD` | Field declaration | Configuration, mapping of a property |
| `PARAMETER` | Formal parameter declaration | Validation rule for a parameter |
| `CONSTRUCTOR` | Constructor declaration | Initialization metadata |
| `TYPE_PARAMETER` | Generic type parameter declaration | Metadata for a type parameter |
| `ANNOTATION_TYPE` | Annotation type declaration | Metadata for an annotation |
| `LOCAL_VARIABLE` | Local variable declaration | Metadata used at source/tool level |

These `ElementType` constants can be combined in a single `@Target({...})`. Not every annotation should support every location: the broader the target, the easier it is for users to place an annotation where processing tools do not expect it.

Example of a repeatable annotation on a method declaration:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@Repeatable(Audits.class)
@interface Audit {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Audits {
    Audit[] value();
}
```

These declarations require corresponding `java.lang.annotation.*` imports. When repeating two `@Audit` annotations on a method, they belong to the method declaration's metadata.

### 1.2. Type-use annotation: describing a type at its point of use

`ElementType.TYPE_USE` applies to **type contexts** per the Java Language Specification, such as:

- The type of a field, local variable, or formal parameter.
- The return type of a method, including valid annotated type components.
- The type of a type argument in generics: `List<@Mark String>`.
- Array type components: `String @Mark []`.
- The receiver type of an instance method: `void work(@Mark Worker this)`.
- Types used in casts, `new`, `extends`, `implements`, and other locations defined by the JLS.

Example of a repeatable annotation on a type use:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@Repeatable(TypeMarks.class)
@interface TypeMark {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface TypeMarks {
    TypeMark[] value();
}
```

Then, in a valid context:

```java
List<@TypeMark("normalized")
     @TypeMark("validated") String> names;
```

Both `@TypeMark` annotations describe the **type argument `String`** inside `List<String>`, not the field declaration itself or the outer `List` type. To retrieve them via reflection, you must traverse from `Field.getAnnotatedType()` to the corresponding **type argument**.

**Note:** the `TYPE_USE` constant itself does not mean Java automatically checks "normalized" or "validated" conditions. These are simply metadata names that you or a tool can interpret.

### 1.3. A single syntactic position can belong to both groups

Consider a field declaration:

```java
@Mark String code;
```

Depending on `Mark`'s `@Target`, an annotation at this position can be interpreted as:

1. Applying only to the **field declaration** when `Mark` has target `FIELD` but not `TYPE_USE`.
2. Applying only to the **type use of `String`** when `Mark` has target `TYPE_USE` but not `FIELD`.
3. Applying **simultaneously** to both the field declaration and the type use when `Mark` supports both `FIELD` and `TYPE_USE` and the context satisfies JLS rules.

The third mechanism is important: syntax shows just one `@Mark` before the field, yet it can contribute metadata to **two different places** in the reflection/class-file model. Never conclude "the annotation sits before the field, so it must only be a declaration annotation".

The JLS also has special rules for annotations on **class/interface/type parameter declarations** when an annotation type declares only `TYPE_USE`. Therefore, accurate interpretation always relies on **language context + `@Target`**, not solely on where the `@` character appears.

## 2. What is `@Repeatable` and how does the container work?

A repeatable annotation type must indicate its **containing annotation type** via `@Repeatable(Container.class)`.

```java
@Repeatable(Labels.class)
@interface Label {
    String value();
}

@interface Labels {
    Label[] value();
}
```

In a location where both `Label` and `Labels` are permitted, Java allows:

```java
@Label("one")
@Label("two")
class Example {
}
```

The compiler represents multiple `@Label` annotations through an **implicit container annotation** whose `Labels.value()` array holds the two base annotations in order of appearance.

Structurally equivalent syntax:

```java
@Labels({@Label("one"), @Label("two")})
class Example {
}
```

These two examples are **two separate ways of writing**, not placed side by side on the same class declaration. When users need to manipulate the container directly, they can write `@Labels` explicitly.

### 2.1. Conditions for a valid container

Given `@Repeatable(Labels.class)` on `Label`:

- Container `Labels` must have **`Label[] value();`** — exact name `value` and exact array type.
- If the container has annotation elements other than `value`, they must have **default values**.
- The container's retention **must not be shorter** than the base annotation's retention.
- The container's `@Target` must satisfy compatibility rules with the base annotation's target.
- If the base annotation has `@Documented`, the container must also have it.
- If the base annotation has `@Inherited`, the container must also have it.

These conditions are checked by the compiler. A type merely writing `@Repeatable(X.class)` where `X` lacks a proper `value()` is **not sufficient** to be a valid repeatable annotation.

### 2.2. Relationship between base and container `@Target`

When you want repetition on **method declarations**, both base and container must be applicable in method declaration contexts. Easy-to-read form:

```java
@Target(ElementType.METHOD)
@Repeatable(Audits.class)
@interface Audit { String value(); }

@Target(ElementType.METHOD)
@interface Audits { Audit[] value(); }
```

When you want repetition on **type uses**, both base and container must be applicable in type contexts:

```java
@Target(ElementType.TYPE_USE)
@Repeatable(TypeMarks.class)
@interface TypeMark { String value(); }

@Target(ElementType.TYPE_USE)
@interface TypeMarks { TypeMark[] value(); }
```

Do not put `@Target(METHOD)` only on the container and expect to repeat `@TypeMark` inside generic `List<...>`: target `METHOD` is inappropriate for a type argument.

**JLS nuance:** base and container targets **do not have to be identical**. The container can apply to a narrower set of locations when satisfying `@Target` relationships under `9.6.3`; this can also cause **some locations to permit a single annotation while disallowing multiple repeated annotations**. The safe approach in typical API design is to give both types the same target list matching real needs.

### 2.3. Declaration and type-use containers do not "swap places"

A container synthesized from multiple `@Audit` annotations on a method declaration still belongs to the **declaration context**. It does not become an annotation on the return type merely because the method has a return type.

Similarly, multiple `@TypeMark` annotations before `String` of a return type produce metadata for the **type-use context**, not becoming a method declaration annotation automatically.

When an annotation type has `@Target({METHOD,TYPE_USE})`, the same annotation placed before the return type can take effect in both contexts per the JLS. When you do not want that, separate the annotation types by purpose or place the annotation in an unambiguous position.

## 3. Declaration examples: repeating annotations on class, method, field, parameter

### 3.1. On a method declaration

```java
@Audit("security-review")
@Audit("performance-review")
public String perform(String input) {
    return input.trim();
}
```

`Audit` declares target `METHOD`, so both annotations belong to the method. With runtime retention:

```java
Method method = Service.class.getDeclaredMethod(
        "perform", String.class);

Audit[] reviews =
        method.getDeclaredAnnotationsByType(Audit.class);
```

`reviews.length == 2`, preserving the order `security-review` then `performance-review`. This reflection snippet assumes `Service` and `Audit` are validly declared in the same context, and `Method` is `java.lang.reflect.Method`.

### 3.2. On a class declaration

With a dedicated type:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Owners.class)
@interface Owner {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Owners {
    Owner[] value();
}

@Owner("platform")
@Owner("education")
class Catalog {
}
```

`Catalog.class.getDeclaredAnnotationsByType(Owner.class)` returns both annotations in exact order. Here `TYPE` is the target for **class/interface declarations**, not to be confused with `TYPE_USE` of a type argument `List<String>`.

### 3.3. On a field declaration

To attach multiple metadata items to the field itself:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.FIELD)
@Repeatable(Columns.class)
@interface Column {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.FIELD)
@interface Columns {
    Column[] value();
}

class RowData {
    @Column("public")
    @Column("indexed")
    String key;
}
```

At reflection time, query `Field.getDeclaredAnnotationsByType(Column.class)`. Because `Column` only has `FIELD`, not `TYPE_USE`, it does not separately describe the `String` type.

### 3.4. On a formal parameter declaration

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.PARAMETER)
@Repeatable(Checks.class)
@interface Check {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.PARAMETER)
@interface Checks {
    Check[] value();
}

class Form {
    void submit(@Check("required")
                @Check("trim") String name) {
    }
}
```

Here the repeated annotations belong to the **declaration of parameter `name`**. You can use `Method.getParameters()[0].getDeclaredAnnotationsByType(Check.class)` or corresponding parameter-declaration APIs. `Check` does not automatically attach to the parameter type when the target is only `PARAMETER`.

**Remember:** `PARAMETER` and `TYPE_USE` can appear together before a parameter type, yet they carry two different meanings and can require two different reflection paths.

## 4. Type-use examples: return type, parameter, generic, and array

### 4.1. Method return type

```java
class Sanitizer {
    public @TypeMark("trimmed")
           @TypeMark("printable") String sanitize(String input) {
        return input.trim();
    }
}
```

Both annotations sit **before the returned `String` type**, with `TypeMark` having only `TYPE_USE`. They attach to the type use of the return type. Reflection:

```java
Method method = Sanitizer.class.getDeclaredMethod(
        "sanitize", String.class);

TypeMark[] marks = method.getAnnotatedReturnType()
        .getAnnotationsByType(TypeMark.class);
```

`marks.length == 2`. Querying `method.getDeclaredAnnotationsByType(TypeMark.class)` cannot substitute for this; it queries the method **declaration**, not the return type.

### 4.2. Formal parameter type

```java
class Sanitizer {
    void send(@TypeMark("raw")
              @TypeMark("external") String input) {
    }
}
```

With `TypeMark` having only `TYPE_USE`, use:

```java
Method method = Sanitizer.class.getDeclaredMethod(
        "send", String.class);

TypeMark[] marks =
        method.getAnnotatedParameterTypes()[0]
              .getAnnotationsByType(TypeMark.class);
```

Do not use `method.getParameterAnnotations()` as a full substitute, because that returns parameter declaration annotations; when type annotations are needed, `getAnnotatedParameterTypes()` reflects the right metadata layer.

### 4.3. Type arguments in generics

```java
class Catalog {
    List<@TypeMark("trusted")
         @TypeMark("normalized") String> names;
}
```

These annotations belong to the **type argument `String`**, sitting **inside** the `List<String>` type. To read:

```java
Field field = Catalog.class.getDeclaredField("names");

AnnotatedParameterizedType listType =
        (AnnotatedParameterizedType) field.getAnnotatedType();

AnnotatedType elementType =
        listType.getAnnotatedActualTypeArguments()[0];

TypeMark[] marks =
        elementType.getAnnotationsByType(TypeMark.class);
```

`marks.length == 2` if the annotation has `RUNTIME` retention. Querying `field.getAnnotatedType().getAnnotationsByType(...)` at the **outer level** can return empty because the annotations attach to the **type argument**, not `List`.

This is a common reflection mistake: *reading the right type tree, but at the wrong node*. `AnnotatedParameterizedType` lets you descend into generic components. For nested types like `Map<String,List<@TypeMark String>>`, you must traverse multiple `AnnotatedType` levels accordingly.

### 4.4. Arrays: annotating the right dimension level

```java
class Data {
    String @TypeMark("array")
           @TypeMark("verified") [] values;
}
```

In the syntax `String @TypeMark(...) []`, annotations attach at the **corresponding array type level**, not as declaration annotations of the field.

`AnnotatedArrayType` represents an annotated array type. You can call `getAnnotationsByType` on the array node or descend into `getAnnotatedGenericComponentType()` to inspect annotations on the element type. For multidimensional arrays, each `[]` group can carry annotations for a different dimension; inspect the exact position in source and in the type tree.

Do not confuse:

```java
@TypeMark("element") String[] names;
String @TypeMark("array") [] values;
```

In the first case, `@TypeMark` before `String` attaches to the **element type** per Java rules on array levels; in the second case, it attaches to the **array type** level. For a `TYPE_USE`-only annotation, the two cases are not synonymous.

### 4.5. Type-use annotations in casts, `new`, wildcards, and receivers

Illustrative syntax (placed in a context with appropriate type declarations):

```java
Object obj = "x";
String text = (@TypeMark("checked")
               @TypeMark("verified") String) obj;

List<@TypeMark("input")
     @TypeMark("safe") String> values = new ArrayList<>();

List<? extends @TypeMark("upper")
                   @TypeMark("bound") Number> numbers;
```

Java allows type annotations in many type contexts, including cast types, type arguments, and wildcard bounds per JLS rules. However, **not every type-use location has a core reflection API to query like a `Field`**. For example, a cast expression inside a method body has no universal `Method.getAnnotatedCastTypes()`; tools may need to analyze source or bytecode.

The receiver parameter (Java 8) is also a meaningful type-use context:

```java
class Processor {
    void run(@TypeMark("receiver")
             @TypeMark("audited") Processor this) {
    }
}
```

With runtime retention, this can be read from `Method.getAnnotatedReceiverType().getAnnotationsByType(TypeMark.class)`. The receiver parameter **is not a formal parameter**, so it does not increase `Method.getParameterCount()`.

## 5. Positions that are "both declaration and type use": a repeated annotation seen in two places

Suppose you define a repeatable annotation with **two targets**:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.FIELD, ElementType.TYPE_USE})
@Repeatable(DualMarks.class)
@interface DualMark {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.FIELD, ElementType.TYPE_USE})
@interface DualMarks {
    DualMark[] value();
}
```

Then:

```java
class Account {
    @DualMark("indexed")
    @DualMark("reviewed")
    String id;
}
```

Under Java rules, annotations placed before the field can be both **field declaration annotations** and **annotations on the field's type use**, because `DualMark` and container `DualMarks` support both `FIELD` and `TYPE_USE`.

During reflection, the two queries are **two distinct questions**:

```java
Field field = Account.class.getDeclaredField("id");

DualMark[] declarationMarks =
        field.getDeclaredAnnotationsByType(DualMark.class);

DualMark[] typeMarks =
        field.getAnnotatedType()
             .getAnnotationsByType(DualMark.class);
```

In this example, both arrays describe the same two labels in their respective contexts.

**Do not infer that another declaration with two targets will always be read identically by tools at every position.** Syntactic positions and JLS "closest type" rules determine whether an annotation applies to a declaration, a type use, or both. For instance, when writing `@TypeMark` before a generic type, the target must be checked on the right generic node or array level.

### 5.1. Should you design an annotation supporting both targets?

**Yes**, if your tool genuinely wants to allow both consistent interpretations—for example, an annotation recording metadata for both the field itself and the field's type use.

**Separate into two annotation types** if the meanings differ:

- `@Persisted` on field declaration: describes field storage strategy.
- `@Validated` on `String` type: describes input criteria for values of that type.

When separated, metadata-reading APIs are clearer and less error-prone. A single annotation meaning "both persistence and type validation" can force processing code to coordinate two unrelated sets of rules.

## 6. Compiler mechanism: container in the right context

In a valid declaration context:

```java
@Audit("first")
@Audit("second")
void process() {}
```

The compiler treats the repetitions as an `@Audits` annotation containing an `Audit[]` array in source order.

In a valid type context:

```java
@TypeMark("A") @TypeMark("B") String value;
```

If `TypeMark` only has `TYPE_USE`, the compiler represents the container at the appropriate **type-annotation location**, distinct from declaration-annotation locations.

At the class-file level, Java uses separate metadata attributes:

- `RuntimeVisibleAnnotations` / `RuntimeInvisibleAnnotations` for declaration annotations.
- `RuntimeVisibleTypeAnnotations` / `RuntimeInvisibleTypeAnnotations` for type annotations.

This detail explains why a tool that only reads declaration annotations can **miss** type-use metadata even when the source code appears to place the annotation right before a field.

### 6.1. Retention determines observability

| Retention | Meaning | Core reflection at runtime |
| --- | --- | --- |
| `SOURCE` | Used at source; not required to be stored in class file | Not visible |
| `CLASS` | Stored in class file per annotation rules | Not directly reflected like `RUNTIME` |
| `RUNTIME` | Data retained for runtime APIs at supported locations | Yes, when the API queries the right location |

For the program below to observe annotations from `Method`, `Field`, and `AnnotatedType`, both the base annotation and container are declared `@Retention(RUNTIME)`.

An annotation with `@Target(TYPE_USE)` but only `@Retention(CLASS)` **does not automatically appear** when calling `getAnnotatedReturnType().getAnnotationsByType(...)` at runtime.

### 6.2. Do not treat annotations as automatic enforcement mechanisms

Attaching:

```java
List<@TypeMark("non-null")
     @TypeMark("trusted") String> values;
```

does not make Java forbid `null`, verify data sources, or sanitize content automatically. `"non-null"`/`"trusted"` are merely String values written by the author. A type-checker or framework may define custom semantics, but you must verify that specific tool's support.

Repeatable annotations only allow **one metadata type to appear multiple times in the same context**; they do not combine rules with "AND" or "OR" unless you define that yourself.

## 7. Reflection: different entry points

### 7.1. Annotations on declarations

APIs such as:

```java
Class.getDeclaredAnnotationsByType(...)
Method.getDeclaredAnnotationsByType(...)
Field.getDeclaredAnnotationsByType(...)
Parameter.getDeclaredAnnotationsByType(...)
```

read from the corresponding **declaration** object. Depending on `@Inherited` and `getAnnotationsByType` vs. `getDeclaredAnnotationsByType`, search scope on classes can differ. For methods and fields, do not assume metadata from a superclass transfers automatically to overriding methods or shadowed fields.

### 7.2. Annotations on a type

Representative APIs:

```java
Method.getAnnotatedReturnType()
Method.getAnnotatedParameterTypes()
Method.getAnnotatedReceiverType()
Field.getAnnotatedType()
Constructor.getAnnotatedParameterTypes()
```

bring you to an `AnnotatedType`. From there, query:

```java
annotatedType.getAnnotationsByType(TypeMark.class)
```

to collect annotations of the same repeatable type at **that exact type node**.

When types are more complex:

- `AnnotatedParameterizedType` for type arguments: `getAnnotatedActualTypeArguments()`.
- `AnnotatedArrayType` for array components: `getAnnotatedGenericComponentType()`.
- `AnnotatedWildcardType` for bounds: `getAnnotatedUpperBounds()` or `getAnnotatedLowerBounds()`.
- `AnnotatedTypeVariable` for bounds of a type variable.

### 7.3. Do not use the wrong API and conclude annotations were lost

Field example:

```java
List<@TypeMark("element")
     @TypeMark("checked") String> names;
```

The following calls are not equivalent:

```java
Field field = Sample.class.getDeclaredField("names");

// Query the field declaration:
TypeMark[] onField =
        field.getDeclaredAnnotationsByType(TypeMark.class);

// Query the first type argument of generic List<String>:
AnnotatedParameterizedType type =
        (AnnotatedParameterizedType) field.getAnnotatedType();

TypeMark[] onElement =
        type.getAnnotatedActualTypeArguments()[0]
            .getAnnotationsByType(TypeMark.class);
```

With `TypeMark` having only `TYPE_USE`, `onField` is empty while `onElement` has two elements. Because `AnnotatedType` is a **type tree**, picking the wrong level still yields an empty result without the data actually being lost.

### 7.4. `getAnnotation` differs from `getAnnotationsByType`

A repeatable annotation type has two presence forms:

- A single annotation can be directly present.
- Multiple repeated annotations are typically represented indirectly in a **container**.

With multiple indirectly contained annotations, `getAnnotation(Base.class)` does not necessarily look through the container. `getAnnotationsByType(Base.class)` and `getDeclaredAnnotationsByType(Base.class)` are designed to retrieve contained annotations according to the rules.

Do not simply count `getAnnotations()` on a declaration to infer the number of base annotations; you may receive one container instead of multiple base annotations.

### 7.5. Allowed yet confusing case: one base and one container

JLS `9.7.5` **does not prohibit every way of placing one base annotation alongside a container annotation**. It prohibits **multiple base annotations** simultaneously with a container in the same context, and imposes constraints when one base appears with multiple containers.

Therefore, instead of memorizing a slogan like "never have `@Tag` together with `@Tags`", understand that mixed syntax has detailed rules and **should be avoided in ordinary APIs because it easily causes confusion during reflection**. The clearest practice is to choose either **multiple base annotations** or **one explicit container**, without mixing both styles when unnecessary.

## 8. Complete Java program: distinguishing declaration, type use, and both

Create the file **`RepeatableContextsDemo.java`** below. The program uses Java 8+ APIs, compiles/runs on JDK 17+, and has no external library dependencies.

The program defines three annotation pairs:

1. `Audit` / `Audits`: `METHOD` only — metadata on **declaration**.
2. `TypeMark` / `TypeMarks`: `TYPE_USE` only — metadata on **type use**.
3. `DualMark` / `DualMarks`: both `FIELD` and `TYPE_USE` — one position can be **both**.

It uses reflection to read each annotation from the right place:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.List;

public class RepeatableContextsDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @Repeatable(Audits.class)
    public @interface Audit {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface Audits {
        Audit[] value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @Repeatable(TypeMarks.class)
    public @interface TypeMark {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    public @interface TypeMarks {
        TypeMark[] value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target({ElementType.FIELD, ElementType.TYPE_USE})
    @Repeatable(DualMarks.class)
    public @interface DualMark {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target({ElementType.FIELD, ElementType.TYPE_USE})
    public @interface DualMarks {
        DualMark[] value();
    }

    static final class Sample {

        @DualMark("stored")
        @DualMark("reviewed")
        private String id = "A1";

        private List<@TypeMark("element-a")
                     @TypeMark("element-b") String> names =
                Arrays.asList("Ada", "Lin");

        @Audit("checked")
        @Audit("logged")
        public @TypeMark("trimmed")
               @TypeMark("displayed") String format(
                   @TypeMark("input")
                   @TypeMark("validated") String raw) {
            return raw.trim();
        }
    }

    public static void main(String[] args) throws Exception {
        Sample sample = new Sample();
        System.out.println("Call: " + sample.format(" Java "));

        Method format = Sample.class.getDeclaredMethod(
                "format", String.class);

        Audit[] audits =
                format.getDeclaredAnnotationsByType(Audit.class);
        System.out.println("Method audits: " + audits.length);
        System.out.println("First audit: " + audits[0].value());

        TypeMark[] onMethodDeclaration =
                format.getDeclaredAnnotationsByType(TypeMark.class);
        System.out.println("Type marks on method declaration: "
                + onMethodDeclaration.length);

        TypeMark[] onReturn =
                format.getAnnotatedReturnType()
                      .getAnnotationsByType(TypeMark.class);
        System.out.println("Return type marks: " + onReturn.length);
        System.out.println("First return mark: " + onReturn[0].value());

        TypeMark[] onParameterType =
                format.getAnnotatedParameterTypes()[0]
                      .getAnnotationsByType(TypeMark.class);
        System.out.println("Parameter type marks: "
                + onParameterType.length);

        TypeMark[] onParameterDeclaration =
                format.getParameters()[0]
                      .getDeclaredAnnotationsByType(TypeMark.class);
        System.out.println("Parameter declaration marks: "
                + onParameterDeclaration.length);

        Field id = Sample.class.getDeclaredField("id");
        System.out.println("Dual field declaration marks: "
                + id.getDeclaredAnnotationsByType(DualMark.class).length);
        System.out.println("Dual field type marks: "
                + id.getAnnotatedType()
                    .getAnnotationsByType(DualMark.class).length);

        Field names = Sample.class.getDeclaredField("names");
        AnnotatedParameterizedType listType =
                (AnnotatedParameterizedType) names.getAnnotatedType();
        AnnotatedType element =
                listType.getAnnotatedActualTypeArguments()[0];
        System.out.println("Generic element marks: "
                + element.getAnnotationsByType(TypeMark.class).length);
    }
}
```

Compile and run:

```bash
javac RepeatableContextsDemo.java
java RepeatableContextsDemo
```

**Expected stdout:**

```text
Call: Java
Method audits: 2
First audit: checked
Type marks on method declaration: 0
Return type marks: 2
First return mark: trimmed
Parameter type marks: 2
Parameter declaration marks: 0
Dual field declaration marks: 2
Dual field type marks: 2
Generic element marks: 2
```

**Explanation:**

1. `format(" Java ")` returns `"Java"` due to `trim()`; the annotations do not alter the method's result.
2. `format.getDeclaredAnnotationsByType(Audit.class)` returns two annotations because `Audit` targets `METHOD`. Order is preserved as `checked` then `logged`.
3. `format.getDeclaredAnnotationsByType(TypeMark.class)` returns empty because `TypeMark` attaches only to type uses in this example.
4. `format.getAnnotatedReturnType()` contains the two `TypeMark` annotations of the returned `String`: `trimmed` and `displayed`.
5. `format.getAnnotatedParameterTypes()[0]` contains the two `TypeMark` annotations of the formal parameter type `String raw`. However, `Parameter.getDeclaredAnnotationsByType(TypeMark.class)` is not where this type-use metadata lives.
6. Field `id` has two `DualMark` annotations. Because `DualMark` supports both `FIELD` and `TYPE_USE`, we read two annotations on the **field declaration** and two annotations on the **field type**.
7. Field `names` has outer type `List<...>`. Descending into `AnnotatedParameterizedType.getAnnotatedActualTypeArguments()[0]` reveals the two annotations on the **type argument `String`**.

This program illustrates metadata and does not define any enforcement logic to check `trimmed`, `displayed`, `stored`, or `validated`. For those labels to have business effect, a tool or framework must interpret them separately.

## 9. Cases that easily go wrong at compile time

### 9.1. Repeatable has `TYPE_USE`, but container lacks it

```java
@Target(ElementType.TYPE_USE)
@Repeatable(TypeMarks.class)
@interface TypeMark {
    String value();
}

// INVALID if container only has target METHOD:
@Target(ElementType.METHOD)
@interface TypeMarks {
    TypeMark[] value();
}
```

This declaration pair does not satisfy container-to-base compatibility under JLS rules. To repeat inside `List<@TypeMark ... String>`, the container must support appropriate type-use contexts.

### 9.2. Declaration annotation used with an invalid target

If an annotation only targets `METHOD`, do not use it on a type argument:

```java
// DOES NOT COMPILE:
// List<@Audit("wrong-target") String> labels;
```

`Audit` is a declaration annotation for methods, not a type-use annotation. To annotate a type argument, define a separate annotation with `TYPE_USE` and a compatible container.

### 9.3. Generic declaration queried on the wrong reflection node

```java
List<@TypeMark("a")
     @TypeMark("b") String> names;
```

Calling `Field.getDeclaredAnnotationsByType(TypeMark.class)` returns empty; this **does not mean the compiler dropped the annotations**. They sit on the **type argument**. Use `AnnotatedParameterizedType` and navigate to the `String` node.

### 9.4. Confusing `TYPE_PARAMETER` with `TYPE_USE`

`TYPE_PARAMETER` is used on **generic type parameter declarations**, e.g., `class Box<@Mark T>` when `Mark` is appropriate. `TYPE_USE` is used at type-use locations, such as `List<@Mark String>`. An annotation type having only `TYPE_PARAMETER` cannot therefore be attached arbitrarily to every type argument in code.

### 9.5. Using the wrong retention and expecting reflection to see metadata

A `SOURCE` or `CLASS` annotation cannot be expected to appear directly through the Reflection API's `getAnnotationsByType` the way `RUNTIME` works. If the goal is runtime reflection, declare `RUNTIME` retention consistently on both base and container.

### 9.6. Missing multiple annotations by calling a singular API

`getAnnotation(TypeMark.class)` is not responsible for unwrapping every implicit container. When there are multiple annotations of the same type, use `getAnnotationsByType(TypeMark.class)` or `getDeclaredAnnotationsByType(TypeMark.class)` on the **right AnnotatedElement**.

### 9.7. Confusing method declaration with method return type

`Method.getAnnotationsByType(Audit.class)` returns annotations on the method; `Method.getAnnotatedReturnType().getAnnotationsByType(TypeMark.class)` returns annotations on the return type. Do not treat these two calls as interchangeable.

### 9.8. Overusing `@Target({METHOD, TYPE_USE})`

When the same annotation can apply to both declarations and type uses, metadata sometimes appears in both places. If the two business meanings are distinct, split them into two separate annotations so readers and reflection tools have a clear interface.

### 9.9. Assuming type-use metadata is checked by the JVM based on label names

`@TypeMark("non-null")` does not make the JVM reject `null` automatically. Type-use annotations are descriptive data. Enforcement requires a tool that understands the annotation's semantics and integrates into the build or runtime lifecycle.

### 9.10. Assuming every type use has a reflection object

Runtime reflection can read type annotations on class/method/field elements and many represented type components. However, type uses on **local variables, casts, and `new` expressions** have no 1-to-1 core reflection API akin to `Field.getAnnotatedType()`. Analyzing them typically requires appropriate source processing or class-file processing.

### 9.11. Mixing base with container and thinking it is always allowed or always banned

JLS `9.7.5` has exact limits. **Multiple base annotations of the same type plus a container** in the same context is an error. However, **one** base and **one** container are not automatically forbidden by this relationship alone. Even when permitted by the rules, avoid ambiguous designs that can cause metadata readers to behave unexpectedly.

## 10. When to choose declaration annotations vs. type-use annotations?

| Business question | Typically appropriate choice | Reflection location |
| --- | --- | --- |
| "This method is audited in two steps" | Repeatable `@Target(METHOD)` | `Method.getAnnotationsByType` |
| "This field maps to two config labels" | Repeatable `@Target(FIELD)` | `Field.getAnnotationsByType` |
| "The method's result type carries two data conditions" | Repeatable `@Target(TYPE_USE)` on return type | `Method.getAnnotatedReturnType()` |
| "Type argument `String` in `List` has two labels" | Repeatable `@Target(TYPE_USE)` on type argument | `AnnotatedParameterizedType` |
| "Formal parameter has two declaration-level validation labels" | Repeatable `@Target(PARAMETER)` | `Parameter.getAnnotationsByType` |
| "The parameter's type is annotated with two labels" | Repeatable `@Target(TYPE_USE)` | `Method.getAnnotatedParameterTypes()` |
| "A field needs both declaration and type meanings" | `@Target({FIELD, TYPE_USE})` if justified | `Field` and `Field.getAnnotatedType()` |
| "Instance method receiver carries two type labels" | `TYPE_USE` on `TypeName this` | `Method.getAnnotatedReceiverType()` |
| "Type use on cast inside method body" | `TYPE_USE`, code analysis tool | No direct core reflection API for cast expressions |

### 10.1. Why is distinguishing locations so important?

Suppose a framework uses `@Tag` for both field mapping and type constraints. If it only reads `Field.getAnnotations()`, it may miss annotations placed on type arguments or array components. Conversely, if it only reads `Field.getAnnotatedType()`, it may miss declaration-only metadata. This can cause bugs in validation, serialization, schema generation, or static analysis tools.

A proper implementation must define **which annotation locations the framework supports** and use the right metadata-reading path. Do not treat Java's annotation list as a flat "bag of metadata" for every context.

## 11. Design and review checklist

1. **Is the target a declaration or a type use?** Write out the annotation's business definition clearly.
2. **Is `@Target` accurate?** Use `METHOD/FIELD/PARAMETER` for respective declarations; `TYPE_USE` for type-use locations.
3. **Is repeatable truly needed?** If only one metadata entry is needed, do not add `@Repeatable` unnecessarily.
4. **Does the base annotation point to the right container?** `@Repeatable(Container.class)`.
5. **Does the container have exact `Base[] value()`?** The return type must be an array of the base annotation.
6. **Do extra container elements have defaults?** The compiler needs to synthesize an implicit container when repeated.
7. **Is the container's target compatible with the base and intended repetition sites?** Do not assume both targets must be identical; check the JLS.
8. **Is retention long enough?** If runtime reflection is needed, both base and container should have `RUNTIME`.
9. **Are `@Documented` and `@Inherited` constraints satisfied?** When the base has them, the container needs them accordingly.
10. **When reading declarations, are you using `Method/Field/Parameter` properly?** Do not use `AnnotatedType` in place of every declaration.
11. **When reading type uses, are you navigating to the right `AnnotatedType` node?** Return type, parameter type, generic argument, array dimension, and receiver are separate locations.
12. **Are you using `...AnnotationsByType` to retrieve all repeated annotations?** Do not rely only on singular `getAnnotation`.
13. **When a position can be both declaration and type use, does tooling handle both?** Define policies to avoid double reading or omissions.
14. **Does metadata enforce behavior on its own?** No; a specific checker/framework is needed.
15. **Have you written tests for one annotation, two annotations, explicit containers, and invalid targets?** Test both storage and reading.
16. **Have you verified source level and APIs?** Java 8+ supports repeatable/type annotations; code in this lesson using older syntax remains valid in newer JDKs.

## 12. Self-check

1. How do `@Target(METHOD)` and `@Target(TYPE_USE)` differ when an annotation appears before a method's return type?
2. Should two `@TypeMark` annotations placed inside `List<@TypeMark String>` be read via `Field.getAnnotationsByType` or via `AnnotatedParameterizedType`?
3. Why does the container for `@Repeatable(TypeMarks.class)` require exact `TypeMark[] value()`?
4. If the base has `RUNTIME` while the container has `CLASS`, what is the problem?
5. With `@Target({FIELD,TYPE_USE})`, why can an annotation before a field be observed on both the field declaration and the field type?
6. Why can `getAnnotation(Base.class)` return null while `getAnnotationsByType(Base.class)` returns two annotations?
7. If an annotation named `"non-null"` sits on a type use, does Java perform null checks automatically?
8. Why might annotations on casts inside a method body require class-file/source tooling instead of core reflection?
9. Is every way of mixing a base annotation with its container prohibited by the JLS?
10. If you want an annotation on a generic parameter declaration, which context does the `TYPE_PARAMETER` constant correspond to?

**Conclusion:** `@Repeatable` answers **"how many annotations of the same type may be written at one location?"**, whereas `@Target` and JLS contexts answer **"is that location a declaration or a type use?"**. A valid container enables repetition, yet metadata must be read from **the right element kind and the right type node**. Design applicability targets explicitly, keep appropriate retention, and use `getAnnotationsByType` on `Method/Field/Parameter` or `AnnotatedType` according to the annotation's exact meaning.

## Official references

- Java Language Specification (Java SE 26), **`9.7.4 — Where Annotations May Appear`**: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.7.4
- Java Language Specification (Java SE 26), **`9.7.5 — Multiple Annotations of the Same Interface`**: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.7.5
- Java Language Specification (Java SE 26), **`9.6.3 — Repeatable Annotation Interfaces`**: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.6.3
- Java SE 25 API, **`java.lang.annotation.ElementType`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/ElementType.html
- Java SE 25 API, **`java.lang.reflect.AnnotatedType`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedType.html
- Java SE 25 API, **`java.lang.reflect.AnnotatedParameterizedType`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedParameterizedType.html
