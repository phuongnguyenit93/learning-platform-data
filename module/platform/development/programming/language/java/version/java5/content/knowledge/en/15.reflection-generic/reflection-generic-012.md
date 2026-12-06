# Identifying Enum Classes and Retrieving Enum Constants

When writing ordinary application code, we know the name of an `enum` type upfront and can call `OrderStatus.values()` to get its constants. However, a reflection library, UI generator, or configuration processor sometimes receives only a `Class<?>`. In that case, the program must determine **whether the described type is an enum**, and if so, **which enum constants are declared**.

The two core APIs are:

- `Class.isEnum()`: checks whether the `Class<?>` object represents **a declared enum type**.
- `Class.getEnumConstants()`: returns **an array of enum constants in declaration order**, or `null` if the `Class` object does not represent an enum type.

This lesson belongs to the **Reflection generic** chapter in the `JAVA_VERSION_JAVA5` module. Reflection and enums have been supported since Java 5; these APIs remain useful in modern Java for generating forms, reading configuration, building registries, and inspecting metadata in a type-safe manner. Examples focus on techniques still applicable today while clarifying tricky cases when an enum has constant-specific class bodies.

## 1. Distinguishing an Enum, an Enum Constant, and a `Class` Object

Consider the declaration:

```java
enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED
}
```

Here:

1. `OrderStatus` is the **enum type**.
2. `OrderStatus.PAID` is **an enum constant**, i.e., an object of type `OrderStatus`.
3. `OrderStatus.class` is the **`Class<OrderStatus>` object** describing the `OrderStatus` type at runtime.

Do not confuse checking for an **enum type** with checking whether **a value is an enum constant**:

```java
Class<OrderStatus> type = OrderStatus.class;
OrderStatus value = OrderStatus.PAID;

System.out.println(type.isEnum());               // true
System.out.println(value instanceof Enum<?>);    // true
System.out.println(value.getDeclaringClass()
    == OrderStatus.class);                        // true
```

`isEnum()` applies to `Class`; `instanceof Enum<?>` applies to an **object**; `getDeclaringClass()` applies to **an enum constant** and returns the enum type that declared that constant.

## 2. Identifying Enum Types with `Class.isEnum()`

`Class.isEnum()` returns `true` when the `Class` object represents an actual enum type, including an enum type with no constants. Ordinary classes, interfaces, arrays, and `java.lang.Enum` itself are not **concrete enum declarations**.

```java
public class IsEnumDemo {
    enum Priority {
        LOW, MEDIUM, HIGH
    }

    enum Empty {
    }

    public static void main(String[] args) {
        System.out.println(Priority.class.isEnum()); // true
        System.out.println(Empty.class.isEnum());    // true
        System.out.println(String.class.isEnum());   // false
        System.out.println(Enum.class.isEnum());     // false
        System.out.println(Priority[].class.isEnum()); // false
    }
}
```

An important point is that `Enum.class` is the **base class** of all enums, yet `Enum.class.isEnum()` is still `false`. Furthermore, a type indirectly inheriting from `Enum` does not necessarily mean that `Class` object is the declared enum type itself, especially when a constant has its own class body (see section 5).

**Do not replace `isEnum()` with `Enum.class.isAssignableFrom(candidate)` if the goal is to identify a declared enum type.** `isAssignableFrom` only checks type relationships; that check also accepts `Enum.class` itself and anonymous subclasses of enum constants.

## 3. Retrieving the Constant List with `getEnumConstants()`

Method signature:

```java
public T[] getEnumConstants()
```

When `Class<T>` is an enum type, `getEnumConstants()` returns a `T[]` array. For non-enum classes, the result is `null`, **not an empty array**.

**Standalone runnable example:**

```java
import java.util.Arrays;

public class EnumConstantsDemo {
    enum OrderStatus {
        NEW, PAID, SHIPPED, CANCELLED
    }

    enum Empty {
    }

    public static void main(String[] args) {
        Class<OrderStatus> type = OrderStatus.class;
        OrderStatus[] constants = type.getEnumConstants();

        System.out.println(Arrays.toString(constants));
        // [NEW, PAID, SHIPPED, CANCELLED]

        System.out.println(Empty.class.isEnum()); // true
        System.out.println(Empty.class.getEnumConstants().length); // 0

        System.out.println(String.class.getEnumConstants() == null);
        // true
    }
}
```

Properties of the resulting array:

- Contains **all declared enum constants**, in **the order they appear in the declaration**.
- When the enum has no constants, the array has length **`0`**.
- When the type is not an enum, the method returns **`null`**.
- Has type `OrderStatus[]` if the type token has type `Class<OrderStatus>`; with `Class<?>`, the compile-time type of the elements is usually not specific enough for business logic.
- This is a result array for the caller; mutating elements in this array does not create or remove constants of the enum type.

Declaration order helps present lists consistently in UIs, but **you should not use order/`ordinal()` as a persistent identifier in a database**: adding or reordering constants can change the ordering.

## 4. When You Only Have `Class<?>`: Check First, Then Process Constants

A general-purpose tool typically receives `Class<?>` instead of `Class<MyEnum>`. Guard reading the array with `isEnum()`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class EnumInspector {
    private EnumInspector() {
    }

    public static List<String> constantNames(Class<?> candidate) {
        Objects.requireNonNull(candidate, "candidate");
        if (!candidate.isEnum()) {
            throw new IllegalArgumentException(
                "Kiểu không phải enum: " + candidate.getName()
            );
        }

        Object[] constants = candidate.getEnumConstants();
        List<String> names = new ArrayList<>(constants.length);

        for (Object constant : constants) {
            Enum<?> value = (Enum<?>) constant;
            names.add(value.name());
        }
        return List.copyOf(names);
    }

    enum Priority {
        LOW, MEDIUM, HIGH
    }

    public static void main(String[] args) {
        System.out.println(constantNames(Priority.class));
        // [LOW, MEDIUM, HIGH]

        // constantNames(String.class);
        // -> IllegalArgumentException
    }
}
```

Because `isEnum()` has confirmed the type is an enum, each object in the array can be handled through `Enum<?>` without assuming a specific business enum type. The `name()` and `ordinal()` methods are defined commonly on `java.lang.Enum`.

Returning `List.copyOf(names)` creates a list unmodifiable through the returned reference; this approach suits providing enum name lists as **read-only metadata**. `List.copyOf` was introduced in Java 10, and this code targets modern Java; enum identification still relies on APIs introduced in Java 5.

Do not use `candidate.getEnumConstants().length` directly without checking the type first, because non-enum classes return `null` and will cause a `NullPointerException`.

## 5. Special Case: Constant-Specific Class Bodies

An enum constant can have a **constant-specific class body** to implement behavior different from the remaining constants:

```java
public class EnumSubclassDemo {
    enum Operation {
        ADD {
            @Override
            int apply(int left, int right) {
                return left + right;
            }
        },
        MULTIPLY {
            @Override
            int apply(int left, int right) {
                return left * right;
            }
        };

        abstract int apply(int left, int right);
    }

    public static void main(String[] args) {
        Operation operation = Operation.ADD;

        System.out.println(Operation.class.isEnum()); // true
        System.out.println(operation.getClass().isEnum()); // false
        System.out.println(operation.getClass().getEnumConstants() == null);
        // true

        System.out.println(operation.getDeclaringClass()
            == Operation.class); // true

        System.out.println(operation.getDeclaringClass().isEnum()); // true
        System.out.println(operation.apply(2, 3)); // 5
    }
}
```

Because `ADD` has its own class body, `operation.getClass()` describes the **anonymous subclass** used to implement the constant's specific behavior. That subclass is not the **declared enum type**, so `isEnum()` returns `false` and `getEnumConstants()` returns `null`.

To find **all constants of the same enum type** from an `Enum<?>` object, start with:

```java
Enum<?> value = EnumSubclassDemo.Operation.ADD;
Class<?> enumType = value.getDeclaringClass();
Object[] all = enumType.getEnumConstants();

System.out.println(all.length); // 2
```

**Rule to remember:** `value.getDeclaringClass()` is the right choice when you need the enum type declaring a constant. `value.getClass()` returns the actual runtime class, which may be an anonymous subclass and unsuitable for retrieving the enum constant list.

## 6. `values()` and `getEnumConstants()`: How Are They Alike and Different?

Every enum declaration has a compiler-provided `values()` method:

```java
OrderStatus[] values = OrderStatus.values();
```

Meanwhile, the `Class<OrderStatus>` object has the general reflection method:

```java
OrderStatus[] constants = OrderStatus.class.getEnumConstants();
```

| Criterion | `OrderStatus.values()` | `OrderStatus.class.getEnumConstants()` |
| --- | --- | --- |
| Is the enum type known upfront in code? | Yes, `OrderStatus` is written explicitly | May be known, or only held as `Class<?>` at runtime |
| Where does the method live? | Static method compiler-generated on the specific enum | Instance method on `java.lang.Class` |
| Result for an enum | Array of constants in declaration order | Array of constants in declaration order |
| Result for a non-enum type | No corresponding `values()` | `null` |
| Typical use case | Business code knowing the enum type | Frameworks, reflection, code using dynamic types |

When the enum name is already known in source code, `values()` is usually simpler and easier to read. When you only have `Class<?>`, `getEnumConstants()` avoids having to look up and invoke the `values` method via reflection.

There is no need to call `getDeclaredMethod("values")` just to retrieve enum constants. `Class.getEnumConstants()` already provides a purposeful API for this need.

## 7. Generic Methods: Preserving Enum Types in APIs

When the caller has `Class<E>` with the bound `E extends Enum<E>`, you can write an API returning properly typed elements:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public final class EnumCatalog {
    private EnumCatalog() {
    }

    public static <E extends Enum<E>> List<E> constants(
            Class<E> enumType) {
        Objects.requireNonNull(enumType, "enumType");
        E[] constants = enumType.getEnumConstants();

        if (constants == null) {
            throw new IllegalArgumentException(
                "Đối số phải là kiểu enum được khai báo"
            );
        }
        return List.copyOf(Arrays.asList(constants));
    }

    enum Level {
        BASIC, STANDARD, PREMIUM
    }

    public static void main(String[] args) {
        List<Level> levels = constants(Level.class);
        System.out.println(levels); // [BASIC, STANDARD, PREMIUM]
    }
}
```

Key points:

- `<E extends Enum<E>>` expresses the generic relationship of enum types in Java.
- `Class<E>` acts as a **type token**, helping the compiler infer the type `List<Level>` from `Level.class`.
- `getEnumConstants()` has return type `E[]` thanks to the generic information on `Class<E>`.
- `List.copyOf(...)` returns a read-only list by contract and disallows modifying elements in the list.
- Checking for a `null` result remains useful at boundaries with raw-type code or inadequately type-checked reflection operations.

There is no `Class<List<Level>>` type via a literal `List<Level>.class`. Enum reflection lets you discover **the set of constants of a specific enum**, yet does not eliminate the *type erasure* limitations of generics.

## 8. Reading Additional Metadata from Constants with `Field.isEnumConstant()`

`getEnumConstants()` is the best choice if you only need the **list of constants**. When needing to check metadata on each **constant declaration** (e.g., `@Deprecated` or a business annotation), you can use `Field` and `Field.isEnumConstant()`.

```java
import java.lang.reflect.Field;

public class EnumFieldsDemo {
    enum PaymentState {
        CREATED,
        CONFIRMED,
        CANCELLED;

        private final String group = "payment";
    }

    public static void main(String[] args) {
        for (Field field : PaymentState.class.getDeclaredFields()) {
            if (field.isEnumConstant()) {
                System.out.println(field.getName());
            }
        }
    }
}
```

The output includes the three names `CREATED`, `CONFIRMED`, `CANCELLED`. The `group` field is not an enum constant, so `isEnumConstant()` is `false`.

Distinctions:

| API | What Is It Used For? |
| --- | --- |
| `Class.getEnumConstants()` | Retrieve objects of all enum constants, in exact declaration order |
| `Field.isEnumConstant()` | Identify whether a field is an enum constant declaration |
| `Field.getAnnotation(...)` | Read annotations attached to a field declaration, including enum constants |
| `Enum.name()` | Get the declared name of an enum constant |
| `Enum.getDeclaringClass()` | Get the enum type declaring the constant |

The order returned by `getDeclaredFields()` **is not guaranteed to follow declaration order**. If enum order is needed for display, use `getEnumConstants()`; only use `Field` to supplement metadata of the corresponding constant.

Example combining **constants and annotations**:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.reflect.Field;

public class EnumAnnotationDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @interface Label {
        String value();
    }

    enum State {
        @Label("Mới tạo") NEW,
        @Label("Đã xử lý") DONE
    }

    public static void main(String[] args)
            throws NoSuchFieldException {
        for (State constant : State.class.getEnumConstants()) {
            Field field = State.class.getDeclaredField(constant.name());
            Label label = field.getAnnotation(Label.class);
            System.out.println(constant.name() + ": " + label.value());
        }
    }
}
```

In this case, the `@Label` annotation has `RUNTIME` retention so reflection can read it. You must check `label != null` if not every constant is guaranteed to have the annotation. For required metadata, a missing annotation should be handled as a clear configuration error, avoiding `NullPointerException` when calling `label.value()`.

## 9. Finding a Constant by Name: `Enum.valueOf` and Naming Rules

To look up a constant when **the enum type is already known**, you do not need to iterate through the array yourself:

```java
enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED
}

OrderStatus status =
    Enum.valueOf(OrderStatus.class, "PAID");

System.out.println(status == OrderStatus.PAID); // true
```

`Enum.valueOf(Class<T>, String)` takes a `Class<T>` type token with `T extends Enum<T>` and finds the constant by **exact declared name**, case-sensitively. If the name does not exist or is empty, it throws `IllegalArgumentException`; if the passed name is `null`, it throws `NullPointerException`.

```java
// Không tìm thấy "paid" vì tên đúng là "PAID":
// Enum.valueOf(OrderStatus.class, "paid");
```

You can wrap the input-handling logic:

```java
import java.util.Optional;

public final class EnumParser {
    private EnumParser() {
    }

    public static <E extends Enum<E>> Optional<E> find(
            Class<E> enumType, String name) {
        if (enumType == null || name == null) {
            return Optional.empty();
        }
        try {
            return Optional.of(Enum.valueOf(enumType, name));
        } catch (IllegalArgumentException ignored) {
            return Optional.empty();
        }
    }
}
```

The method above maintains **exact matching** and does not automatically convert case. If the system has rules accepting `paid` or `Paid`, input normalization must be explicitly defined. In systems with external codes that need long-term compatibility, use an **explicit identifier code per constant** or a dedicated mapping table instead of relying on storing `ordinal()` or forever depending on enum names that might change during refactoring.

### `name()` Differs from `toString()`

`name()` returns the **declared name** of the constant. `toString()` can be overridden to return a friendly label:

```java
enum Result {
    SUCCESS {
        @Override
        public String toString() {
            return "Thành công";
        }
    },
    FAILED
}

System.out.println(Result.SUCCESS.name());     // SUCCESS
System.out.println(Result.SUCCESS.toString()); // Thành công
```

`Enum.valueOf(Result.class, "Thành công")` will **not** find the constant, because it uses the declared name `SUCCESS` rather than the `toString()` output. For user display, labels can be internationalized separately; when identifying constants in Java, use `name()` or a stable code specified by the API.

## 10. Dynamically Loaded Enum Classes: Validate Before Use

In some applications, class names are read from a **trusted** configuration. You can obtain `Class<?>` via `Class.forName(...)` and then check:

```java
public final class ConfiguredEnumInspector {
    private ConfiguredEnumInspector() {
    }

    public static String[] enumNames(String className)
            throws ClassNotFoundException {
        Class<?> candidate = Class.forName(className);

        if (!candidate.isEnum()) {
            throw new IllegalArgumentException(
                "Không phải kiểu enum: " + className
            );
        }

        Object[] values = candidate.getEnumConstants();
        String[] names = new String[values.length];
        for (int i = 0; i < values.length; i++) {
            names[i] = ((Enum<?>) values[i]).name();
        }
        return names;
    }
}
```

`Class.forName(String)` can trigger class initialization when the class is loaded. Do not let users arbitrarily specify class names for the application to load and initialize without clear restriction rules. For internal configuration, you can pre-register permitted enums using `Map<String, Class<? extends Enum<?>>>` or an equivalent registry, and then operate on verified type tokens.

**Do not confuse checking an enum with validating input data.** Knowing a class is an enum does not guarantee that a configuration string matches a constant name, that a constant has a required annotation, or that a business operation is permitted to use that constant. Additional checks must be performed according to the application's contract.

## 11. Relationship with `EnumSet` and `EnumMap`

When an enum type is known at compile time, specialized collections are the natural choice:

```java
import java.util.EnumMap;
import java.util.EnumSet;

enum Permission {
    READ, WRITE, DELETE
}

EnumSet<Permission> all = EnumSet.allOf(Permission.class);

EnumMap<Permission, String> descriptions =
    new EnumMap<>(Permission.class);
descriptions.put(Permission.READ, "Đọc dữ liệu");
descriptions.put(Permission.WRITE, "Ghi dữ liệu");
descriptions.put(Permission.DELETE, "Xóa dữ liệu");
```

`EnumSet.allOf(Permission.class)` also creates a set containing all enum constants, yet the result is **a mutable `EnumSet<Permission>`**, whereas `Permission.class.getEnumConstants()` returns a **`Permission[]` array**. Choose the API by purpose: **metadata**, **permission set**, or **enum-keyed map**.

If you only have `Class<?>` from reflection and need to create a concretely typed `EnumSet`/`EnumMap`, design an appropriate generic API or delegate collection creation to a component that knows the enum type. Avoid unchecked casts merely to satisfy a signature.

## 12. Common Mistakes and Fixes

| Mistake | Cause | How to Handle |
| --- | --- | --- |
| `getEnumConstants()` returns `null` and calling `length` | Passed type is not an enum | Check `isEnum()` first |
| `getClass().isEnum()` is `false` even when holding an enum constant | Constant has its own class body; runtime class is an anonymous subclass | Use `getDeclaringClass()` |
| `Enum.class.isEnum()` is `false` | `Enum` is the base class, not an enum declaration | Use the token of the concrete enum |
| `Enum.class.isAssignableFrom(type)` returns `true` for unwanted cases | Only checks inheritance relationship | Use `Class.isEnum()` to identify declared enums |
| `getDeclaredFields()` includes ordinary or internal fields | Scans all fields of the class | Filter with `Field.isEnumConstant()`; if only constants are needed, use `getEnumConstants()` |
| Constant not found via `Enum.valueOf` | Wrong name, case mismatch, or using `toString()` label | Match `name()` or an explicit mapping code |
| Stored constant names/`ordinal()` change meaning | Reordering or renaming constants | Use a stable external code when long-term persistence is needed |
| Trying to pass `Class<?>` to an API requiring `Class<E extends Enum<E>>` | Insufficient type info at compile time | Use a generic/type-token API with proper bounds or iterate as `Enum<?>` |
| Reflection misses annotations on constants | Annotation does not use `RUNTIME` retention or field lacks annotation | Declare proper retention and handle missing cases |
| Iterating in `getDeclaredFields()` order | Reflection does not guarantee field ordering | Iterate `getEnumConstants()` when declaration order is needed |

## 13. Self-Practice: Correctly Identifying Enums

Consider the following code:

```java
enum Mode {
    BASIC,
    CUSTOM {
        @Override
        String label() {
            return "Tùy chỉnh";
        }
    };

    String label() {
        return name();
    }
}

Class<?> first = Mode.class;
Class<?> second = Mode.CUSTOM.getClass();
Class<?> third = Mode.CUSTOM.getDeclaringClass();
```

Predict the results of:

1. `first.isEnum()`.
2. `second.isEnum()`.
3. `third.isEnum()`.
4. `second.getEnumConstants() == null`.
5. `third.getEnumConstants().length`.
6. `Mode.CUSTOM.toString()` and `Mode.CUSTOM.name()`.

**Answers:**

| Question | Result | Explanation |
| --- | --- | --- |
| 1 | `true` | `Mode.class` represents the enum declaration |
| 2 | `false` | `CUSTOM` has an anonymous subclass created by its own class body |
| 3 | `true` | `getDeclaringClass()` returns `Mode.class` |
| 4 | `true` | The anonymous subclass is not a declared enum type |
| 5 | `2` | Enum `Mode` has two constants: `BASIC` and `CUSTOM` |
| 6 | `CUSTOM` and `CUSTOM` | `toString()` is not overridden in the example, so it uses the default name; `label()` returns "Tùy chỉnh" |

**Extension exercise:** write a function `List<String> names(Class<?> candidate)` using `isEnum()` and `getEnumConstants()`, returning an unmodifiable list of names when the type is valid. Test sequentially with `Mode.class`, `String.class`, `Mode.CUSTOM.getClass()`, and `Mode.CUSTOM.getDeclaringClass()`. Explain why the last two values lead to different results.

## 14. Takeaways for Applying in Modern Java

1. **Check for a declared enum type:** use `Class.isEnum()` on the available type token.
2. **Retrieve all constants:** use `Class.getEnumConstants()`; check for `null` on non-enum types, and use length `0` to recognize an empty enum.
3. **Given an enum constant:** use `Enum.getDeclaringClass()` to retrieve the original enum type; do not rely on `getClass()` if the constant has its own class body.
4. **Enum type known in code:** prefer `MyEnum.values()`; for a dynamic type token, use `getEnumConstants()`.
5. **Need metadata on constant declarations:** use `Field.isEnumConstant()` and `Field.getAnnotation(...)`; do not rely on the ordering of `getDeclaredFields()`.
6. **Look up a constant by name:** use `Enum.valueOf(MyEnum.class, name)` and handle invalid names; distinguish `name()` from `toString()` and avoid storing `ordinal()` as a persistent identifier.
7. **Building generic APIs:** pass `Class<E>` with `E extends Enum<E>` so the compiler preserves the element type, and only use reflection when working with types unknown upfront.

Clearly understanding the difference between a **declared enum type**, an **enum constant object**, and the **runtime class of a constant with its own class body** is the foundation for using reflection accurately. `isEnum()` and `getEnumConstants()` provide a direct, clear way to identify and enumerate enums that remains well suited for today's Java tools.
