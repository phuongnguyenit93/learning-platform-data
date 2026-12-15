# Built-in annotations, retention, and targets

In Java 27, **annotations** are structured metadata attached to program declarations or type-use positions. They enable the compiler, analysis tools, annotation processors, and libraries to recognize additional information without changing method signatures or class structures.

A familiar example:

~~~java
class Parent {
    public String label() {
        return "Parent";
    }
}

class Child extends Parent {
    @Override
    public String label() {
        return "Child";
    }
}
~~~

**@Override** tells the compiler that **Child.label()** must actually override or implement a valid method. If the name or signature is misspelled, the compiler reports an error instead of silently treating it as a new method.

Two concepts govern annotation design:

- **Retention:** until which stage the metadata is kept — only in source code, in the compiled class file, or accessible via reflection at runtime?
- **Target:** which program elements the annotation is allowed to be placed on — classes, methods, fields, parameters, record components, or type-use positions?

Understanding these two concepts prevents misconceptions such as “attaching an annotation makes the program automatically validate data” or “if an annotation is in the source code, reflection can definitely read it”.

This article focuses on annotation APIs and syntax still applicable in Java 27, avoiding outdated patterns as recommendations for new development.

## 1. Annotations are metadata, not method calls

An annotation has the form:

~~~java
@Override
public String toString() {
    return "Sample";
}
~~~

Or with data elements:

~~~java
@Deprecated(since = "2.0", forRemoval = false)
public void oldEntryPoint() {
    // Only illustrates how to mark an API being replaced.
}
~~~

The information inside an annotation is declared according to an **annotation type**. The **@Name** syntax at a use site is a language-level **annotation instance**, not an invocation of an ordinary constructor.

Annotations can be consumed by a system in several ways:

1. **The compiler** checks certain built-in annotations, such as **@Override**.
2. **Annotation processors** read metadata during compilation to validate or generate source code.
3. **Tools** read metadata in **.class** files according to the tool's purpose.
4. **Reflection** accesses annotations with appropriate retention at runtime.
5. **Frameworks** interpret annotations and decide behavior such as registering handlers or configuring data.

Simply attaching an application-defined annotation **does not automatically create business rules or side effects**. There must be a compiler, processor, framework, or application code that reads and enforces that contract.

### Distinguishing annotations from comments

Regular comments primarily serve human readers of the code. Annotations are structured and typed according to Java rules, so tools can process them more reliably.

~~~java
// Important method.
public void calculate() {}
~~~

The comment above has no mandatory meaning to the compiler. By contrast:

~~~java
@Deprecated(since = "2.0")
public void calculate() {}
~~~

**@Deprecated** has a standard meaning for Java tools and method call sites, even though it does not automatically stop the method from working.

## 2. Commonly used built-in annotations

Java provides standard annotations suited for many compilation and API design needs.

| Annotation | Package | Common meaning |
|---|---|---|
| **@Override** | **java.lang** | Checks the intent to override or implement a method |
| **@Deprecated** | **java.lang** | Marks an API as no longer recommended for use |
| **@SuppressWarnings** | **java.lang** | Requests suppressing the specified compiler warning categories within the applicable scope |
| **@SafeVarargs** | **java.lang** | Asserts that an eligible varargs declaration does not perform unsafe operations on varargs arguments |
| **@FunctionalInterface** | **java.lang** | Checks that an interface satisfies the functional interface contract |
| **@Serial** | **java.io** | Checks the declaration intent of certain members related to Java Object Serialization when maintaining code that uses this mechanism |
| **@Native** | **java.lang.annotation** | Marks a constant field that may be referenced from native code according to tool contracts |

This article prioritizes the first five annotations because they are widely used in modern Java code. **@Serial** remains a valid annotation when maintaining systems that already use Java Object Serialization; however, having that annotation should not be taken as a recommendation to choose native Java serialization for a new data design. **@Native** has a more specialized scope of use.

In addition, Java has **meta-annotations** in **java.lang.annotation** to configure annotation types, especially **@Retention**, **@Target**, **@Documented**, **@Inherited**, and **@Repeatable**.

## 3. @Override: verifying the overriding contract

**@Override** is placed on a method declaration to ask the compiler to verify that the method actually overrides a superclass method or implements an interface method according to Java rules.

~~~java
interface Formatter {
    String format(String text);
}

final class UppercaseFormatter implements Formatter {
    @Override
    public String format(String text) {
        return text.toUpperCase(java.util.Locale.ROOT);
    }
}
~~~

Here, **format(String)** in **UppercaseFormatter** implements the method from **Formatter**.

If misspelled:

~~~java
final class BrokenFormatter implements Formatter {
    // @Override
    // public String formats(String text) { return text; }
    //
    // This class will not compile if it does not implement format(String),
    // unless it is declared abstract.
}
~~~

For a class that already has an inherited implementation and a new method accidentally has a misspelled name, **@Override** also helps catch a case that would otherwise be easy to miss because adding a new method is syntactically valid.

### Practical rules

- Attach **@Override** to methods intended to override.
- Do not use the annotation to attempt to override **private**, **static**, or **final** methods: overriding rules do not permit those cases in the same way.
- **@Override** does not replace the rules regarding access level, return type, and checked exceptions of the overriding method.

**@Override** serves compile-time checking; runtime code does not need to use reflection to read it.

## 4. @Deprecated: signaling that an API should be replaced

**@Deprecated** is used when a class, method, or API element is no longer recommended for new code. It supports warnings at call sites and can be displayed in documentation.

~~~java
public final class ReportService {
    public String render(String content) {
        return "Report: " + content;
    }

    /**
     * @deprecated Use {@link #render(String)}.
     */
    @Deprecated(since = "2.0", forRemoval = false)
    public String createReport(String content) {
        return render(content);
    }
}
~~~

Notable elements:

- **since:** a string describing the version in which the API was marked deprecated; this is documentation information and does not by itself alter compatibility.
- **forRemoval:** **true** if the API owner intends to remove the element in a future version; **false** expresses no commitment to removal.

The example above keeps the old method as a forwarding path while providing the replacement API. When writing new code, users should call **render(...)**.

**@Deprecated does not disable the method and does not automatically delete the API**. Nor does it mean that every long-standing annotation is obsolete: **@Deprecated** itself remains a useful standard tool for API evolution.

### @Deprecated and Javadoc @deprecated

The two serve complementary roles:

- The **@Deprecated** annotation produces metadata that the compiler and tools can recognize.
- The Javadoc **@deprecated** tag explains the reason and suggests a replacement for human readers.

For public APIs, both should be used when deprecating, along with clear migration guidance.

## 5. @SuppressWarnings: limiting warning suppression scope

**@SuppressWarnings** lets you ask the compiler not to display certain warning categories on a corresponding declaration or scope.

Common example:

~~~java
@SuppressWarnings("unchecked")
void methodWithReviewedUncheckedOperation() {
    // Only suppress when the type cast has been proven safe.
}
~~~

Some common warning names supported by **javac** include:

- **"unchecked"** — generic operations that cannot be fully verified at compile time.
- **"deprecation"** — use of an API marked deprecated.
- **"removal"** — use of an API marked for removal.
- **"rawtypes"** — use of a raw generic type.

Warning names and application details can vary by compiler or version. Do not assume every compiler interprets every warning string identically.

### Prefer fixing the root cause over hiding warnings

For example, instead of using a raw type:

~~~java
import java.util.List;

List<String> names = List.of("Lan", "Minh");
String first = names.get(0);
~~~

The code is properly typed and therefore does not need **@SuppressWarnings("unchecked")**.

If an unavoidable unchecked cast genuinely exists in an infrastructure layer, limit the annotation to the exact variable, method, or smallest scope Java permits, and document why the operation is safe.

**@SuppressWarnings does not make a dangerous operation safe**. It only affects matching warnings from the compilation tool.

## 6. @SafeVarargs: asserting safety with generic varargs

Varargs are represented by Java via an array. When using a generic type without full runtime type information, such as **List<String>...**, accessing it through a wider array type can lead to **heap pollution**.

**@SafeVarargs** indicates that the author has verified an eligible varargs method or constructor and confirms that the use of the varargs parameter is safe under Java's contract.

~~~java
import java.util.ArrayList;
import java.util.List;

final class CollectionsExample {
    private CollectionsExample() {}

    @SafeVarargs
    static <T> List<T> merge(List<? extends T>... sources) {
        List<T> result = new ArrayList<>();

        for (List<? extends T> source : sources) {
            result.addAll(source);
        }

        return List.copyOf(result);
    }
}
~~~

In the example:

- The method does not write values of the wrong type into the **sources** array.
- The method does not return the **sources** array or store it for external modification.
- The method only reads each list, accumulates results, and returns an unmodifiable list.
- **List.copyOf(...)** rejects null elements according to its contract.

### Where @SafeVarargs can be used

In current Java, this annotation is only valid on **varargs constructors**, or **varargs methods** declared **static**, **final**, or **private**. Overridable instance methods are not eligible.

**Do not add @SafeVarargs to hide a warning without inspecting the body**. The annotation does not change type erasure or add runtime array type checks.

## 7. @FunctionalInterface: verifying a functional contract

**@FunctionalInterface** requires the interface to be a valid **functional interface**, having exactly one abstract method under Java rules.

~~~java
@FunctionalInterface
interface TextCheck {
    boolean test(String text);

    default TextCheck negate() {
        return value -> !test(value);
    }
}
~~~

Using a lambda:

~~~java
TextCheck nonBlank = text -> text != null && !text.isBlank();

System.out.println(nonBlank.test("Java")); // true
System.out.println(nonBlank.test("   "));  // false
~~~

Having a default method does not stop an interface from being functional. Abstract methods with the same signature as public methods of **Object** are also governed by specific rules rather than simply counting lines with the `abstract` keyword.

If a second independent abstract method is accidentally added, the compiler reports an error as long as the interface remains annotated with **@FunctionalInterface**.

The annotation is not required for an interface to qualify for lambda expressions, but it should be used if the interface is intentionally designed as a functional interface.

## 8. Declaring custom annotations with @interface

Java uses the **@interface** syntax to declare an annotation type.

Example:

~~~java
@interface Label {
    String value();
}
~~~

The **value()** method here is an **annotation element**, not an ordinary business-logic method. When an annotation has a single required element named **value**, the shorthand form can be used:

~~~java
@Label("public-api")
class PublicApi {}
~~~

Equivalent full form:

~~~java
@Label(value = "public-api")
class PublicApiAlternative {}
~~~

An annotation type can define multiple elements with default values:

~~~java
@interface ApiInfo {
    String name();

    int version() default 1;

    String[] tags() default {};
}
~~~

Usage:

~~~java
@ApiInfo(
        name = "payments",
        version = 2,
        tags = {"public", "stable"}
)
class PaymentApi {}
~~~

If **version** or **tags** is omitted, Java applies the declared default value. If there is no default, the annotation user must supply the required element.

### Data types allowed for annotation elements

Valid types include:

- Primitive types such as **boolean**, **int**, **long**, **double**.
- **String**.
- **Class** or an allowed parameterized **Class** form, such as **Class<?>**.
- Enum types.
- Another annotation type.
- One-dimensional arrays of the eligible types listed above.

Example:

~~~java
enum Severity {
    INFO, WARNING, ERROR
}

@interface Rule {
    Severity level() default Severity.INFO;

    Class<?> handler() default Object.class;

    String[] labels() default {};
}
~~~

You cannot use a **List<String>** as an annotation element type, you cannot use **null** as an element value, and you cannot declare an annotation method with arbitrary parameters or **throws** clauses like ordinary application methods.

Element values must belong to annotation expression forms permitted by the language, such as compile-time constants for Strings/primitives, enum constants, class literals, nested annotations, or arrays of valid values.

## 9. What is a meta-annotation?

A **meta-annotation** is an annotation placed on an annotation type declaration itself to describe how the new annotation is used.

Example:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@interface Tracked {
    String value();
}
~~~

In this example:

- **@Retention(RetentionPolicy.RUNTIME)** asks to keep the metadata so reflection can read it at runtime.
- **@Target({ElementType.TYPE, ElementType.METHOD})** restricts where the annotation can be used to type and method declarations.
- **Tracked.value()** is a data element that callers must provide.

~~~java
@Tracked("service")
class InventoryService {
    @Tracked("operation")
    public void refresh() {}
}
~~~

The **@Tracked** annotation in the example only provides metadata; there is no processing logic yet. To collect metrics, log, or perform checks based on the metadata, a processor or reflection code must actively read and interpret it.

## 10. @Retention and the three RetentionPolicy levels

**@Retention** is a meta-annotation that determines until which stage an annotation is retained.

| RetentionPolicy | Where is it kept? | Readable by normal reflection at runtime? | Common uses |
|---|---|---|---|
| **SOURCE** | Present in source code, discarded from class files per retention rules | No | Compiler warnings, source code checks, annotation processing |
| **CLASS** | May be stored in **.class** files, but not kept as runtime-accessible annotations | No | Bytecode analysis or processing tools |
| **RUNTIME** | Stored in class files and accessible via appropriate reflection mechanisms | Yes | Frameworks or applications reading metadata at runtime |

Important point: **if @Retention is omitted, the default retention is CLASS**, not RUNTIME.

### SOURCE: serving the compilation stage only

~~~java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.SOURCE)
@interface SourceReview {
    String owner();
}
~~~

An annotation processor can read **@SourceReview** during compilation, but **Class.getAnnotation(SourceReview.class)** cannot be used to find this metadata at runtime.

**@Override** and **@SuppressWarnings** are examples of built-in annotations whose meaning is primarily at the compiler level.

### CLASS: kept in class files, not runtime reflection

~~~java
@Retention(RetentionPolicy.CLASS)
@interface BytecodeMarker {
    String value();
}
~~~

Metadata of **@BytecodeMarker** can be used by tools working with class files according to their capabilities. However, do not expect **getAnnotation(BytecodeMarker.class)** to return this annotation at runtime.

Distinguish bytecode analysis tools from ordinary reflection APIs. CLASS retention is still useful even though it is not exposed via reflection like RUNTIME.

### RUNTIME: readable while the program runs

~~~java
@Retention(RetentionPolicy.RUNTIME)
@interface Endpoint {
    String path();
}

@Endpoint(path = "/health")
class HealthEndpoint {}
~~~

Using reflection:

~~~java
Endpoint endpoint = HealthEndpoint.class.getAnnotation(Endpoint.class);

if (endpoint != null) {
    System.out.println(endpoint.path()); // /health
}
~~~

**RUNTIME** does not mean Java automatically handles endpoints or starts an HTTP server. It only provides metadata for application code or a framework to read and perform the corresponding behavior.

### Which retention is appropriate?

- Only serving the compiler or an annotation processor: usually consider **SOURCE**.
- Serving bytecode inspection tools without needing reflection: consider **CLASS**.
- Actually needing to be read via reflection in a running program: use **RUNTIME**.

Do not choose **RUNTIME** simply out of a belief that it is always “stronger”. It causes metadata to persist and be readable at runtime even without a real need. Design based on the consumer of the metadata.

## 11. @Target and important ElementTypes

**@Target** restricts the positions where an annotation type may appear. Its value is one or more **ElementType** constants.

| ElementType | Represented position |
|---|---|
| **TYPE** | Class, interface, enum, record, or annotation type declarations according to applicability rules |
| **FIELD** | Class/interface fields, including enum constants in applicable contexts |
| **METHOD** | Methods |
| **PARAMETER** | Formal parameters of a method or constructor |
| **CONSTRUCTOR** | Constructors |
| **LOCAL_VARIABLE** | Local variable declarations |
| **ANNOTATION_TYPE** | Annotation type declarations |
| **PACKAGE** | Package declarations |
| **MODULE** | Module declarations |
| **TYPE_PARAMETER** | Type parameter declarations, e.g., **<T>** |
| **TYPE_USE** | Type-use positions: parameterized types, return types, casts, generic type arguments... |
| **RECORD_COMPONENT** | Record component declarations |

Example of declaring a target for methods and constructors:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target({ElementType.METHOD, ElementType.CONSTRUCTOR})
@interface Audited {}
~~~

Valid usage:

~~~java
class BillingService {
    @Audited
    BillingService() {}

    @Audited
    void charge() {}
}
~~~

Placing **@Audited** directly on a class would be invalid with the declared target.

### Should @Target be omitted?

If an annotation does not declare **@Target**, Java allows its use in the declaration contexts defined by the language by default; this **does not mean** the annotation is automatically applicable to all **TYPE_USE** positions.

For a carefully designed annotation, **@Target** should be declared explicitly so users know the intended scope and the compiler catches misplaced uses.

### Do not duplicate ElementType values

~~~java
// INVALID example:
// @Target({ElementType.TYPE, ElementType.TYPE})
// @interface InvalidTarget {}
~~~

**ElementType** values in a target declaration must not be repeated.

## 12. How do TYPE, TYPE_PARAMETER, and TYPE_USE differ?

These three are easily confused because all three relate to data types.

**TYPE** targets *the declaration of a type*:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@interface ServiceType {}

@ServiceType
class TaskService {}
~~~

**TYPE_PARAMETER** targets *the declaration of a type parameter*, such as `T` in a generic class:

~~~java
@Target(ElementType.TYPE_PARAMETER)
@interface TypeParameterNote {}

class Repository<@TypeParameterNote T> {}
~~~

**TYPE_USE** targets *a position where a type is used*, including a type argument:

~~~java
@Target(ElementType.TYPE_USE)
@interface TypeUseNote {}

class Example {
    java.util.List<@TypeUseNote String> names;
}
~~~

An annotation targeting **TYPE_USE** can apply in many positions that are not class declarations; whereas **TYPE_PARAMETER** explicitly expresses the intent to attach to the generic parameter itself.

### TYPE_USE does not automatically enforce null checks

Example:

~~~java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface RequiredValue {}

class Customer {
    java.util.List<@RequiredValue String> names;
}
~~~

The **@RequiredValue** annotation does not by itself prevent a null element from being added to the list. To enforce such a constraint, the application must have a checker, analysis tool, or runtime code that actually understands the annotation.

Java does not provide a universal built-in annotation that automatically makes every labeled position non-null during execution.

## 13. Annotations used with record components

**ElementType.RECORD_COMPONENT** supports attaching metadata to record components.

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.RECORD_COMPONENT)
@interface FieldLabel {
    String value();
}

record Employee(
        @FieldLabel("employee_id") long id,
        @FieldLabel("full_name") String name
) {}
~~~

Components can be retrieved via reflection:

~~~java
for (var component : Employee.class.getRecordComponents()) {
    FieldLabel label = component.getAnnotation(FieldLabel.class);

    if (label != null) {
        System.out.println(component.getName() + " -> " + label.value());
    }
}
~~~

Output:

~~~text
id -> employee_id
name -> full_name
~~~

Record components have rules governing how certain annotations propagate to automatically generated fields, accessors, or constructor parameters **if the target permits**. Therefore, clearly determine whether the consumer will read the annotation on the **record component**, field, method, or parameter. Do not assume every annotation is present at all of those locations.

In the example, the annotation targets only **RECORD_COMPONENT**, so we read it directly from **RecordComponent**.

## 14. Reading annotations with reflection

For annotations with **RetentionPolicy.RUNTIME**, APIs such as the following can be used:

- **getAnnotation(AnnotationType.class)**: retrieves a matching annotation or **null**.
- **isAnnotationPresent(AnnotationType.class)**: checks presence according to the element's contract.
- **getDeclaredAnnotation(...)**: finds an annotation declared directly on the corresponding element.
- **getAnnotations()** and **getDeclaredAnnotations()**: retrieve annotations according to their respective rules.
- **getAnnotationsByType(...)**: useful when an annotation is repeatable.
- **getAnnotatedType()**, **getAnnotatedReturnType()**, **getAnnotatedParameterTypes()**: access metadata at type-use positions.

These APIs belong to the reflection family, including **java.lang.reflect.AnnotatedElement** and **AnnotatedType**.

### Example: reading a method annotation

~~~java
import java.lang.annotation.*;
import java.lang.reflect.Method;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Permission {
    String value();
}

class DataController {
    @Permission("data:read")
    public void read() {}
}

class ReadAnnotationDemo {
    public static void main(String[] args) throws Exception {
        Method method = DataController.class.getMethod("read");

        Permission permission = method.getAnnotation(Permission.class);

        System.out.println(permission.value()); // data:read
    }
}
~~~

In the example, **getMethod("read")** looks up the corresponding public method; if not found, Java may throw **NoSuchMethodException**. Check **permission != null** if the method is not guaranteed to carry the annotation.

### Declaration annotations and type-use annotations are not necessarily read via the same path

An annotation placed on a method, class, or field itself and an annotation placed on the **used type** may reside in different reflective structures.

Example:

~~~java
import java.lang.annotation.*;
import java.lang.reflect.*;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface CheckedType {}

class Example {
    java.util.List<@CheckedType String> values;
}

class InspectTypeUse {
    public static void main(String[] args) throws Exception {
        Field field = Example.class.getDeclaredField("values");

        AnnotatedParameterizedType annotated =
                (AnnotatedParameterizedType) field.getAnnotatedType();

        AnnotatedType element =
                annotated.getAnnotatedActualTypeArguments()[0];

        System.out.println(
                element.isAnnotationPresent(CheckedType.class)); // true
    }
}
~~~

Here, **@CheckedType** is on the type argument **String**, not a direct annotation on the field **values**. Thus **field.getAnnotatedType()** is used instead of just **field.getAnnotation(CheckedType.class)**.

**RUNTIME retention only makes metadata accessible through the appropriate APIs**; it does not guarantee that an arbitrary reflection method will find an annotation in every position.

## 15. @Documented: including metadata in API documentation

**@Documented** is a meta-annotation indicating that uses of an annotation type should be included in API documentation generated by tools such as Javadoc.

~~~java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Documented
@Target(ElementType.TYPE)
@interface PublicContract {}

@PublicContract
class PublicService {}
~~~

The meaning of **@Documented** pertains to **documentation**. It does not give an annotation RUNTIME retention and does not automatically create logic checks.

If you want an annotation to be both documented and readable via reflection, you must also declare the appropriate retention:

~~~java
import java.lang.annotation.*;

@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface VisibleAtRuntime {}
~~~

Meta-annotations serve distinct purposes, so **@Documented** cannot be used in place of **@Retention** or **@Target**.

## 16. @Inherited: inheriting annotations on classes

**@Inherited** is a meta-annotation allowing certain annotations placed on a **class** to be treated by reflection as inherited from the superclass when querying annotations on a subclass.

~~~java
import java.lang.annotation.*;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Category {
    String value();
}

@Category("service")
class BaseService {}

class ReportService extends BaseService {}
~~~

Reading:

~~~java
Category category = ReportService.class.getAnnotation(Category.class);

System.out.println(category.value()); // service
~~~

**ReportService** does not declare **@Category** directly, yet querying via **getAnnotation(...)** can locate the annotation on the superclass thanks to the **@Inherited** contract.

To check whether it is declared directly:

~~~java
Category direct =
        ReportService.class.getDeclaredAnnotation(Category.class);

System.out.println(direct == null); // true
~~~

### Important limitations

**@Inherited**:

- Applies only to annotation inheritance on **classes**; it does not make annotations on interfaces automatically inherited by implementing classes.
- Does not cause annotations on superclass methods or fields to automatically become annotations on subclass methods or fields.
- Does not replace normal class inheritance relationships.
- Has no runtime lookup effect if the annotation is not retained with an appropriate retention policy.

If a subclass declares an annotation of the same type, the subclass's direct declaration takes precedence in the corresponding lookup.

Therefore, only attach **@Inherited** when metadata semantics truly follow superclass relationships. For contracts that want to aggregate metadata from interfaces or multiple sources, a custom lookup algorithm is required.

## 17. @Repeatable: allowing multiple annotations of the same type

In some cases, an element needs multiple pieces of metadata of the same kind, such as multiple roles or configuration rules.

**@Repeatable** allows the same annotation type to be used multiple times at a single position. The repeatable annotation must specify a **container annotation type** whose **value()** element is an array of the contained annotation.

~~~java
import java.lang.annotation.*;

@Repeatable(Roles.class)
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Role {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Roles {
    Role[] value();
}

@Role("reader")
@Role("writer")
class FileController {}
~~~

Reading:

~~~java
for (Role role : FileController.class.getAnnotationsByType(Role.class)) {
    System.out.println(role.value());
}
~~~

Output:

~~~text
reader
writer
~~~

### Why is there a container annotation?

In the representation of repeatable annotations, Java uses an appropriate container annotation to store multiple occurrences that need to be held together. **getAnnotationsByType(Role.class)** is designed to return annotations of the same type according to repeatable-annotation lookup rules, including inspecting the container.

Do not rely only on **getAnnotation(Role.class)** assuming it always returns all repeated annotations.

### Required constraints

The container must satisfy language requirements, including:

- Having a **value()** element returning an array of the exact contained annotation type.
- Container retention being compatible with the repeatable annotation's retention.
- Container target satisfying compatibility rules with the repeatable annotation's target.
- Related meta-annotations, such as **@Inherited**, also needing to be consistent when designing inherited metadata.

For use with runtime reflection, in the example above both **Role** and **Roles** choose **RUNTIME**. Designing repeatable annotations for a public API should clearly document the semantics when users attach multiple values or when the container is declared explicitly.

## 18. Annotation processors and runtime reflection

Annotations commonly appear in two different architectural styles.

### Compile-time processing

An annotation processor integrated with the compiler can read metadata in source code and assist with validation or code generation. Annotations such as **@Generated** in **javax.annotation.processing** serve to mark source generated by a tool. When metadata is only needed for compilation, SOURCE retention can be sufficient.

Example annotation intended for a checking tool:

~~~java
import java.lang.annotation.*;

@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE)
@interface GenerateAdapter {}

@GenerateAdapter
interface PaymentApi {}
~~~

This snippet **does not automatically generate an adapter class**. A configured and implemented annotation processor is required to read **@GenerateAdapter** and perform the work.

### Runtime processing

A framework can use reflection to read RUNTIME annotations:

~~~java
import java.lang.annotation.*;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Route {
    String value();
}

class Controller {
    @Route("/health")
    public String health() {
        return "OK";
    }
}
~~~

This is only metadata. To function as an HTTP endpoint, a program or framework still has to find methods carrying **@Route**, register routes, and invoke the method according to its protocol.

### Runtime retention does not grant extra reflection access

Keeping an annotation at runtime **does not automatically grant permission** to access private members, cross module boundaries, or bypass access control.

If a program uses the Java Platform Module System (JPMS), reflection capabilities on elements in packages of other modules depend on **exports**, **opens**, and corresponding access rules. Do not treat **@Retention(RUNTIME)** as a way to “unlock” every class.

## 19. Standalone comprehensive example

The following program combines built-in annotations, retention, targets, record components, type-use annotations, repeatable annotations, and reflection. Everything is placed in a single **AnnotationDemo.java** file for easy experimentation.

~~~java
import java.lang.annotation.Documented;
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

public class AnnotationDemo {
    @Documented
    @Retention(RetentionPolicy.RUNTIME)
    @Target({ElementType.TYPE, ElementType.METHOD})
    public @interface Endpoint {
        String path();
        String[] methods() default {"GET"};
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    @Repeatable(Roles.class)
    public @interface Role {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    public @interface Roles {
        Role[] value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    public @interface CheckedType {}

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.RECORD_COMPONENT)
    public @interface DisplayName {
        String value();
    }

    @FunctionalInterface
    public interface Action {
        void execute();
    }

    @Endpoint(path = "/items")
    @Role("reader")
    @Role("writer")
    public static final class ItemApi {
        public List<@CheckedType String> names = List.of("A", "B");

        @Endpoint(path = "/items", methods = {"GET", "POST"})
        public void list() {}

        @Override
        public String toString() {
            return "ItemApi";
        }
    }

    public record Item(@DisplayName("item_id") long id) {}

    public static void main(String[] args) throws Exception {
        Endpoint typeEndpoint =
                ItemApi.class.getAnnotation(Endpoint.class);

        System.out.println(typeEndpoint.path());
        System.out.println(Arrays.toString(typeEndpoint.methods()));

        String[] roles = Arrays.stream(
                        ItemApi.class.getAnnotationsByType(Role.class))
                .map(Role::value)
                .toArray(String[]::new);

        System.out.println(Arrays.toString(roles));

        Method method = ItemApi.class.getDeclaredMethod("list");
        Endpoint methodEndpoint =
                method.getAnnotation(Endpoint.class);

        System.out.println(
                Arrays.toString(methodEndpoint.methods()));

        Field field = ItemApi.class.getDeclaredField("names");
        AnnotatedParameterizedType annotated =
                (AnnotatedParameterizedType) field.getAnnotatedType();

        AnnotatedType stringArgument =
                annotated.getAnnotatedActualTypeArguments()[0];

        System.out.println(
                stringArgument.isAnnotationPresent(CheckedType.class));

        var component = Item.class.getRecordComponents()[0];
        DisplayName displayName =
                component.getAnnotation(DisplayName.class);

        System.out.println(displayName.value());

        Action action = () -> System.out.println("Action executed");
        action.execute();
    }
}
~~~

Output:

~~~text
/items
[GET]
[reader, writer]
[GET, POST]
true
item_id
Action executed
~~~

### Mechanisms demonstrated in the program

1. **@Endpoint** has RUNTIME retention and TYPE/METHOD targets; reflection can read metadata on both the class and the method.
2. **methods() default {"GET"}** makes **@Endpoint(path="/items")** valid without passing a `methods` array.
3. **@Role** is attached twice via **@Repeatable(Roles.class)**; **getAnnotationsByType(...)** retrieves both values.
4. **@CheckedType** is placed on the **String** type argument of **List**. Metadata is read from **AnnotatedParameterizedType**, not as a direct annotation on the field.
5. **@DisplayName** targets RECORD_COMPONENT and is read from **RecordComponent**.
6. **@FunctionalInterface** verifies that **Action** has a SAM contract compatible with a lambda.
7. **@Override** verifies that **toString()** overrides a valid method of **Object**.
8. Despite having many annotations, the application only executes behaviors explicitly written in **main()**. Metadata does not automatically create HTTP APIs, authorization, or validation.

When building a real framework, define policies for when an annotation is absent, when a method is inaccessible via reflection, when multiple matching annotations exist, or when classes are loaded from other modules.

## 20. Common misconceptions and errors

| Situation | Cause | Resolution |
|---|---|---|
| **getAnnotation(...)** returns null despite annotation in source | Annotation uses SOURCE/CLASS retention or wrong element is queried | Set RUNTIME if reflection is genuinely needed; check the right reflective target |
| Annotation cannot be placed on a method | **@Target** lacks METHOD | Adjust target to match the design contract |
| Annotation placed on field is not found on type argument | FIELD and TYPE_USE are different locations | Use TYPE_USE target and read via **AnnotatedType** APIs |
| Marked **@Required** yet null can still be passed | Custom annotation has no built-in checking logic | Implement an actual validator or input check |
| **@Override** reports an error | Signature does not match or method cannot be overridden | Fix signature and review inheritance rules |
| **@FunctionalInterface** reports an error | Interface does not meet single abstract method condition | Check independent abstract methods |
| **@SuppressWarnings** does not prevent ClassCastException | Suppressing a warning does not fix type errors | Eliminate dangerous unchecked operations |
| Using **@SafeVarargs** to hide heap-pollution operations | Annotation is only an assertion, not a safety proof | Audit varargs array usage and preserve type safety |
| Forgetting to declare **@Retention** | Default is CLASS, not RUNTIME | Declare RUNTIME when reflection is required |
| Using **@Documented** expecting reflection to read it | @Documented controls doc generation, not retention | Declare appropriate @Retention |
| Expecting interface annotations to appear on implementing classes | @Inherited does not apply to interfaces that way | Query interfaces explicitly if contract requires |
| Expecting superclass method annotations to be “inherited” on override | @Inherited only has rules for class annotations | Implement a hierarchy traversal algorithm for methods |
| Using **getAnnotation(...)** on repeatable annotations and missing values | @Repeatable container not unpacked | Use **getAnnotationsByType(...)** |
| Using framework annotations without configuring processor/runtime | Annotations have no automatic effect | Install and configure the metadata consumer |
| Framework cannot read private members | Access/JPMS limits do not depend on retention | Design reflection APIs and module configuration properly |

## 21. Annotation design and usage checklist

Before defining a new annotation or exposing an annotation in a public API, verify:

- Does the annotation serve the compiler, bytecode tools, or runtime code?
- Is **RetentionPolicy.SOURCE**, **CLASS**, or **RUNTIME** chosen appropriately for the purpose?
- Are you implicitly relying on default CLASS retention while needing reflection?
- Is **@Target** declared for the exact supported locations, including TYPE_USE, TYPE_PARAMETER, or RECORD_COMPONENT if needed?
- Do annotation elements use data types permitted by Java?
- Are required elements and default values clear to callers?
- Is metadata being confused with validation or automatic behavior?
- If API documentation is needed, should **@Documented** be used?
- If metadata inheritance is desired, do the limits of **@Inherited** fit?
- If annotations can repeat, does the **@Repeatable** container have matching target, retention, and `value` method?
- If using runtime reflection, are you reading declaration annotations or type-use annotations correctly?
- With Java modules, are consumers ensured the necessary access permissions?
- Are **@Override** and **@FunctionalInterface** used so the compiler catches contract errors?
- Are **@SuppressWarnings** and **@SafeVarargs** avoided when merely masking warnings?
- Are you avoiding creating new annotations when a clear data type, interface, or method already expresses the requirement?

## Conclusion

**Built-in annotations** such as **@Override**, **@Deprecated**, **@SuppressWarnings**, **@SafeVarargs**, and **@FunctionalInterface** provide contracts with the compiler and Java tools. For custom annotations, **@Retention** determines how long metadata is kept; **@Target** determines valid placement sites. Other meta-annotations such as **@Documented**, **@Inherited**, and **@Repeatable** add rules for documentation, class-hierarchy metadata lookup, and repeated annotations.

In Java 27, design annotations around **the person or tool that will consume the metadata**, not merely around the **@Name** syntax. RUNTIME retention does not automatically perform validation, TYPE_USE does not automatically guarantee non-nullness, and @Inherited does not turn every inheritance relationship into an automatic metadata propagation system. By clearly separating **declaration, retention, retrieval, and interpretation** of annotations, APIs become easier to understand, less dependent on implicit assumptions, and easier to maintain.
