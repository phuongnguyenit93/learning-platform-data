# Building an Annotation-Driven Data Validator

## 1. Problem: turning data rules into checkable metadata

In many Java applications, data crosses system boundaries before entering business logic: JSON from HTTP, queue messages, forms, service calls, or data from external systems. Each field can have its own contract: username must not be blank, age must lie within a range, identifier must have a value. If checked with `if` statements scattered across controllers and services, the same rule is easily duplicated, omitted, or enforced inconsistently.

**Runtime annotations** allow declaring rules right next to the data-carrying members and then using a **validator** to read annotations via Reflection while the application runs. Example:

~~~java
@NotBlank
public String getUsername() {
    return username;
}

@IntRange(min = 18, max = 120)
public Integer getAge() {
    return age;
}
~~~

The syntax above only describes metadata; it **does not validate data automatically**. A program or library must actively read the annotations, retrieve the field/method values, and enforce the declared rules.

In the `JAVA_VERSION_JAVA5` module, annotations and the Reflection mechanism are foundations introduced in Java 5 and still used in modern Java frameworks. This lesson focuses on building a small validator to understand the principles, then compares it with widely used data validation tools, especially Jakarta Validation. The examples use modern Java APIs that remain applicable; the complete illustrative code in Section 5 uses Java 11 or later.

After this lesson, you will be able to:

- Create annotations with `@Target`, `@Retention(RUNTIME)`, and configuration attributes.
- Read annotations using `Method.getAnnotation(...)`, invoke getters via Reflection, and return validation results.
- Design clear contracts for `null`, wrong data types, out-of-range values, and misconfigured annotations.
- Explain differences among inherited methods, runtime annotations, private members, and module access rules.
- Distinguish a custom-built learning validator from using Jakarta Validation in production projects.

## 2. Processing pipeline of an annotation-driven validator

A validator is only truly useful when it has all three components:

1. **Rule declaration:** Annotations specify constraint types and parameters, such as `@IntRange(min = 18, max = 120)`.
2. **Rule interpreter:** Reflection code locates annotations, reads metadata, and retrieves data values.
3. **Validation result:** Returns a list of errors that can be used to reject input, display messages, or log in a controlled manner.

~~~text
Đối tượng đầu vào (SignUpRequest)
         |
         v
Đọc phương thức getter (Reflection)
         |
         v
Tìm @NotBlank / @IntRange
         |
         v
Đọc giá trị getter + thuộc tính annotation
         |
         v
Kiểm tra null / chuỗi trắng / khoảng số
         |
         +---- Hợp lệ ----> Danh sách lỗi rỗng
         |
         +---- Vi phạm ---> Danh sách lỗi kèm tên trường và quy tắc
~~~

This separation decouples **rule description** from **rule enforcement code**. A DTO class can focus on describing data structure, while the validator implements shared logic.

However, metadata does not replace checks at data boundaries: the receiving layer must **invoke the validator** and decide how to handle results before performing business operations.

## 3. Why are `@Retention(RUNTIME)` and `@Target` needed?

A developer-defined annotation can serve many purposes: guiding the compiler, code generation tools, or runtime frameworks. For Reflection to read an annotation while the program is running, the proper retention must be specified.

| Retention | Where does the annotation exist? | Readable via standard runtime Reflection? |
| --- | --- | --- |
| `RetentionPolicy.SOURCE` | Only in source; need not be saved in the class file | No |
| `RetentionPolicy.CLASS` | Stored in the class file but not kept for runtime Reflection access | No |
| `RetentionPolicy.RUNTIME` | Present in the class file and provided by the JVM to Reflection | **Yes** |

`CLASS` is the default retention when `@Retention` is omitted. Therefore, a custom annotation without `@Retention(RetentionPolicy.RUNTIME)` typically causes `getAnnotation(...)` to return `null` at runtime, even though the annotation is attached in source code.

`@Target` restricts where the annotation is allowed to appear:

| Common target | Example location |
| --- | --- |
| `ElementType.FIELD` | Field of a class |
| `ElementType.METHOD` | Method, commonly a getter during data validation |
| `ElementType.PARAMETER` | Method or constructor parameter |
| `ElementType.TYPE` | Class, interface, enum, or annotation type as appropriate |
| `ElementType.RECORD_COMPONENT` | Record component in modern Java |
| `ElementType.TYPE_USE` | Location where a type is used, such as a generic argument |

The example below chooses **`METHOD`** and requires placing annotations on **public zero-argument** getters. This approach lets Reflection invoke public methods without having to open access to private fields using `setAccessible(true)`. If a project chooses field annotations, the validator needs a different Reflection strategy; declarations and reading strategies must not be mixed arbitrarily.

## 4. Defining the contract of two constraints

We need a validator for sign-up data consisting of a username and an age:

| Annotation | Applicable type in example | Valid values | Invalid values |
| --- | --- | --- | --- |
| `@NotBlank` | Getter returning `String` | Non-`null` and contains at least one non-whitespace character per `String.isBlank()` | `null`, `""`, `"   "` |
| `@IntRange(min, max)` | Getter returning `int` or `Integer` | Integer in **[min, max]**, inclusive | Out of range, `null` for `Integer` |
 
Choosing specific error behavior is an API decision. In this educational validator, **`@IntRange` intentionally rejects `null`** to demonstrate contract definition. In Jakarta Validation, constraints like `@Min` and `@Max` normally **accept `null`**; requiring non-null needs adding `@NotNull`. Do not assume one tool's nullability rules apply unchanged to another tool.

We also define: `min > max` is a **misconfigured annotation**, not a user input error. The validator will throw a configuration error so the developer fixes the declaration.

Similarly, placing `@NotBlank` on a method returning `Integer` is an annotation misuse error. Do not silently convert numbers to strings or ignore the constraint; the validator should report an early-detectable configuration error.

## 5. Building a complete validator in Java

This is a self-contained example that can be placed in `RuntimeAnnotationValidationDemo.java` and run with Java 11 or later. It uses `String.isBlank()` (Java 11) and `List.copyOf()` (Java 10). The `RUNTIME` annotation mechanism and Reflection remain foundations preserved since Java 5.

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public final class RuntimeAnnotationValidationDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface NotBlank {
        String message() default "must not be blank";
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface IntRange {
        int min();
        int max();
        String message() default "is outside the allowed range";
    }

    public static final class SignUpRequest {
        private final String username;
        private final Integer age;

        public SignUpRequest(String username, Integer age) {
            this.username = username;
            this.age = age;
        }

        @NotBlank(message = "username must not be blank")
        public String getUsername() {
            return username;
        }

        @IntRange(min = 18, max = 120)
        public Integer getAge() {
            return age;
        }
    }

    public static final class Validator {
        public static List<String> validate(Object target) {
            Objects.requireNonNull(target, "target");
            List<String> errors = new ArrayList<>();

            for (Method method : target.getClass().getMethods()) {
                NotBlank notBlank = method.getAnnotation(NotBlank.class);
                IntRange range = method.getAnnotation(IntRange.class);

                if (notBlank == null && range == null) {
                    continue;
                }

                if (method.getParameterCount() != 0
                        || method.getReturnType() == void.class) {
                    throw new IllegalStateException(
                            "Constraint must annotate a zero-arg getter: "
                                    + method.getName());
                }

                if (notBlank != null
                        && method.getReturnType() != String.class) {
                    throw new IllegalStateException(
                            "@NotBlank requires String: " + method.getName());
                }

                if (range != null) {
                    Class<?> type = method.getReturnType();
                    if (type != int.class && type != Integer.class) {
                        throw new IllegalStateException(
                                "@IntRange requires int/Integer: "
                                        + method.getName());
                    }
                    if (range.min() > range.max()) {
                        throw new IllegalStateException(
                                "Invalid @IntRange on " + method.getName());
                    }
                }

                Object value;
                try {
                    value = method.invoke(target);
                } catch (IllegalAccessException e) {
                    throw new IllegalStateException(
                            "Cannot access getter " + method.getName(), e);
                } catch (InvocationTargetException e) {
                    throw new IllegalStateException(
                            "Getter failed: " + method.getName(), e.getCause());
                }

                if (notBlank != null
                        && (value == null || ((String) value).isBlank())) {
                    errors.add(method.getName() + ": "
                            + notBlank.message());
                }

                if (range != null) {
                    if (value == null) {
                        errors.add(method.getName() + ": "
                                + range.message());
                    } else {
                        int number = (Integer) value;
                        if (number < range.min() || number > range.max()) {
                            errors.add(method.getName() + ": "
                                    + range.message());
                        }
                    }
                }
            }

            Collections.sort(errors); // Thứ tự lỗi dễ dự đoán khi hiển thị.
            return List.copyOf(errors);
        }
    }

    public static void main(String[] args) {
        SignUpRequest invalid = new SignUpRequest("   ", 15);
        List<String> errors = Validator.validate(invalid);
        errors.forEach(System.out::println);

        SignUpRequest valid = new SignUpRequest("alice", 25);
        System.out.println("Valid: " + Validator.validate(valid).isEmpty());
    }
}
~~~

The output for the invalid object consists of two error lines (sorted):

~~~text
getAge: is outside the allowed range
getUsername: username must not be blank
Valid: true
~~~

**What the code does:**

1. Two annotations are defined with `RUNTIME` and `METHOD`; `IntRange` has required attributes `min`, `max` and a message with a default value.
2. `getMethods()` collects the **public** methods provided by the class, including inherited public methods. `getAnnotation(...)` inspects metadata on each returned method.
3. The validator skips methods without constraints and verifies that getters follow the **zero-parameter, non-void return** form.
4. Before reading values, the validator checks whether the annotation is applied to the proper return type and whether the range values are valid.
5. `Method.invoke(target)` calls the getter; a primitive `int` result is boxed by Reflection into `Integer`.
6. The validator separates data errors from configuration or getter-invocation errors. Data errors are added to `List<String>`; configuration and Reflection errors are thrown as `IllegalStateException`.
7. The error list is sorted and returned in immutable form, letting the caller decide how to respond to the client.

This code demonstrates **single-pass validation of an object with public getters**, not a complete validation library. Mapping errors to HTTP responses, handling multi-level nesting, collections, message localization, and metadata caching are additional responsibilities of the application or a dedicated framework.

## 6. Finding annotations and invoking getters: Reflection APIs to remember

Key APIs in the example include:

| API | Purpose | Notes |
| --- | --- | --- |
| `obj.getClass()` | Retrieves the `Class<?>` corresponding to the object | Only use when `obj` is non-`null` |
| `Class.getMethods()` | Retrieves public methods, including inherited public ones | Return order is not guaranteed; may include methods from `Object` |
| `Class.getDeclaredMethods()` | Retrieves methods directly declared by the class, regardless of visibility | Does not include inherited methods |
| `Method.getAnnotation(A.class)` | Retrieves annotation of type `A` if present on the method | Returns `null` if absent or lacking runtime retention |
| `Method.isAnnotationPresent(A.class)` | Checks whether an annotation of type `A` exists | Convenient when annotation parameters are not needed |
| `Method.invoke(target)` | Invokes the method via Reflection | May throw access errors or wrap exceptions thrown by the getter |
| `method.getParameterCount()`, `getReturnType()` | Checks method signature shape | Helps avoid invoking a method that is not a getter |

In the example, the validator uses `getMethods()` because annotations are placed on `public` getters. Switching to `getDeclaredMethods()` inspects only methods directly declared by the current class; you must decide yourself whether to walk superclasses.

When reading annotations on fields, the APIs are `Field.getAnnotation(...)` and `Field.get(object)`. However, private fields are not automatically accessible from a validator in another class. In modern Java, using `setAccessible(true)` or `trySetAccessible()` has access restrictions, especially under the Java Platform Module System. Prefer a clear Reflection contract or an established validation library that already handles these cases instead of trying to bypass module encapsulation.

## 7. Annotations on classes and inherited methods do not behave identically

This is an easy source of confusion when designing frameworks:

- `@Inherited` only has meaning under Java rules for **annotations on class declarations**, and does not cause annotations on every method/field to propagate to overriding methods.
- When `getMethods()` returns a public method **inherited from a superclass** that the subclass did not override, Reflection can see the annotation declared on that superclass method itself.
- If a subclass **overrides a getter** yet omits the annotation, the overriding method's `Method` does not automatically inherit the annotation from the superclass method. The illustrative validator here would skip that constraint.
- With an interface, annotations placed on interface methods also **do not automatically appear** on implementing methods. To use rules from interfaces, the validator must actively read interface structures and merge metadata.

Example:

~~~java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface RequiredText {}

class ParentForm {
    @RequiredText
    public String getName() {
        return "parent";
    }
}

class ChildForm extends ParentForm {
    @Override
    public String getName() {
        return ""; // Không tự được gắn @RequiredText.
    }
}
~~~

Result: `ChildForm.class.getMethod("getName").getAnnotation(RequiredText.class)` returns `null`, because annotations are not copied onto overriding methods. When a system needs to inherit constraints from superclasses and interfaces, it must define **specific merging rules**, accounting for overrides/bridge methods and framework contracts. Do not assume plain Reflection handles everything automatically.

## 8. Distinguishing three groups of errors

A user-friendly validator must clearly distinguish **data errors** from **rule definition errors** or **Reflection execution errors**.

| Group | Example | Appropriate handling |
| --- | --- | --- |
| Input data violations | Whitespace-only username, age `15` | Collect violations, return an appropriate invalid-input response |
| Misconfigured annotation or getter | `@NotBlank` on `Integer`; `@IntRange(min=100, max=1)` | Report configuration error, fix source; do not blame the client |
| Reflective data-reading error | Getter throws exception, inaccessible due to module/visibility | Report operational/programming error or handle per application contract |

Do not lump all three into a single `"invalid request"` message, as doing so hides source code bugs and makes operations hard to diagnose. In web applications, it is usually best to validate rule configurations early at startup rather than discovering annotation errors for the first time when receiving a request.

The example uses `List<String>` for simplicity of learning; real systems typically need structured errors such as `path`, `constraintCode`, `message`, and sometimes constraint parameters. That allows the API layer to return consistent error codes and localize displayed messages without parsing free-form strings.

## 9. Validator invocations must sit at trust boundaries

Attaching annotations does not automatically block invalid data:

~~~java
SignUpRequest request = new SignUpRequest("", 15);
// Annotation đã nằm trên các getter, nhưng vẫn chưa có bước kiểm tra.
List<String> violations =
        RuntimeAnnotationValidationDemo.Validator.validate(request);

if (!violations.isEmpty()) {
    throw new IllegalArgumentException("Invalid sign-up request: " + violations);
}

// Chỉ tiếp tục dùng request khi các quy tắc đã được kiểm tra.
~~~

In a real controller, do not collapse every error into an `IllegalArgumentException` like the minimal example. Instead, the HTTP handler can transform data errors into a structured response while keeping configuration or Reflection errors separate for investigation.

Identify validation checkpoints at every data entry flow: HTTP, message consumers, batch imports, or service calls from outside the module. If an entry path forgets to invoke the validator, the annotation becomes passive documentation and protects nothing.

Another concern is **domain business invariants**. Even if a DTO is valid at the boundary, a domain object still needs to enforce critical invariants itself via constructors/factories or business methods. Validation metadata cannot replace checks tied to mutable state, such as ensuring purchase quantity does not exceed inventory at transaction time.

## 10. Limitations of the example and extension scenarios

The validator in Section 5 is intentionally limited for clarity. Before using it on complex data, the following problems must be addressed:

| Need | Problem if using only the current example | Extension direction |
| --- | --- | --- |
| Nested data | Does not automatically traverse child objects | Create object-graph traversal rules, guard against reference cycles |
| Lists and maps | Does not validate individual elements | Define rules for elements/collections, paths such as `addresses[2].city` |
| Multi-field validation | Cannot compare `startDate` with `endDate` | Class-level constraints or model-specific rules |
| Context-based validation groups | Registration and updates have different rules | Validation groups or separate DTOs/contracts |
| Repeated and composed constraints | One method only supports two hardcoded rule types | Design registry/handler, deliberately support multiple constraints |
| Inheritance or interfaces | Overriding method annotations are not carried over | Merge metadata from the type hierarchy per an explicit policy |
| Performance | Every validation iterates methods and reads annotations | Cache read-only metadata by `Class<?>`, avoid unnecessary getter calls |
| Getters with side effects | `Method.invoke` actually executes getter code | Require side-effect-free getters and validate only trusted types |
| Private/module access | Not all fields/methods are reflectively accessible | Use public accessors or module/framework-supported mechanisms |
| Error messages | `List<String>` is hard for machines to process, lacks standard error paths | Use a `Violation` object with path, code, params, and message |

In multi-threaded systems, annotation descriptor caches must be implemented safely (e.g., immutable configuration data and concurrent structures where needed). However, **do not build a full-featured custom framework just to use a few annotations**; choose a battle-tested validation library once requirements exceed the example's scope.

## 11. In real projects: Jakarta Validation

Modern Java commonly uses **Jakarta Validation** (`jakarta.validation` API) together with a compatible implementation such as Hibernate Validator. This is an external library/specification outside the JDK, not built-in annotations that automatically operate merely by running Java.

Example DTO with constraints:

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public final class RegistrationDto {
    @NotBlank
    private String username;

    @NotNull
    @Min(18)
    @Max(120)
    private Integer age;

    // Constructor, getters/setters hoặc binding phù hợp do ứng dụng cung cấp.
}
~~~

Unlike the custom `@IntRange` in Section 5, standard constraints `@Min` and `@Max` do not automatically require the property to be non-`null`; `@NotNull` handles that. `@NotBlank` is used for non-empty string contents per Jakarta Validation rules.

To validate using the standard API, the application needs the API dependency and a compatible provider; the conceptual flow is:

~~~java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import java.util.Set;

// registrationDto là một RegistrationDto được tạo/binding trước đó.
try (ValidatorFactory factory = Validation.buildDefaultValidatorFactory()) {
    Validator validator = factory.getValidator();
    Set<ConstraintViolation<RegistrationDto>> violations =
            validator.validate(registrationDto);
    // Chuyển violations thành kết quả theo hợp đồng API của ứng dụng.
}
~~~

Typically, `ValidatorFactory` should be initialized and reused across the application lifecycle rather than created anew on every request; the `try` block in the example only illustrates resource cleanup. A web framework may integrate validator calls at the request boundary through its own mechanism, yet **you must verify actual integration settings**: declaring annotations does not guarantee an endpoint is always validated.

Compared to the small validator, Jakarta Validation supports many constraints, nested object graphs (such as `@Valid`), custom constraints, groups, and structured `ConstraintViolation` results. Choosing standard or custom annotations must still be grounded in the input contract, not merely to save a few lines of `if`.

## 12. Extension exercises with guided answers

Suppose an account creation API has the data model:

~~~java
public final class RegistrationInput {
    private final String username;
    private final Integer age;

    public RegistrationInput(String username, Integer age) {
        this.username = username;
        this.age = age;
    }

    @RuntimeAnnotationValidationDemo.NotBlank
    public String getUsername() {
        return username;
    }

    @RuntimeAnnotationValidationDemo.IntRange(min = 18, max = 120)
    public Integer getAge() {
        return age;
    }
}
~~~

Questions:

1. Why is `username = "   "` rejected while `username = "alice"` is valid?
2. Is `age = null` rejected? What happens if the `null` check inside the validator body is removed?
3. If `@Retention(RUNTIME)` on `IntRange` is changed to `@Retention(CLASS)`, will the validator still see the constraint via Reflection?
4. If `@IntRange` is placed on a getter returning `Long`, should the application report a data error or a configuration error?
5. If a subclass overrides `getAge()` without redeclaring the annotation, will the current validator automatically read the superclass method's annotation?
6. If the system needs to validate a list of addresses inside a user object, what capabilities must be added?

**Suggested answers:**

- `String.isBlank()` recognizes empty or whitespace-only strings; data with non-whitespace characters passes the illustrative `@NotBlank` condition.
- `@IntRange` in this lesson rejects `null`. Removing the check could lead to unboxing/casting errors or missing data being treated incorrectly.
- `RetentionPolicy.CLASS` does not expose annotations to standard runtime Reflection, so `getAnnotation` returns `null` and the constraint is skipped.
- `@IntRange` in the example only accepts `int` or `Integer`; placing it on `Long` is a rule-declaration mistake and should report a configuration error.
- Superclass method annotations are not automatically copied onto overriding methods. To apply inherited constraints, the framework must have a lookup/merging strategy.
- It must traverse the object graph, track field paths, handle collections, prevent reference cycles, and define validation rules on child objects.

## 13. Design and operations checklist

When building or using an annotation-driven data validator:

1. **Define the data contract first:** required or optional, whether `null` is allowed, valid ranges, and what errors must be returned to callers.
2. **Ensure annotations are readable at runtime:** use `@Retention(RUNTIME)` and `@Target` matching how Reflection looks them up.
3. **Separate input errors from configuration errors:** a misdeclared constraint must be detected clearly, never disguised as a client error.
4. **Control access patterns:** choose appropriate getters/fields, avoiding reliance on unauthorized opening of private access.
5. **Define inheritance and nested validation:** do not assume overriding method, interface, or child-object metadata will be discovered automatically.
6. **Invoke the validator at the right boundaries:** ensure every data flow requiring trust performs validation prior to business logic.
7. **Keep messages structured:** return path, rule code, and localizable message; avoid exposing sensitive data in messages.
8. **Choose tools to fit needs:** learn the mechanism via Reflection and custom annotations, but use Jakarta Validation and an appropriate provider when full production features are needed.
9. **Measure performance purposefully:** cache metadata if needed, without speculative premature optimization; watch out for getters that may have side effects.
10. **Maintain domain checks:** DTO validation protects data boundaries, while domain models must protect their own invariants.

Annotations only describe a rule; **the validator actually reads, interprets, and enforces that rule**. By using `RUNTIME` retention, picking the right annotation placement, distinguishing data errors from configuration errors, and controlling Reflection clearly, we can build a transparent validation layer. These principles continue to apply in modern Java, even though most real-world projects use a maintained Jakarta Validation implementation rather than building an entire framework from scratch.
