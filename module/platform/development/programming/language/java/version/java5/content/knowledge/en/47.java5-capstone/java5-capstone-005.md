# Validating Configuration with Runtime Annotations

## 1. Lab Objectives

Java applications commonly read configuration from properties files, environment variables, startup arguments, or configuration management systems. A successfully parsed value is not necessarily valid: host may be blank, port may be out of range, worker count may be 0, or a required property may be missing.

This lab builds a runtime configuration validator using **annotations and reflection**. We attach rules to the getters of a configuration class, then use reflection to read annotations, invoke getters, and collect errors before the application starts.

Desired outcomes:

- Declare rules right beside configuration properties.
- Process only annotations retained at runtime.
- Check getter signatures before invoking via reflection.
- Report all errors in a single pass rather than stopping at the first error.
- Avoid accessing private fields arbitrarily.
- Use Java 5 syntax and document limitations on modern JDKs.

This lesson belongs to the **Comprehensive Practice** chapter of the `JAVA_VERSION_JAVA5` module. Generics, annotations, and reflection are Java 5 foundations still used in modern Java libraries, frameworks, and applications.

## 2. Required Knowledge

### 2.1. Annotations Are Metadata

Annotations describe supplemental information for classes, methods, fields, parameters, or other Java-permitted elements. Annotations do not execute validation logic on their own. An application or framework must read the metadata and perform the corresponding behavior.

Example of a simple annotation:

```java
public @interface Required {
}
```

The declaration above creates an annotation type. When `@Required` is placed on a method, the compiler stores metadata according to the annotation's retention policy.

### 2.2. Retention Determines Where Annotations Remain

`RetentionPolicy` has three values:

| Retention | Metadata Lifecycle | Readable via Runtime Reflection? |
| --- | --- | --- |
| `SOURCE` | Only present in source during compilation | No |
| `CLASS` | Recorded in the class file | Not through ordinary reflection |
| `RUNTIME` | Retained so the JVM exposes it to reflection | Yes |

If the goal is validating configuration when the application runs, the annotation must declare `@Retention(RetentionPolicy.RUNTIME)`. If `@Retention` is omitted, the default retention is `CLASS`, so the reflection validator will not see the annotation as expected.

### 2.3. Target Constrains Where Annotations Can Be Placed

`@Target` specifies where an annotation is allowed to appear. In this lesson, rules are placed on getters:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Required {
}
```

Using `ElementType.METHOD` makes the compiler reject mistakenly placing `@Required` on a class or field. For other annotations, you can choose `FIELD`, `TYPE`, `PARAMETER`, or multiple targets if needed by the domain.

### 2.4. Reading Annotations with Reflection

A `Method` object can query annotations via `getAnnotation`:

```java
Method method = target.getClass().getMethod("getHost");
Required required = method.getAnnotation(Required.class);

if (required != null) {
    System.out.println("Getter has @Required");
}
```

Reflection lets an application read metadata and invoke methods at runtime. However, it does not replace compile-time type checking; the validator must still verify that the method has an appropriate signature.

## 3. Designing Configuration Rules

We implement two annotations to illustrate two common constraint types.

### 3.1. @Required

`@Required` applies to getters returning `String` and requires a non-null value that is non-empty after trimming.

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Required {
}
```

The annotation needs no attributes because the rule has a single fixed meaning.

### 3.2. @IntRange

`@IntRange` describes a valid range for integral values:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface IntRange {
    long min();
    long max();
}
```

Usage:

```java
@IntRange(min = 1, max = 65535)
public int getPort() {
    return port;
}
```

Annotation values must be valid constant expressions according to Java rules. Both attributes use `long` to represent a wider range than `int`.

### 3.3. Why Attach Annotations to Getters?

A configuration class can keep fields private and expose public getters. The validator only needs to call the getters without opening access to private fields.

This preserves encapsulation, puts rules right next to the reading API, and avoids relying on `setAccessible(true)`. Annotations on fields are also valid if declaring target `ElementType.FIELD`, though reading private fields may then require deep reflective access. This lesson chooses public getters to reduce dependence on internal access privileges.

## 4. Configuration Class Model

Suppose the application has three values:

- `host`: required host name.
- `port`: TCP port from 1 to 65535.
- `workerCount`: number of workers from 1 to 128.

Configuration class:

```java
public final class AppConfig {

    private final String host;
    private final int port;
    private final int workerCount;

    public AppConfig(
            String host,
            int port,
            int workerCount) {

        this.host = host;
        this.port = port;
        this.workerCount = workerCount;
    }

    @Required
    public String getHost() {
        return host;
    }

    @IntRange(min = 1, max = 65535)
    public int getPort() {
        return port;
    }

    @IntRange(min = 1, max = 128)
    public int getWorkerCount() {
        return workerCount;
    }
}
```

The constructor does not validate data itself to illustrate that validation is a separate step. In real applications, you can construct the object from parsed config and invoke the validator before initializing servers or thread pools.

Do not include secrets such as passwords, tokens, or private keys in validation errors. The validator only needs to report the property name and the violated rule.

## 5. Building RuntimeConfigValidator

The validator performs these steps:

1. Accept the configuration object.
2. Retrieve public methods via `Class.getMethods()`.
3. Look for `@Required` and `@IntRange` on each method.
4. Check that the method has no parameters and is not static.
5. Check that the return type matches the annotation.
6. Invoke the getter using `Method.invoke`.
7. Evaluate the value and append errors to a list.
8. Return all errors so the caller can decide whether to start the application.

### 5.1. Checking Metadata Before Invoking

Not every method is a valid getter. An annotation could be misplaced on a method taking parameters or returning an incompatible type.

The validator enforces:

- Getters must be public instance methods.
- Getters take no parameters.
- `@Required` only applies to getters returning `String`.
- `@IntRange` only applies to getters returning `int`, `Integer`, `long`, or `Long`.
- `min` must not be greater than `max`.

If metadata is invalid, record an annotation declaration error and skip invoking that method. This separates rule definition errors from configuration value errors.

### 5.2. Complete Validator Implementation

The example below places all types in one file for easy execution. In a real project, annotations and validators can be split into separate files.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.ArrayList;
import java.util.List;

public final class RuntimeConfigValidationDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface Required {
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface IntRange {
        long min();
        long max();
    }

    public static final class AppConfig {

        private final String host;
        private final int port;
        private final int workerCount;

        public AppConfig(
                String host,
                int port,
                int workerCount) {

            this.host = host;
            this.port = port;
            this.workerCount = workerCount;
        }

        @Required
        public String getHost() {
            return host;
        }

        @IntRange(min = 1, max = 65535)
        public int getPort() {
            return port;
        }

        @IntRange(min = 1, max = 128)
        public int getWorkerCount() {
            return workerCount;
        }
    }

    public static final class RuntimeConfigValidator {

        public static List<String> validate(Object target) {
            if (target == null) {
                throw new IllegalArgumentException(
                        "Configuration object must not be null"
                );
            }

            List<String> errors = new ArrayList<String>();
            Method[] methods = target.getClass().getMethods();

            for (int i = 0; i < methods.length; i++) {
                Method method = methods[i];

                Required required =
                        method.getAnnotation(Required.class);

                IntRange range =
                        method.getAnnotation(IntRange.class);

                if (required == null && range == null) {
                    continue;
                }

                if (method.getParameterTypes().length != 0
                        || Modifier.isStatic(method.getModifiers())) {
                    errors.add(
                            method.getName()
                            + " must be a public instance getter "
                            + "without parameters"
                    );
                    continue;
                }

                if (required != null
                        && method.getReturnType() != String.class) {
                    errors.add(
                            method.getName()
                            + " uses @Required but does not return String"
                    );
                    continue;
                }

                if (range != null
                        && !isIntegralType(method.getReturnType())) {
                    errors.add(
                            method.getName()
                            + " uses @IntRange but has a non-integral type"
                    );
                    continue;
                }

                if (range != null && range.min() > range.max()) {
                    errors.add(
                            method.getName()
                            + " has invalid @IntRange metadata"
                    );
                    continue;
                }

                try {
                    Object value = method.invoke(
                            target,
                            new Object[0]
                    );

                    if (required != null) {
                        validateRequired(method, value, errors);
                    }

                    if (range != null) {
                        validateRange(method, value, range, errors);
                    }

                } catch (IllegalAccessException e) {
                    errors.add(
                            method.getName()
                            + " cannot be accessed by the validator"
                    );

                } catch (InvocationTargetException e) {
                    Throwable cause = e.getTargetException();

                    errors.add(
                            method.getName()
                            + " failed while reading configuration: "
                            + cause.getClass().getName()
                    );

                } catch (SecurityException e) {
                    errors.add(
                            method.getName()
                            + " is blocked by the runtime access policy"
                    );
                }
            }

            return errors;
        }

        private static boolean isIntegralType(Class<?> type) {
            return type == Integer.TYPE
                    || type == Integer.class
                    || type == Long.TYPE
                    || type == Long.class;
        }

        private static void validateRequired(
                Method method,
                Object value,
                List<String> errors) {

            if (value == null
                    || ((String) value).trim().length() == 0) {
                errors.add(
                        method.getName()
                        + " is required and must not be blank"
                );
            }
        }

        private static void validateRange(
                Method method,
                Object value,
                IntRange range,
                List<String> errors) {

            if (value == null) {
                errors.add(
                        method.getName()
                        + " must not be null"
                );
                return;
            }

            long number = ((Number) value).longValue();

            if (number < range.min() || number > range.max()) {
                errors.add(
                        method.getName()
                        + " must be between "
                        + range.min()
                        + " and "
                        + range.max()
                );
            }
        }
    }

    public static void main(String[] args) {
        AppConfig config = new AppConfig(
                " ",
                70000,
                0
        );

        List<String> errors =
                RuntimeConfigValidator.validate(config);

        if (errors.isEmpty()) {
            System.out.println("Configuration is valid");
        } else {
            System.out.println("Configuration is invalid:");

            for (int i = 0; i < errors.size(); i++) {
                System.out.println("- " + errors.get(i));
            }
        }
    }
}
```

Expected output:

```text
Configuration is invalid:
- getHost is required and must not be blank
- getPort must be between 1 and 65535
- getWorkerCount must be between 1 and 128
```

The example uses `getMethods()` so it only scans public methods, including inherited public methods. No need to open access to private fields. If a getter throws an exception, `Method.invoke` wraps the cause in `InvocationTargetException`; the validator records the exception class name without printing sensitive configuration values.

With valid configuration, such as host `api.internal`, port `443`, and worker count `16`, the validator returns an empty error list. The `@Required` rule in the example only checks null and blank strings; it does not verify DNS, reachability to the host, or permission to bind the port. Those environment checks belong to a separate health check or business validation step.

## 6. Running Validation in the Application Lifecycle

Validation should run after parsing configuration and before creating resources that depend on that configuration.

Startup flow:

```mermaid
flowchart TD
    A["Đọc nguồn cấu hình"] --> B["Parse thành AppConfig"]
    B --> C["RuntimeConfigValidator.validate"]
    C --> D{"Có lỗi?"}
    D -->|"Có"| E["Ghi lỗi đã làm sạch và dừng startup"]
    D -->|"Không"| F["Khởi tạo server / executor / client"]
    F --> G["Ứng dụng sẵn sàng"]
```

Fail-fast caller example:

```java
AppConfig config = loadConfiguration();

List<String> errors =
        RuntimeConfigValidationDemo.RuntimeConfigValidator
                .validate(config);

if (!errors.isEmpty()) {
    StringBuffer message =
            new StringBuffer("Invalid application configuration:");

    for (int i = 0; i < errors.size(); i++) {
        message.append("\n - ");
        message.append(errors.get(i));
    }

    throw new IllegalArgumentException(message.toString());
}

// Chỉ tạo tài nguyên sau khi cấu hình hợp lệ.
startServer(config);
```

Do not wait until the first request to discover an invalid port or empty host. Failing fast at startup ensures configuration errors are caught early and prevents leaving the process in a half-initialized state.

If configuration can be reloaded while the application is running, build a new configuration snapshot, validate the entire snapshot, and only then replace the current configuration. Do not update individual fields piecemeal so other threads never observe a mixed state.

## 7. Annotations Alone Do Not Guarantee Valid Data

Annotations only describe rules. Without code that reads annotations and calls the validator, invalid values can still be used.

Points to remember:

- Annotations do not execute automatically when an object is constructed.
- Constructors do not automatically run validators just because getters have annotations.
- Not every framework understands custom-defined annotations.
- The validator must be invoked at the exact boundary receiving configuration.
- Do not allow resource-creation code to bypass the validation step.

In large systems, you can integrate the validator into a factory or configuration bootstrap so all configuration creation paths pass through the same check point.

## 8. @Inherited and Annotation Inheritance Limits

`@Inherited` only affects annotations placed on classes and queried through class annotation mechanisms. It does not make annotations on methods or fields automatically inherited when a subclass overrides a method.

Example:

```java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface ValidatedConfig {
}
```

If `@Inherited` is placed on an annotation with `@Target(ElementType.METHOD)`, it does not make method annotations inherited. When a subclass overrides a getter, the annotation needs to be reapplied on the overriding method if the validator relies on that method.

Validator design should state its policy explicitly:

- Only read annotations on the actual public methods returned by `getMethods()`.
- Or explicitly traverse each class in the hierarchy using `getDeclaredMethods()` and define how overridden methods are handled.
- Do not mix the two policies without precedence rules.

For this lab, the validator uses public methods and does not infer annotations from overridden methods.

## 9. Extending Rules as Needed

As system requirements grow, you can extend with separate annotations. Avoid creating one generic annotation with too many optional attributes when each rule has a distinct meaning.

| Annotation | Example Rule | Data Type |
| --- | --- | --- |
| `@Pattern` | Value matches regular expression | String |
| `@AllowedValues` | Value belongs to allowed set | String or enum |
| `@Positive` | Number greater than 0 | Numeric types |
| `@MaxLength` | Length does not exceed limit | String, collection |
| `@NotNull` | Value is non-null | Reference type |

Each annotation must define its retention, target, allowed method types, and error reporting. If a rule needs to compare multiple properties, the validator can take additional context instead of cramming all logic into a single annotation.

### 9.1. Validating Strings with Pattern

Example annotation for environment name format:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Matches {
    String value();
}
```

The validator can use `java.util.regex.Pattern` to compile the expression and validate strings. In production systems, compile patterns once when creating validator metadata rather than recompiling per object.

Do not allow untrusted configurations to supply arbitrary complex regexes without limits; an expression with heavy backtracking can consume excessive CPU.

### 9.2. Validating Value Sets

For properties like deployment environment, an enum is usually better than arbitrary strings:

```java
public enum Environment {
    DEVELOPMENT,
    STAGING,
    PRODUCTION
}
```

Getters returning an enum can be checked by the validator for null or allowed subsets. Both enums and annotations are Java 5 features useful for representing configurations with finite value domains.

## 10. Performance and Metadata Caching

Reflection has overhead, but configuration validation usually runs at startup or reload rather than per request. For most applications, scanning once at initialization is sufficient.

If optimization is needed:

1. Scan methods and read annotations once per config class.
2. Create an immutable descriptor holding the Method and rules.
3. Reuse descriptors when validating multiple snapshots of the same type.
4. Do not invoke the validator repeatedly on request hot paths.
5. Measure with realistic workloads before adding complex caching.

When an application supports plugins or short-lived class loaders, a static cache holding strong references to `Class` or `Method` objects can pin the class loader and prevent unloading. Caches must have clear lifecycles and be cleared when plugins stop. Do not build unbounded global caches merely to save one method scan.

## 11. Safety When Using Reflection on Modern JDKs

The example uses public getters and `getMethods()` to avoid deep access into private fields. On JDK 9+, the module system can restrict reflective access across modules.

Guidelines:

- Only scan configuration classes that the application trusts.
- Only invoke methods that are allowlisted or carry valid annotations.
- Do not use `setAccessible(true)` as a way to bypass module boundaries.
- With named modules, ensure API packages are exported appropriately if the validator lives in a different module.
- Do not invoke arbitrary methods on objects supplied by untrusted users.
- Do not include passwords, tokens, or sensitive data in error messages.
- Do not treat configuration validation as an authorization mechanism.

Annotations are not a security boundary. An attacker can bypass the validator if the application allows alternate instantiation paths or mutates data after validation. Sensitive configuration still needs source control, access control, and lifecycle management.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Forgetting `@Retention(RUNTIME)` | Reflection does not see the annotation | Declare runtime retention |
| Using `RetentionPolicy.CLASS` for a runtime validator | Metadata unavailable via normal reflection | Choose RUNTIME |
| Placing annotation on wrong element | Compiler rejects or validator misses it | Declare and use `@Target` consistently |
| Thinking annotations run by themselves | No actual validation occurs | Write code reading annotations and invoking validator |
| Not checking getter signature | ClassCastException or invocation error | Check parameters and return type beforehand |
| Using `getDeclaredMethods()` but forgetting superclasses | Inherited getters are missed | Explicitly choose getMethods or hierarchy traversal |
| Assuming `@Inherited` applies to methods | Rules lost on override | Place annotation on override or define explicit policy |
| Using `setAccessible(true)` arbitrarily | Hits module encapsulation and widens privileges unnecessarily | Use public APIs |
| Reporting only the first error | Operators must fix across multiple rounds | Collect all independent errors |
| Logging secret values in errors | Credentials leak in logs | Log only property name and rule |
| Validating after creating thread pool/server | Resources already created with invalid config | Validate before initialization |
| Unbounded global Method/Class cache | Can retain plugin class loaders | Manage cache by lifecycle |
| Using unbounded regexes | Can cause high CPU consumption | Limit patterns and measure execution time |
| Treating validation as authorization | Incorrect privilege grants | Use dedicated security policies |

## 13. Lab Completion Checklist

- Does the annotation have `@Retention(RetentionPolicy.RUNTIME)`?
- Does `@Target` properly restrict placement to getters?
- Do rules clearly specify data types and validity conditions?
- Does the validator check method signatures before invoking?
- Are getters public and parameterless?
- Are null, blank strings, and null wrappers handled?
- Are multiple errors collected in a single pass?
- Are annotation metadata errors distinguished from config value errors?
- Is `InvocationTargetException` handled without leaking secrets?
- Does validation run before resource creation?
- Is there a clear policy for overridden methods and inherited annotations?
- Does reflection caching have a lifecycle compatible with class loaders?
- Is `setAccessible(true)` avoided when unnecessary?
- Are reloaded configs validated via snapshots before being applied?

## 14. Self-Check Exercises

1. Why does a runtime validator need RetentionPolicy.RUNTIME?
2. If @Retention is omitted, what is the default retention?
3. What does @Target(ElementType.METHOD) do?
4. Do annotations perform data validation by themselves?
5. What does Method.getAnnotation() return when the method lacks that annotation?
6. Why does this lesson place annotations on public getters?
7. How does Class.getMethods() differ from getDeclaredMethods()?
8. Why is it necessary to check return types before calling Method.invoke()?
9. What does InvocationTargetException indicate?
10. Why should a validator return multiple errors instead of stopping at the first error?
11. Does @Inherited automatically apply to annotations on methods?
12. Why should setAccessible(true) not be used arbitrarily?
13. At which stage should configuration validation run?
14. Why should password values not be logged in validation errors?
15. How can a global Method cache affect class unloading?
16. When reloading configuration, why validate a snapshot before replacing?
17. How do runtime annotations differ from compile-time annotation processing?
18. Why does validation not replace authorization?

**Answer hints:**

1. So the JVM retains metadata for reflection.
2. CLASS.
3. Restricts the annotation to only be attached to methods.
4. No; the application/framework must read the annotation and execute logic.
5. null.
6. To read values through public APIs without exposing private fields.
7. getMethods() returns public methods including inherited ones; getDeclaredMethods() returns methods declared directly in the class.
8. To avoid calling wrong types or methods that do not satisfy the validator contract.
9. The getter invoked via reflection threw an exception.
10. So operators can fix multiple errors in one pass.
11. No; @Inherited only affects annotations on classes.
12. Because it can violate module access and grant unnecessary privileges.
13. After parsing and before creating dependent resources.
14. Because logs can be accessed by multiple people or external systems.
15. References to Method can pin the Class and its class loader.
16. To prevent the application from seeing partially applied or invalid new configuration.
17. Runtime reflection reads metadata at runtime; compile-time processing handles annotations during the build.
18. Validation checks data validity; authorization decides what actions a principal is allowed to perform.

## 15. References

- [Java SE API — Annotation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Annotation.html): annotation model in Java.
- [Java SE API — Retention](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html): retention policies.
- [Java SE API — Target](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Target.html): permitted targets for annotations.
- [Java SE API — Method](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): reading annotations, method signatures, and invoke.
- [Java SE API — Class](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): querying methods and reflection.
- [Java Language Specification — Annotations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html): declaring annotation interfaces and annotation rules.
- [Java Platform Module System](https://openjdk.org/projects/jigsaw/spec/): module readability, exports, opens, and reflective access on JDK 9+.

**Takeaway:** Runtime annotations only supply metadata; the validator must read the metadata, check getter signatures, retrieve values, and apply rules. Run validation before the application creates resources, collect clear errors, keep sensitive data out of logs, and manage reflection caches according to class loader lifecycles.
