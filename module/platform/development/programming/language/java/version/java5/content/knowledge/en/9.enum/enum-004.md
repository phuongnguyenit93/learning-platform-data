# Initialization Rules and Static Field References in Enums

## 1. The Problem to Understand

Since Java 5, `enum` has been a special class type used to represent a named, predefined set of values. `enum` remains widely used in modern Java: processing states, event types, operation permissions, simple strategies, and keys for `EnumMap`/`EnumSet`.

An `enum` can have constructors, instance fields, methods, `static` fields, and `static` initializer blocks. A common pitfall is that **enum constants are themselves `static final` fields of the enum type**, and they are created before ordinary `static` fields declared by the programmer. Therefore, a constructor invoked when creating an enum constant cannot assume all `static` data of the enum is already ready.

After this lesson, you will be able to:

- Accurately describe the order of creating enum constants, running constructors, and initializing `static` fields.
- Explain why constructors and instance initializers are restricted from referencing `static` fields of the enum itself.
- Distinguish `static final` from a **constant variable** (compile-time constant variable).
- Identify initialization dependency cycles, including indirect calls through `static` methods.
- Safely build `static` lookup tables only after enum constants have been created.

## 2. How Are Enum Constants Initialized?

Example:

```java
enum TaskState {
    NEW("N"),
    RUNNING("R"),
    DONE("D");

    private final String code;

    TaskState(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }
}
```

Each constant `NEW`, `RUNNING`, `DONE` represents **a single unique object** created when the enum class is initialized. According to JLS §8.9.3, each constant name corresponds to an implicitly declared `public static final TaskState` field. These implicit fields are declared in the order of the enum constants, **before** explicit `static` fields written after the `;`.

When an enum class needs to be initialized, the execution flow is essentially:

1. The JVM prepares the class, during which `static` fields without a running initializer usually hold default values (e.g., `null` for references, `0` for `int`). **Constant variables** follow special initialization rules and receive their constant values early.
2. Enum constants are created one by one in declaration order. For each constant, instance initialization and the enum constructor execute to establish that object's state.
3. After the enum constants, initializers of explicit `static` fields and `static { ... }` blocks run in textual order of appearance inside the enum body.
4. Once class initialization completes, external code can use the constants and the completed `static` data.

Typical ordering diagram:

```text
Bắt đầu khởi tạo TaskState
  |
  +-- Constant variable: giá trị hằng được gán sớm (nếu có)
  |
  +-- Tạo NEW       -> khởi tạo instance -> constructor("N")
  +-- Tạo RUNNING   -> khởi tạo instance -> constructor("R")
  +-- Tạo DONE      -> khởi tạo instance -> constructor("D")
  |
  +-- Chạy initializer của trường static tường minh
  +-- Chạy static block theo thứ tự khai báo
  |
  +-- Hoàn tất khởi tạo TaskState
```

At the application level, accessing `TaskState.NEW` or calling `TaskState.values()` for the first time usually triggers the JVM to initialize `TaskState` if it has not been initialized yet. Exact details follow class initialization rules in JLS §12.4; Java does not recreate enum constants every time a method is called.

### 2.1. Verifying the Order by Example

```java
enum Stage {
    FIRST("F"),
    SECOND("S");

    private final String code;

    Stage(String code) {
        this.code = code;
        System.out.println("constructor " + name());
    }

    private static final String MESSAGE = initMessage();

    private static String initMessage() {
        System.out.println("static field initializer");
        return "ready";
    }

    static {
        System.out.println("static block: " + MESSAGE);
    }
}

public class EnumInitOrderDemo {
    public static void main(String[] args) {
        System.out.println(Stage.SECOND);
    }
}
```

Output on first initialization of `Stage`:

```text
constructor FIRST
constructor SECOND
static field initializer
static block: ready
SECOND
```

The constructor runs **once per enum constant**; `static` initializers and `static` blocks run **once per class** when the class is initialized. The example only uses `println` for illustration; real constructors should focus on assigning instance state and validating parameters.

## 3. Rules Restricting Access to `static` Fields

JLS §8.9.2 specifies: inside an enum's **constructor**, **instance initializer block**, or **instance field initializer**, directly referencing a `static` field **declared in the same enum** is a compile-time error, **unless that field is a constant variable**.

Three restricted locations:

| Location | Example | Can it directly read a non-constant-variable `static` field of the same enum? |
| --- | --- | --- |
| Constructor | `State() { ... }` | No |
| Instance field initializer | `private final int x = counter;` | No |
| Instance initializer block | `{ counter++; }` | No |
| Static field initializer | `static final Map<?, ?> m = ...;` | Yes, but initialization order must be observed |
| Static initializer block | `static { ... }` | Yes, once the required data has been initialized |

Example that **does not compile**:

```java
import java.util.HashMap;
import java.util.Map;

enum BadState {
    OPEN, CLOSED;

    private static final Map<String, BadState> INDEX =
            new HashMap<String, BadState>();

    BadState() {
        // LỖI BIÊN DỊCH: tham chiếu trực tiếp INDEX từ enum constructor
        INDEX.put(name(), this);
    }
}
```

Even though `INDEX` has `static final`, it is **not a constant variable**. If this code were allowed to run, while `OPEN` is being created, the initializer `new HashMap<...>()` after the enum constant list has not run yet; `INDEX` would still be `null`. The rule above catches this bug at compile time.

This restriction also applies to the enum constants themselves, because they are `static` fields of the enum:

```java
enum Mode {
    FAST(true), SAFE(false);

    private final boolean fast;

    Mode(boolean fast) {
        this.fast = fast;
        // if (this == FAST) { ... } // LỖI: tham chiếu trường static FAST
    }
}
```

**Solution:** pass the necessary data through constructor parameters such as `FAST(true)`, and store it in a `final` instance field. Do not rely on whether another enum constant has already been created.

## 4. When Is `static final` Considered a Constant Variable?

`final` means a reference or variable cannot be reassigned after initialization; **it does not automatically make the initializer run early**. Under JLS §4.12.4, a *constant variable* must be a `final` variable of primitive type or `String` that is initialized with a **constant expression** per JLS §15.29.

Example:

```java
enum RetryPolicy {
    QUICK(1),
    NORMAL(3);

    private static final int MAX_ATTEMPTS = 5;          // constant variable
    private static final String PREFIX = "retry-";      // constant variable

    // Không phải constant variable, dù khai báo static final:
    private static final Integer BOXED_MAX = 5;
    private static final int PARSED_MAX = Integer.parseInt("5");

    private final String label;

    RetryPolicy(int attempts) {
        if (attempts > MAX_ATTEMPTS) { // HỢP LỆ
            throw new IllegalArgumentException("Too many attempts");
        }
        this.label = PREFIX + attempts; // HỢP LỆ

        // System.out.println(BOXED_MAX); // LỖI BIÊN DỊCH
        // System.out.println(PARSED_MAX); // LỖI BIÊN DỊCH
    }

    public String label() {
        return label;
    }
}
```

| Field Declaration | Constant variable? | Readable from enum constructor? |
| --- | --- | --- |
| `static final int LIMIT = 10;` | Yes | Yes |
| `static final long TIMEOUT = 5L * 1000;` | Yes | Yes |
| `static final String PREFIX = "ID-";` | Yes | Yes |
| `static final Integer LIMIT = 10;` | No: `Integer` is a reference type, not `String` | No |
| `static final int LIMIT = compute();` | No: method call | No |
| `static final List<String> NAMES = ...;` | No: object reference | No |
| `static int count = 0;` | No: not `final` | No |

If a configuration value needed to construct each enum constant is a constant variable, accessing it directly from the constructor is valid. If it is an object or a runtime-computed value, pass it into the constructor, or build the auxiliary structure after the constants already exist.

## 5. Dangerous Pitfall: Indirect Calls via a `static` Method

The compiler check targets **direct references to `static` fields from restricted locations**. Calling a `static` method from a constructor may compile, yet that method can still access an uninitialized field.

```java
import java.util.HashMap;
import java.util.Map;

enum UnsafeStatus {
    PENDING, COMPLETE;

    private static final Map<String, UnsafeStatus> INDEX =
            new HashMap<String, UnsafeStatus>();

    UnsafeStatus() {
        register(this); // Lời gọi hợp lệ về cú pháp, nhưng nguy hiểm
    }

    private static void register(UnsafeStatus item) {
        INDEX.put(item.name(), item); // INDEX vẫn null lúc tạo PENDING
    }
}
```

When the enum initializes, `PENDING`'s constructor calls `register(this)` before `INDEX = new HashMap<...>()` executes. Thus the code hits a `NullPointerException` during class initialization; on first access, the failure may surface as `ExceptionInInitializerError` with root cause `NullPointerException`. After one failed initialization, subsequent uses may even encounter `NoClassDefFoundError` because the class is in an erroneous initialization state.

A `static` method does not cause a `static` field to be initialized earlier. If a constructor calls such a method, inspect **the entire call chain**, including indirect helpers elsewhere, to avoid initialization dependency cycles.

## 6. Correct Pattern: Building a Lookup Table After Enum Constants

A common need is looking up an enum by a code stored in a database or exchanged via an API. The safe design is for each constant to receive its code via the constructor and only **afterward** populate the lookup table in a `static` block.

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

enum JobStatus {
    NEW("N"),
    RUNNING("R"),
    DONE("D");

    private static final int MAX_CODE_LENGTH = 4; // constant variable
    private final String code;
    private static final Map<String, JobStatus> BY_CODE;

    JobStatus(String code) {
        if (code == null || code.length() > MAX_CODE_LENGTH) {
            throw new IllegalArgumentException("Invalid status code");
        }
        this.code = code;
    }

    public String code() {
        return code;
    }

    static {
        Map<String, JobStatus> temp = new HashMap<String, JobStatus>();
        for (JobStatus status : values()) {
            if (temp.put(status.code, status) != null) {
                throw new IllegalStateException("Duplicate status code: " + status.code);
            }
        }
        BY_CODE = Collections.unmodifiableMap(temp);
    }

    public static JobStatus fromCode(String code) {
        JobStatus status = BY_CODE.get(code);
        if (status == null) {
            throw new IllegalArgumentException("Unknown status code: " + code);
        }
        return status;
    }
}

public class JobStatusDemo {
    public static void main(String[] args) {
        System.out.println(JobStatus.fromCode("R")); // RUNNING
        System.out.println(JobStatus.DONE.code());    // D
        System.out.println(JobStatus.fromCode("R") == JobStatus.RUNNING); // true
    }
}
```

Why this is safe:

1. `NEW("N")`, `RUNNING("R")`, `DONE("D")` set each `code` in a `final` instance field; the constructor only references `MAX_CODE_LENGTH`, which is a constant variable.
2. When the `static` block executes, **all enum constants have already been created**. Calling `values()` can enumerate all constants.
3. The `temp` map is built locally, detects duplicate codes, and is then wrapped with `Collections.unmodifiableMap`.
4. The `BY_CODE` field is assigned once after data validation; once class initialization succeeds, `fromCode` only reads the completed map.

Note: `Collections.unmodifiableMap` creates a *view* that disallows modification through that view; keeping `temp` scoped solely to the `static` block leaves the application no remaining handle to mutate the underlying map. Since both the `String` keys and `enum` values here are immutable, the result is a stable lookup table.

If the keys are **the enum type itself**, `EnumMap<JobStatus, Value>` or `EnumSet<JobStatus>` is usually more suitable than `HashMap`/`HashSet`. But when looking up from a string code like `"R"`, `Map<String, JobStatus>` is a sensible model.

## 7. Distinguishing Initialization Order of `static` Fields and `static` Blocks

Inside the enum body, ordinary `static` fields and `static` blocks execute in **textual order after the constant list**. Only constant variables are the important exception because they are assigned early.

```java
enum Settings {
    DEFAULT;

    private static final String FIRST = build("first");

    static {
        System.out.println("block sees: " + FIRST); // first
    }

    private static final String SECOND = build("second");

    private static String build(String input) {
        System.out.println("init " + input);
        return input;
    }

    public static String second() {
        return SECOND;
    }
}
```

The execution order during initialization is: create `DEFAULT`, assign `FIRST` via `build("first")`, run the `static` block, then assign `SECOND`. Because `build(...)` is a method call, `FIRST` and `SECOND` are **not** constant variables even though both are `static final String`.

Do not call an initializer helper method that internally relies on a `static` field that will only be assigned in a later step. For example, `static final Map ... = createMap()` is safe when `createMap()` only uses already-created constants and does not depend on other fields that are not yet ready; whether the helper method is written earlier or later in the source file does not change initializer execution order.

## 8. Practice Scenarios

**Case A: Constructor parameters instead of reading a global map**

```java
enum AccessLevel {
    GUEST(0), MEMBER(10), ADMIN(100);

    private final int weight;

    AccessLevel(int weight) {
        this.weight = weight;
    }

    public int weight() {
        return weight;
    }
}
```

This is the right approach when data belongs tightly to each enum constant. `weight` is a `final` instance field initialized in the constructor, with no `static` dependencies.

**Case B: Initializing a constant set after creating enum constants**

```java
import java.util.EnumSet;
import java.util.Set;

enum Operation {
    READ, WRITE, DELETE;

    private static final Set<Operation> MUTATING =
            EnumSet.of(WRITE, DELETE);

    public boolean mutatesData() {
        return MUTATING.contains(this);
    }
}
```

Initializing `MUTATING` in a `static` field after the constant list is safe; the expression executes after the constants have been created. If you need to prevent other parts of the program from modifying the set, keep the set `private` and do not return the mutable reference directly; for more sensitive configuration data, wrap it with `Collections.unmodifiableSet`.

The example above also reinforces a design rule: use `EnumSet` for a finite set of enum values. This structure still has its place in modern Java.

**Case C: Calling `values()` from a constructor**

Do not build a lookup table using `values()` inside an enum constructor. At that point the class is still being initialized; there is no guarantee that all constants are ready. Keep iterating over `values()` inside a `static` initializer or in methods called **after** the class has successfully initialized.

## 9. Summary of Rules to Remember

| Situation | Verdict | Recommended Action |
| --- | --- | --- |
| Enum constructor assigns a `final` instance field from a parameter | Valid | Keep per-constant state on the instance |
| Constructor reads `static final int LIMIT = 5` | Valid | This is a constant variable |
| Constructor reads a `static final Map` of the same enum | Compile-time error | Move processing to a static initializer after the constant list |
| Instance field initializer reads a non-constant-variable `static` field of the same enum | Compile-time error | Initialize from parameters or compute afterward |
| Constructor calls a static helper, helper reads an uninitialized map | May compile but fails at runtime | Eliminate the dependency cycle; build table after constants are ready |
| Static block iterates `values()` to build an index | Valid when block runs after constants | Build the index once and check uniqueness |
| Using `static final` for an object expecting early initialization | Not guaranteed | Distinguish `final` from a constant variable |

When reviewing an enum with `static` data, trace the timing of enum constant creation and the execution order of initializers. Any data used by a constructor must be ready when the constructor runs. If you need to construct a structure based on all enum constants, the `static` initialization section after the constant list is the right place.

## References

- [Java Language Specification, Java SE 26 – §8.9 Enum Classes, §8.9.2 Enum Body Declarations and §8.9.3 Enum Members](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.9.2) — restrictions on `static` field references, implicit ordering of constants, and examples of fixing initialization cycles.
- [Java Language Specification, Java SE 26 – §4.12.4 `final` Variables](https://docs.oracle.com/javase/specs/jls/se26/html/jls-4.html#jls-4.12.4) — definition of a constant variable.
- [Java Language Specification, Java SE 26 – §12.4 Initialization of Classes and Interfaces](https://docs.oracle.com/javase/specs/jls/se26/html/jls-12.html#jls-12.4) — timing and mechanism of class initialization.
- [Java SE 26 API – `EnumMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/EnumMap.html) and [`EnumSet`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/EnumSet.html) — appropriate data structures for enum keys or value sets.
