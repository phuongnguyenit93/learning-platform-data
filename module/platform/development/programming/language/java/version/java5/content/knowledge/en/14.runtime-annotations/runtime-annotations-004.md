# Distinguishing Directly Declared Annotations from Inherited Ones

When using runtime annotations in Java, the same question—"does this class have that annotation?"—can produce different answers depending on **where the annotation is directly written**, **whether the annotation has `@Inherited`**, and **which reflection API is called**. This distinction is very important in systems that use annotations to declare configurations, register components, or mark characteristics of a class.

Since Java 5, Java has had annotations, `@Retention(RetentionPolicy.RUNTIME)`, `@Inherited`, and reflection APIs such as `getAnnotation`, `getAnnotations`, and `getDeclaredAnnotations`. These mechanisms are still used in modern Java. Since Java 8, reflection added `getDeclaredAnnotation` and `...ByType` methods to make querying more convenient, especially with repeatable annotations.

**Goal:** distinguish **directly declared** (declared/directly present) annotations from annotations **found via inheritance** (inherited/present); know when `@Inherited` takes effect; choose the right reflection API; and avoid wrong assumptions about annotations on interfaces, methods, or permission systems.

## 1. Two basic concepts: directly declared and inherited

Consider an annotation marking a service group:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface ServiceGroup {
    String value();
}
```

Applied to a superclass:

```java
@ServiceGroup("orders")
class BaseOrderService {
}

class ExpressOrderService extends BaseOrderService {
}
```

In the example:

- `BaseOrderService` **directly declares** `@ServiceGroup("orders")`: the annotation is on this class declaration in source code.
- `ExpressOrderService` **does not directly declare** `@ServiceGroup`: there is no such annotation line in the subclass's source code.
- Because the `ServiceGroup` annotation type is marked `@Inherited`, certain `Class` reflection APIs can return the annotation from the superclass when querying `ExpressOrderService`.

Annotation inheritance here is a **reflection metadata lookup rule**. The compiler does not copy a `@ServiceGroup` instance into each subclass's declaration or class file. Therefore, "inherited" and "directly declared" remain two distinct states.

## 2. Conditions for reflection to see annotations from a superclass

For an annotation attached to a class declaration, the following factors must align:

| Component | Role |
| --- | --- |
| `@Target(ElementType.TYPE)` | Allows using the annotation on class declarations (and corresponding type declarations) |
| `@Retention(RetentionPolicy.RUNTIME)` | Retains metadata so core reflection can read it at runtime |
| `@Inherited` | Allows the `Class` annotation lookup mechanism to examine superclasses if the queried class does not declare an annotation of the same type |
| `extends` relationship between classes | Provides the superclass chain for reflection to search |
| Appropriate reflection API | `getAnnotation` and `getAnnotations` can include inherited annotations; `getDeclaredAnnotation` and `getDeclaredAnnotations` only check direct declarations |

`@Target`, `@Retention`, and `@Inherited` answer **three different questions**:

1. Where is the annotation allowed to be placed?
2. Until which stage is the annotation retained?
3. When querying annotations of a subclass, can annotations be retrieved from a superclass?

**`@Inherited` alone is not enough** if the annotation does not have `RUNTIME`. If `@Retention` is forgotten, the default is `RetentionPolicy.CLASS`; the annotation may remain in the `.class` file, but core reflection cannot read it as shown in the examples of this lesson.

## 3. Complete example: direct query and inherited query

The example below can be saved in a single file `AnnotationInheritanceDemo.java` and run on a modern JDK:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface ModuleName {
    String value();
}

@ModuleName("billing")
class BaseModule {
}

class InvoiceModule extends BaseModule {
}

@ModuleName("invoicing")
class CustomizedInvoiceModule extends BaseModule {
}

public class AnnotationInheritanceDemo {
    public static void main(String[] args) {
        show("BaseModule", BaseModule.class);
        show("InvoiceModule", InvoiceModule.class);
        show("CustomizedInvoiceModule", CustomizedInvoiceModule.class);
    }

    private static void show(String label, Class<?> type) {
        ModuleName declared = type.getDeclaredAnnotation(ModuleName.class);
        ModuleName visible = type.getAnnotation(ModuleName.class);

        String declaredValue =
                declared == null ? "<none>" : declared.value();
        String visibleValue =
                visible == null ? "<none>" : visible.value();

        System.out.println(label + " declared=" + declaredValue
                + ", visible=" + visibleValue);
    }
}
```

Output:

```text
BaseModule declared=billing, visible=billing
InvoiceModule declared=<none>, visible=billing
CustomizedInvoiceModule declared=invoicing, visible=invoicing
```

Meaning:

- `BaseModule.class.getDeclaredAnnotation(...)` returns `@ModuleName("billing")` because the annotation is declared directly on the class.
- `InvoiceModule.class.getDeclaredAnnotation(...)` returns `null` because the subclass does not declare it directly. `getAnnotation(...)` still finds `@ModuleName("billing")` on the superclass thanks to `@Inherited`.
- `CustomizedInvoiceModule` declares its own `@ModuleName("invoicing")`, so `getAnnotation(...)` returns this direct annotation. The corresponding annotation from the superclass does not override the subclass's own configuration.

Note: `Class.getDeclaredAnnotation(Class<A>)` was introduced in **Java 8**. When working with older APIs, you can iterate over the `getDeclaredAnnotations()` array to find directly declared annotations. In modern Java, `getDeclaredAnnotation` is usually easier to read.

## 4. Comparing reflection APIs

`java.lang.Class` implements `AnnotatedElement`, providing annotation query methods. For **classes** and **non-repeatable annotations**, they can be understood as:

| API | Can return directly declared annotation? | Can see `@Inherited` from superclass? | When not found |
| --- | --- | --- | --- |
| `type.getDeclaredAnnotation(A.class)` | Yes | No | `null` |
| `type.getAnnotation(A.class)` | Yes | Yes | `null` |
| `type.isAnnotationPresent(A.class)` | Yes | Yes | `false` |
| `type.getDeclaredAnnotations()` | Yes (array of direct annotations) | No | Empty array |
| `type.getAnnotations()` | Yes | Yes (annotations inherited per `@Inherited` rules) | Empty array |
| `type.getDeclaredAnnotationsByType(A.class)` | Yes, including repeatable annotations per `@Repeatable` | No | Empty array |
| `type.getAnnotationsByType(A.class)` | Yes, including repeatable annotations per `@Repeatable` | Yes under corresponding inheritance conditions | Empty array |

`getDeclaredAnnotation`, `getDeclaredAnnotationsByType`, and `getAnnotationsByType` have existed since **Java 8**. The `ByType` methods also handle **repeatable annotations**; repeatable cases have rules regarding container annotations, so not every result should be inferred solely from the simple rows of the table.

### What does `isAnnotationPresent` mean?

```java
boolean visible = InvoiceModule.class
        .isAnnotationPresent(ModuleName.class); // true

boolean directlyDeclared = InvoiceModule.class
        .getDeclaredAnnotation(ModuleName.class) != null; // false
```

`isAnnotationPresent` is semantically equivalent to checking `getAnnotation(...) != null` in standard cases. Therefore, **"present" does not mean "declared directly on this class"**.

When business code needs to distinguish the two cases, do not only use `isAnnotationPresent`:

```java
static boolean declaresOwnModuleName(Class<?> type) {
    return type.getDeclaredAnnotation(ModuleName.class) != null;
}

static boolean hasEffectiveModuleName(Class<?> type) {
    return type.getAnnotation(ModuleName.class) != null;
}
```

The two functions describe two different meanings; avoid generic names like `hasAnnotation` when the policy depends on whether the annotation is direct or inherited.

## 5. Only `@Inherited` enables annotation inheritance on classes

Not every annotation is searched by reflection on superclasses. Consider an annotation type **without** `@Inherited`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface LocalRegistration {
}

@LocalRegistration
class RegisteredParent {
}

class UnregisteredChild extends RegisteredParent {
}
```

Output:

```java
System.out.println(
        RegisteredParent.class.isAnnotationPresent(LocalRegistration.class)
); // true

System.out.println(
        UnregisteredChild.class.isAnnotationPresent(LocalRegistration.class)
); // false
```

Even though `UnregisteredChild extends RegisteredParent`, this annotation is not reported as present on the subclass because `LocalRegistration` does not have `@Inherited`.

This is often a sensible choice for annotations that mean **registering the annotated class itself**, such as requiring each class to explicitly declare its participation in a processing mechanism. Conversely, an annotation describing a shared characteristic of **an entire class family** may suit `@Inherited` if explicit per-class declaration is not required.

## 6. Multi-level superclasses and redeclaration on a subclass

`@Inherited` allows reflection to walk up **the chain of superclasses**, not just an immediate parent class:

```java
@ModuleName("base")
class RootModule {
}

class IntermediateModule extends RootModule {
}

class LeafModule extends IntermediateModule {
}
```

```java
System.out.println(
        LeafModule.class.getAnnotation(ModuleName.class).value()
); // base

System.out.println(
        LeafModule.class.getDeclaredAnnotation(ModuleName.class)
); // null
```

When an intermediate class in the chain redeclares an annotation of the same type, the subclass sees the **closest** declaration:

```java
@ModuleName("base")
class Root {
}

@ModuleName("middle")
class Middle extends Root {
}

class Leaf extends Middle {
}

System.out.println(
        Leaf.class.getAnnotation(ModuleName.class).value()
); // middle
```

These `System.out.println(...)` calls must be placed inside a valid method or block of a Java class. The enum/annotation/class declarations in the examples are conceptually independent and can be combined into a demo file when placed appropriately.

**Rule:** a direct annotation on the queried class takes precedence; only if absent does reflection examine superclasses according to `@Inherited` rules. Querying does not modify the subclass's `.class` file.

## 7. `@Inherited` does not apply to interfaces

A common misconception is that if an interface is annotated, classes implementing that interface automatically see the annotation thanks to `@Inherited`. **This is not true under standard Java reflection.**

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface ApiContract {
}

@ApiContract
interface PaymentGateway {
}

class BankGateway implements PaymentGateway {
}
```

Observation:

```java
System.out.println(
        PaymentGateway.class.isAnnotationPresent(ApiContract.class)
); // true

System.out.println(
        BankGateway.class.isAnnotationPresent(ApiContract.class)
); // false
```

`BankGateway` **implements** `PaymentGateway`, but `@Inherited` only governs lookup along **class superclass inheritance**, not interface implementation relationships. Even a subinterface `extends PaymentGateway` does not automatically inherit annotations via `@Inherited`.

Some frameworks have their **own annotation lookup rules** and may intentionally scan interfaces as well. When working with a framework, rely on that framework's contract; do not equate it with Java's `Class.getAnnotation` behavior.

## 8. `@Inherited` does not cause method annotations to be inherited

`@Inherited` only has a special effect when querying **annotations on class declarations**. It does not cause an overriding method to automatically acquire the annotation of the overridden method.

Example:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface AuditedAction {
}

class BaseHandler {
    @AuditedAction
    public void handle() {
    }
}

class OverrideHandler extends BaseHandler {
    @Override
    public void handle() {
    }
}
```

Check:

```java
import java.lang.reflect.Method;

Method parentMethod = BaseHandler.class.getMethod("handle");
Method childMethod = OverrideHandler.class.getMethod("handle");

System.out.println(
        parentMethod.isAnnotationPresent(AuditedAction.class)
); // true

System.out.println(
        childMethod.isAnnotationPresent(AuditedAction.class)
); // false
```

`OverrideHandler.handle()` is **a different method declaration**; `@Inherited` does not copy `@AuditedAction` onto it. If a system needs to account for metadata of overridden methods, it must actively traverse related methods in the superclass chain, applying its own precedence rules.

### A subtle point easily confused with `getMethod`

If the subclass **does not override** the method:

```java
class PlainHandler extends BaseHandler {
}

Method method = PlainHandler.class.getMethod("handle");
System.out.println(method.getDeclaringClass() == BaseHandler.class); // true
System.out.println(method.isAnnotationPresent(AuditedAction.class)); // true
```

Here `getMethod("handle")` finds the **public method inherited and declared in `BaseHandler`**. Because the returned `Method` actually describes the superclass's method, it still has `@AuditedAction`. This result **does not prove** that the method's annotation was propagated by `@Inherited` to a new declaration in the subclass.

If you need to inspect only methods **declared** by the subclass, use `getDeclaredMethod(...)` and handle `NoSuchMethodException` if absent.

## 9. `getAnnotations` and `getDeclaredAnnotations` can return different results

Suppose a subclass adds an annotation of its own:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface InternalOnly {
}

@ModuleName("base")
class ParentComponent {
}

@InternalOnly
class ChildComponent extends ParentComponent {
}
```

`ChildComponent.class.getDeclaredAnnotations()` includes only `@InternalOnly`. Meanwhile, `ChildComponent.class.getAnnotations()` can return both `@InternalOnly` **and** `@ModuleName("base")` because `@ModuleName` has `@Inherited`.

To inspect by type, you can write:

```java
Class<?> type = ChildComponent.class;

System.out.println(
        type.getDeclaredAnnotation(InternalOnly.class) != null
); // true

System.out.println(
        type.getDeclaredAnnotation(ModuleName.class) != null
); // false

System.out.println(
        type.getAnnotation(ModuleName.class) != null
); // true
```

**Do not depend on element order** in the array returned by `getAnnotations()` or `getDeclaredAnnotations()`. If you need to find a specific annotation, query by **annotation type**, or iterate the array and check `annotation.annotationType()`.

### Distinguishing queries by element

APIs like `getAnnotation` appear on many kinds of `AnnotatedElement`, but the inheritance rule described in this lesson applies to **class annotations**:

| Queried object | Used when needing metadata of | Does `@Inherited` automatically search superclasses? |
| --- | --- | --- |
| `Class<?>` | Class declaration | Yes, if the annotation type is marked `@Inherited` and conditions are met |
| `Method` | A specific method declaration | No |
| `Field` | A specific field declaration | No |
| `Constructor<?>` | A constructor declaration | No |
| `Parameter` (Java 8+) | A reflected parameter declaration | No |

Additionally, `@Inherited` does not replace the reflection mechanism for **type-use annotations**, repeatable annotations, or framework-specific rules. You must choose the API corresponding to the exact location where the annotation is declared.

## 10. Notes on repeatable annotations since Java 8

Java 8 supports `@Repeatable`, allowing multiple annotations of the same type on a single declaration. Reflection since Java 8 adds:

```java
type.getAnnotationsByType(Label.class);
type.getDeclaredAnnotationsByType(Label.class);
```

These APIs know how to extract multiple annotations through the **container annotation** of `@Repeatable`. Therefore, they behave differently from `getAnnotation`/`getDeclaredAnnotation` when there are multiple declarations of the same type.

When an annotation type is both `@Repeatable` and `@Inherited`, you must understand container rules and how a class's direct annotation declaration can affect superclass lookup. Do not simply combine all superclass annotations into the subclass manually and call that `@Inherited` semantics.

For **non-repeatable** markers, the table in Section 4 and the `@ModuleName` examples provide the clearest baseline. When implementing framework metadata with repeatable annotations, rely on the `...ByType` APIs and properly test cases involving containers, direct declarations, and superclasses.

## 11. Practical applications and design notes

### 11.1. When should `@Inherited` be used?

`@Inherited` is appropriate when an annotation describes a **default characteristic of an entire class family** and allows subclasses to inherit the configuration when nothing else is declared.

For example, a system can use `@ModuleName` as a default group label for subclasses:

```java
static String effectiveModuleName(Class<?> type) {
    ModuleName annotation = type.getAnnotation(ModuleName.class);
    return annotation == null ? "unknown" : annotation.value();
}
```

For components that must **register independently**, check the directly declared annotation:

```java
static boolean hasOwnRegistration(Class<?> type) {
    return type.getDeclaredAnnotation(ModuleName.class) != null;
}
```

These two rules serve different purposes. API designers should document the contract clearly: "inheritable configuration" or "each class must declare directly."

### 11.2. Caution when annotations relate to security

Annotations used to describe access permissions, check conditions, or roles require careful consideration before adding `@Inherited`. A new subclass might unexpectedly **inherit metadata** from a superclass even though the subclass author did not explicitly declare it.

That does not mean `@Inherited` automatically grants permissions: an annotation is only metadata. Granting or denying access still depends on the code/framework interpreting the annotation, configuration, user identity, and requested resource. A security system must explicitly decide **whether to accept policy inheritance**, enforce checks at execution points, and have tests for new subclasses.

### 11.3. Differences between Java reflection and framework scanning

A framework may implement its own scanning mechanism: reading annotations on interfaces, on overridden methods, on superclasses, or composed annotations (meta-annotations). This can extend behavior compared to the JDK's `Class.getAnnotation` and `Method.getAnnotation`.

When an annotation is "seen" in a framework, you must know **which scanning rules** the framework uses. You cannot rely solely on `@Inherited` to deduce the behavior of every library.

### 11.4. Avoiding misunderstandings between inheritance in source code and class files

An annotation inherited via reflection does not become a **directly declared** annotation on the subclass. When inspecting class files with a tool like `javap -v`, the superclass's direct annotation resides in the superclass's class file; there is no guarantee that the metadata is copied as a direct annotation into the subclass's class file.

Therefore, if a tool only reads `Child.class` without traversing superclasses, it may not find an annotation that `Class.getAnnotation` returns at runtime.

## 12. Practice exercises

### Exercise 1 — Direct or inherited?

Given:

```java
@ModuleName("root")
class Parent {
}

class Child extends Parent {
}

@ModuleName("child")
class ChildOverride extends Parent {
}
```

Predict:

```java
Parent.class.getDeclaredAnnotation(ModuleName.class) != null
Child.class.getDeclaredAnnotation(ModuleName.class) != null
Child.class.getAnnotation(ModuleName.class).value()
ChildOverride.class.getAnnotation(ModuleName.class).value()
```

**Answer:** `true`, `false`, `"root"`, `"child"` respectively. An annotation declared on the subclass takes precedence when querying annotations of the same type.

### Exercise 2 — What changes if `@Inherited` is removed?

Suppose `@Inherited` is removed from the `ModuleName` annotation type while keeping `@Retention(RUNTIME)`, and the classes are recompiled.

**Question:** What is `Child.class.getAnnotation(ModuleName.class)`?

**Answer:** `null`, because `Child` does not directly declare the annotation and the annotation type does not enable inheritance semantics for reflection. `Parent.class.getAnnotation(ModuleName.class)` still reads `Parent`'s direct annotation.

### Exercise 3 — Interfaces and methods

`@ApiContract` is placed on interface `PaymentGateway` and has `@Inherited`. `@AuditedAction` is placed on `BaseHandler.handle()` and also has `@Inherited`.

**Question:** Why are `BankGateway.class.isAnnotationPresent(ApiContract.class)` and `OverrideHandler.class.getMethod("handle").isAnnotationPresent(AuditedAction.class)` both `false`?

**Answer:** `@Inherited` does not traverse interface `implements` relationships and does not propagate annotations to overriding method declarations. The non-overriding `PlainHandler` case can give a different result because `getMethod` returns the method declared in the superclass itself.

### Exercise 4 — Choosing the appropriate API

A tool needs to:

1. Know whether a class **declares its own** `@ModuleName` annotation.
2. Retrieve the **effective** module name for the class, allowing inheritance from superclasses.
3. Retrieve only **directly declared** annotations to display in a documentation tool.

**Answer:** (1) `getDeclaredAnnotation(ModuleName.class) != null`; (2) `getAnnotation(ModuleName.class)` then read `value()` if non-`null`; (3) `getDeclaredAnnotations()`.

## Key takeaways

- **Directly declared** means an annotation written on the very element being inspected; **inherited** means an annotation found by reflection APIs from a superclass according to `@Inherited` rules.
- `getDeclaredAnnotation` and `getDeclaredAnnotations` only observe direct metadata; `getAnnotation`, `isAnnotationPresent`, and `getAnnotations` can see inherited annotations on **classes**.
- `@Inherited` requires the annotation to be visible at runtime when using core reflection; it does **not** apply to interfaces or annotations on overriding methods.
- A subclass declaring an annotation of the same type uses its own direct annotation when calling `getAnnotation`.
- Standard reflection APIs and framework annotation scanning mechanisms can yield different results; always check the consumer's contract.
- When metadata relates to authorization, critical configuration, or component registration, explicitly decide whether to allow inheritance or require per-class declarations.
