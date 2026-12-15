# Target, Retention, Documented, and Inherited Relationships in Repeatable Annotations (Java 8)

## 1. The nature of repeatable annotations

Since Java 8, **repeatable annotations** allow repeating the same annotation on **a single location** permitted by Java. For example:

```java
@Role("read")
@Role("write")
class AccountService { }
```

This is an illustrative snippet, assuming `Role` is declared repeatable and allowed on classes. Key point: Java does not merely allow multiple annotations with the same name. A **base annotation** (*repeatable annotation type*, denoted A) must declare `@Repeatable(Container.class)`, and the **containing annotation** (*containing annotation type*, denoted AC) must satisfy the conditions of the Java Language Specification (JLS).

Four meta-annotations to study in this relationship:

- **`@Target`**: specifies where the annotation can be used.
- **`@Retention`**: specifies whether metadata persists to source, class file, or runtime.
- **`@Documented`**: specifies the policy for including the annotation in API documentation (Javadoc).
- **`@Inherited`**: specifies how annotations on a class can be looked up from a superclass.

These rules were introduced with repeatable annotations in Java 8 and **still apply in modern Java**. This lesson uses only maintained knowledge and APIs, without legacy or obsolete mechanisms.

After this lesson, you will know how to define valid base/container pairs, read metadata via reflection, explain inheritance scenarios, and recognize examples the compiler must reject.

## 2. Structure of the base annotation and container

Minimal example:

```java
import java.lang.annotation.Repeatable;

@Repeatable(Tags.class)
@interface Tag {
    String value();
}

@interface Tags {
    Tag[] value();
}
```

`Tag` is the base annotation; `Tags` is the container designated by `@Repeatable`. When multiple `@Tag` annotations are used, Java represents them via a container holding an array of `Tag` in source order.

A valid container must:

1. Have a **`value()` element returning an array of the exact base annotation**, here `Tag[]`.
2. For any element **other than `value()`**, if present, provide a **default value** so the compiler can synthesize an implicit container.
3. Have `@Target`, `@Retention`, `@Documented`, and `@Inherited` conforming to the correlation conditions specified by the JLS.

Point 1 cannot be replaced by `String[]`, `Object[]`, or `List<Tag>`. The `Tag[]` form is a **mandatory structure**, not merely a convenient option.

**Note on retention:** the two annotations just declared have no `@Retention`, so they default to `RetentionPolicy.CLASS`. They can be accepted by the compiler, but Java runtime reflection does not guarantee access to them. To verify `getAnnotationsByType` at runtime, use a pair with `RUNTIME` retention as shown in Section 9.

## 3. Summary of the four mandatory relationships

| Meta-annotation | On base A | On container AC | Rule |
| --- | --- | --- | --- |
| `@Target` | Where A can be used | Where AC can be used | A is applicable at least to the kinds of locations where AC is applicable, subject to JLS semantic exceptions. |
| `@Retention` | Lifetime of A's metadata | Lifetime of AC's metadata | AC must be retained **at least as long as A**. |
| `@Documented` | Base appears in docs | Container appears in docs | If A is Documented, then AC must also be Documented. |
| `@Inherited` | Class annotation can be inherited | Container can be inherited | If A is Inherited, then AC must also be Inherited. |

The last two rows are **one-way** conditions: if base has it ⇒ container must have it. **Having it on the container without the base having it can still be valid**. Java does not require the pair of annotations to always be identical in every piece of metadata, though for an easy-to-use API it is normally best to keep them consistent.

## 4. `@Target`: restricting where annotations may repeat

Java has various `ElementType` constants such as `TYPE`, `METHOD`, `FIELD`, `PARAMETER`, `TYPE_USE`, and `TYPE_PARAMETER`. `@Target` describes where an annotation may be applied.

### The container is allowed to be narrower than the base

Valid example:

```java
@Target({ElementType.TYPE, ElementType.METHOD})
@Repeatable(Items.class)
@interface Item {
    String value();
}

@Target(ElementType.TYPE)
@interface Items {
    Item[] value();
}
```

Assuming `Target`, `ElementType`, and `Repeatable` are imported. Base `Item` is permitted on **TYPE and METHOD**; container `Items` is permitted only on **TYPE**. This is valid: **the container is narrower than the base**.

Consequences:

- A single `@Item("a")` on a method is valid.
- `@Item("a") @Item("b")` on a class is valid.
- `@Item("a") @Item("b")` on a method **is invalid**, because the compiler needs the implicit `@Items` container at `METHOD`, yet `Items` does not permit `METHOD`.

Therefore, do not mistakenly assume the container must include **every target** of the base. In principle, **any location where repetition is desired must permit both the base and the container**.

### The container must not be broader than the base's applicability

Invalid example, intentionally fails to compile:

```java
@Target(ElementType.METHOD)
@Repeatable(Events.class)
@interface Event { String value(); }

@Target({ElementType.METHOD, ElementType.FIELD})
@interface Events { Event[] value(); }
```

The `Events` container allows `FIELD`, yet the base `Event` does not allow `FIELD`. This is an error in the target relationship.

### Special cases from the JLS

The target comparison rule is not simply a subset check between two enum arrays in every case. JLS §9.6.3 defines equivalence capabilities:

- AC has `ANNOTATION_TYPE`: A must have at least one of `ANNOTATION_TYPE`, `TYPE`, `TYPE_USE`.
- AC has `TYPE`: A must have at least one of `TYPE`, `TYPE_USE`.
- AC has `TYPE_PARAMETER`: A must have at least one of `TYPE_PARAMETER`, `TYPE_USE`.

Understand this as a relationship regarding **where the annotation can actually be applied**. If creating repeatable annotations on type-use/generics, write compile tests for the exact syntax rather than inferring everything solely from enum names.

**Having no `@Target` also does not mean automatically supporting every `TYPE_USE`**. An annotation without `@Target` can apply in declaration contexts per the JLS, but is not automatically allowed in every type context such as `List<@X String>`.

## 5. `@Retention`: lifecycle of base and container

`RetentionPolicy` has three levels:

```text
SOURCE -> CLASS -> RUNTIME
```

| Base A | Valid AC Retention | Invalid AC Retention |
| --- | --- | --- |
| SOURCE | SOURCE, CLASS, RUNTIME | No level shorter than SOURCE |
| CLASS | CLASS, RUNTIME | SOURCE |
| RUNTIME | RUNTIME | SOURCE, CLASS |

The principle is that **the container must not live shorter than the base**. When A appears multiple times, the compiler stores the repeated values via the container. If the base promises to exist at `RUNTIME` while the container is kept only until `CLASS`, runtime clients lack the matching metadata level; the compiler rejects it.

Valid example:

```java
@Retention(RetentionPolicy.RUNTIME)
@Repeatable(Flags.class)
@interface Flag { String value(); }

@Retention(RetentionPolicy.RUNTIME)
@interface Flags { Flag[] value(); }
```

Invalid example, intentionally fails to compile:

```java
@Retention(RetentionPolicy.RUNTIME)
@Repeatable(Marks.class)
@interface Mark { String value(); }

@Retention(RetentionPolicy.CLASS)
@interface Marks { Mark[] value(); }
```

Base `RUNTIME`, container `CLASS`: invalid.

An annotation without `@Retention` defaults to **CLASS**, not `RUNTIME`. If the system actually reads via Java reflection, choose `RUNTIME` for both base and container and test it. If using only a static analyzer or class-file reader, `CLASS` or `SOURCE` may be appropriate depending on the tool.

**Two independent conditions:** `@Documented` does not automatically give an annotation runtime retention; `@Inherited` also does not change retention level.

## 6. `@Documented`: one-way relationship and Javadoc

`@Documented` instructs Java documentation tools that the annotation type should be treated as information appearing in the **API documentation** of annotated elements.

Valid example:

```java
@Documented
@Repeatable(Notes.class)
@interface Note { String value(); }

@Documented
@interface Notes { Note[] value(); }
```

When `Note` has `@Documented`, the `Notes` container **must** have `@Documented`. Conversely, if `Notes` has `@Documented` while `Note` does not, the JLS still permits it.

Example that intentionally fails to compile:

```java
@Documented
@Repeatable(Notes.class)
@interface Note { String value(); }

@interface Notes { Note[] value(); } // Missing @Documented.
```

**Do not confuse `@Documented` with `@Retention(RUNTIME)`.** `@Documented` affects Javadoc documentation; `@Retention` affects metadata lifetime. If you want to prove an annotation is rendered in documentation, run the `javadoc` tool on a sample API. Calling `Role.class.isAnnotationPresent(Documented.class)` only proves **the meta-annotation is on the annotation type**, not that HTML was generated properly.

## 7. `@Inherited`: only inherits class annotations under Java rules

`@Inherited` allows reflection to look up annotations of a **subclass** from a **superclass** under defined conditions.

Given base A and container AC:

- A has `@Inherited` ⇒ AC **must** have `@Inherited`.
- AC has `@Inherited` while A does not ⇒ can still be valid, but you must not infer that `getAnnotationsByType(A.class)` will automatically inherit A.
- `@Inherited` does not automatically apply across **interface implementation**.
- `@Inherited` does not automatically transfer annotations on a **superclass method** to an **overriding method**.
- `@Inherited` does not automatically **merge all annotations** across all superclass levels.

Suppose `Role`/`Roles` are both `@Inherited` and `RUNTIME`:

```java
@Role("read")
@Role("write")
class Parent { }

class Child extends Parent { }

@Role("local")
class OverrideChild extends Parent { }
```

Because `Child` has no direct `Role`, `Child.class.getAnnotationsByType(Role.class)` can return inherited `read,write`. However, `Child.class.getDeclaredAnnotationsByType(Role.class)` only reads annotations **on `Child` itself**, so it does not return `Role` from `Parent`.

Because `OverrideChild` has a direct `Role`, `getAnnotationsByType(Role.class)` returns `local`, **without automatically merging** into `local,read,write`.

If a framework needs permission inheritance across superclasses, interfaces, and method overrides, that must be **the framework's own policy**. Java `@Inherited` alone does not promise to perform any such merging.

## 8. Reflection: `getAnnotation` vs. `getAnnotationsByType`

Repeatable annotations can be present as:

- **Directly present**: an annotation A appears directly on the element.
- **Indirectly present**: A is contained inside AC, which is present on the element.
- **Associated**: A is directly/indirectly present, and for classes may come from a superclass if A is inheritable per reflection rules.

| Reflection API | Meaning |
| --- | --- |
| `getAnnotation(A.class)` | Reads one present A; does not unwrap the container into individual A instances. |
| `getDeclaredAnnotation(A.class)` | Reads directly declared A; does not search superclasses. |
| `getAnnotationsByType(A.class)` | Reads associated A instances, including contained and potentially inherited ones. |
| `getDeclaredAnnotationsByType(A.class)` | Reads directly/indirectly present A instances **on the element itself**. |
| `getAnnotation(AC.class)` | Reads the container when present per the API. |
| `getDeclaredAnnotations()` | Reads annotations declared on the element; may see the container instead of each repeated A. |

### One Role vs. two Roles

If a class has only `@Role("one")`, `getAnnotation(Role.class)` can read `Role` directly. However, if a class has `@Role("read") @Role("write")`, the compiler represents them via the `Roles` container; `getAnnotation(Role.class)` may return **null** even though there are two Roles. Use `getAnnotationsByType(Role.class)` to read both values.

When the compiler synthesizes a container due to repetition, base annotation elements are preserved in **left-to-right order** from source. If you use this order for important business logic, you must have a clear contract on processing order and test it in practice.

## 9. Standalone runnable Java example

Create the file **`RepeatableMetaDemo.java`**. The program demonstrates a `Role`/`Roles` pair with full meta-annotations and a non-Inherited `Label`/`Labels` pair, then inspects reflection behavior.

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Arrays;
import java.util.stream.Collectors;

public class RepeatableMetaDemo {
    @Target({ElementType.TYPE, ElementType.METHOD})
    @Retention(RetentionPolicy.RUNTIME)
    @Documented
    @Inherited
    @Repeatable(Roles.class)
    public @interface Role {
        String value();
    }

    @Target({ElementType.TYPE, ElementType.METHOD})
    @Retention(RetentionPolicy.RUNTIME)
    @Documented
    @Inherited
    public @interface Roles {
        Role[] value();
    }

    @Target(ElementType.TYPE)
    @Retention(RetentionPolicy.RUNTIME)
    @Repeatable(Labels.class)
    public @interface Label {
        String value();
    }

    @Target(ElementType.TYPE)
    @Retention(RetentionPolicy.RUNTIME)
    public @interface Labels {
        Label[] value();
    }

    @Role("read")
    @Role("write")
    public static class Parent {
        @Role("base-method")
        public void run() { }
    }

    public static class Child extends Parent {
        @Override public void run() { }
    }

    @Role("local")
    public static class OverrideChild extends Parent { }

    @Label("alpha")
    @Label("beta")
    public static class Plain { }

    public static class PlainChild extends Plain { }

    @Role("one")
    public static class Single { }

    private static String roles(Role[] data) {
        return Arrays.stream(data)
                .map(Role::value)
                .collect(Collectors.joining(","));
    }

    public static void main(String[] args) throws Exception {
        System.out.println("parentDirectRole="
                + (Parent.class.getAnnotation(Role.class) != null));
        System.out.println("parentContainer="
                + (Parent.class.getAnnotation(Roles.class) != null));
        System.out.println("parentByType="
                + roles(Parent.class.getAnnotationsByType(Role.class)));
        System.out.println("childByType="
                + roles(Child.class.getAnnotationsByType(Role.class)));
        System.out.println("childDeclared="
                + Child.class.getDeclaredAnnotationsByType(Role.class).length);
        System.out.println("overrideByType="
                + roles(OverrideChild.class.getAnnotationsByType(Role.class)));
        System.out.println("methodOverrideInherited="
                + Child.class.getDeclaredMethod("run")
                    .getAnnotationsByType(Role.class).length);
        System.out.println("plainChildByType="
                + PlainChild.class.getAnnotationsByType(Label.class).length);
        System.out.println("singleDirect="
                + Single.class.getAnnotation(Role.class).value());
        System.out.println("documented="
                + Role.class.isAnnotationPresent(Documented.class)
                + "/" + Roles.class.isAnnotationPresent(Documented.class));
        System.out.println("inherited="
                + Role.class.isAnnotationPresent(Inherited.class)
                + "/" + Roles.class.isAnnotationPresent(Inherited.class));
    }
}
```

Compile and run with JDK 17+ (using only APIs available since Java 8):

```bash
javac RepeatableMetaDemo.java
java RepeatableMetaDemo
```

**Exact stdout:**

```text
parentDirectRole=false
parentContainer=true
parentByType=read,write
childByType=read,write
childDeclared=0
overrideByType=local
methodOverrideInherited=0
plainChildByType=0
singleDirect=one
documented=true/true
inherited=true/true
```

### Step-by-step explanation of results

1. **`parentDirectRole=false`**: two Roles on `Parent` are represented via a container; `getAnnotation(Role.class)` does not unwrap the container.
2. **`parentContainer=true`**: `getAnnotation(Roles.class)` reads the container.
3. **`parentByType=read,write`**: `getAnnotationsByType(Role.class)` returns all Roles from the container.
4. **`childByType=read,write`**: `Child` has no direct `Role` and `Role` has `@Inherited`, so it can look up `Role` on the superclass.
5. **`childDeclared=0`**: `getDeclaredAnnotationsByType` does not walk up to the superclass.
6. **`overrideByType=local`**: `OverrideChild` has a direct `Role`; the result does not automatically merge `Parent`'s Roles.
7. **`methodOverrideInherited=0`**: the annotation on `Parent.run` does not automatically transfer to `Child.run` when overridden.
8. **`plainChildByType=0`**: `Label` does not have `@Inherited`, so `PlainChild` does not automatically inherit `Plain`'s Labels.
9. **`singleDirect=one`**: `Single` has one direct `Role`, so `getAnnotation(Role.class)` can read it.
10. **`documented=true/true`**: both annotation types have `@Documented`; this is not a Javadoc output test.
11. **`inherited=true/true`**: both annotation types have `@Inherited`, satisfying the JLS relationship.

**Business safety:** `@Role("admin")` does not grant permissions on its own. Security/frameworks must actually read annotations, define policies on inheritance, ordering, merging, and enforce controls.

## 10. Typical compilation errors

The following code blocks are **intentionally invalid**, used solely to illustrate errors and assumed to have imports from `java.lang.annotation`.

### Container `value()` has the wrong type

```java
@Repeatable(BadContainer.class)
@interface Bad { }

@interface BadContainer {
    String[] value(); // Wrong: must be Bad[].
}
```

Container elements other than `value()` must have a **default**, for instance:

```java
@Repeatable(Groups.class)
@interface Group { String value(); }

@interface Groups {
    Group[] value();
    String owner(); // Wrong: missing default.
}
```

### Shorter Container Retention

```java
@Retention(RetentionPolicy.RUNTIME)
@Repeatable(Marks.class)
@interface Mark { String value(); }

@Retention(RetentionPolicy.CLASS)
@interface Marks { Mark[] value(); }
```

Invalid because base is `RUNTIME` while container is only `CLASS`.

### Container missing Documented

```java
@Documented
@Repeatable(Notes.class)
@interface Note { }

@interface Notes { Note[] value(); } // Wrong.
```

If base is `Documented`, container must also be `Documented`.

### Container missing Inherited

```java
@Inherited
@Repeatable(Tags.class)
@interface Tag { }

@interface Tags { Tag[] value(); } // Wrong.
```

If base is `Inherited`, container must also be `Inherited`.

### Incompatible Container target

```java
@Target(ElementType.METHOD)
@Repeatable(Flags.class)
@interface Flag { String value(); }

@Target(ElementType.FIELD)
@interface Flags { Flag[] value(); } // Wrong.
```

Container can be used on `FIELD` while base cannot be used on `FIELD`.

**Do not merge these error examples into the main program**, and do not use them as code templates for real implementations.

## 11. Common runtime misconceptions

| Misconception | Correct understanding |
| --- | --- |
| `getAnnotation(Base.class)` always reads all repeated annotations | It only returns a single present annotation; use `getAnnotationsByType` to read multiple values. |
| With `@Inherited`, classes receive annotations from interfaces | No; Java inherited annotations look up along the **superclass**. |
| With `@Inherited`, overriding methods inherit annotations | No; the framework must have custom logic if that is desired. |
| `getDeclaredAnnotationsByType` walks up to the superclass | No; it only reads directly/indirectly on the current element. |
| A subclass with its own Role automatically merges Parent's Roles | No; default lookup is not a merge operation. |
| Only the container having `@Inherited` makes the base automatically inherited by-type | Do not infer that; `@Inherited` is checked on the queried base type. |
| `@Documented` makes an annotation readable at runtime | No; runtime retention is the job of `@Retention`. |
| Having no `@Target` allows usage in every type-use context | No; type-use requires corresponding applicability. |
| A container may have all targets of the base plus many new targets | No; the container must satisfy JLS target relationships. |
| Annotations make the JVM automatically enforce validation/permissions | No; annotations are metadata for compilers/tools/frameworks to use per contract. |

### Mixing base and container annotations at the same location

Java has rules prohibiting writing **multiple base annotations alongside their container** in certain conflicting ways, e.g., repeating `@Role` and then adding `@Roles` directly at the same location. Choose one valid declaration style rather than using both under the assumption it will improve reflection compatibility.

### When to use `getDeclaredAnnotationsByType`?

Use it when a framework needs **only annotations declared by the current class itself**, ignoring superclasses. If you want inherited semantics, use `getAnnotationsByType` on the class and verify matching `@Inherited`/container setup. For methods, fields, parameters, and interfaces, define explicit policies because default inheritance does not handle the entire application hierarchy.

## 12. Designing safe annotation libraries

When publishing a public repeatable annotation:

1. **Choose just-enough targets**: the declaration/type contexts where base and container need to apply; write compile tests for each location.
2. **Choose retention based on the consumer**: `RUNTIME` if JVM reflection needs to read it, `CLASS`/`SOURCE` if only build-time tooling uses it.
3. **Synchronize Documented and Inherited** when the base has them; keep metadata consistent unless there is a reason to differ.
4. **Name the container clearly**: `Role`/`Roles`, `Rule`/`Rules`; avoid type and name collisions.
5. **Publish semantics**: is the annotation for metadata, validation, routing, or security? Are duplicate values allowed? Is order significant?
6. **Test reflection**: one Role, multiple Roles, direct, inside container, subclass, and subclass with its own Role.
7. **Test real inheritance**: class inheritance differs from interface/method override. If combining is needed, define a custom algorithm.
8. **Run Javadoc** when `@Documented` is part of the API docs commitment.
9. **Ensure tools read properly**: prefer `getAnnotationsByType` for repeatable metadata when all values are needed.
10. **Assess upgrade impact**: changing target, retention, documented, inherited, or container structure can affect client source, frameworks, and documentation.

Such metadata changes might not alter a Java method signature yet still change application behavior. For example, changing `RUNTIME` to `CLASS` causes frameworks to lose annotations; changing `Inherited` can alter results on subclasses; changing `Documented` affects API docs. Therefore, proper versioning and tests are needed.

## 13. Self-check questions

**1.** Base `@Target({TYPE, METHOD})`, container `@Target(TYPE)` — can this be valid?  
**Yes.** The container is narrower than the base. However, you cannot repeat the base on `METHOD` when the container does not apply to `METHOD`.

**2.** Base `RUNTIME`, container `CLASS` — is this valid?  
**No.** The container must not have shorter retention than the base.

**3.** Base `SOURCE`, container `RUNTIME` — can this satisfy the retention condition?  
**Yes** if other rules also hold; it does not automatically guarantee every runtime reading approach fits the goal.

**4.** Base `Documented`, container not `Documented` — valid?  
**No.** The container is required to be `Documented`.

**5.** Container `Documented`, base not `Documented` — valid?  
**Can be valid.** This is a one-way condition.

**6.** Base `Inherited`, container not `Inherited` — valid?  
**No.** The container must be `Inherited`.

**7.** Container `Inherited`, base not `Inherited` — will `getAnnotationsByType(Base.class)` definitely read the base on a subclass?  
**No.** Do not infer base inheritability solely from the container.

**8.** Parent has two Roles; `getAnnotation(Role.class)` returns null. Is it certain there are no Roles?  
**No.** Use `getAnnotationsByType(Role.class)`.

**9.** Child declares no Role; Parent has an inherited Role. Does `getDeclaredAnnotationsByType` on Child read Parent's Role?  
**No.** It only reads annotations on Child.

**10.** Child has its own Role; Parent has two inherited Roles: does Java automatically merge them into three Roles?  
**No.** Direct annotations on Child do not automatically merge with Parent.

**11.** A Child method overrides a Parent method: does `@Inherited` automatically copy method annotations from Parent?  
**No.** Java provides inheritance semantics only for classes.

**12.** Does `@Documented` make an annotation visible to runtime reflection?  
**No.** Appropriate `Retention` and APIs are required.

**13.** Is container `value(): String[]` valid for base `Role`?  
**No.** It must return `Role[]`.

**14.** Is a container with an extra `String owner();` without a default valid?  
**No.** Additional elements require default values.

## 14. Summary and official documentation

**A repeatable annotation is a base/container pair with binding relationships**. The container needs `value(): Base[]`, a compatible target not broader than the base's applicability per the JLS, and retention **no shorter than** the base; when the base is `@Documented` or `@Inherited`, the container must have the matching meta-annotation. The reverse direction of `Documented`/`Inherited` is not mandatory.

**Runtime reflection must read using the right APIs:** `getAnnotationsByType` returns repeated annotations, while `getDeclaredAnnotationsByType` inspects only the current element. `@Inherited` does not traverse interfaces or method overrides and does not merge every class level. These rules remain current in modern Java.

Official source documentation:

- [JLS §9.6.3 — Repeatable Annotation Interfaces](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.3).
- [JLS §9.6.4.1 — Target](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.4.1).
- [JLS §9.6.4.2 — Retention](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.4.2).
- [JLS §9.6.4.3 — Inherited](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.4.3).
- [JLS §9.7.5 — Multiple Annotations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7.5).
- [AnnotatedElement — Reflection API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html).
- [Documented API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Documented.html).
