# @Inherited and Superclass Inheritance Limits

## 1. Problem: Does an annotation on a superclass appear on a subclass?

Suppose a Java application uses an annotation to mark classes whose operations need to be audited (*audit*). A base service class has a shared configuration; subclasses use the same policy unless they explicitly declare a different policy.

```java
@AuditPolicy(level = "STRICT")
class BaseService {
}

class PaymentService extends BaseService {
}
```

When a component calls `PaymentService.class.getAnnotation(AuditPolicy.class)`, does it retrieve the configuration from `BaseService`?

**The answer depends on whether the annotation type is marked with `@Inherited`.** This is a *meta-annotation* in `java.lang.annotation`, introduced in Java 5 and still relevant in modern Java. Under the right conditions, `@Inherited` enables Java reflection annotation lookup to continue searching up the **superclass** chain when the inspected class does not directly declare that annotation.

Importantly: `@Inherited` **does not copy the annotation into the source code or bytecode of the subclass**, does not cause all annotations to be inherited automatically, and does not replace designing a clear contract between library and application.

**Lesson objectives:** accurately understand the rules for looking up annotations through superclasses, recognize cases that are not inherited, and select the appropriate reflection APIs. The content focuses solely on Java 5 mechanisms that still apply in modern Java versions.

## 2. Defining @Inherited properly

`@Inherited` is placed on the **annotation type declaration**, not on each subclass. Typically, if the application needs to read the annotation at runtime, declare it together with `@Retention(RetentionPolicy.RUNTIME)` and restrict its target with `@Target(ElementType.TYPE)`.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface AuditPolicy {
    String level() default "BASIC";
    boolean enabled() default true;
}
```

Explanation of each part:

| Component | Role |
|---|---|
| `public @interface AuditPolicy` | Declares an annotation type with elements `level` and `enabled` |
| `@Inherited` | Specifies superclass lookup when reading this annotation on a class |
| `@Retention(RetentionPolicy.RUNTIME)` | Retains the annotation so Java reflection can access it at runtime |
| `@Target(ElementType.TYPE)` | Allows usage on type declarations, including classes and interfaces |
| Default values in the annotation | Allows omitting certain elements when applying the annotation |

`@Inherited` itself is a meta-annotation that can be placed on an **annotation type**. Writing `@Inherited` directly on a class, method, or field as below is invalid:

```java
// KHÔNG BIÊN DỊCH: @Inherited không được đặt trực tiếp trên class.
// @Inherited
// class BaseService {}
```

To mark a class, place `@AuditPolicy` on that class; `@Inherited` resides in the `AuditPolicy` definition.

**Distinguishing `@Retention` and `@Inherited`:** `@Retention(RUNTIME)` makes the annotation readable via reflection; it does **not** make the annotation automatically follow subclasses. `@Inherited` defines superclass lookup capability; if the annotation type is not retained until runtime, the reflection calls illustrated in this lesson will not find it.

## 3. Complete example: finding annotations across multiple inheritance levels

The example below is a standalone Java file using a nested annotation type for easy testing:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

public class InheritedDemo {

    @Inherited
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    public @interface AuditPolicy {
        String level();
        boolean enabled() default true;
    }

    @AuditPolicy(level = "STRICT")
    static class BaseService {
    }

    static class IntermediateService extends BaseService {
    }

    static class PaymentService extends IntermediateService {
    }

    @AuditPolicy(level = "RELAXED", enabled = false)
    static class CustomService extends BaseService {
    }

    public static void main(String[] args) {
        AuditPolicy inherited =
                PaymentService.class.getAnnotation(AuditPolicy.class);

        System.out.println(inherited.level());   // STRICT
        System.out.println(inherited.enabled()); // true

        System.out.println(
                PaymentService.class.getDeclaredAnnotation(AuditPolicy.class));
        // null: PaymentService không trực tiếp khai báo @AuditPolicy.

        AuditPolicy local =
                CustomService.class.getAnnotation(AuditPolicy.class);

        System.out.println(local.level());   // RELAXED
        System.out.println(local.enabled()); // false
    }
}
```

Observations:

1. `PaymentService` does not declare `@AuditPolicy`, so reflection searches up to `IntermediateService`, then `BaseService`; it returns `@AuditPolicy(level = "STRICT")` on the superclass.
2. `PaymentService.class.getDeclaredAnnotation(...)` returns `null` because this method only searches for annotations **directly on the class itself**.
3. `CustomService` has its own `@AuditPolicy` declaration, so that class's annotation is chosen; superclass values are **not merged** with subclass values.
4. `enabled()` on `PaymentService` receives the annotation's default value `true`; on `CustomService` it receives the explicitly declared `false`.

### 3.1. Lookup diagram

```mermaid
flowchart TD
    A["PaymentService: không khai báo @AuditPolicy"] --> B["IntermediateService: không khai báo"]
    B --> C["BaseService: @AuditPolicy(level = STRICT)"]
    C --> D["Trả về annotation từ BaseService"]

    E["CustomService: @AuditPolicy(level = RELAXED)"] --> F["Trả về annotation tại CustomService"]
```

This is a model of **walking up the superclass chain**. Reflection stops searching for that annotation type at the first class bearing a matching annotation.

## 4. Detailed lookup rules when using reflection

For an annotation type `A` marked with `@Inherited`, when calling `SomeClass.class.getAnnotation(A.class)`:

1. If `SomeClass` has annotation `A` declared directly, the result is the annotation on that class itself.
2. Otherwise, the mechanism checks each direct superclass until it encounters a matching annotation `A`.
3. If the end of the superclass chain is reached without finding it, the result is `null`.
4. If `A` is **not** marked with `@Inherited`, superclass lookup does not occur under this annotation inheritance rule.

You can picture the order:

```text
SpecializedService
    ↓ extends
ConfiguredService      @AuditPolicy(level = "STRICT")
    ↓ extends
BaseService            @AuditPolicy(level = "BASIC")
    ↓ extends
Object

SpecializedService.class.getAnnotation(AuditPolicy.class)
→ lấy chính sách STRICT từ ConfiguredService,
  vì đây là superclass gần nhất có @AuditPolicy.
```

Each annotation type is evaluated independently. A subclass can declare `@AuditPolicy` while still inheriting **another annotation type** with `@Inherited` from its superclass. Declaring one annotation does not automatically block other annotations.

### 4.1. An annotation of the same type on a subclass completely replaces the superclass annotation

Consider an annotation with two elements:

```java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface CachePolicy {
    int ttlSeconds() default 60;
    boolean enabled() default true;
}

@CachePolicy(ttlSeconds = 300, enabled = false)
class BaseRepository {
}

@CachePolicy(ttlSeconds = 30)
class ProductRepository extends BaseRepository {
}
```

`ProductRepository` has a direct annotation with `ttlSeconds = 30`. When queried on this class, `enabled()` receives the **annotation type's default value of `true`**, not automatically taking `false` from `BaseRepository`.

```java
CachePolicy policy = ProductRepository.class.getAnnotation(CachePolicy.class);
System.out.println(policy.ttlSeconds()); // 30
System.out.println(policy.enabled());    // true
```

There is no default "field-by-field configuration merging" behavior. If you need to inherit part of a configuration and override another part, the program or framework must design its own merging rules.

## 5. Distinguishing getAnnotation and getDeclaredAnnotation

A common mistake is reading direct annotations and concluding the subclass has no effective policy. Two groups of methods on `java.lang.Class` (via `AnnotatedElement`) serve different purposes.

| Reflection API | Considers `@Inherited` across superclasses when target is `Class`? | Typical result |
|---|---|---|
| `clazz.getAnnotation(A.class)` | Yes, for `A` marked `@Inherited` | One effective annotation or `null` |
| `clazz.isAnnotationPresent(A.class)` | Yes, following `getAnnotation` logic | `true`/`false` |
| `clazz.getAnnotations()` | Yes | Array of directly present and inherited annotations per rules |
| `clazz.getDeclaredAnnotation(A.class)` | No | Only annotation directly on the class |
| `clazz.getDeclaredAnnotations()` | No | Only directly declared annotations |
| `clazz.getAnnotationsByType(A.class)` | Yes, per specific rules for repeatable annotations | Array of annotations of the same type, considering inheritance when applicable |
| `clazz.getDeclaredAnnotationsByType(A.class)` | No | Direct/indirect via container annotations, only on the class itself |

For a **non-repeatable** annotation like `AuditPolicy` in the earlier example:

```java
boolean available =
        PaymentService.class.isAnnotationPresent(
                InheritedDemo.AuditPolicy.class);
System.out.println(available); // true
```

In the original example, `PaymentService` is a nested class of `InheritedDemo`. When writing your own program, use the type name declared according to your actual code structure.

**Distinguishing "findable" and "directly declared":** When `getAnnotation` returns a superclass's annotation, that does not mean the annotation was copied into the subclass's class file. `getDeclaredAnnotation` is precisely how to check direct declaration sources.

**Note on API versions:** `getAnnotation` and `getAnnotations` have existed for a long time; `getDeclaredAnnotation`, `getAnnotationsByType`, and `getDeclaredAnnotationsByType` date from Java 8. They remain standard APIs and should be used appropriately in modern Java.

## 6. What happens without @Inherited?

`@Retention(RUNTIME)` alone is not enough to bring an annotation to subclasses:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface LocalOnly {
}

@LocalOnly
class OriginalService {
}

class DerivedService extends OriginalService {
}
```

```java
System.out.println(
        OriginalService.class.isAnnotationPresent(LocalOnly.class)); // true

System.out.println(
        DerivedService.class.isAnnotationPresent(LocalOnly.class));  // false
```

Because `LocalOnly` lacks `@Inherited`, Java reflection by default does not apply its annotation lookup rule up superclasses.

This is useful when metadata should describe only **the declared class**, such as an annotation for a specific structural analysis tool where automatically applying it to subclasses could produce the wrong meaning.

## 7. Important limit: not inherited from interfaces

`@Inherited` **takes effect only along a class's superclass chain**. It does not make a class receive annotations from an interface that the class `implements`; nor does it make an interface receive annotations from a superinterface that it `extends`.

Example:

```java
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface TransactionBoundary {
}

@TransactionBoundary
interface TransactionalService {
}

interface ExtendedService extends TransactionalService {
}

class AccountService implements TransactionalService {
}
```

```java
System.out.println(
        TransactionalService.class.isAnnotationPresent(
                TransactionBoundary.class)); // true: có trực tiếp

System.out.println(
        ExtendedService.class.isAnnotationPresent(
                TransactionBoundary.class)); // false

System.out.println(
        AccountService.class.isAnnotationPresent(
                TransactionBoundary.class)); // false
```

Neither `ExtendedService` nor `AccountService` directly declares `@TransactionBoundary`. Java reflection **does not** traverse the interface graph under the `@Inherited` mechanism.

### 7.1. What if a superclass implements an annotated interface?

```java
@TransactionBoundary
interface SecuredOperation {
}

class ParentService implements SecuredOperation {
}

class ChildService extends ParentService {
}
```

`ChildService.class.getAnnotation(TransactionBoundary.class)` still returns `null`: although there is a path through an interface, no class in the `ChildService → ParentService → Object` chain directly bears that annotation.

If you need to inherit information from interfaces, you must design custom lookup rules or use a library supporting the desired semantics. Do not infer from the name "Inherited" that it automatically traverses every Java inheritance relationship.

## 8. Limit: annotations on methods, fields, and constructors are not inherited

`@Inherited` on an **annotation type** only affects annotation lookup when the target is a **class declaration**. When the same annotation is permitted on methods or fields, annotations at those locations **do not automatically transfer to corresponding methods/fields of subclasses**.

Example:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD, ElementType.FIELD})
@interface Trace {
}

@Trace
class ParentWorker {
    @Trace
    public String label;

    @Trace
    public void execute() {
    }
}

class ChildWorker extends ParentWorker {
    public String label;

    @Override
    public void execute() {
    }
}
```

```java
System.out.println(
        ChildWorker.class.isAnnotationPresent(Trace.class)); // true

System.out.println(
        ChildWorker.class.getDeclaredMethod("execute")
                .isAnnotationPresent(Trace.class));          // false

System.out.println(
        ChildWorker.class.getDeclaredField("label")
                .isAnnotationPresent(Trace.class));          // false
```

Explanation:

- The `@Trace` annotation on **class** `ParentWorker` can be looked up from `ChildWorker` because `Trace` carries `@Inherited`.
- `ChildWorker.execute()` is an overriding method yet **does not automatically receive** the annotation of `ParentWorker.execute()`.
- Field `ChildWorker.label` hides the same-named field in the superclass yet **does not automatically receive** the superclass field's annotation.
- Constructors are not inherited like methods, and `@Inherited` creates no inheritance mechanism for constructor annotations either.

**Nuance when using reflection:** if a subclass **does not override** a method and you call `Child.class.getMethod("method")`, reflection can return the `Method` object representing the method declared in the superclass. In that case, the visible annotation is the annotation **actually attached to the superclass's method**, not evidence that `@Inherited` copied the annotation onto a new subclass method.

Similarly, seeing an inherited field via `getField(...)` does not mean a new field was generated with the annotation. Check `getDeclaringClass()` on `Method` or `Field` to know where the member is actually declared.

## 9. @Target.TYPE and effective inheritance scope are not the same

An annotation declared with `@Target(ElementType.TYPE)` can be used on several kinds of type declarations: classes, interfaces, enums, annotation types, and other type forms Java supports. However, being **permitted on** a type does not mean `@Inherited` will **propagate it across every type relationship**.

| Annotation declaration site | Does `@Target(TYPE)` allow it? | Can `@Inherited` take effect when querying a subclass? |
|---|---|---|
| Superclass | Yes | Yes, along the superclass chain |
| Superinterface | Yes | No, interfaces are not traversed |
| An interface implemented by a class | Yes | No, `implements` is not traversed |
| Enum | Yes | Cannot extend an enum with an ordinary subclass to receive annotations |
| Annotation type | Yes | Does not automatically create inheritance across another annotation type |
| Method or field | No, if only `TYPE` | No; placing on members requires adding corresponding targets, yet `@Inherited` still has no effect on members |

The key point is distinguishing **valid annotation locations (`@Target`)** from **annotation lookup rules (`@Inherited`)**.

Furthermore, when nesting a class inside an annotated class, lexical nesting is **not an `extends` relationship**, so the annotation is not inherited automatically either:

```java
@Trace
class Outer {
    static class Nested {
    }
}

System.out.println(
        Outer.Nested.class.isAnnotationPresent(Trace.class)); // false
```

`Nested` is inside `Outer` yet does not extend `Outer`. The example assumes `Trace` is allowed on types as defined in section 8.

## 10. @Inherited combined with repeatable annotations since Java 8

Java 8 added `@Repeatable`, allowing the same annotation type to be placed multiple times on a single program element. With repeatable annotations, distinguish the **repeatable annotation** from the **container annotation** holding the array of those annotations.

If you want repeatable annotations to be inherited on subclasses, declare `@Inherited` consistently on **both the repeatable annotation type and the container type**.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Roles.class)
@interface Role {
    String value();
}

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Roles {
    Role[] value();
}

@Role("READER")
@Role("REVIEWER")
class BaseUser {
}

class DerivedUser extends BaseUser {
}

@Role("ADMIN")
class PrivilegedUser extends BaseUser {
}
```

When reading via `getAnnotationsByType`:

```java
Role[] inheritedRoles =
        DerivedUser.class.getAnnotationsByType(Role.class);
System.out.println(inheritedRoles.length);       // 2
System.out.println(inheritedRoles[0].value());    // READER
System.out.println(inheritedRoles[1].value());    // REVIEWER

Role[] directRoles =
        PrivilegedUser.class.getAnnotationsByType(Role.class);
System.out.println(directRoles.length);          // 1
System.out.println(directRoles[0].value());      // ADMIN
```

Explanation:

- Java can store two repeated `@Role` annotations via a container annotation `@Roles`.
- `getAnnotationsByType(Role.class)` supports reading both directly declared annotations and container-wrapped forms, while also considering inheritance per repeatable annotation rules.
- `DerivedUser` has no `@Role` of its own, so it gets the two roles from `BaseUser`.
- `PrivilegedUser` has `@Role("ADMIN")` directly, so the subclass's annotation set takes precedence and **does not automatically merge** with the superclass's two roles.

**Design warning:** `@Inherited` does not mean "always accumulate" annotations across all superclasses. If you want to aggregate roles from multiple levels, build custom merge rules, considering priority order and deduplication.

Per the specification, when a **repeatable annotation type** is marked `@Inherited`, its container annotation type must also have `@Inherited`. This combination is Java 8+ knowledge that remains important in modern Java.

### 10.1. Why not just use getAnnotation for repeatable annotations?

For repeatable annotations, `getAnnotation(Role.class)` is not the right API to retrieve **all** roles. When two direct annotations are represented by a container, calling `getAnnotation(Role.class)` does not automatically unpack the role array for callers. Use `getAnnotationsByType(Role.class)` when the requirement is to read all values of a repeatable type.

## 11. When should @Inherited be used?

**Suitable case:** An annotation defines **a default policy for an entire class inheritance branch**, such as configuration for a reflection analyzer applied to all specialized subclasses of a base class.

```java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Audited {
    String category();
}

@Audited(category = "BILLING")
class BillingService {
}

class InvoiceService extends BillingService {
}
```

If a tool actively reads `InvoiceService.class.getAnnotation(Audited.class)`, it can see `category = "BILLING"` without redeclaring it.

**Cases requiring care:** An annotation should apply only to explicitly marked classes, or framework-convention logic such as finding metadata from interfaces, overridden methods, or meta-annotations. Adding `@Inherited` alone is insufficient to implement those rules.

Three questions before adding `@Inherited`:

1. Is this policy **truly safe for every subclass to receive by default**?
2. Is the annotation-reading component using a reflection API with `@Inherited`-aware lookup semantics, or only scanning direct declarations?
3. When a subclass redeclares the annotation, should the system treat it as a **full replacement** or want to **merge** individual attributes?

Do not attach `@Inherited` just because the meta-annotation's name sounds like "complete inheritance". It must match how the metadata-reading component handles the class hierarchy.

## 12. When interface or method lookup is needed: design custom policies

Standard Java reflection does not automatically turn `@Inherited` into a mechanism for finding annotations across all relationships in the type system. When business requirements truly demand looking up on interfaces, you can write a specialized lookup helper or use a library/framework with an API explicitly defining that policy.

Simple example illustrating **explicitly scanning direct interfaces** (checking only direct interfaces):

```java
import java.lang.annotation.Annotation;

static <A extends Annotation> A findOnDirectInterfaces(
        Class<?> type, Class<A> annotationType) {

    for (Class<?> contract : type.getInterfaces()) {
        A annotation = contract.getDeclaredAnnotation(annotationType);
        if (annotation != null) {
            return annotation;
        }
    }
    return null;
}
```

This is **not `@Inherited` behavior**; it is an application-defined rule. The method above does not recurse through superinterfaces, does not traverse interfaces from superclasses, and does not define how to choose when multiple interfaces carry the same annotation type.

If requirements are broader, clearly specify:

- Should superclasses, superinterfaces, and interfaces of superclasses be searched?
- When multiple sources exist, what is the priority order and conflict-resolution rule?
- Should meta-annotations and repeatable annotations be read?
- Should results be cached by `Class<?>` or class loader, and what is the cache invalidation mechanism?

Some frameworks have richer composite annotation lookup rules (*merged annotations*) than standard reflection. **Read the contract of the framework API you are using** before assuming that merely adding `@Inherited` will produce the desired behavior.

## 13. Common mistakes and how to handle them

| Symptom | Common cause | How to address |
|---|---|---|
| `Subclass.class.getAnnotation(A.class)` returns `null` | `A` lacks `@Inherited` | If policy permits inheritance through superclasses, add `@Inherited` to the annotation declaration |
| Reflection misses the annotation despite `@Inherited` | Annotation is not retained at runtime | Declare `@Retention(RetentionPolicy.RUNTIME)` |
| Class implementing an interface misses the annotation on the interface | `@Inherited` does not traverse `implements` | Define custom interface lookup when truly needed |
| Overriding method misses the parent method's annotation | `@Inherited` does not apply to methods | Redeclare or use a custom method-hierarchy lookup |
| `getDeclaredAnnotation` on subclass returns `null` | This method intentionally reads only direct annotations | Use `getAnnotation` when inheritance should be considered |
| Subclass declares partial config and loses info from parent | Same-type annotation on subclass replaces parent's entire annotation | Design defaults or explicit merge rules |
| Repeatable annotations not fully read with `getAnnotation` | Repeated occurrences may be wrapped in a container | Use `getAnnotationsByType` |
| Unexpected results in a framework | Framework API has scanning policies different from Java reflection | Check metadata sources, priority order, and exact API being called |

**A quick, reproducible check:** Write a base class with `@A`, a subclass without `@A`, and compare `getAnnotation` against `getDeclaredAnnotation`. Add an interface with `@A` to observe the limit. Finally declare `@A` directly on the subclass to verify the precedence rule.

## 14. Step-by-step practice

**Scenario:** A task execution system has an `@ExecutionPolicy` annotation specifying `timeoutSeconds` and `retryable`. The goal is for tasks to inherit default policies from a base class, while special tasks can redeclare their own.

### Exercise A: Inheritance across a class hierarchy

1. Create `@ExecutionPolicy` with `@Inherited`, `@Retention(RUNTIME)`, `@Target(TYPE)`, having two elements `int timeoutSeconds() default 30` and `boolean retryable() default false`.
2. Put `@ExecutionPolicy(timeoutSeconds = 120, retryable = true)` on `BaseJob`.
3. Create `ImportJob extends BaseJob` with no direct annotation.
4. Use `getAnnotation`, `getDeclaredAnnotation`, and `isAnnotationPresent` to prove `ImportJob` receives the policy from its superclass yet has no directly declared annotation.
5. Create `FastJob extends BaseJob` with `@ExecutionPolicy(timeoutSeconds = 10)`. Observe that `FastJob`'s `retryable()` is `false` per the **annotation type's default**, not `true` from `BaseJob`.

### Exercise B: Interfaces and overriding

1. Create `interface ScheduledJob` with `@ExecutionPolicy(timeoutSeconds = 60)`.
2. Create `class ScheduleRunner implements ScheduledJob`. Verify `ScheduleRunner.class.getAnnotation(ExecutionPolicy.class) == null` if no superclass carries the annotation.
3. Add `@Target({TYPE, METHOD})` to place the same annotation on a superclass method.
4. Override that method in the subclass without attaching the annotation. Inspect the annotation with `getDeclaredMethod(...).getAnnotation(...)`.
5. Explain why the outcomes of both cases are not bugs in reflection.

### Exercise C: Repeatable annotations

1. Create `@Role` along with container `@Roles` bearing `@Inherited` and `@Retention(RUNTIME)`.
2. Attach two `@Role` annotations to the superclass; leave the subclass without role declarations.
3. Use `getAnnotationsByType(Role.class)` to obtain the two roles.
4. Put one `@Role` directly on the subclass and compare results. Explain why accumulation does not happen automatically.

**Completion criteria:** Distinguish *declared* and *inherited* annotations, know the exact superclass scope, explain why a directly declared annotation replaces an annotation of the same type from a superclass, and pick the right reflection API for regular and repeatable annotations.

## 15. Key takeaways

- `@Inherited` is a **meta-annotation on an annotation type**, introduced in Java 5 and still used in modern Java.
- When looking up an annotation on a **class** using appropriate reflection APIs, an annotation marked `@Inherited` can be obtained from the **nearest superclass** bearing that annotation.
- It does **not** make the annotation appear in the subclass's `getDeclaredAnnotations()`, does not copy metadata, and does not merge attributes between superclass and subclass.
- It does **not** inspect implemented interfaces, superinterfaces, annotations on overridden methods, fields, constructors, or nested-class relationships.
- To read annotations at runtime, pay attention to `@Retention(RUNTIME)`; `@Target(TYPE)` determines allowed attachment locations but does not broaden inheritance scope.
- `getAnnotation` / `isAnnotationPresent` consider class inheritance; `getDeclaredAnnotation` / `getDeclaredAnnotations` check only direct declarations.
- For **repeatable** annotations (since Java 8), use `getAnnotationsByType` and declare `@Inherited` consistently on both the repeatable annotation and its container.
- Frameworks may define richer metadata lookup strategies; understand the API you are using so as not to confuse it with default language behavior.

### Standard references

- [Java API — java.lang.annotation.Inherited](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Inherited.html)
- [Java API — java.lang.reflect.AnnotatedElement](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html)
- [Java API — java.lang.Class](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html)
- [Java Language Specification, Section 9.6.4.3 — @Inherited](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.4.3)
- [Java Language Specification, Section 9.6.3 — Repeatable Annotation Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.3)
