# Declaring custom annotations and inspecting metadata

In Java 27, **annotations** are a way to attach **structured metadata** to a declaration or a type-use position. Metadata can describe business names, processing configuration, roles, validation rules, or information for code generation tools. An annotation does not execute logic on its own: **the compiler, an annotation processor, a framework, or the program itself** must read and interpret that data.

For example, instead of maintaining a separate mapping table between operation names and methods, we can attach the information directly to the method:

```java
@Operation(name = "create-order", priority = 10)
public void createOrder() {
    // Business logic
}
```

`@Operation` here is an application-defined annotation, not a built-in Java annotation. For this code to have meaning, we must **declare the annotation**, specify **where it can be placed**, **how long the metadata is retained**, and then build the part that **reads and processes** it.

This lesson belongs to the **Annotations and dynamic access** chapter of module **JAVA_VERSION_JAVA27 – Java 27 and related topics**. The content uses mechanisms supported in Java SE 27: `@interface` declarations, meta-annotations, reflection via `AnnotatedElement`, repeatable annotations, metadata on record components, and distinguishing compile-time reading from runtime reading. Do not rely on unauthorized reflective access or legacy tools when building new solutions.

## 1. Annotations are metadata, not executable statements

An annotation describes information about a program. It is **not** a method call:

```java
@Deprecated
public void oldEntryPoint() {
    // An application method
}
```

`@Deprecated` has special meaning because Java tools recognize it and can warn when the API is used. Similarly, `@Override` is checked by the compiler. Conversely, **custom annotations do not automatically produce behavior** without a component reading and applying them.

For instance:

```java
@interface RequiresPermission {
    String value();
}

@RequiresPermission("orders:write")
void deleteOrder() {
    // No system is checking permissions here yet.
}
```

Attaching `@RequiresPermission` **does not automatically protect** `deleteOrder()`. To enforce access control, the application/framework must check permissions at the proper execution boundary; in secure systems, the presence of metadata must never replace actual authentication and authorization mechanisms.

### 1.1. Three common stages

```text
Declare the annotation
        |
        v
Attach annotation to class / method / field / ...
        |
        +---- Compile-time tools ----> Code generation / warnings / checks
        |
        +---- Runtime reflection ----> Read metadata / configure behavior
        |
        v
Application decides meaning and enforcement responsibility
```

An annotation should clarify the **metadata contract**, while the consuming code is responsible for validating values, handling errors, and executing behavior.

## 2. Declaring custom annotations with `@interface`

In Java, an **annotation interface** is declared using the `@interface` keyword:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Operation {
    String name();
    int priority() default 0;
}
```

Place the `public @interface Operation` declaration in `Operation.java` if using it as a top-level public annotation. Key parts:

- `@interface Operation` defines a new annotation type.
- `String name();` defines an **annotation element** named `name` of type `String`, **required** when attaching the annotation.
- `int priority() default 0;` defines an element with a **default value**; callers may omit it.
- `@Target(ElementType.METHOD)` restricts the annotation so it can only be placed on method declarations.
- `@Retention(RetentionPolicy.RUNTIME)` asks for metadata to be stored so it can be read via reflection at runtime.

Usage:

```java
@Operation(name = "create-order", priority = 10)
public void createOrder() {
}

@Operation(name = "list-orders")
public void listOrders() {
}
```

In the second case, `priority()` receives the default value `0`. Default values are declared inside the **annotation interface**, not at the use site.

An annotation interface differs from a functional interface: declarations like `name()` and `priority()` are **elements describing metadata**, not callback methods implemented via lambdas. Annotation interfaces also cannot be generic or specify superinterfaces with `extends`.

## 3. Annotation elements: data types and restrictions

You cannot place arbitrary Java objects inside an annotation. According to the Java Language Specification, an annotation element's type may only belong to the following groups:

| Valid category | Example element declarations |
| --- | --- |
| Primitive, except `void` | `int retries();`, `boolean enabled();` |
| `String` | `String description();` |
| `Class` or an eligible parameterized form | `Class<?> handler();` |
| Enum | `Severity level();` |
| Another annotation interface | `Constraint rule();` |
| **One-dimensional** array of the types above | `String[] tags();`, `int[] codes();` |

Example of an annotation type using a variety of valid types:

```java
enum Severity {
    LOW, MEDIUM, HIGH
}

@interface Constraint {
    int minimum() default 0;
}

@interface PropertyInfo {
    String name();
    Severity severity() default Severity.MEDIUM;
    Class<?> converter() default String.class;
    Constraint rule() default @Constraint(minimum = 1);
    String[] aliases() default {};
}
```

Usage:

```java
@PropertyInfo(
        name = "customer-id",
        severity = Severity.HIGH,
        converter = Long.class,
        rule = @Constraint(minimum = 100),
        aliases = {"id", "customerId"})
String customerId;
```

**Invalid** types for annotation elements include `List<String>`, `Map`, arbitrary business objects, two-dimensional arrays such as `String[][]`, and methods taking parameters like `String name(int index);`. You cannot declare an element with a `throws` clause.

### 3.1. Annotation values must be representable at compile time

Annotation values are not results computed arbitrarily at runtime. Example:

```java
static final String PREFIX = "order";
static final String ROUTE = PREFIX + "-create";

@Operation(name = ROUTE)
void create() {}
```

This is a valid constant `String` value. Conversely, you cannot pass the result of a runtime method call:

```java
// @Operation(name = System.getenv("OPERATION_NAME"))
// void create() {} // Invalid: expression is not a permitted annotation value
```

For `Class`, use a **class literal** like `String.class`. For enums, use an **enum constant**. For nested annotations, use an annotation value like `@Constraint(minimum = 2)`. For arrays, supply valid values using annotation array syntax.

### 3.2. Annotation elements do not accept `null`

There is no `null` annotation value. If you need to represent “unconfigured”, design a clear default value, such as an empty array, an `UNSPECIFIED` enum constant, or a suitable `Class<?>` sentinel:

```java
@interface OptionalHandler {
    Class<?> type() default Void.class;
}
```

If using a sentinel, explain how it is interpreted in the API documentation. Do not infer that every `Void.class` means “none” in other annotations.

## 4. Three ways to write annotations at use sites

Java has three common syntactic forms:

### 4.1. Marker annotation: no elements

```java
@interface Auditable {}

@Auditable
class InvoiceService {}
```

`@Auditable` is a marker annotation: its mere presence conveys information.

### 4.2. Single-element annotation: `value()` element

```java
@interface Label {
    String value();
}

@Label("backend")
class BackendService {}
```

When the only element passed is named `value`, Java lets you write `@Label("backend")` instead of `@Label(value = "backend")`.

### 4.3. Normal annotation: name–value pairs

```java
@interface RetryPolicy {
    int attempts();
    long delayMillis() default 0L;
}

@RetryPolicy(attempts = 3, delayMillis = 200L)
class JobWorker {}
```

**Note:** `@RetryPolicy` only stores metadata. It is the consuming tool/application that decides whether to actually retry, which exceptions to retry, whether to apply backoff/jitter, and whether the operation is guaranteed idempotent.

### 4.4. For arrays, a single element can be written concisely

```java
@interface Tags {
    String[] value();
}

@Tags({"java", "reflection"})
class MetadataTopic {}

@Tags("java")
class OneTagTopic {}
```

Both forms are valid: an array-typed annotation element can use a single value in place of a single-element array initializer in annotation syntax.

## 5. `@Target`: where can an annotation be attached?

The `@Target` meta-annotation uses the `ElementType` enum to control **syntactic locations** where an annotation is allowed to appear.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target({ElementType.TYPE, ElementType.METHOD})
@interface Feature {
    String value();
}
```

The `@Feature` annotation above can be attached to class/interface/record/enum or method declarations, but cannot arbitrarily be placed on method parameters without adding `ElementType.PARAMETER`.

| `ElementType` | Applicable location |
| --- | --- |
| `TYPE` | Class, interface, enum, record, and annotation interface declarations |
| `METHOD` | Method declarations |
| `FIELD` | Field declarations, including enum constants |
| `CONSTRUCTOR` | Constructor declarations |
| `PARAMETER` | Formal parameter declarations |
| `LOCAL_VARIABLE` | Local variable declarations |
| `ANNOTATION_TYPE` | Annotation interface declarations |
| `PACKAGE` | Package declarations |
| `MODULE` | Module declarations |
| `TYPE_PARAMETER` | Type parameter declarations such as `<T>` |
| `TYPE_USE` | Type-use positions, including type arguments |
| `RECORD_COMPONENT` | A component in a record header |

If `@Target` is **omitted**, the annotation can be used in the **declaration contexts** permitted by the JLS, but is **not implicitly** usable in all `TYPE_USE` contexts. For libraries, declare `@Target` explicitly to avoid accidentally allowing annotations in places processing tools do not support.

### 5.1. Distinguishing `TYPE` from `TYPE_USE`

`TYPE` describes **the declaration of a type**:

```java
@Target(ElementType.TYPE)
@interface Component {}

@Component
class OrderController {}
```

`TYPE_USE` describes **the position where a type is used**:

```java
@Target(ElementType.TYPE_USE)
@interface NonBlankText {}

List<@NonBlankText String> names;
```

`@NonBlankText` **does not automatically verify** whether `String` values are blank. It only provides metadata for a static analyzer or an execution program purposefully interpreting it.

## 6. `@Retention`: until which stage does metadata persist?

`@Retention` selects one of the three policies of `RetentionPolicy`:

| Policy | In source | In `.class` file | Readable via core reflection at runtime |
| --- | --- | --- | --- |
| `SOURCE` | Yes | Not retained | No |
| `CLASS` | Yes | Present per class-file rules | No |
| `RUNTIME` | Yes | Present per class-file rules | **Yes** |

Example:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.RUNTIME)
@interface RuntimeMarker {}
```

For annotations meant to be read by **runtime reflection**, declare `RUNTIME`. If `@Retention` is omitted, the default policy is **`CLASS`**, not `RUNTIME`.

This explains a very common bug:

```java
@interface MyTag {} // Default retention is CLASS

@MyTag
class TaggedClass {}

System.out.println(
        TaggedClass.class.isAnnotationPresent(MyTag.class));
// false
```

The `false` result does not mean the annotation was never in source; it indicates that the metadata **is not available for lookup via runtime reflection**.

**Technical note:** `RUNTIME` policy does not guarantee that annotations in every syntactic position can be read via the same API. For instance, annotations on local variable declarations or lambda parameters do not have a contract for storage in class files like method/field declarations under the JLS. Choose the right metadata source and API for the annotated **location**.

## 7. Other useful meta-annotations

A meta-annotation is an annotation attached to an **annotation interface declaration** to describe that annotation itself.

### 7.1. `@Documented`

`@Documented` advises documentation tools, particularly Javadoc, to include the annotation in the documentation of annotated elements. It does not cause the annotation to be executed or enforce business rules.

```java
import java.lang.annotation.Documented;

@Documented
@interface PublicContract {
    String value();
}
```

### 7.2. `@Inherited`

`@Inherited` allows an **annotation on a class declaration** to be found when queried on a subclass in certain reflection methods, if the subclass has no declaration of its own. It **does not** automatically propagate annotations from an interface to an implementing class and does not cause method annotations to be automatically inherited upon overriding.

Details and examples are in section 11.

### 7.3. `@Repeatable`

`@Repeatable` allows attaching multiple annotations of the same type at one position by defining a **container annotation**. When reading via reflection, prefer `getAnnotationsByType(...)` or `getDeclaredAnnotationsByType(...)` to obtain all elements. See section 10 for an example.

## 8. Reading annotations via reflection: `AnnotatedElement`

`java.lang.reflect.AnnotatedElement` is the common interface for many reflection objects, including `Class`, `Method`, `Field`, `Constructor`, `Parameter`, and `RecordComponent`.

Important methods:

| API | Interpretation |
| --- | --- |
| `getAnnotation(A.class)` | Retrieves one annotation of type `A` if **present**; otherwise returns `null` |
| `isAnnotationPresent(A.class)` | Checks whether an annotation of type `A` is **present** |
| `getDeclaredAnnotation(A.class)` | Retrieves only an annotation **directly declared** on the element |
| `getAnnotations()` | Returns all annotations **present** per reflection contract |
| `getDeclaredAnnotations()` | Returns directly declared annotations |
| `getAnnotationsByType(A.class)` | Retrieves annotations of type `A`, supporting **repeatable containers** and conditional inheritance |
| `getDeclaredAnnotationsByType(A.class)` | Retrieves annotations of type `A` directly or via container on that element itself; **does not** look up superclasses |

The terms **directly present**, **indirectly present**, **present**, and **associated** have specific technical definitions in `AnnotatedElement`. In particular, a repeatable annotation may reside in a **container** instead of appearing directly; therefore `getAnnotation(...)` is not a general solution for all repeatable annotations.

### 8.1. Example: reading method metadata

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface ApiAction {
    String value();
    int rank() default 1;
}

class Service {
    @ApiAction(value = "approve", rank = 5)
    public void approve() {}
}

Method method = Service.class.getDeclaredMethod("approve");
ApiAction action = method.getDeclaredAnnotation(ApiAction.class);

if (action != null) {
    System.out.println(action.value()); // approve
    System.out.println(action.rank());  // 5
}
```

This is an **illustrative snippet**: statements starting from `Method method = ...` must be placed inside a method that handles or declares `NoSuchMethodException`. Section 16 contains a standalone, directly runnable `Demo.java` program.

`getDeclaredMethod("approve")` searches for a method **declared directly in `Service`** matching the name and parameter list. If the method is overloaded, parameter types must be passed, such as `getDeclaredMethod("submit", String.class, int.class)`.

### 8.2. `getMethod` differs from `getDeclaredMethod`

- `getMethod(...)` looks for matching **public methods**, including inherited public methods per Java reflection rules.
- `getDeclaredMethod(...)` looks for methods **declared in the examined class**, regardless of access modifier, but does not search inherited methods.
- `getMethods()` and `getDeclaredMethods()` return arrays with **no guaranteed fixed order**. When printing reports or generating metadata requiring deterministic output, sort them according to application criteria.

**Important:** Finding a `Method` and reading its annotation **does not mean** you have permission to invoke that method, especially for private members in applications using the Java Platform Module System (JPMS).

## 9. Default elements and inspecting metadata declarations

An annotation element can have a default value:

```java
@interface ExportSettings {
    String format() default "json";
    int version() default 1;
}

@ExportSettings
class DefaultExport {}
```

When reading the annotation instance:

```java
ExportSettings settings =
        DefaultExport.class.getAnnotation(ExportSettings.class);
```

If `@Retention(RUNTIME)` is **not** declared on `ExportSettings`, `settings` is `null` at runtime. For reflection reading goals, redefine the annotation as follows:

```java
@java.lang.annotation.Retention(
        java.lang.annotation.RetentionPolicy.RUNTIME)
@interface ExportSettings {
    String format() default "json";
    int version() default 1;
}
```

The two `ExportSettings` declarations above are **two versions for comparison**; do not put both in the same program. With the `RUNTIME` version, calling `settings.format()` and `settings.version()` returns `"json"` and `1`.

### 9.1. Reading default values directly on the annotation interface

`Method.getDefaultValue()` returns the default value of an **annotation element declaration**, or `null` if the element has no default.

```java
import java.lang.reflect.Method;

Method formatElement =
        ExportSettings.class.getDeclaredMethod("format");
Method versionElement =
        ExportSettings.class.getDeclaredMethod("version");

System.out.println(formatElement.getDefaultValue());  // json
System.out.println(versionElement.getDefaultValue()); // 1
```

Default declarations are **part of the annotation interface contract**. Changing a default value in a later release can change how metadata is read for sites that used the annotation without passing that element. Manage compatibility changes carefully when publishing annotations as APIs.

### 9.2. Do not make assumptions when reading metadata from different library versions

If an annotation interface changes while the bytecode at use sites has not been recompiled, errors related to incomplete metadata or mismatched element types can occur, such as `IncompleteAnnotationException` when accessing a newly added required element missing in older data.

For shared libraries, consider providing sensible defaults for new elements and testing multi-version compatibility. Do not use defaults indiscriminately to mask genuinely required metadata.

## 10. Repeatable annotations: declaring and reading multiple values

A method or class sometimes needs multiple metadata items of the same type. For example, an API may carry multiple classification labels.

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

@Label("api")
@Label("internal")
class InvoiceHandler {}
```

In the example:

- `@Repeatable(Labels.class)` designates `Labels` as the **container annotation**.
- The container must have a `value()` element returning type `Label[]`.
- Retention and target of the container must satisfy compatibility constraints with the repeatable annotation; here both are `RUNTIME` and `TYPE`.
- Java can represent the two `@Label` annotations as container metadata in the class file.

Reading properly:

```java
Label[] labels =
        InvoiceHandler.class.getAnnotationsByType(Label.class);

for (Label label : labels) {
    System.out.println(label.value());
}
// api
// internal
```

Do not assume `getAnnotation(Label.class)` always returns the first annotation when repeated multiple times. It may return `null` if only the container `Labels` is directly stored in metadata. `getAnnotationsByType` is designed to **unpack the container** and return the repeated values.

### 10.1. `getDeclaredAnnotationsByType` differs from `getAnnotationsByType`

`getDeclaredAnnotationsByType(Label.class)` checks metadata only on the **current element**, still supporting container unpacking. `getAnnotationsByType(Label.class)` also has rules supporting class-level inheritance if the annotation type has `@Inherited` and no associated annotation is directly declared.

When intending to read metadata **without allowing inheritance**, prefer the `Declared...` variant to avoid accidentally picking up configuration from a superclass.

## 11. `@Inherited`: class-level annotation inheritance

Example:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Environment {
    String value();
}

@Environment("production")
class BaseService {}

class ReportService extends BaseService {}
```

Reading via reflection:

```java
Environment inherited =
        ReportService.class.getAnnotation(Environment.class);
Environment declared =
        ReportService.class.getDeclaredAnnotation(Environment.class);

System.out.println(inherited.value()); // production
System.out.println(declared);          // null
```

`ReportService` does not declare `@Environment` directly, yet `getAnnotation` sees the value from the superclass due to `@Inherited`.

**Mandatory limitations to remember:**

1. `@Inherited` affects annotation lookup on **class declarations**; it does not “copy” the annotation into the subclass source.
2. Annotations on **interfaces** are not automatically inherited by implementing classes via `@Inherited`.
3. Annotations on **methods** are not automatically inherited by overriding methods via `@Inherited`.
4. `getDeclaredAnnotation` and `getDeclaredAnnotationsByType` do not search superclasses for metadata.
5. If a subclass declares a corresponding annotation itself, lookup rules can prioritize the subclass metadata.

A framework wishing to inherit method or interface metadata can build its own lookup algorithm, but that is a **framework rule**, not the default behavior of `@Inherited` in Java reflection.

## 12. Annotations on record components

Java 27 supports `ElementType.RECORD_COMPONENT` and the `Class.getRecordComponents()` API. This is the proper place to read metadata attached directly to a record's components.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.RECORD_COMPONENT)
@interface ColumnName {
    String value();
}

record Customer(
        @ColumnName("customer_id") String id,
        @ColumnName("full_name") String name) {}
```

Reading metadata:

```java
import java.lang.reflect.RecordComponent;

for (RecordComponent component :
        Customer.class.getRecordComponents()) {
    ColumnName column = component.getAnnotation(ColumnName.class);
    System.out.println(component.getName() + " -> " + column.value());
}
// id -> customer_id
// name -> full_name
```

`RecordComponent` is an `AnnotatedElement`, so it has annotation-reading APIs similar to `Method`/`Field`.

Do not assume that an annotation placed on a record component will appear everywhere else, such as on fields, accessors, and constructor parameters. Propagation of annotations to generated members depends on **target applicability** and record rules. When aiming to read record component metadata, query **`RecordComponent` itself** rather than guessing from generated members.

## 13. TYPE_USE annotations: metadata at the exact type-use position

An annotation on a **declaration** differs from an annotation on a **type use**. Java allows attaching annotations to generic type arguments and other type-use positions when `@Target(TYPE_USE)` permits.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.List;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface ReviewedText {}

class MessageBatch {
    List<@ReviewedText String> messages;
}
```

`@ReviewedText` in the example is attached to the **element type `String`**, not an ordinary declaration annotation on the field `messages`. Therefore, simply calling `Field.getAnnotation(ReviewedText.class)` targets the **wrong metadata location**.

You can navigate via `AnnotatedType`:

```java
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Field;

Field field = MessageBatch.class.getDeclaredField("messages");
AnnotatedParameterizedType parameterized =
        (AnnotatedParameterizedType) field.getAnnotatedType();

AnnotatedType elementType =
        parameterized.getAnnotatedActualTypeArguments()[0];

System.out.println(
        elementType.isAnnotationPresent(ReviewedText.class));
// true
```

This reflection snippet needs to be placed inside a method declaring/handling `NoSuchFieldException`. For complex generic types, check the `AnnotatedType` kind before casting to `AnnotatedParameterizedType`.

**Distinction needed:** Even with `@Target(TYPE_USE)` and `@Retention(RUNTIME)`, this custom annotation **does not automatically make the Java compiler validate** string contents. Only a dedicated static analyzer, type checker, or runtime logic can enforce specific rules.

## 14. Compile-time annotation processing vs. runtime reflection

There are two distinct metadata processing paths in the Java ecosystem:

| Aspect | Compile-time annotation processing | Runtime reflection |
| --- | --- | --- |
| Timing | Compiler/build | Running JVM |
| Typical APIs | `javax.annotation.processing`, `javax.lang.model` | `java.lang.reflect` |
| Input | Source/element model of compilation | Classes and metadata available at runtime |
| Retention policy | `RUNTIME` not required | Requires `RUNTIME` to read present annotations via reflection |
| Uses | Contract checks, build errors, generating source/resources | Registering handlers, reading config, building schemas, processing metadata |
| Limits | Does not directly execute runtime business logic | Does not modify bytecode or bypass access control |

### 14.1. Annotation processors

Annotation processors implement the API of the `java.compiler` module, typically extending `AbstractProcessor` and working with `RoundEnvironment`, `Element`, `TypeElement`, `Messager`, and `Filer`. They can discover annotations, check declarations, and generate valid sources/resources during compilation.

Checking idea:

```java
// Inside an appropriate processor:
for (Element element :
        roundEnv.getElementsAnnotatedWith(Operation.class)) {
    // Check values/types or emit error messages using Messager.
}
```

This is an **illustrative fragment**, not a complete processor. In a real project, you must properly implement `Processor`, declare supported annotations, source version, processor registration with the build tool, and use only APIs allowed during processing rounds.

### 14.2. Runtime reflection

With `@Retention(RUNTIME)`, an application can query metadata on available classes/methods/fields and decide how to handle them. Lookup **does not** mean every declaration is permitted to be accessed or invoked dynamically.

Do not use reflection to replace every static call path: if an API can use an interface or method reference with clear types, that approach is usually easier to maintain. Reflection is justified when metadata genuinely drives behavior selection in frameworks, plugin registries, mappers, or similar systems.

## 15. Reflection, access permissions, and the Java Platform Module System

`@Retention(RUNTIME)` metadata can be present in a class file, yet **reading metadata** and **member access permissions** are two different issues.

`Class.getDeclaredMethods()` can describe even declared private methods, but that does not mean those private methods can be invoked from any module. Java 27 enforces strong encapsulation in the Java Platform Module System (JPMS).

Example module configuration:

```java
module com.example.orders {
    exports com.example.orders.api;
    opens com.example.orders.internal to com.example.framework;
}
```

- `exports` grants ordinary access to public types of the exported package, provided other access rules are also satisfied.
- `opens` permits **deep reflection** into the opened package at runtime; here only for the `com.example.framework` module.
- `getDeclaredMethod(...)` retrieves the method descriptor; `Method.invoke(...)` is a separate action and remains subject to access checks.
- `trySetAccessible()` can fail; `setAccessible(true)` can throw `InaccessibleObjectException` when blocked.

**Java 27 recommendation:** design public APIs or configure limited `opens` for trusted frameworks if deep reflection is genuinely needed. Do not use tricks to open all packages or unconditionally alter accessibility just to avoid clean interface/module design.

If an application only needs to read annotations on public methods that are already accessible, deep reflection is usually unnecessary. For private classes or methods in unopened packages, respect those access boundaries rather than treating annotations as an “access pass”.

## 16. Standalone example: declaring annotations and scanning method metadata

Put all the following code into `Demo.java`. The program declares an annotation with required and optional metadata, attaches it to two public methods, and uses reflection to scan the results. Sorting methods ensures stable output independent of `getDeclaredMethods()` order.

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.Comparator;

public class Demo {
    enum Verb {
        READ, WRITE
    }

    @Documented
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Command {
        String value();
        Verb verb() default Verb.READ;
        String[] tags() default {};
    }

    static final class OrderService {
        @Command(
                value = "/orders",
                verb = Verb.WRITE,
                tags = {"sales", "create"})
        public void create() {
        }

        @Command("/orders")
        public void list() {
        }

        public void health() {
            // No Command annotation.
        }
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {

        Method[] methods = OrderService.class.getDeclaredMethods();
        Arrays.sort(methods, Comparator.comparing(Method::getName));

        for (Method method : methods) {
            Command info = method.getDeclaredAnnotation(Command.class);
            if (info == null) {
                continue;
            }

            System.out.println(
                    method.getName()
                    + ": " + info.verb()
                    + " " + info.value()
                    + " tags=" + Arrays.toString(info.tags()));
        }

        Method verbElement = Command.class.getDeclaredMethod("verb");
        System.out.println(
                "default verb: " + verbElement.getDefaultValue());
    }
}
```

Compile and run:

```shell
javac Demo.java
java Demo
```

Output:

```text
create: WRITE /orders tags=[sales, create]
list: READ /orders tags=[]
default verb: READ
```

Points to observe:

1. `@Command` has `RUNTIME` retention so reflection can read it.
2. `@Target(METHOD)` restricts the annotation to method declarations.
3. `Command.value()` is a required element, with the `@Command("/orders")` shorthand when only passing `value`.
4. `verb()` and `tags()` have default values; when omitted on `list()`, reflection returns the defaults.
5. `health()` is skipped because it lacks `@Command`.
6. `Method.getDefaultValue()` reads the default declared on the annotation interface without needing an annotated method.
7. The example only **reads and prints metadata**; it does not call `OrderService.create()` or enforce any permission merely because `@Command` is present.

All syntax above belongs to stable Java SE 27 and requires no `--enable-preview` or external libraries.

## 17. Common mistakes

| Situation | Why it is wrong or risky | Resolution |
| --- | --- | --- |
| Declaring `@interface Tag` without `@Retention(RUNTIME)`, then using reflection | Default retention is `CLASS` | Add `@Retention(RUNTIME)` when the API needs runtime metadata |
| Believing attaching a custom annotation invokes logic automatically | Metadata is not an executable instruction | Explicitly write the processor/framework/consumer |
| Declaring `List<String> values();` in an annotation | Annotation elements do not accept arbitrary generic objects | Use valid element types such as `String[]` |
| Passing `null` to an element | `null` is not a valid annotation value | Design a clear default or meaningful sentinel |
| Using `System.getenv()` return value directly in an annotation | Not a valid compile-time annotation value | Put runtime configuration in the application instead of static metadata |
| Declaring `@Target(METHOD)` and placing it on a field | Invalid syntactic location | Choose the correct `ElementType` |
| Using `Field.getAnnotation` to read an annotation on a generic type argument | Declaration metadata differs from type-use metadata | Use `getAnnotatedType()` and appropriate `AnnotatedType` APIs |
| Using `getAnnotation(A.class)` to read multiple repeatable `@A`s | May only see the container, not individual annotations | Use `getAnnotationsByType(A.class)` |
| Using `@Inherited` expecting overriding methods to inherit annotations | `@Inherited` applies only to class lookup | Define an explicit method-inheritance strategy in the framework |
| Using `@Inherited` to retrieve annotations from interfaces | Not automatically inherited via interfaces | Explicitly traverse interfaces/supertypes when needed |
| Forgetting to distinguish `getAnnotation` and `getDeclaredAnnotation` | Can inadvertently pick up metadata from superclasses | Choose the right inherited/declared semantics |
| Assuming `getDeclaredMethods()` has a stable order | API gives no guarantee | Sort if deterministic output is required |
| Finding a method with reflection and assuming a private method can be invoked | JPMS/access checks still apply | Use public APIs or open packages in a controlled manner |
| Using annotations as proof of authorization | Annotations do not enforce authorization | Perform real permission checks at execution boundaries |
| Adding a new non-default annotation element to a library with older bytecode | Can cause runtime metadata reading errors | Assess compatibility and provide defaults if appropriate |
| Using reflection everywhere instead of interfaces/static types | Dynamic coupling, harder to catch errors and maintain | Use reflection at boundaries that genuinely need metadata |

## 18. Design and testing checklist

1. **What does the annotation describe?** Does the metadata have clear business/architectural meaning or is it just a decorative label?
2. **Who consumes the annotation?** The compiler, an annotation processor, a framework, or custom reflection code?
3. **Is `@Retention` chosen properly?** `RUNTIME` only when runtime inspection is truly needed; `SOURCE` or `CLASS` suits other needs.
4. **Does `@Target` restrict to the right locations?** Consider methods, fields, types, record components, parameters, and type uses separately.
5. **Do annotation elements have valid types?** Avoid arbitrary objects, generic collections, and multidimensional arrays.
6. **Which elements are truly required?** Consider meaningful defaults for optional ones.
7. **If metadata can repeat, are the container and `@Repeatable` declared properly?** Read with `getAnnotationsByType`.
8. **Is inheritance expected?** Understand the limits of `@Inherited` on classes and the difference between declared/present.
9. **For record components and TYPE_USE, are you querying the right reflective object?** Do not confuse declaration annotations with type-use metadata.
10. **How do default elements evolve across versions?** Test compatibility with older bytecode.
11. **Do you depend on reflection array ordering?** Sort to guarantee stable output when needed.
12. **Do you need to access private members across another module?** Design `exports`/`opens` clearly; do not abuse `setAccessible`.
13. **Are annotations being confused with enforcing security/validation rules?** Separate metadata from code enforcement.
14. **Have you tested the case where annotations are absent?** `getAnnotation` may return `null`; `getAnnotationsByType` may return an empty array.
15. **Have you tested runtime behavior with real class files and dependency versions?** Especially when metadata is a public contract across modules.

## 19. Summary

To declare custom annotations in Java 27, use `@interface` with **annotation elements** of JLS-permitted types. `@Target` decides where the annotation can be written; `@Retention` decides until which stage metadata persists. If it must be read via runtime reflection, `RetentionPolicy.RUNTIME` is required, along with the appropriate API from `AnnotatedElement`, `Method`, `Field`, `Class`, `RecordComponent`, or `AnnotatedType` depending on annotation placement.

`getAnnotation(...)` fits non-repeatable metadata; `getAnnotationsByType(...)` fits `@Repeatable` annotations. Distinguish `getDeclared...` and `get...` to avoid misinterpreting inheritance; `@Inherited` has its effect only on **class annotations**, and does not automatically propagate to interfaces or overriding methods.

Finally, annotations are **descriptions**, not mechanisms that automatically execute logic, validate data, or open access permissions. Annotation processors can validate/generate at compile time; reflection can read metadata at runtime; both must respect Java 27 API contracts and security boundaries.

## References

- [Java Language Specification, Java SE 27 — JLS 9.6 Annotation Interfaces](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.6) — annotation interface declarations and structural characteristics.
- [Java Language Specification, Java SE 27 — JLS 9.6.1 Annotation Interface Elements](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.6.1) — valid element types and declaration constraints.
- [Java Language Specification, Java SE 27 — JLS 9.6.2 Defaults for Annotation Interface Elements](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.6.2) — default values.
- [Java Language Specification, Java SE 27 — JLS 9.6.3 Repeatable Annotation Interfaces](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.6.3) — container and repeatable requirements.
- [Java Language Specification, Java SE 27 — JLS 9.6.4 Predefined Annotation Interfaces](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.6.4) — `@Target`, `@Retention`, `@Inherited`, `@Repeatable`.
- [Java Language Specification, Java SE 27 — JLS 9.7 Annotations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.7) — marker, single-element, normal annotations, and where they may be used.
- [AnnotatedElement (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AnnotatedElement.html) — get/declared/getByType and inheritance/repeatable semantics.
- [ElementType (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/annotation/ElementType.html) — list of declaration/type-use contexts and `RECORD_COMPONENT`.
- [RetentionPolicy (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/annotation/RetentionPolicy.html) — `SOURCE`, `CLASS`, `RUNTIME`.
- [Repeatable (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/annotation/Repeatable.html) — container annotations.
- [RecordComponent (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/RecordComponent.html) — querying record component metadata.
- [Method (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Method.html) — `getDefaultValue` and method metadata.
- [Annotation Processing (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/package-summary.html) — compile-time annotation processing API.
