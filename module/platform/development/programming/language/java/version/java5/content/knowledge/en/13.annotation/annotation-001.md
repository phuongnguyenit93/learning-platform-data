# Annotations and the Role of Program Metadata

## 1. What is an annotation?

An **annotation** is a way to attach structured **metadata** (*metadata*) to Java source code. Metadata describes a class, method, field, parameter, or type use; it provides information for the **compiler, build tools, annotation processors, or applications/frameworks** to interpret according to a defined contract.

Annotations were introduced in Java 5, around the same time as generics and several other language improvements. This mechanism remains a practical foundation in modern Java: checking overrides with `@Override`, marking APIs that should no longer be used with `@Deprecated`, defining compile-time processing contracts, or configuring framework behavior.

First example:

```java
class BaseService {
    String description() {
        return "base";
    }
}

class UserService extends BaseService {
    @Override
    String description() {
        return "user";
    }
}
```

`@Override` tells the compiler that the author **intends to override a method**. The compiler will report an error if the declaration does not actually override or implement a valid method in a parent class/interface. This annotation is not a method call and does not add business logic on its own.

By the end of this lesson, you should be able to:

- State what kind of metadata annotations store and who can consume that information.
- Distinguish annotations, comments, modifiers, and executable code.
- Read and write basic annotation syntax, including required elements and default values.
- Understand the roles of `@Retention` and `@Target` with respect to annotation usage and readability.
- Create a simple annotation and read it at runtime using reflection.
- Evaluate when annotations provide value and what limitations to keep in mind.

## 2. What role does metadata play in a program?

Metadata can be used at **different times** in the software lifecycle:

| Where it is used | What metadata helps do | Examples |
| --- | --- | --- |
| Compiler | Check an intent or issue a warning | `@Override`, `@Deprecated`, `@SuppressWarnings` |
| Compile-time annotation processor | Analyze declarations, verify conventions, generate source code/resources when configured | Generating code for mappers, component registration, or type contracts |
| Analysis and documentation tools | Read markers describing APIs, policies, or declaration semantics | `@Documented` with custom annotations |
| Applications/frameworks at runtime | Use reflection to look up configuration and decide processing | Endpoint mapping, task registration, data condition checks |

Conceptual flow:

```mermaid
flowchart LR
    A[Mã nguồn có annotation] --> B[Trình biên dịch Java]
    B --> C[Kiểm tra và bộ xử lý được cấu hình]
    B --> D[Class file]
    D --> E[Reflection hoặc framework lúc chạy]
    D --> F[Công cụ đọc bytecode]
```

This is a diagram of **usage possibilities**, not meaning that every annotation is processed through all steps. Whether it remains present in the class file and can be read via reflection depends on `@Retention`; whether a specific behavior occurs depends on **the component that understands that annotation**.

Key point to remember: **attaching an annotation does not automatically execute a feature**. If you define `@AuditEvent` on a method without code or a framework that reads and enforces the corresponding rule, the program will not automatically write audit logs. Annotations are only descriptive data.

## 3. How do annotations differ from comments, modifiers, and interfaces?

```java
// TODO: xem lại chính sách cache
@Deprecated(since = "2.0")
public String oldApi() {
    return "old";
}
```

| Construct | Role | Consequence |
| --- | --- | --- |
| Comment `// ...` or `/* ... */` | Notes for readers and source-processing tools | Does not automatically become class file metadata |
| Modifier `public`, `final`, `static` | Keywords with semantics defined by the language and JVM | Directly affects access, overriding, binding, etc. |
| Annotation `@Deprecated` | Typed metadata recognized by supporting components | May trigger warnings or be read by tools under specific rules |
| Interface | Type contract implemented by a class | Participates in type checking and polymorphism |

Annotations do not replace type design, business constraints, or input validation. For example, a custom `@Required` annotation **does not automatically prevent `null` values**; an actual validator is needed to enforce that meaning.

## 4. Syntax for using annotations in Java

An annotation is applied using the syntax `@AnnotationName` before an allowed location. It can have no elements, one element, or multiple elements.

### 4.1. Marker annotation

A marker annotation declares no data elements. Standard annotation example:

```java
class OrderService {
    @Override
    public String toString() {
        return "OrderService";
    }
}
```

`@Override` is an annotation that requires no arguments. You can also declare your own marker annotation when only a present/absent flag is needed:

```java
@interface InternalOnly {
}

@InternalOnly
class InternalCalculator {
}
```

`InternalOnly` in the example is just a declared marker. Since there is no processor yet, it **does not automatically block** class access.

### 4.2. Annotations with elements and default values

In an annotation definition, an element is declared like a parameterless method. Its value can be given using `default`:

```java
@interface ApiInfo {
    String owner();
    int version() default 1;
    String[] tags() default {};
}

@ApiInfo(owner = "team-orders", tags = {"billing", "core"})
class PaymentEndpoint {
}
```

In the example:

- `owner()` is a **required** element; if omitted at the usage site, the compiler reports an error.
- `version()` has a default value of `1`; usage sites can write `version = 2` to change it.
- `tags()` is a string array; a list of elements can be passed inside `{ }`.
- Annotation element values must be **valid compile-time constants** or special forms permitted by the language; arbitrary methods cannot be called to compute dynamic values at the declaration site.

### 4.3. Element named `value`

When an annotation has an element named `value` and only that element is assigned, Java allows omitting `value =`:

```java
@interface Topic {
    String value();
}

@Topic("payments")         // viết ngắn gọn
class PaymentService {
}

@Topic(value = "shipping")  // tương đương
class ShippingService {
}
```

For annotations with multiple elements, using the explicit name syntax is usually easier to read.

### 4.4. Which types are allowed as annotation elements?

Valid return types for elements include:

- Primitive types such as `boolean`, `int`, `long`.
- `String`.
- `Class` or permitted parameterized forms, such as `Class<?>`.
- An `enum` type.
- Another annotation type.
- A **one-dimensional** array of the valid types listed above.

Example:

```java
enum Severity { INFO, WARNING, ERROR }

@interface Signal {
    Severity level();
    Class<?> handledBy();
    String[] categories() default {};
}
```

You cannot declare an element returning `List<String>`, `Map<String, Object>`, or an arbitrary object. `null` is also not a valid annotation element value. This keeps metadata clearly structured and storable in class files according to Java's rules.

## 5. `@Retention`: how long does an annotation persist?

A custom annotation is declared using `@interface`. A **meta-annotation** is an annotation placed on the definition of another annotation. `@Retention` determines how long an annotation persists.

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.RUNTIME)
@interface RuntimeMarker {
}
```

| `RetentionPolicy` | Present in source code | Present in class file | Readable via Java reflection at runtime |
| --- | --- | --- | --- |
| `SOURCE` | Yes | No | No |
| `CLASS` | Yes | Yes | No |
| `RUNTIME` | Yes | Yes | Yes |

**The default is `RetentionPolicy.CLASS`** if `@Retention` is omitted. Therefore, declaring `@interface X {}` and calling `getAnnotation(X.class)` at runtime will not yield the expected result: this kind of annotation is not retained for reflection.

Examples of intent:

- `SOURCE` suits information needed only during compilation or source code analysis.
- `CLASS` suits tools that read class files without needing to expose the annotation to Java reflection.
- `RUNTIME` is for cases where the program/framework actively inspects metadata at runtime.

**Choose the minimum retention level that meets the need.** There is no need to set every annotation to `RUNTIME`; runtime metadata is only useful when a component needs to read it.

## 6. `@Target`: where can an annotation be attached?

`@Target` restricts the locations where an annotation can be used, helping the compiler catch misuse in the wrong context:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.METHOD)
@interface ReviewedMethod {
}

class ReportService {
    @ReviewedMethod
    void generate() {
    }
}
```

If `@ReviewedMethod` is placed directly on a field, the compiler will reject it because the annotation is only for methods.

Common locations:

| `ElementType` | Meaning |
| --- | --- |
| `TYPE` | Class, interface, enum, or annotation declaration |
| `METHOD` | Method declaration |
| `FIELD` | Field or enum constant declaration |
| `PARAMETER` | Method or constructor parameter |
| `CONSTRUCTOR` | Constructor declaration |
| `ANNOTATION_TYPE` | Annotation type declaration |
| `PACKAGE` | Package declaration |
| `TYPE_USE` | Type use location, including generic type arguments (since Java 8) |
| `TYPE_PARAMETER` | Type parameter declaration (since Java 8) |
| `MODULE`, `RECORD_COMPONENT` | Additional locations in newer Java versions |

Multiple locations can be allowed:

```java
@Target({ElementType.TYPE, ElementType.METHOD})
@interface StableContract {
}
```

`@Target` only restricts valid locations; it **does not automatically create behavior** at the annotated site. For example, an annotation on a parameter does not automatically validate the parameter's value.

## 7. Runnable example: defining an annotation and reading it via reflection

Create a file `AnnotationMetadataDemo.java`. The example demonstrates a metadata label about a business event; the program reads the label via reflection and prints the information.

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.util.Arrays;

@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface AuditEvent {
    String action();
    int version() default 1;
    String[] tags() default {};
}

class PaymentService {
    @AuditEvent(
        action = "payment.refund",
        version = 2,
        tags = {"payments", "audit"}
    )
    public void refund(String paymentId) {
        System.out.println("Processing refund for " + paymentId);
    }
}

public class AnnotationMetadataDemo {
    public static void main(String[] args)
            throws NoSuchMethodException {
        Method method = PaymentService.class
                .getDeclaredMethod("refund", String.class);

        AuditEvent event = method.getAnnotation(AuditEvent.class);
        if (event != null) {
            System.out.println(event.action());               // payment.refund
            System.out.println(event.version());              // 2
            System.out.println(Arrays.toString(event.tags())); // [payments, audit]
        }
    }
}
```

Explanation following the data flow:

1. `@interface AuditEvent` declares a **metadata type** with elements `action`, `version`, and `tags`.
2. `@Target(ElementType.METHOD)` restricts the annotation to method declarations only.
3. `@Retention(RetentionPolicy.RUNTIME)` allows reflection to read the metadata at runtime.
4. `@AuditEvent(...)` on `refund` **declares data** about the method; it does not perform auditing itself.
5. `getDeclaredMethod("refund", String.class)` retrieves the reflection object for the method with the exact name and parameter list.
6. `getAnnotation(AuditEvent.class)` returns the corresponding annotation, or `null` if no metadata of this type is present on the method.

`main` only **reads and prints metadata**; it does not call `PaymentService.refund` and does not write a real audit event. In an application, a framework or processing component must actively read the annotation and then execute the relevant logic.

If retention is changed to `SOURCE` or `CLASS`, the `getAnnotation` call at runtime can no longer read this `AuditEvent`. That is a common reason why reflection returns `null` even though the annotation is visible in the source code.

## 8. How can annotations drive a framework?

When a framework supports annotations, it typically establishes a **processing convention**: classes or methods bearing a particular annotation are placed into a list, registered as a component, or checked against a rule.

Conceptual example in a web application:

```java
// Cú pháp minh họa cho một framework có hỗ trợ tương ứng:
// @GetMapping("/orders/{id}")
// public OrderDto getOrder(@PathVariable String id) { ... }
```

If the framework supports `@GetMapping` and `@PathVariable`, it reads the metadata, resolves the path, and binds the parameter when a request arrives. Java has no automatic web routing engine merely because `@...` symbols appear. Behavior comes from **configured framework code**.

Common modern use cases:

| Use case | Descriptive metadata | Executing component |
| --- | --- | --- |
| HTTP routing | Path, HTTP method, parameter bindings | Web framework |
| Validation | Constraints such as non-null, length, value range | Properly invoked validation engine |
| Dependency injection | Component declaration points or dependency injection sites | DI container |
| Serialization | Field names, mapping rules, conversion config | Serializer/deserializer |
| Testing | Marking test methods and execution configuration | Test runner |
| Compile-time code generation | Intent to generate classes, mappers, or helper code | Configured annotation processor |

When designing an API with annotations, clearly document **who reads it**, **when it is read**, **how absence is handled**, and **its exact effect**. Do not treat the presence of an annotation as proof that a security constraint or data validation has been enforced.

## 9. Standard annotations that remain very useful

### 9.1. `@Override`: the compiler verifies intent

```java
class User {
    @Override
    public String toString() {
        return "User";
    }
}
```

This annotation helps catch renaming mistakes, wrong parameters, or inheritance contract changes. It has `SOURCE` retention, so it does not need to be read via reflection at runtime.

### 9.2. `@Deprecated`: signaling API lifecycle

```java
class Prices {
    @Deprecated(since = "2.0", forRemoval = false)
    static int oldAmount() {
        return 100;
    }

    static int currentAmount() {
        return 100;
    }
}
```

`@Deprecated` advises callers to migrate to a new API. Since Java 9, the annotation has `since` and `forRemoval` elements. `forRemoval = true` indicates an intention for potential removal in the future; it **does not mean the API is removed immediately**. When declaring a deprecated API, also use Javadoc `@deprecated` to indicate the replacement.

### 9.3. `@SuppressWarnings`: limiting suppressed warnings

```java
@SuppressWarnings("unchecked")
static <T> T castTrustedValue(Object value) {
    return (T) value;
}
```

The example shows the syntax, **not recommending** arbitrary casts: the compiler cannot verify that `(T) value` is safe after type erasure. Only use suppression after verifying the safety conditions of the specific code snippet. Do not use it to hide logic bugs or suppress warnings across an entire project.

### 9.4. `@FunctionalInterface`: checking the interface contract

```java
@FunctionalInterface
interface Converter {
    String convert(int value);
}

Converter numberToText = value -> Integer.toString(value);
```

`@FunctionalInterface` (Java 8) requires an interface to have exactly one abstract method under *functional interface* rules, helping the compiler catch changes that break this contract. This mechanism relates directly to lambdas and method references in modern Java.

## 10. Other meta-annotations to know

Beyond `@Retention` and `@Target`, Java has other important meta-annotations:

| Meta-annotation | Role |
| --- | --- |
| `@Documented` | Indicates that uses of the annotation are included in API documentation generated by tools like Javadoc |
| `@Inherited` | For annotations on **classes**, allows annotation lookup on a subclass to inherit metadata from the superclass if the subclass does not declare it directly |
| `@Repeatable` | Allows using the same annotation type multiple times on the same location according to a container annotation contract (since Java 8) |

### 10.1. Limits of `@Inherited`

`@Inherited` does **not** mean annotations on methods are automatically copied to overriding methods, nor does it cause implementing classes to automatically inherit annotations from interfaces.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface ServiceCategory {
    String value();
}

@ServiceCategory("billing")
class BasePaymentService {
}

class OnlinePaymentService extends BasePaymentService {
}

class MetadataInspection {
    static void inspect() {
        // Có thể tìm annotation được thừa hưởng từ lớp cha.
        ServiceCategory meta =
                OnlinePaymentService.class.getAnnotation(ServiceCategory.class);
        System.out.println(meta.value()); // billing
    }
}
```

With reflection, `getDeclaredAnnotation` only finds annotations declared **directly** on the inspected element; `getAnnotation` can retrieve inherited annotations on classes under `@Inherited` rules. Inheritance applies only along the class hierarchy and must not be generalized to all type structures.

### 10.2. Repeatable annotations

Since Java 8, `@Repeatable` supports attaching the same annotation multiple times:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Labels.class)
@interface Label {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Labels {
    Label[] value();
}

@Label("internal")
@Label("payments")
class SettlementJob {
}

Label[] labels = SettlementJob.class.getAnnotationsByType(Label.class);
// labels.length == 2
```

`Labels` is the **container** annotation holding multiple `Label` instances. For repeatable annotations, `getAnnotationsByType` is more appropriate than `getAnnotation` when retrieving all labels of the same type. The container must satisfy Java's constraints on the `value` element, retention, target, and related meta-annotations.

## 11. Principles for designing annotations in modern applications

### 11.1. Choose meaningful names and scopes

Names like `@AuditEvent`, `@PublicApi`, and `@RequiresRole` describe purpose more clearly than a generic name like `@Info`. However, an annotation named `@RequiresRole` is only metadata until a component actually **checks permissions**; the name itself does not create access control.

### 11.2. Keep the metadata contract stable

Annotations used across multiple modules can become part of a public contract. Renaming an element, removing an element, or adding a required element without `default` can break compilation of existing usages or cause runtime compatibility issues. Review versioning and documentation before modifying a published annotation.

### 11.3. Choose retention and target intentionally

If rules only need to be detected during compilation, `SOURCE` may suffice. If reflection must read the information, choose `RUNTIME`. Restricting `@Target` helps prevent misplacement and makes the contract easier to understand.

### 11.4. Separate metadata from business logic

An annotation is easy to test when it only provides immutable configuration data, while processing logic resides in application or framework code. Rules with many dynamic dependencies such as user state, session permissions, or database data still require an execution component with clear inputs and error handling.

### 11.5. Consider transparency

When encountering `@Something`, a reader should be able to find documentation stating whether it is processed at build time or runtime, in what order, and what happens if no component reads the metadata. If an important behavior is hard to trace because annotations are scanned across many layers, using ordinary method calls or explicit configuration may be easier to maintain.

## 12. Common pitfalls and self-check exercises

| Symptom | Common cause | How to check or resolve |
| --- | --- | --- |
| Reflection returns `null` even though the annotation is in source code | Retention is not `RUNTIME` or wrong element is inspected | Check `@Retention`, `getDeclaredMethod`, and exact annotation type |
| Compiler reports the annotation is not allowed at this location | `@Target` does not include the used location | Adjust target appropriately or place the annotation in the right spot |
| Missing element when applying annotation | Element has no `default` | Provide a valid value or design a default if needed |
| Annotation attached but business behavior does not change | No processor/framework reads or applies metadata | Check configuration, scanning lifecycle, and executing component |
| Annotation on an interface is not seen when querying implementing class | `@Inherited` does not apply from interface → class | Look up interfaces in tool logic if needed |
| Warning hidden by suppression but runtime error still occurs | Suppression only affects compiler warnings | Verify data, types, and prove the conversion is safe |

### Exercise 1: Choose retention

An application uses reflection to find methods with `@AuditEvent` at runtime. If the annotation definition does not declare `@Retention`, what happens?

**Answer:** The default retention is `CLASS`; metadata is not exposed to Java reflection at runtime. `@Retention(RetentionPolicy.RUNTIME)` is required for `getAnnotation` to read it.

### Exercise 2: Spot the declaration error

```java
@interface HandlerInfo {
    String action();
    int priority() default 1;
}

// @HandlerInfo(priority = 3)
// class PaymentHandler {}
```

**Answer:** Missing required element `action`. For example, declare `@HandlerInfo(action = "payment", priority = 3)`. The `priority` element has a default so it can be omitted.

### Exercise 3: Predict the effect

```java
@interface RequiresApproval {
}

@RequiresApproval
class TransferService {
    void transfer() {
        System.out.println("transfer");
    }
}
```

If an application simply creates `new TransferService()` and calls `transfer()`, does an approval step automatically occur?

**Answer:** No. The annotation here is only metadata; the program does not yet have code or a framework handling approval requirements. Moreover, if you want to read it via reflection, an appropriate retention must be set.

### Exercise 4: Propose a design

A team wants a compile-time tool to flag methods that must not be called directly outside the module. Does the team need metadata in the class file for a runtime framework?

**Suggested answer:** If the goal is truly only build/compile-time checking, `SOURCE` retention and `METHOD` target can be chosen along with developing or configuring a suitable checker. If access must be prevented at runtime, an actual enforcement mechanism is required; an annotation alone cannot replace access control.

## 13. Reference documentation

- [Java Language Specification — `9.7 Annotations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7): syntax, usage locations, and annotation rules.
- [Java Language Specification — `9.6 Annotation Interfaces](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6): elements, default values, and annotation definition contracts.
- [Java SE 25 API — Retention](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html) and [RetentionPolicy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/RetentionPolicy.html): metadata lifetime.
- [Java SE 25 API — Target](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Target.html) and [ElementType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/ElementType.html): valid declaration locations.
- [Java SE 25 API — AnnotatedElement](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html): accessing annotations via reflection.
- [Java SE 25 API — Deprecated](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Deprecated.html): semantics of `since` and `forRemoval`.

**Remember:** Annotations are structured, typed metadata attached to code for the compiler or supporting tools/software to interpret. You must consider **annotation content**, **retention**, **target**, and **processing component** together to understand what actual effect it has in a Java program.
