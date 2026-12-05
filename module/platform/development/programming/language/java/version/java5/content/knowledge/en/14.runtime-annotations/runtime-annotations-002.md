# Reading Annotations on Classes, Methods, Constructors, and Fields

Annotations are **metadata** attached to Java declarations. Some annotations only have meaning at compile time or for code analysis tools; others are retained when the program runs so frameworks or applications can read and process them. The mechanism for reading annotations at runtime is primarily based on **reflection** in `java.lang.reflect` and the `java.lang.reflect.AnnotatedElement` interface.

In the **Runtime Annotations** chapter of the `JAVA_VERSION_JAVA5` module, this lesson explains how to retrieve annotations from **classes (`Class`), methods (`Method`), constructors (`Constructor`), and fields (`Field`)**, read annotation values, and distinguish directly declared annotations from annotations that may be inherited. This foundation appeared in Java 5 and **remains essential in modern Java**, especially when building libraries, handler registries, configuration checks, or reading metadata for internal tools.

## 1. Prerequisite: `@Retention(RUNTIME)`

To read an annotation via reflection at runtime, that annotation type must declare **`@Retention(RetentionPolicy.RUNTIME)`**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target({
    ElementType.TYPE,
    ElementType.METHOD,
    ElementType.CONSTRUCTOR,
    ElementType.FIELD
})
public @interface ApiInfo {
    String value();
    int version() default 1;
}
```

Here:

- `@interface ApiInfo` defines an **annotation type** with a required `value()` element and a `version()` element with a default value of `1`.
- `@Retention(RUNTIME)` instructs the compiler to keep the metadata in the class file and make it available through reflection APIs at runtime.
- `@Target` allows placing `@ApiInfo` on classes, methods, constructors, and fields. Wherever an annotation is intended to be used, the corresponding `ElementType` must be included in its declaration.
- `@ApiInfo("...")` is shorthand equivalent to `@ApiInfo(value = "...")` when only supplying the element named `value`.

The three different retention policies:

| Retention | After compilation | Read annotation via reflection at runtime |
| --- | --- | --- |
| `SOURCE` | Not retained in the class file | No |
| `CLASS` | May remain in the class file | Not through standard annotation reflection |
| `RUNTIME` | Retained in the class file | Yes |

If `@Retention` is not declared, the default value is **`RetentionPolicy.CLASS`**. Therefore, **simply writing an annotation on a method is not enough** to read it at runtime. `@Documented` only concerns API documentation, and `@Inherited` concerns certain cases of class annotation inheritance; neither **replaces** `@Retention(RUNTIME)`.

## 2. Overview of the required reflection APIs

`Class<?>`, `Method`, `Constructor<?>`, and `Field` all implement the **`AnnotatedElement`** interface, so they all support a unified group of annotation-reading methods.

| API on `AnnotatedElement` | Meaning |
| --- | --- |
| `getAnnotation(MyAnnotation.class)` | Retrieves the annotation of the requested type; returns `null` if no annotation is present per API rules |
| `getDeclaredAnnotation(MyAnnotation.class)` | Retrieves the annotation **directly declared** on the element; returns `null` if absent |
| `isAnnotationPresent(MyAnnotation.class)` | Checks whether an annotation of that type is present |
| `getAnnotations()` | Retrieves annotations present on the element |
| `getDeclaredAnnotations()` | Retrieves annotations directly declared on the element |
| `getAnnotationsByType(MyAnnotation.class)` | Retrieves annotations by type, handling repeatable (`@Repeatable`) annotations as well |
| `getDeclaredAnnotationsByType(MyAnnotation.class)` | Similar, but considers directly declared annotations |

The `Declared` APIs help distinguish annotations **actually declared on the current element** from annotations that may be considered present due to class inheritance rules. The methods `getDeclaredAnnotation`, `getAnnotationsByType`, and `getDeclaredAnnotationsByType` were added in Java 8 and continue to be used in modern Java.

Important point: the `@Inherited` mechanism only applies to **class annotations** when queried through the relevant APIs; it does not automatically copy method or field annotations from a superclass down to a subclass.

## 3. Complete example: reading annotations on four element kinds

The example below contains **a single standalone Java file**. The `ApiInfo` annotation type is nested inside the demo class for easy practice. A business class `PaymentService` is annotated in four locations, and the program reads them back via reflection.

**File `RuntimeAnnotationDemo.java`:**

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedElement;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;

public class RuntimeAnnotationDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target({
        ElementType.TYPE,
        ElementType.METHOD,
        ElementType.CONSTRUCTOR,
        ElementType.FIELD
    })
    public @interface ApiInfo {
        String value();
        int version() default 1;
    }

    @ApiInfo("Dịch vụ thanh toán")
    static class PaymentService {
        @ApiInfo("Mã kho lưu trữ")
        private final String repositoryId;

        @ApiInfo(value = "Khởi tạo dịch vụ", version = 2)
        public PaymentService(String repositoryId) {
            this.repositoryId = repositoryId;
        }

        @ApiInfo("Xử lý thanh toán")
        public String process(long amount) {
            return repositoryId + ": " + amount;
        }
    }

    private static void printInfo(
            String label, AnnotatedElement element) {
        ApiInfo info = element.getAnnotation(ApiInfo.class);

        if (info == null) {
            System.out.println(label + ": không có @ApiInfo");
        } else {
            System.out.println(label + ": " + info.value()
                + " (v" + info.version() + ")");
        }
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        Class<PaymentService> type = PaymentService.class;

        Constructor<PaymentService> constructor =
            type.getDeclaredConstructor(String.class);

        Field field = type.getDeclaredField("repositoryId");

        Method method =
            type.getDeclaredMethod("process", long.class);

        printInfo("Lớp", type);
        printInfo("Hàm tạo", constructor);
        printInfo("Trường", field);
        printInfo("Phương thức", method);
    }
}
```

**Output:**

```text
Lớp: Dịch vụ thanh toán (v1)
Hàm tạo: Khởi tạo dịch vụ (v2)
Trường: Mã kho lưu trữ (v1)
Phương thức: Xử lý thanh toán (v1)
```

Points to observe:

1. `PaymentService.class` returns a `Class<PaymentService>` object used to query the class's metadata.
2. `getDeclaredConstructor(String.class)` finds the constructor with **exactly one `String` parameter**.
3. `getDeclaredField("repositoryId")` finds the field by name, even when the field is `private`.
4. `getDeclaredMethod("process", long.class)` finds the `process` method with a **`long` parameter**, not `Long`.
5. `printInfo` accepts `AnnotatedElement`, so the same API works for all four element kinds.
6. `info.value()` and `info.version()` read the annotation elements. The `version` value is explicitly declared on the constructor; the other locations use the default value `1`.

Reading an annotation on a `private` field using `getDeclaredField` followed by `getAnnotation` **does not require `setAccessible(true)`**. Those two calls read declaration metadata, not the field's content in an object. Accessing the **value** of a private field via reflection is a separate operation and may be subject to Java access restrictions as well as the module system.

## 4. Reading annotations on a class (`Class`)

Once you have the class type:

```java
Class<?> type = RuntimeAnnotationDemo.PaymentService.class;

RuntimeAnnotationDemo.ApiInfo info =
    type.getAnnotation(RuntimeAnnotationDemo.ApiInfo.class);

if (info != null) {
    System.out.println(info.value()); // Dịch vụ thanh toán
}
```

`Class<?>` represents **a loaded Java type** and allows reading annotations on the type declaration. Besides using a literal `SomeClass.class`, a framework can receive a `Class<?>` from a registration mechanism or from an existing object via `object.getClass()`.

Common operations:

```java
boolean annotated = type.isAnnotationPresent(
    RuntimeAnnotationDemo.ApiInfo.class
);

java.lang.annotation.Annotation[] annotations =
    type.getDeclaredAnnotations();
```

`isAnnotationPresent` is suitable when you only need to know whether metadata exists. `getAnnotation` is suitable when you also need to read configuration values. `getDeclaredAnnotations()` returns an array of directly declared annotations, which may be empty if there are none; do not rely on the **array element order** to dictate business logic.

### Direct declaration vs. inheritance on classes

For an annotation type marked with `@Inherited`, calling `getAnnotation` on a subclass can return the annotation declared on the superclass:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Category {
    String value();
}

@Category("business")
class BaseService {
}

class OrderService extends BaseService {
}

class InheritanceDemo {
    public static void main(String[] args) {
        Category inherited =
            OrderService.class.getAnnotation(Category.class);
        Category declared =
            OrderService.class.getDeclaredAnnotation(Category.class);

        System.out.println(inherited.value()); // business
        System.out.println(declared);          // null
    }
}
```

`getAnnotation` sees `@Category` present through inheritance; `getDeclaredAnnotation` only looks on `OrderService` itself, so it returns `null`. `@Inherited` applies to **class inheritance**, does not automatically apply to interfaces implemented by a class, and does not inherit annotations on fields, constructors, or overriding methods.

## 5. Reading annotations on a method (`Method`)

A `Method` object represents a specific method declaration:

```java
Method method = RuntimeAnnotationDemo.PaymentService.class
    .getDeclaredMethod("process", long.class);

RuntimeAnnotationDemo.ApiInfo annotation =
    method.getAnnotation(RuntimeAnnotationDemo.ApiInfo.class);

System.out.println(annotation.value()); // Xử lý thanh toán
```

When retrieving a `Method` by name, you must provide **the parameter types in the exact order**:

| Call | What is found |
| --- | --- |
| `getDeclaredMethod("run")` | Method named `run` with no parameters, declared directly on the class |
| `getDeclaredMethod("process", long.class)` | Method `process(long)` declared directly on the class |
| `getMethod("process", long.class)` | **Public** method with that signature, including inherited public methods |
| `getDeclaredMethods()` | Array of methods declared in the class, including private ones; not limited to annotated methods |
| `getMethods()` | Array of public methods of the class, including inherited public methods |

`getDeclaredMethod` does not automatically look in the superclass if the method is not redeclared in the current class. `getMethod` can find inherited public methods. Therefore, you need to know **whether you want to scan the metadata of the current class or the entire public API visible from that class**.

Example of scanning annotated methods:

```java
for (Method candidate
        : RuntimeAnnotationDemo.PaymentService.class
            .getDeclaredMethods()) {
    RuntimeAnnotationDemo.ApiInfo info =
        candidate.getDeclaredAnnotation(
            RuntimeAnnotationDemo.ApiInfo.class
        );

    if (info != null) {
        System.out.println(candidate.getName() + ": " + info.value());
    }
}
```

**Note on overriding:** if a subclass overrides a method from a superclass without reattaching the annotation, the `Method` object of the overriding method **does not automatically inherit** the superclass method's annotation. When using a framework that has rules for searching annotations across a method hierarchy, that is **additional framework logic**, not something `@Inherited` does by default for `Method`.

## 6. Reading annotations on a constructor (`Constructor`)

Constructors do not have names like regular methods in the reflection API. We use:

```java
Constructor<RuntimeAnnotationDemo.PaymentService> constructor =
    RuntimeAnnotationDemo.PaymentService.class
        .getDeclaredConstructor(String.class);

RuntimeAnnotationDemo.ApiInfo info =
    constructor.getAnnotation(RuntimeAnnotationDemo.ApiInfo.class);

System.out.println(info.version()); // 2
```

Related methods:

| API | Scope |
| --- | --- |
| `getDeclaredConstructor(parameterTypes...)` | Finds a constructor declared in the class, without restricting to public |
| `getConstructor(parameterTypes...)` | Only finds public constructors |
| `getDeclaredConstructors()` | All constructors declared in the class |
| `getConstructors()` | Public constructors of the class |

Constructors are **not inherited** when a subclass extends a superclass. Therefore, there is no situation where a constructor automatically receives the annotation of a superclass constructor.

For example, business code might attach `@Inject` or a configuration annotation to a constructor to describe how to construct the object. However, **an annotation by itself does not perform dependency injection**. The framework must actively find the constructor, inspect the annotation, and decide how to instantiate the object.

To **only read annotations**, there is no need to call `newInstance(...)` or change the constructor's access permissions.

## 7. Reading annotations on a field (`Field`)

Similar to methods and constructors:

```java
Field field = RuntimeAnnotationDemo.PaymentService.class
    .getDeclaredField("repositoryId");

RuntimeAnnotationDemo.ApiInfo info =
    field.getAnnotation(RuntimeAnnotationDemo.ApiInfo.class);

System.out.println(info.value()); // Mã kho lưu trữ
```

Field-selection APIs:

| API | Scope |
| --- | --- |
| `getDeclaredField("fieldName")` | Directly declared field, including private |
| `getField("fieldName")` | Public field, including inherited public fields |
| `getDeclaredFields()` | All fields declared in the class |
| `getFields()` | Public fields visible through the class, including inherited public members |

Example of scanning fields with metadata:

```java
for (Field candidate
        : RuntimeAnnotationDemo.PaymentService.class
            .getDeclaredFields()) {
    if (candidate.isAnnotationPresent(
            RuntimeAnnotationDemo.ApiInfo.class)) {
        System.out.println(candidate.getName());
    }
}
```

Points to distinguish:

- `Field#getAnnotation(...)` reads metadata on the **field declaration**.
- `Field#get(instance)` reads the **field value** of an object and is subject to separate access checks.
- `getDeclaredFields()` only iterates over fields declared in the current class; to inspect fields declared in superclasses, you must intentionally traverse the hierarchy.
- Avoid calling `setAccessible(true)` merely to read annotations. In modern Java, encapsulation enforced by the module system can block attempts to force access to private fields.

If a framework's annotation is used to configure data mapping or validation, explicitly handle missing fields, wrong types, absent annotations, or invalid configuration values instead of assuming every field is already annotated.

## 8. Comparing `getAnnotation`, `getDeclaredAnnotation`, and related APIs

Consider any `AnnotatedElement`:

```java
import java.lang.reflect.AnnotatedElement;

static void inspect(AnnotatedElement element) {
    for (java.lang.annotation.Annotation annotation
            : element.getDeclaredAnnotations()) {
        System.out.println(annotation.annotationType().getName());
    }
}
```

For **non-class elements**, the difference between "present" and "directly declared" generally does not come from class-level inheritance like `@Inherited`. However, with `Class<?>`, this distinction can determine whether superclass annotations are retrieved.

| Need | Start with |
| --- | --- |
| Only check for a marker annotation | `isAnnotationPresent(Marker.class)` |
| Read a specific annotation | `getAnnotation(Config.class)` |
| Only accept annotations attached directly on the class | `getDeclaredAnnotation(Config.class)` |
| Scan all annotations declared on the element | `getDeclaredAnnotations()` |
| Support repeatable annotations | `getAnnotationsByType(Flag.class)` |

### Repeatable annotations (`@Repeatable`)

Since Java 8, an annotation can be marked `@Repeatable` to attach multiple times to the same element when a proper container annotation is declared. If designing metadata that way, prefer the API:

```java
MyTag[] tags = method.getAnnotationsByType(MyTag.class);
```

In this illustrative line, `MyTag` must be a valid repeatable annotation type already defined in the project. Unlike `getAnnotation(MyTag.class)`, `getAnnotationsByType` can retrieve multiple annotation values held inside the container and has its own inheritance rules when applied to classes. Do not rely on a single `getAnnotation` call to retrieve all repeatable annotations.

### Annotations on parameters and type-use locations

Beyond the four main locations in this lesson, Java also supports annotations on **parameters** and **type uses**. They have dedicated APIs: `Executable#getParameterAnnotations()` or `Parameter#getAnnotations()` for parameters, and `AnnotatedType` subtypes for type-use annotations. If an annotation is placed with `@Target(TYPE_USE)`, do not assume `Field#getAnnotation` or `Method#getAnnotation` will expose every annotation within the type structure.

## 9. Application: reading metadata to register handlers

A common usage pattern is registering methods marked with a custom annotation. Instead of writing many conditional branches by method name, the system can scan metadata and build a configuration table.

**Marker annotation:**

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Handles {
    String value();
}
```

**Class containing handlers:**

```java
class EventHandlers {
    @Handles("order.created")
    public void onOrderCreated(String payload) {
        System.out.println(payload);
    }

    @Handles("order.cancelled")
    public void onOrderCancelled(String payload) {
        System.out.println(payload);
    }

    public void helper() {
        // Không được đăng ký vì không gắn @Handles.
    }
}
```

**Scanning and validating metadata:**

```java
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.HashMap;
import java.util.Map;

public class HandlerRegistryDemo {
    public static void main(String[] args) {
        Map<String, Method> registry = new HashMap<>();

        for (Method method : EventHandlers.class.getDeclaredMethods()) {
            Handles handles = method.getDeclaredAnnotation(Handles.class);
            if (handles == null) {
                continue;
            }
            if (!Modifier.isPublic(method.getModifiers())
                    || method.getParameterCount() != 1
                    || method.getParameterTypes()[0] != String.class
                    || method.getReturnType() != void.class) {
                throw new IllegalArgumentException(
                    "Sai chữ ký handler: " + method.getName()
                );
            }
            if (registry.putIfAbsent(handles.value(), method) != null) {
                throw new IllegalArgumentException(
                    "Trùng loại sự kiện: " + handles.value()
                );
            }
        }

        System.out.println(registry.keySet());
    }
}
```

The example shows that reflection helps build a **lookup table from metadata**, but the annotation only supplies data. To execute a handler, the application still has to manage the target instance, method invocation, error handling, and security rules. Here only the registration step is performed to focus on **reading annotations**, without invoking methods via reflection.

In real systems, limit scanning scope to explicitly registered classes, validate signatures, and handle duplicate keys. There is no need to scan the entire classpath on every event. Scan results can be stored in a read-only registry after initialization to avoid repeating reflection overhead.

## 10. Common errors and how to fix them

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `getAnnotation(...)` returns `null` even though source has annotation | Annotation uses `SOURCE`, `CLASS`, or omits `@Retention` | Declare `@Retention(RUNTIME)` if runtime reflection is needed |
| `NoSuchMethodException` when finding overload | Wrong parameter name or types, confusing `int` with `Integer` | Pass exact parameter types in exact order |
| `NoSuchFieldException` | Wrong field name or using `getField` for a private field | Use `getDeclaredField` and verify the name |
| Cannot find method on subclass | Using `getDeclaredMethod` while the method is only declared on superclass | Choose `getMethod` when inherited public methods are needed |
| Annotation not seen on overriding method | `@Inherited` only applies to classes | Reattach the annotation or write custom hierarchy traversal logic |
| Constructor annotation not seen on subclass | Constructors are not inherited | Read constructors of each individual class |
| Accessing private field causes access error | Confusing reading annotations with reading field values | Only use `getDeclaredField` and `getAnnotation` to read metadata |
| Scanning produces inconsistent order | Relying on order of `getDeclaredMethods()` or `getDeclaredFields()` | Do not depend on order; sort explicitly if needed |
| Annotation name matches, but metadata is wrong | Not validating values or duplicate identifiers | Validate configuration when building the registry |
| A repeatable annotation is missed | Only calling `getAnnotation` | Use `getAnnotationsByType` |

### Do not treat annotations as an automatic execution mechanism

Marking `@Handles("order.created")` does not automatically cause the method to be called. Similarly, marking a permission-checking annotation does not mean the system has **enforced access control**. Runtime annotations only have business effect when code or a framework reads them and applies the proper rules.

### Do not assume everything reflected is accessible

Reflection allows looking up metadata of many non-public members, but **being able to look up metadata does not mean being permitted to invoke private methods or access private data**. When using the Java Platform Module System (JPMS), unopened packages can block deep reflective access. Runtime metadata designs should avoid requiring `setAccessible(true)` when unnecessary.

## 11. Practice exercise: predict the output

Given the following annotation and types:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@interface Flag {
    String value();
}

@Flag("base-type")
class Parent {
    @Flag("base-method")
    public void run() {
    }
}

class Child extends Parent {
    @Override
    public void run() {
    }
}
```

Queries:

```java
Flag a = Child.class.getAnnotation(Flag.class);
Flag b = Child.class.getDeclaredAnnotation(Flag.class);
Flag c = Child.class.getDeclaredMethod("run")
    .getAnnotation(Flag.class);
Flag d = Parent.class.getDeclaredMethod("run")
    .getAnnotation(Flag.class);
```

**Answers:**

1. `a.value()` is `"base-type"`: `@Inherited` allows finding the annotation on the superclass when querying the `Child` class.
2. `b` is `null`: `Child` does not directly declare `@Flag`.
3. `c` is `null`: `Child.run()` is an overriding method without `@Flag`, and method annotations are not inherited by default.
4. `d.value()` is `"base-method"`: the annotation is directly declared on `Parent.run()`.

**Extension exercise:** adding a constructor with `@Flag` will not compile because `@Target` does not currently include `ElementType.CONSTRUCTOR`. To support constructors, add the appropriate target to the `@Flag` declaration, then retrieve the constructor via `getDeclaredConstructor(...)` to read the annotation.

## 12. Rules for application in modern Java

1. Use `@Retention(RUNTIME)` for annotations that must be read by reflection, and `@Target` to restrict to the exact element kinds.
2. Retrieve `Class`, `Method`, `Constructor`, or `Field` objects with the appropriate API; specify **the exact name and parameter types** when looking up methods/constructors.
3. Reuse `AnnotatedElement` when a common annotation-reading API is needed across multiple element kinds.
4. Distinguish `getAnnotation` and `getDeclaredAnnotation`, especially on classes with `@Inherited` annotations; do not assume annotations on methods/fields/constructors are inherited.
5. Do not call `setAccessible(true)` just to read metadata. Accessing private data or invoking private members is a separate concern subject to access and module limits.
6. When building tools or frameworks, validate signatures, data types, and duplicate metadata; limit scanning scope and build registries at initialization instead of scanning continuously.
7. Remember that annotations only describe information: **the code processing the annotations** determines application behavior.

The ability to read runtime annotations bridges **declarative metadata** and **metadata-driven processing logic**. Understanding the scope of `Class`, `Method`, `Constructor`, and `Field` helps build Java tools that are testable, clear, and well-suited to modern application development.
