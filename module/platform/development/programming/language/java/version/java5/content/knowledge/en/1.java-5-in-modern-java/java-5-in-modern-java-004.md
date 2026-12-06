# Relationship Between Enums, Annotations, and Runtime Type Information

> **Chapter:** Java 5 in Modern Java  
> **Focus:** How `enum`, annotations, and reflection work together to describe data, attach rules to declarations, and read that information while the application is running. These are foundations introduced in Java 5 that still appear widely in modern Java.

## 1. How Are the Three Concepts Related?

Java 5 added both **enumerated types (`enum`)** and **annotations**. Together with Java's reflection API, they allow programs to work with two different kinds of information:

- **Type and values:** `enum` declares a dedicated type with a finite set of constants. Each constant is an object of the enumerated type, which can be checked and processed in a type-safe manner.
- **Declaration metadata:** annotations attach information to classes, methods, fields, parameters, or other supported declaration sites. Annotations can carry `enum` values to avoid typo-prone strings.
- **Runtime-readable information:** reflection provides `Class`, `Field`, `Method`, and related APIs to inspect types, `enum` constants, and annotations retained until runtime.

You can visualize the usage flow:

```text
enum Stage { NEW, RUNNING, DONE }
           │
           ├── Xác định tập giá trị Stage hợp lệ
           │
           └── Làm giá trị phần tử annotation:
                 @AllowedStages({Stage.NEW, Stage.RUNNING})
                                  │
                            Gắn lên phương thức
                                  │
                  Reflection đọc Method + annotation
                                  │
                     Mã ứng dụng kiểm tra quy tắc
```

**Core distinction:** `enum` creates a real type and objects at runtime; annotations describe *declarations*; reflection is the mechanism for observing information exposed by the JVM/declared elements. An annotation itself does not execute validation logic or grant permissions.

## 2. Enum Is a Real Type at Runtime

Example:

```java
enum Stage {
    NEW,
    RUNNING,
    DONE
}

Stage stage = Stage.RUNNING;

System.out.println(stage == Stage.RUNNING);         // true
System.out.println(stage.name());                   // RUNNING
System.out.println(stage.getDeclaringClass());      // class Stage
System.out.println(Stage.class.isEnum());           // true
```

Each `enum` constant is a unique instance within its type. Comparing two constants of the same type with `==` is appropriate. `Stage.class` is the `Class<Stage>` object representing the type; `Class.isEnum()` indicates whether that class is an enumerated type.

Related APIs that remain useful:

| API | Meaning | When to use |
|---|---|---|
| `Stage.values()` | Returns an array of constants in declaration order | Iterating through states; building UI choices |
| `Stage.valueOf("RUNNING")` | Finds a constant by exact name; throws `IllegalArgumentException` if absent | Converting a controlled string to a typed value |
| `stage.name()` | Constant name as declared in source code | Technical identifier; compatibility must be considered if persisted |
| `stage.getDeclaringClass()` | The `enum` class that declared the constant | Determining the base type, even if the constant has its own class body |
| `Stage.class.getEnumConstants()` | Returns the array of constants via reflection | Tools/frameworks processing `Class<?>` dynamically |
| `Field.isEnumConstant()` | Indicates whether a `Field` represents an `enum` constant | Distinguishing enum constants from ordinary fields |

`getEnumConstants()` returns `null` for a `Class` that does not represent an `enum` type. When operating on a dynamic type, check `isEnum()` first.

**Storage note:** `name()` is the identifier name in code. If constant names are used in JSON, configuration, databases, or inter-service communication, renaming can break data or compatibility. When identifiers must remain stable long-term, consider a dedicated code and explicit conversion rules.

## 3. Annotations Describe Declarations; Retention Determines Runtime Readability

An annotation is defined using `@interface`. Two meta-annotations are especially important:

- `@Target`: specifies the kinds of elements to which the annotation can be attached, such as `ElementType.TYPE` for classes/`enum`s or `ElementType.FIELD` for fields and **`enum` constants**.
- `@Retention`: determines until which stage the annotation is retained.

| Retention | Retention scope | Readable via reflection at runtime? |
|---|---|---|
| `RetentionPolicy.SOURCE` | Only in source code, usually for compiler checks | No |
| `RetentionPolicy.CLASS` | Recorded in `.class` files, not required to be exposed by the JVM via reflection | No |
| `RetentionPolicy.RUNTIME` | Retained so the JVM can expose it via reflection | Yes |

If `@Retention` is omitted, the default is `CLASS`. Thus an annotation may appear in source code yet `getAnnotation(...)` still returns `null` at runtime.

Example of an annotation holding an `enum` value:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface AllowedStages {
    Stage[] value();
}

// Ví dụ sử dụng trên một phương thức:
// @AllowedStages({Stage.NEW, Stage.RUNNING})
```

In an annotation declaration, element types can be primitive types, `String`, `Class`, `enum`, annotation types, or one-dimensional arrays of those types. You cannot declare an annotation element of type `List<Stage>` or pass `null`. To support a set of multiple states, use `Stage[]`.

An annotation can be placed on an **`enum` class** or on **individual `enum` constants**, which are two different positions:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Domain {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.FIELD)
@interface Label {
    String value();
}

@Domain("workflow")
enum Stage {
    @Label("Mới tạo") NEW,
    @Label("Đang chạy") RUNNING,
    @Label("Hoàn thành") DONE
}
```

Here `@Domain` belongs to the `Stage` type declaration; `@Label` belongs to the field representing each constant `NEW`, `RUNNING`, `DONE`. To read `@Label`, you must look up the corresponding `Field`, not look for the annotation on the `Stage.NEW` object.

## 4. Complete Example: Enum as Data, Annotation as Rule, Reflection as Reader

The following example uses syntax and APIs available since Java 5, while also running on modern JDKs. Create the file `EnumAnnotationReflectionDemo.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.EnumSet;

public final class EnumAnnotationReflectionDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.FIELD)
    public @interface Label {
        String value();
    }

    public enum Stage {
        @Label("Mới tạo") NEW,
        @Label("Đang chạy") RUNNING,
        @Label("Hoàn thành") DONE
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface AllowedStages {
        Stage[] value();
    }

    public static final class Workflow {
        @AllowedStages({Stage.NEW, Stage.RUNNING})
        public void execute() {
            System.out.println("Thực hiện công việc");
        }
    }

    public static void main(String[] args) throws Exception {
        Class<Stage> type = Stage.class;
        System.out.println("isEnum: " + type.isEnum());

        // Enum constant là một Field; annotation @Label nằm trên Field.
        for (Stage stage : type.getEnumConstants()) {
            Field constantField = type.getField(stage.name());
            Label label = constantField.getAnnotation(Label.class);
            String display = label == null ? stage.name() : label.value();
            System.out.println(stage.name() + " -> " + display);
        }

        // Annotation @AllowedStages nằm trên phương thức execute().
        Method method = Workflow.class.getMethod("execute");
        AllowedStages rule = method.getAnnotation(AllowedStages.class);

        EnumSet<Stage> allowed = EnumSet.noneOf(Stage.class);
        if (rule != null) {
            for (Stage value : rule.value()) {
                allowed.add(value);
            }
        }

        System.out.println(
                "RUNNING được phép: " + allowed.contains(Stage.RUNNING));
        System.out.println(
                "DONE được phép: " + allowed.contains(Stage.DONE));
    }
}
```

Output:

```text
isEnum: true
NEW -> Mới tạo
RUNNING -> Đang chạy
DONE -> Hoàn thành
RUNNING được phép: true
DONE được phép: false
```

Step-by-step explanation:

1. `Stage.class` provides `Class<Stage>`; `isEnum()` and `getEnumConstants()` enable discovering constants at runtime.
2. Each constant is declared as a `public static final` field of the `enum` type. `getField(stage.name())` finds that field; `getAnnotation(Label.class)` reads the metadata attached to the field.
3. `Workflow.class.getMethod("execute")` retrieves method declaration info, then `getAnnotation(AllowedStages.class)` reads the list of states.
4. The `Stage[]` array in the annotation is transferred into `EnumSet<Stage>` for type-safe `contains` checks. `EnumSet` is optimized for sets of values of an `enum` type.
5. The example only **reads and evaluates** the rule. To actually block an operation, application or framework code must check the result **before** invoking that operation; merely attaching `@AllowedStages` does not automatically prevent the call.

You do not need to instantiate `Workflow` to read annotations on a method declaration. Likewise, reading annotations on an `enum` constant operates on the field's metadata, not by calling a method on the constant.

## 5. What Runtime Type Information Can and Cannot Provide

Some reflection objects and their uses:

| Object/API | Observable information |
|---|---|
| `Class<?>` | Runtime type, name, `isEnum()`, `enum` constants, annotations attached to the type |
| `Field` | Field name, field type, `enum` constants, field annotations |
| `Method` | Method name, return type, parameters, method annotations |
| `AnnotatedElement` | Common interface for elements supporting `getAnnotation(...)`, `getAnnotations()`, `isAnnotationPresent(...)` |
| `Type` / `ParameterizedType` | Generic type information stored on *declarations* when available |

It is especially important to distinguish the **runtime type of an object** from the **generic type on a declaration**. Generics are also a Java 5 foundation, but most type parameter information is erased when the program runs (*type erasure*):

```java
List<String> names = new ArrayList<String>();
List<Integer> numbers = new ArrayList<Integer>();

// Cả hai đối tượng đều là ArrayList tại runtime.
System.out.println(names.getClass() == numbers.getClass()); // true
```

Thanks to declaration metadata, reflection can still sometimes read generic parameters written in field/method definitions:

```java
class Data {
    List<String> names;
}

Field field = Data.class.getDeclaredField("names");
System.out.println(field.getGenericType());
// java.util.List<java.lang.String>
```

This does **not** mean the runtime distinguishes `List<String>` from `List<Integer>` by calling `getClass()` on each list. The `List<String>` information in the second example is attached to the *`names` field declaration*; it does not prove the actual element type of an arbitrary `List` object.

For `enum`, constant-set information is not erased that way: `Stage.class.getEnumConstants()` still retrieves `Stage` values at runtime. Meanwhile, annotations can only be read via reflection when retention and attachment target meet the requirements.

## 6. Important Misconceptions to Avoid

| Misconception | Correct understanding |
|---|---|
| "Annotations on enum constants reside on the enum object." | An `enum` constant is a field; annotations declared on the constant are read via `Field`. |
| "Any annotation can be read via reflection." | Only annotations with `RetentionPolicy.RUNTIME` are exposed by standard reflection APIs at runtime. |
| "`@Target(ElementType.TYPE)` also applies to individual constants." | `TYPE` applies to the `enum` type declaration; individual constants require `FIELD`. |
| "Attaching an annotation makes the rule take effect automatically." | Code or a framework must process the annotation to enforce the rule. |
| "Reflection always knows the actual `T` of every generic object." | Most type parameter info on an *object* does not exist due to type erasure; generic metadata of a *declaration* is a different matter. |
| "`getClass()` and `getDeclaringClass()` of an enum constant are always identical." | A constant with its own class body may have its own runtime class; `getDeclaringClass()` returns the base `enum` type. |

There is another subtlety regarding annotation inheritance: `@Inherited` only affects looking up annotations on *classes* along the superclass chain in applicable APIs. It does not automatically cause annotations on fields/methods to be inherited, nor does it apply to inheritance from interfaces. For annotations on `enum` constants, always read the declared field directly.

When handling an annotation that might be absent, always account for `getAnnotation(...) == null`. With externally received data, `Enum.valueOf(...)` must handle invalid names rather than assuming every string can be converted to a constant.

## 7. Design Choices in Modern Java

**Use `enum` directly** when the set of values is finite, carries business meaning, and needs compiler checking: order statuses, job types, priority levels. If each state has fixed properties, you can usually put them into the `enum`'s own constructor:

```java
enum Priority {
    LOW("Thấp"),
    HIGH("Cao");

    private final String label;

    Priority(String label) {
        this.label = label;
    }

    public String getLabel() {
        return label;
    }
}
```

For a simple display label, this approach is usually easier to read and maintain than writing reflection to retrieve `@Label`. When you need to map states to mutable data, `EnumMap<Priority, V>` is a natural choice; for a subset of states, use `EnumSet<Priority>`.

**Use annotations with `enum` values** when declaring metadata for other components, such as states an operation supports, handler groups, configuration, or framework policies. Values constrained by an `enum` type help catch errors at compile time and support refactoring tools.

**Use reflection** when writing tools/frameworks or needing to inspect declarations dynamically. If metadata is looked up repeatedly, you can read and validate it once at startup and store the result in a typed structure, rather than repeating reflection lookups on hot execution paths. When annotations are used for authorization or validation, the enforcement mechanism must still check them in the appropriate runtime context.

These Java 5 foundations continue to be useful on modern JDKs. Additional annotation capabilities appeared in later versions, such as type-use annotations (`ElementType.TYPE_USE`) from Java 8; do not mistake them for features already present in Java 5.

## 8. Hands-On Practice

Extend the example in section 4 by adding a `CANCELLED` constant to `Stage`, attaching a Vietnamese label with `@Label`, without adding it to `@AllowedStages` on `Workflow.execute()`. Then verify:

- `Stage.class.getEnumConstants()` includes the new constant and reflection reads its label accurately.
- The `EnumSet` constructed from the annotation does not contain `CANCELLED`.
- Calling `getAnnotation(Label.class)` directly on `Stage.class` does not yield the constant's label: you must use the corresponding `Field`.
- Changing `@Retention(RetentionPolicy.RUNTIME)` on `Label` to `CLASS` requires the label-reading code to handle a `null` result.

From this lesson, the practical relationship is: **`enum` represents typed value sets; annotations use those values to describe declarations; reflection reads declarations and metadata surviving at runtime for application code to interpret.**

### API Documentation Worth Consulting

- [`java.lang.Enum`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Enum.html) and [`java.lang.Class`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html).
- [`java.lang.annotation.Retention`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html), [`RetentionPolicy`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/RetentionPolicy.html), and [`Target`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Target.html).
- [`java.lang.reflect.AnnotatedElement`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html), [`Field`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html), and [`Method`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html).
- [`java.util.EnumSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html) and [`EnumMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html).
