# Reading Annotations on Method Parameters

## 1. Context and goals

Annotations were introduced in Java 5 to describe metadata directly in source code. One use case that remains very useful in modern Java is attaching metadata to **individual method parameters**, such as marking a required parameter, bounding a numeric value, describing an input field name, or specifying conversion rules. Libraries and frameworks can use reflection to read that metadata at runtime.

For example, a method with two parameters:

```java
void register(@Required String username, @Range(min = 1, max = 20) int quantity) {
    // Xử lý đăng ký
}
```

Here, `@Required` is attached to the `username` parameter; `@Range` is attached to the `quantity` parameter. Attaching annotations **does not automatically validate** empty strings or out-of-range numbers. The program must actively read the annotations and apply the appropriate rules.

After this lesson, you will be able to:

- Define parameter annotations using `@Target(ElementType.PARAMETER)` and retain them at runtime using `@Retention(RetentionPolicy.RUNTIME)`.
- Use `Method.getParameterAnnotations()` to read metadata by **parameter position**, even when parameter names are not present in bytecode.
- Use `Method.getParameters()` and `Parameter.getAnnotation(...)` for convenient access with the modern Java API.
- Distinguish annotations on a **parameter declaration** from annotations on a **parameter's type** (`TYPE_USE`).
- Avoid common pitfalls regarding retention, overloads, parameter names, inherited methods, and reading metadata from untrusted data.

## 2. Conditions for reading annotations via reflection

Two meta-annotations to pay attention to:

| Declaration | Role |
| --- | --- |
| `@Target(ElementType.PARAMETER)` | Allows attaching the annotation to a **parameter declaration** of a method or constructor. |
| `@Retention(RetentionPolicy.RUNTIME)` | Retains the annotation so reflection APIs can query it at runtime. |

Example creating two annotation types:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
@interface Required {
    String message() default "Giá trị bắt buộc";
}

@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
@interface Range {
    int min();
    int max();
}
```

`Required.message()` has a default value; `Range.min()` and `Range.max()` must be supplied when used. These are **annotation elements**, not regular business methods.

If `@Retention` is not declared, the default policy is `CLASS`. The annotation may still exist in the class file for certain tools, but **is not returned via standard runtime reflection**. `SOURCE` only serves the source stage; `RUNTIME` is the required choice for this lesson.

`PARAMETER` scope differs from `METHOD`:

```java
@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
@interface Audited {}

class AccountService {
    @Audited // Annotation của phương thức
    void update(@Required String accountId) { // Annotation của tham số
    }
}
```

`@Audited` is read from the `Method` object; `@Required` must be read from the **parameter of the Method**. The two locations have separate contracts and reflection APIs.

## 3. Complete example: reading annotations of each parameter

Place the entire code below in the file `RuntimeParameterAnnotationsDemo.java`. The example uses annotation syntax available since Java 5 and uses the `Parameter` API available since Java 8, which is still supported in modern Java.

```java
import java.lang.annotation.Annotation;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;

public class RuntimeParameterAnnotationsDemo {

    @Target(ElementType.PARAMETER)
    @Retention(RetentionPolicy.RUNTIME)
    public @interface Required {
        String message() default "Bắt buộc";
    }

    @Target(ElementType.PARAMETER)
    @Retention(RetentionPolicy.RUNTIME)
    public @interface Range {
        int min();
        int max();
    }

    static final class OrderService {
        public void create(
                @Required(message = "Thiếu mã khách hàng") String customerId,
                @Range(min = 1, max = 100) int quantity,
                String traceId
        ) {
            // Minh họa khai báo; không xử lý nghiệp vụ ở đây.
        }
    }

    public static void main(String[] args) throws NoSuchMethodException {
        Method method = OrderService.class.getDeclaredMethod(
                "create", String.class, int.class, String.class);

        Annotation[][] annotations = method.getParameterAnnotations();
        Parameter[] parameters = method.getParameters();

        for (int i = 0; i < parameters.length; i++) {
            Parameter parameter = parameters[i];

            String displayName = parameter.isNamePresent()
                    ? parameter.getName()
                    : "parameter #" + i;
            System.out.println(i + ": " + displayName);

            for (Annotation annotation : annotations[i]) {
                if (annotation instanceof Required) {
                    Required required = (Required) annotation;
                    System.out.println("  Required: " + required.message());
                }
                if (annotation instanceof Range) {
                    Range range = (Range) annotation;
                    System.out.println(
                            "  Range: " + range.min() + ".." + range.max());
                }
            }
        }
    }
}
```

When compiled with the option to preserve parameter names, you can see output equivalent to:

```text
0: customerId
  Required: Thiếu mã khách hàng
1: quantity
  Range: 1..100
2: traceId
```

If parameter names are not preserved during compilation, the example still reads **the exact annotations and values**; only the displayed names are replaced with `parameter #0`, `parameter #1`, `parameter #2` thanks to the `isNamePresent()` branch.

Points to note:

1. `getDeclaredMethod("create", String.class, int.class, String.class)` identifies the exact method by **name and parameter type order**.
2. `getParameterAnnotations()` returns a **two-dimensional array**: the outer dimension follows parameter position, and the inner dimension contains annotations present on that parameter.
3. The `traceId` parameter has no annotations, so `annotations[2]` is an empty array, **not `null`**.
4. Annotations hold metadata; the loop above is the application code deciding how to interpret that metadata.

## 4. Reading with `Method.getParameterAnnotations()`

This is the approach available since Java 5. Method declaration:

```java
public Annotation[][] getParameterAnnotations()
```

Its structure can be visualized as follows:

```text
method: create(customerId, quantity, traceId)
                       |
                       v
             getParameterAnnotations()
                       |
              Annotation[][]
              ├── [0] -> [@Required(...)]
              ├── [1] -> [@Range(min=1, max=100)]
              └── [2] -> []
```

To look only for a specific annotation, you can iterate and match by annotation class instead of relying on the order of annotations in the array:

```java
import java.lang.annotation.Annotation;
import java.lang.reflect.Method;

// Biến method là java.lang.reflect.Method, đã lấy bằng getDeclaredMethod.
Annotation[][] all = method.getParameterAnnotations();
for (int parameterIndex = 0; parameterIndex < all.length; parameterIndex++) {
    for (Annotation annotation : all[parameterIndex]) {
        if (annotation.annotationType() == Required.class) {
            Required required = (Required) annotation;
            System.out.println(parameterIndex + " -> " + required.message());
        }
    }
}
```

The code above assumes `Required` is an annotation type defined within program scope. If `Required` is nested inside `RuntimeParameterAnnotationsDemo`, then when referencing it from an outside class you must write `RuntimeParameterAnnotationsDemo.Required.class` or import the corresponding type.

### When is the 2D array useful?

- When building a tool compatible with the Java 5 reflection API.
- When analyzing **all annotations across all parameters**, even when annotation types are not known in advance.
- When mapping metadata by **parameter position**, avoiding reliance on parameter names that might not be stored in the class file.

For regular methods, the index of the annotation array matches the parameter order reported by reflection. When handling constructors, compiler-generated methods, or implicit parameters as well, you should check information about **synthetic/implicit parameters**; do not assume every element in the reflection list has an explicit parameter name written in source code.

## 5. Modern reading with `java.lang.reflect.Parameter`

Since Java 8, `Method.getParameters()` returns `Parameter[]`. Each `Parameter` implements `AnnotatedElement` and provides operations such as:

| API | Result |
| --- | --- |
| `parameter.getAnnotations()` | Array of annotations on the parameter declaration; empty array if none. |
| `parameter.getAnnotation(Required.class)` | A `Required` instance if present, otherwise `null`. |
| `parameter.isAnnotationPresent(Required.class)` | `true` or `false` depending on whether the annotation is present. |
| `parameter.getAnnotationsByType(Tag.class)` | Array of `Tag` annotations; handles `@Repeatable` types. |
| `parameter.getType()` | Raw parameter type as `Class<?>`. |
| `parameter.getParameterizedType()` | Declared type information, which may include generics. |
| `parameter.getName()` | Name provided by reflection; check `isNamePresent()` before treating it as the source name. |
| `parameter.isNamePresent()` | Indicates whether the class file contains parameter name metadata. |

Example reading directly by type:

```java
Method method = OrderService.class.getDeclaredMethod(
        "create", String.class, int.class, String.class);

Parameter[] parameters = method.getParameters();
Required required = parameters[0].getAnnotation(Required.class);
Range range = parameters[1].getAnnotation(Range.class);
Required noRequired = parameters[2].getAnnotation(Required.class);

System.out.println(required.message()); // Thiếu mã khách hàng
System.out.println(range.max());         // 100
System.out.println(noRequired == null);  // true
```

Here, `OrderService`, `Required`, and `Range` are the types declared in the Section 3 example; outside the enclosing demo class, use the appropriate type names.

If you only need to query one annotation type on a single parameter, `getAnnotation(AnnotationType.class)` is usually cleaner than iterating through the entire `Annotation[][]`. Conversely, if building a general-purpose metadata scanner, iterating over `getAnnotations()` or `getParameterAnnotations()` is more convenient.

## 6. Parameter names and the `-parameters` option

**Reading annotations does not require keeping parameter names in the class file.** However, if the program wants to print or map by actual names `customerId`, `quantity`, `traceId`, it should be compiled with:

```bash
javac -parameters RuntimeParameterAnnotationsDemo.java
java RuntimeParameterAnnotationsDemo
```

With `-parameters`, parameter names are stored in the `MethodParameters` attribute in the class file and can be verified by `Parameter.isNamePresent()`. Without name metadata, `getName()` may return a synthesized name like `arg0`, which is not guaranteed to match the name written in source code.

Do not use synthesized names from `getName()` as API keys, JSON field names, or external application data contracts. When stable meaningful names are required, declare them explicitly as an annotation element, such as `@FieldName("customer_id")`, instead of depending on compiler settings.

## 7. Distinguishing parameter annotations from *parameter type* annotations

Since Java 8, `ElementType.TYPE_USE` allows attaching annotations to **type-use locations**. This is a different concept from `ElementType.PARAMETER`, which marks the **parameter declaration** itself.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Method;

public class ParameterTypeUseDemo {
    @Target(ElementType.TYPE_USE)
    @Retention(RetentionPolicy.RUNTIME)
    @interface NonEmptyType {}

    static void print(@NonEmptyType String message) {}

    public static void main(String[] args) throws NoSuchMethodException {
        Method method = ParameterTypeUseDemo.class.getDeclaredMethod(
                "print", String.class);
        AnnotatedType type = method.getAnnotatedParameterTypes()[0];

        System.out.println(
                type.isAnnotationPresent(NonEmptyType.class)); // true
    }
}
```

In this example, `@NonEmptyType` is declared **only for `TYPE_USE`**, so `getAnnotatedParameterTypes()` must be used to read metadata on the `String` type. Do not assume that `getParameterAnnotations()` returns annotations on type-use locations.

| Want to read | Annotation example | Appropriate API |
| --- | --- | --- |
| Metadata about a **parameter declaration** | `@Required String id` with `@Target(PARAMETER)` | `Parameter.getAnnotation(...)` or `Method.getParameterAnnotations()`. |
| Metadata about a **used type** | `@NonEmptyType String id` with `@Target(TYPE_USE)` | `Method.getAnnotatedParameterTypes()`, then inspect `AnnotatedType`. |

An annotation can be declared for multiple `ElementType` targets if the design requires it, but that does not make the two API groups above equivalent. This is an important distinction when integrating type-checking libraries or static analysis tools.

## 8. Practical considerations when using reflection

### 8.1. Selecting the right method overload

`Class.getDeclaredMethod(name, parameterTypes...)` finds a method by **exact name and parameter type list**. When multiple overloads exist, using only the name without considering the signature is insufficient:

```java
class JobService {
    void run(@Required String id) {}
    void run(int jobId) {}
}

Method method = JobService.class.getDeclaredMethod(
        "run", String.class);
// Đọc annotation của phiên bản run(String), không phải run(int).
```

`getDeclaredMethod` queries methods declared in the class; `getMethod` only finds **public** methods, though it can find inherited public methods as well. Merely reading metadata does not imply invoking the method, so there is no need to arbitrarily open access with `setAccessible(true)`.

### 8.2. Parameter annotations are not automatically copied on override

`@Inherited` is a rule with limited scope for class annotations and **does not create an automatic inheritance mechanism for method parameter annotations**. For example:

```java
interface Repository {
    void save(@Required String id);
}

class RepositoryImpl implements Repository {
    @Override
    public void save(String id) {}
}
```

Reading the parameter of `RepositoryImpl.save(String)` will not automatically see `@Required` from `Repository.save(String)`. If a framework wants to apply annotations on an interface, it must have logic to actively find and process the corresponding method on the interface.

### 8.3. Annotations do not automatically validate runtime values

For instance, `@Range(min = 1, max = 100)` only specifies the declared value range. To use the annotation for actual requirement checks, the application still has to validate the **passed-in value**:

```java
static void validateQuantity(int quantity, Range range) {
    if (range != null &&
            (quantity < range.min() || quantity > range.max())) {
        throw new IllegalArgumentException(
                "quantity ngoài khoảng cho phép");
    }
}
```

The function above is illustrative logic for a single parameter. A real system also needs to define how input values map to parameter positions, handle types, `null` data, error messages, and check access permissions. Do not treat an annotation as an effective security or validation mechanism **without an enforcing component**.

### 8.4. Distinguishing absent annotations from annotations with default values

The following two situations are not the same:

- `parameter.getAnnotation(Required.class) == null`: no annotation of that type was found on the inspected parameter.
- `@Required` is present without specifying `message`: the annotation object still exists and `required.message()` returns the default value declared in the annotation type.

With `getAnnotationsByType(...)`, if no matching annotation is present, the result is an **empty array**. Do not confuse it with `null` returned by `getAnnotation(...)` when the requested type is not found.

### 8.5. Reflection overhead and maintainability

In endpoint builders, parameter binding, or high-volume request processing, scanning reflection repeatedly on every request is usually unnecessary. You can read metadata when initializing the component, build a validated rule descriptor, and store it for reuse. When doing so, define an appropriate lifecycle and cache management strategy, especially when the application dynamically loads classes.

Do not tie sensitive business logic to compiler-generated parameter names or to the order of annotations in `Annotation[]`. Identify rules via **annotation type** and parameters positioned by method signature.

## 9. Self-check scenarios

**Question 1.** The method `void send(@Required String address, int retries)` has two parameters. What structure does `getParameterAnnotations()` return?

**Answer:** An outer array of length two; element `[0]` contains `@Required`; element `[1]` is an empty annotation array, not `null`.

**Question 2.** An annotation is declared `@Target(PARAMETER)` without declaring `@Retention`. Can `Parameter.getAnnotation(...)` be used to read it at runtime?

**Answer:** Not according to the runtime reflection contract. The default retention is `CLASS`; reading via reflection requires `@Retention(RetentionPolicy.RUNTIME)`.

**Question 3.** Without using `javac -parameters`, can the program still read `@Range(min=1, max=100)` on a parameter?

**Answer:** Yes, as long as the annotation has `RUNTIME` retention. The `-parameters` option only relates to preserving actual parameter names in the class file.

**Question 4.** Why can `Method.getAnnotation(Required.class)` not replace `method.getParameters()[0].getAnnotation(Required.class)`?

**Answer:** The first call looks up an annotation attached to the **method**; the second call looks up an annotation attached to the **first parameter**.

**Question 5.** An annotation is restricted to `@Target(TYPE_USE)` and placed before `String` in a parameter declaration. Which API reads it?

**Answer:** `method.getAnnotatedParameterTypes()[index]`, and then use the methods of `AnnotatedType` to query annotations on the type-use location.

**Question 6.** Why should you not rely on `@Required` placed on an interface's parameter to assume every implementation class automatically has that annotation?

**Answer:** Annotations on method parameters are not automatically inherited upon override. The framework must decide how to look up annotations across interfaces, superclasses, and implementations.

## Key takeaways

To read annotations on method parameters at runtime, declare `@Target(ElementType.PARAMETER)`, `@Retention(RetentionPolicy.RUNTIME)`, and use reflection to obtain the exact `Method`. `getParameterAnnotations()` supports index-based reading since Java 5, while `Parameter.getAnnotation(...)` is the convenient API in modern Java. Parameters without annotations return an empty array or `null` depending on the API; actual parameter names depend on compile-time metadata, whereas annotations can still be read without names. Distinguish metadata of a **parameter declaration** from that of a **parameter type**; every business rule attached by an annotation requires an actual processing component.

### References

- [Java SE 25 API — `Method` and `Executable.getParameterAnnotations()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Executable.html): annotation array in parameter order.
- [Java SE 25 API — `Parameter`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Parameter.html): accessing annotations, types, and parameter name information.
- [Java SE 25 API — `ElementType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/ElementType.html): distinguishing `PARAMETER` from `TYPE_USE`.
- [Java SE 25 API — `RetentionPolicy`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/RetentionPolicy.html): `SOURCE`, `CLASS`, and `RUNTIME`.
- [Java SE 25 API — `AnnotatedType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedType.html): reading annotations attached to used types.
