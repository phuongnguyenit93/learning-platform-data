# Retention Requirements for Reflective Annotation Access

## 1. Why is an annotation present in source code but invisible to reflection?

In Java, **annotations** provide metadata for classes, methods, fields, and many other locations. Annotations were introduced in **Java 5** and remain the foundation of frameworks, configuration validators, testing libraries, and code analysis tools in modern Java. **Reflection** is the API that allows a program to inspect types, methods, and metadata at runtime.

Consider an annotation placed on a method:

```java
@interface ScheduledTask {
    String value();
}

class Worker {
    @ScheduledTask("daily-report")
    public void execute() {
    }
}
```

The code above compiles, but if you look up `ScheduledTask` using `Method.getAnnotation(...)` at runtime, the result will be `null`. The reason: the annotation **does not declare a runtime retention policy**, so Java defaults to `RetentionPolicy.CLASS`.

To read an annotation directly via reflection, the following conditions must typically be met:

1. **The annotation type is declared with `@Retention(RetentionPolicy.RUNTIME)`** so that the metadata remains available to the Java runtime.
2. **The annotation is actually attached to the right element and the right location.** An annotation on a method is different from an annotation on the return type of the method.
3. **The reflection code queries the right object and uses the appropriate API**, such as `Class`, `Method`, `Field`, `Parameter`, or `AnnotatedType`.
4. **The type, member, and metadata are accessible in the running context.** Selecting the wrong class, the wrong method signature, a different class loader, or a location not represented by the reflection API can all cause unexpected results.

`RUNTIME` is a **necessary condition** for reading annotations via standard reflection, **not a guarantee that every kind of annotation and every location has a corresponding reflection API**. An annotation does not automatically execute a task merely because it is retained until runtime.

## 2. `@Retention` and the three retention levels

`@Retention` belongs to `java.lang.annotation` and is a meta-annotation used to configure the **retention policy of an annotation** defined with `@interface`.

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.RUNTIME)
@interface Traceable {
}
```

The three constants of the `RetentionPolicy` enum:

| Policy | Present in source code | Stored in `.class` | Typically readable via Java reflection |
| --- | --- | --- | --- |
| `SOURCE` | Yes | No | No |
| `CLASS` | Yes | Yes | No |
| `RUNTIME` | Yes | Yes | Yes, at locations supported by the reflection API |

- **`SOURCE`** is suitable for metadata used when analyzing or compiling source code. For example, the `@Override` annotation is processed by the compiler and does not need to be read at runtime.
- **`CLASS`** retains metadata in bytecode so class-file processing tools can observe it; the JVM does not include these annotations in standard reflection query results by default. **This is the default value when `@Retention` is not declared.**
- **`RUNTIME`** retains metadata for the Java runtime and allows appropriate reflection methods to read it.

Choose retention based on **who needs to use the metadata and at which stage**. If a tool only needs to inspect the annotation at compile time, retaining it until runtime may be unnecessary. If the program needs to look it up via `getAnnotation` while running, `RUNTIME` must be declared.

### `@Retention` differs from `@Target`

`@Target` answers the question **"where can the annotation be placed?"**; `@Retention` answers **"until when is the annotation kept?"**. They operate independently and are often declared together:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
@interface CommandName {
    String value();
}
```

`@Target(METHOD)` does not replace `@Retention(RUNTIME)`; declaring runtime retention also does not allow placing `@CommandName` on a field.

## 3. Complete example: declaring, applying, and reading an annotation at runtime

Create a file `RuntimeAnnotationDemo.java` with the following content:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;

@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
@interface TaskName {
    String value();
}

class ReportService {
    @TaskName("monthly-summary")
    public void generate() {
        System.out.println("Generating...");
    }

    public void cleanup() {
    }
}

public class RuntimeAnnotationDemo {
    public static void main(String[] args) throws NoSuchMethodException {
        Method generate = ReportService.class.getDeclaredMethod("generate");
        TaskName task = generate.getAnnotation(TaskName.class);

        if (task != null) {
            System.out.println(task.value()); // monthly-summary
        }

        Method cleanup = ReportService.class.getDeclaredMethod("cleanup");
        System.out.println(cleanup.getAnnotation(TaskName.class)); // null
        System.out.println(generate.isAnnotationPresent(TaskName.class)); // true
    }
}
```

In the example:

1. `@interface TaskName` declares an annotation type with a `value()` element.
2. `@Target(METHOD)` restricts where it can be used: methods.
3. `@Retention(RUNTIME)` ensures the annotation is retained to be read via reflection.
4. `ReportService.class.getDeclaredMethod("generate")` retrieves the **exact method** to inspect.
5. `generate.getAnnotation(TaskName.class)` returns the annotation object if present; when absent, it returns `null`.
6. `task.value()` reads the value attached in `@TaskName("monthly-summary")`.

The `generate()` method is **not invoked** when the program reads the annotation. Reflection only retrieves metadata; to execute the work, the application must have code that actively invokes the method or performs the corresponding action.

Useful experiment: remove the `@Retention(RetentionPolicy.RUNTIME)` line, recompile, and run again. `generate.getAnnotation(TaskName.class)` will return `null` because the default retention reverts to `CLASS`.

## 4. Why is `CLASS` not enough, even though the annotation is in the `.class` file?

To distinguish two easily confused concepts, consider the following three annotations:

```java
@Retention(RetentionPolicy.SOURCE)
@interface SourceOnly {}

@Retention(RetentionPolicy.CLASS)
@interface BytecodeOnly {}

@Retention(RetentionPolicy.RUNTIME)
@interface VisibleAtRuntime {}
```

The declarations above are standalone snippets and require imports from `java.lang.annotation` as in the previous sections.

If all three are attached to a class, only `VisibleAtRuntime` can be read by standard reflection APIs after compilation.

**Being present in bytecode** and **being queryable by Java reflection** are two different levels of guarantee. A class-file tool or bytecode library can parse `CLASS` information depending on the class file format, but `Class.getAnnotation(BytecodeOnly.class)` does not return that annotation.

In a class file, retained annotation metadata is represented using appropriate attributes, such as runtime-visible and runtime-invisible attribute groups. This is a useful explanation when investigating issues, though regular applications should use the reflection API rather than manually decoding class files.

**Note when changing retention:** if you compiled an annotated class with the `CLASS` policy and then only changed the annotation definition to `RUNTIME` without recompiling the annotated class, the old metadata will not automatically become runtime-visible. Recompile the affected classes and verify the actual deployed artifact.

## 5. Reading the right element: `Class`, `Method`, `Field`, `Constructor`

Reflection provides objects representing program elements. A runtime annotation does not automatically "move" from one element to another.

| Annotation placed on | Object to query | API example |
| --- | --- | --- |
| Class/interface/enum declaration | `Class<?>` | `MyType.class.getAnnotation(...)` |
| Method declaration | `Method` | `method.getAnnotation(...)` |
| Field declaration | `Field` | `field.getDeclaredAnnotation(...)` |
| Constructor declaration | `Constructor<?>` | `constructor.isAnnotationPresent(...)` |
| Method parameter declaration | `Parameter` (Java 8+) or parameter annotation list | `method.getParameters()[0].getAnnotation(...)` |
| Package declaration | `Package` | `clazz.getPackage().getAnnotation(...)` |
| Record component declaration (Java 16+) | `RecordComponent` | `type.getRecordComponents()[0].getAnnotation(...)` |
| Annotation on a **data type use** | Appropriate `AnnotatedType` (Java 8+) | `field.getAnnotatedType()` |

For example, the `@TaskName` annotation was placed on a **method** in the previous section. Calling `ReportService.class.getAnnotation(TaskName.class)` will not find it because that call queries the metadata of the **class**, whereas the annotation resides on the **method**.

### Method name and signature must match

```java
class AccountService {
    @TaskName("lookup")
    public String findById(long id) {
        return "Account-" + id;
    }
}

// Đúng: findById nhận long
Method method = AccountService.class.getDeclaredMethod(
        "findById", long.class
);

// Sai nếu chạy: getDeclaredMethod("findById") ném NoSuchMethodException
// vì không có phiên bản không tham số.
```

`getDeclaredMethod` finds a method **declared directly** on the type; `getMethod` finds a **public method** and can also return an inherited method. Similarly, `getDeclaredField` sees declared `private` fields as well, whereas `getField` is only for eligible `public` fields.

**Reading metadata of a `private` member does not mean invoking or modifying that member.** Normally `setAccessible(true)` is not needed just to query annotations on a `Field` or `Method`. Accessing a field's value or invoking a method is subject to additional access rules, including module restrictions in modern Java.

## 6. `getAnnotation`, `getDeclaredAnnotation`, and `isAnnotationPresent`

Common APIs of `AnnotatedElement`:

| API | Primary meaning |
| --- | --- |
| `getAnnotation(A.class)` | Returns an annotation of type `A` if **present** according to API rules; otherwise `null` |
| `getDeclaredAnnotation(A.class)` | Only looks up annotations **directly present** on the element, without inheritance |
| `isAnnotationPresent(A.class)` | Returns `true` if `getAnnotation(A.class)` finds one |
| `getAnnotations()` | Array of annotations present on the element |
| `getDeclaredAnnotations()` | Array of annotations directly declared |
| `getAnnotationsByType(A.class)` | Looks up annotations by type, accounting for **repeatable** annotations (Java 8+) |

The word "present" has a special meaning with `@Inherited` on classes. Aside from that case, if an annotation is on a field or method, it does not automatically appear when querying the `Class` containing that member.

Do not assume `getAnnotations()` always returns every annotation of the same kind when an annotation is repeatable; Section 9 explains when `getAnnotationsByType` is needed.

### `@Inherited` applies only to class inheritance

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface ServiceTier {
    String value();
}

@ServiceTier("standard")
class BaseService {
}

class PremiumService extends BaseService {
}

public class InheritanceDemo {
    public static void main(String[] args) {
        ServiceTier viaHierarchy =
                PremiumService.class.getAnnotation(ServiceTier.class);
        ServiceTier onlyDeclared =
                PremiumService.class.getDeclaredAnnotation(ServiceTier.class);

        System.out.println(viaHierarchy.value()); // standard
        System.out.println(onlyDeclared);          // null
    }
}
```

`@Inherited` allows `getAnnotation` on a **subclass** to find the annotation on the superclass (when the subclass does not directly declare that annotation). `getDeclaredAnnotation` only inspects the subclass, so it returns `null`.

Important limitations:

- `@Inherited` only works for **annotations on class declarations** along class inheritance; it **does not automatically apply to interfaces**.
- Annotations on methods, fields, or constructors are **not automatically inherited** via `@Inherited`. If a subclass overrides a method, the new method does not automatically receive the superclass method's annotation.
- You can use `getMethod` to obtain a method inherited from a superclass and read the annotation on that superclass method itself; this differs from the annotation being copied to an overriding method.

## 7. Annotations on method parameters

Annotations can be attached to **formal parameter** declarations and read at runtime, provided the annotation has the appropriate target and retention.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;

@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
@interface RequiredInput {
}

class ImportService {
    public void importData(@RequiredInput String path, boolean dryRun) {
    }
}

public class ParameterAnnotationDemo {
    public static void main(String[] args) throws NoSuchMethodException {
        Method method = ImportService.class.getDeclaredMethod(
                "importData", String.class, boolean.class
        );

        Parameter[] parameters = method.getParameters();

        System.out.println(parameters[0]
                .isAnnotationPresent(RequiredInput.class)); // true
        System.out.println(parameters[1]
                .isAnnotationPresent(RequiredInput.class)); // false
    }
}
```

`Parameter` is a Java 8+ reflection API. Additionally, `Method.getParameterAnnotations()` returns a two-dimensional array of annotations on each parameter, supporting older APIs.

Parameter names (`path`, `dryRun`) may require compiler configuration such as `-parameters` to appear accurately in reflection; **this is independent of whether the parameter's annotations are retained until runtime**.

## 8. `TYPE_USE`: even with proper retention, it must be read via `AnnotatedType`

Java 8 extended annotations to **type use locations** (`ElementType.TYPE_USE`), such as `String` in `List<String>`. An annotation at this location does not necessarily appear when querying annotations directly on a field or method.

Standalone example, save as `TypeUseRuntimeDemo.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Field;
import java.util.List;

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface NonNullType {
}

class MessageBatch {
    private List<@NonNullType String> messages;
}

public class TypeUseRuntimeDemo {
    public static void main(String[] args) throws NoSuchFieldException {
        Field field = MessageBatch.class.getDeclaredField("messages");

        System.out.println(field.isAnnotationPresent(NonNullType.class));
        // false: annotation không nằm trên khai báo field

        AnnotatedType fieldType = field.getAnnotatedType();
        AnnotatedParameterizedType listType =
                (AnnotatedParameterizedType) fieldType;

        AnnotatedType elementType =
                listType.getAnnotatedActualTypeArguments()[0];

        System.out.println(
                elementType.isAnnotationPresent(NonNullType.class)
        ); // true: annotation nằm trên kiểu String của phần tử List
    }
}
```

`getAnnotatedType()`, `getAnnotatedReturnType()`, `getAnnotatedParameterTypes()`, and `AnnotatedType` objects allow reaching metadata of **used types**, including generic type arguments.

If `@NonNullType` does not have runtime retention, the `AnnotatedType` path will not see that annotation either. On the other hand, `@NonNullType` is only metadata: the JVM does not automatically check whether `messages` or each element is non-`null`.

Some locations in source code, such as **local variable declarations**, do not have a corresponding element object to query using standard reflection. Therefore, runtime retention does not guarantee that every annotation at every location inside a method body can be read via `Class`, `Method`, or `Field`.

## 9. Repeatable annotations and `getAnnotationsByType`

Java 8 supports **repeatable annotations**, allowing multiple annotations of the same type on a single declaration. If you only use `getAnnotation`, you may miss annotations stored indirectly inside a **container annotation**. The `getAnnotationsByType` API is designed for this case.

Example running on Java 8+:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Repeatable(Labels.class)
@interface Label {
    String value();
}

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@interface Labels {
    Label[] value();
}

@Label("public")
@Label("reviewed")
class Manual {
}

public class RepeatableDemo {
    public static void main(String[] args) {
        Label[] labels = Manual.class.getAnnotationsByType(Label.class);

        for (Label label : labels) {
            System.out.println(label.value());
        }

        System.out.println(labels.length); // 2
        System.out.println(Manual.class.getAnnotation(Label.class)); // null
    }
}
```

When used repeatedly as in the example, the `Label` annotations are represented indirectly through `Labels` at runtime. Therefore:

- `getAnnotationsByType(Label.class)` returns both `Label` instances.
- `getAnnotation(Label.class)` does not unwrap the container the way `getAnnotationsByType` does, so this example prints `null`.
- You must design **compatible retention and target** for the repeatable annotation and its container. If a framework expects multiple values, it should query using the appropriate API instead of assuming each annotation type can only have a single value.

## 10. Application example: reading metadata and deciding an action

Frameworks often read annotations at startup or when processing an object to build lookup maps, configurations, validators, or task lists. The following example simulates discovering methods annotated with `@CommandName`.

```java
// File: CommandScannerDemo.java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;

@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
@interface CommandName {
    String value();
}

class Commands {
    @CommandName("refresh-cache")
    public void refresh() {
    }

    @CommandName("clear-temp")
    public void clear() {
    }

    public void helper() {
    }
}

public class CommandScannerDemo {
    public static void main(String[] args) {
        for (Method method : Commands.class.getDeclaredMethods()) {
            CommandName name = method.getAnnotation(CommandName.class);

            if (name != null) {
                System.out.println(name.value() + " -> " + method.getName());
            }
        }
    }
}
```

The example only **lists** the marked methods. It does not execute the commands, nor does it implement security or permission checks on its own. In a real system, executing based on input data requires checking contracts, access permissions, method signatures, and error handling separately.

Do not rely on the **order** of `getDeclaredMethods()` in the output; the API does not guarantee sorting methods in declaration order. If you want a stable command table, sort using an explicit rule before displaying or using it.

## 11. When reflection returns `null` or an empty array: troubleshooting steps

If an annotation is present in the source code but the tool cannot find it at runtime, check in order:

1. **Locate the exact annotation definition.** Is `@Retention(RetentionPolicy.RUNTIME)` declared? If not, the default is `CLASS`.
2. **Check `@Target` and placement.** Is the annotation attached to a class, method, field, parameter, or *used type*?
3. **Confirm the artifact was recompiled and newly deployed.** Changing retention without recompiling the annotated class can leave behind an old class file.
4. **Query the right type and member.** For overloads, pass the exact parameter type list to `getDeclaredMethod`; for `private` fields, use `getDeclaredField` if appropriate.
5. **Choose the right API.** `getAnnotation` for a single annotation; `getAnnotationsByType` for repeatable annotations; `getAnnotatedType` and related APIs for type-use annotations.
6. **Distinguish direct declarations from inheritance.** Check `getDeclaredAnnotation`, `getAnnotation`, `@Inherited`, and method overriding.
7. **Check the runtime version and class-loading environment.** Verify the right artifact and the right class loader/module are running; two classes with the same name loaded by different class loaders may not be the same annotation type in reflection.

If `method.getAnnotation(TaskName.class)` returns `null`, do not immediately write `method.getAnnotation(TaskName.class).value()`. Assign the result to a variable, check for `null`, and decide whether to skip, report a configuration error, or apply a default according to application requirements.

### Common error table

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `getAnnotation(...)` returns `null` for a newly created annotation | Missing `@Retention(RUNTIME)` | Declare retention and recompile |
| Has `RUNTIME`, but querying `Class` does not find a method annotation | Querying the wrong element | Retrieve the corresponding `Method` first |
| `NoSuchMethodException` | Wrong name/signature or using `getMethod` on a non-public method | Review parameter types and choose `getDeclaredMethod` appropriately |
| Annotation on a generic argument does not appear in `Field.getAnnotation` | The annotation is `TYPE_USE` | Traverse via `AnnotatedType` and generic type arguments |
| `getAnnotation` does not return repeatable annotations | Annotations are inside a container | Use `getAnnotationsByType` |
| Subclass does not see an interface's annotation | `@Inherited` does not apply to interfaces | Query the interface and define custom lookup logic |
| Superclass method annotation is not seen on an overriding method | Method annotations are not automatically inherited | Determine whether custom hierarchy traversal is needed |
| Annotation is found, but expected behavior does not occur | Annotation only holds metadata | Add code that reads it and executes the corresponding behavior |

## 12. Principles for designing maintainable runtime annotations

- **Only choose `RUNTIME` when there is a need to query metadata at runtime.** For metadata used solely for source checks, `SOURCE` may be more appropriate.
- **Declare `@Target` explicitly** to prevent misplacement. Do not broaden to `TYPE_USE` if the framework only knows how to read field or method declaration annotations.
- **Specify the metadata-reading API in the usage contract.** If the annotation is placed on a method, state clearly that the framework checks `Method`; if on a type use, use `AnnotatedType`.
- **Distinguish an absent annotation from an annotation with default values.** An annotation element with `default` still only applies when the annotation itself is present or when code is designed to use a fallback.
- **Do not rely on unguaranteed reflection ordering.** When scanning multiple members, sort results if order matters to the output.
- **Be careful when changing annotation names, elements, or retention on a published API.** Compiled classes, reflection code, and related configuration data may need updating.
- **Do not treat annotations as an automatic security or data-validation mechanism.** Safety rules must be enforced by the library, framework, or application code; untrusted input still requires full validation and permission checks.

## 13. Practice exercises

### Exercise 1 — Predict the output

Suppose you have:

```java
@interface DebugTag {}

@DebugTag
class Example {}

boolean result = Example.class.isAnnotationPresent(DebugTag.class);
```

What is the value of `result`? What declaration must be added so the result becomes `true` at runtime? **Hint:** `@Retention(RetentionPolicy.RUNTIME)` on the `DebugTag` definition.

### Exercise 2 — Attach in the right place

Create an `@MetricsName` annotation applicable only to methods with runtime retention. Place it on a method taking a `String`; use `getDeclaredMethod("name", String.class)` to find the exact overload and print the annotation value. Try looking it up with `Class.getAnnotation` and explain the difference.

### Exercise 3 — Read a generic type element

Create the `List<@NonNullType String>` field from Section 8. Use `getAnnotatedType()` and `AnnotatedParameterizedType` to check the annotation on `String`. Explain why `Field.getAnnotation(NonNullType.class)` returns `null`.

### Exercise 4 — Inheritance and repeatable annotations

Create a superclass with `@ServiceTier` and a subclass with no annotations declared. Compare `getAnnotation` and `getDeclaredAnnotation`. Then place two `@Label` annotations on a class and compare `getAnnotation` with `getAnnotationsByType`.

### Exercise 5 — Design a scanner

Write a program that scans `@CommandName` methods of a class. Print only the command name and method name; do not invoke them. Add handling for when two methods have the same command name, and explain why the program should not depend on the order of `getDeclaredMethods()`.

## 14. Key takeaways

- **`@Retention(RetentionPolicy.RUNTIME)` is the fundamental requirement** for an annotation to be readable via Java reflection at runtime. If `@Retention` is omitted, the default value is `CLASS`.
- `SOURCE` is not stored in class files; `CLASS` is stored in bytecode but not exposed via standard reflection; `RUNTIME` retains metadata for runtime.
- To read an annotation correctly, you must **query the right element and the right location**: `Class`, `Method`, `Field`, `Parameter`, `AnnotatedType`, etc., matching the declaration.
- `@Inherited` only governs annotation inheritance on class declarations; `getAnnotationsByType` is for repeatable annotations; `AnnotatedType` is for type-use annotations.
- Runtime retention does not cause an annotation to validate, log, or execute behavior on its own. Application or framework code must process the metadata with its own rules.
- When reflection does not find an annotation, check retention, target, placement, query API, recompilation, and the running artifact/class loader.
