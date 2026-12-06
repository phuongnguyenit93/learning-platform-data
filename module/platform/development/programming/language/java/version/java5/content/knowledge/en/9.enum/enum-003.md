# Fields, Constructors, and Methods in Enums

`enum` (enumerated type) was introduced into Java in version 5 and remains an important tool in modern Java. An `enum` is not merely a list of constant names: **each enum constant is a strongly typed object** that can carry its own data, be initialized via a constructor, and provide methods describing business rules.

This lesson belongs to the **Enum** chapter of the **JAVA_VERSION_JAVA5** module. The goal is to build enums with clear data and behavior, leveraging Java 5 syntax alongside `EnumSet`, `EnumMap`, `switch`, and generics that remain widely used. The examples prioritize practices that are still appropriate today: immutable state, stable identifiers, input validation, and avoiding reliance on declaration order.

## 1. From a Collection of Constants to a Type with Data and Behavior

A basic enum:

~~~java
enum OrderStatus {
    CREATED,
    PAID,
    SHIPPED,
    COMPLETED,
    CANCELLED
}
~~~

Each name such as `OrderStatus.PAID` is an object of type `OrderStatus`. Compared to standalone `int` or `String` constants, enums allow the compiler to perform type checking and only accept declared values.

When you need to represent additional data codes, display labels, or state transition rules, you can place **fields**, **constructors**, and **methods** directly inside the enum:

~~~mermaid
classDiagram
    class OrderStatus {
      <<enumeration>>
      CREATED
      PAID
      SHIPPED
      COMPLETED
      CANCELLED
      -String code
      -String label
      -boolean terminal
      +getCode() String
      +getLabel() String
      +isTerminal() boolean
      +canTransitionTo(OrderStatus) boolean
      +fromCode(String) OrderStatus
    }
~~~

Think of an enum as a *domain type* representing a valid set of values and their behavior. Not every list of strings needs an enum: an enum fits when the value set is relatively fixed and managed by source code.

## 2. Declaring Fields and Constructors in an Enum

The complete example below describes an order lifecycle. The `code` is used for exchanging data externally, `label` serves as a display illustration, and `terminal` indicates a final state.

~~~java
public enum OrderStatus {
    CREATED("CRT", "Đã tạo", false),
    PAID("PAY", "Đã thanh toán", false),
    SHIPPED("SHP", "Đang giao", false),
    COMPLETED("CMP", "Hoàn tất", true),
    CANCELLED("CXL", "Đã hủy", true);

    private final String code;
    private final String label;
    private final boolean terminal;

    OrderStatus(String code, String label, boolean terminal) {
        if (code == null || code.length() == 0 || label == null) {
            throw new IllegalArgumentException("Thông tin trạng thái không hợp lệ");
        }
        this.code = code;
        this.label = label;
        this.terminal = terminal;
    }

    public String getCode() {
        return code;
    }

    public String getLabel() {
        return label;
    }

    public boolean isTerminal() {
        return terminal;
    }

    public boolean canTransitionTo(OrderStatus next) {
        if (next == null) {
            return false;
        }

        switch (this) {
            case CREATED:
                return next == PAID || next == CANCELLED;
            case PAID:
                return next == SHIPPED || next == CANCELLED;
            case SHIPPED:
                return next == COMPLETED;
            case COMPLETED:
            case CANCELLED:
                return false;
            default:
                throw new IllegalStateException(
                    "Chưa xử lý trạng thái: " + name()
                );
        }
    }

    public static OrderStatus fromCode(String code) {
        for (OrderStatus status : values()) {
            if (status.code.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException("Mã trạng thái không tồn tại: " + code);
    }
}
~~~

This is a self-contained enum that compiles from Java 5 onward. Key points to note:

1. **Each constant invokes the constructor:** `CREATED("CRT", "Đã tạo", false)` passes three arguments to `OrderStatus(String, String, boolean)`. This constructor is called by Java when creating the enum constants, not every time a variable references them.
2. **Semicolon after the constant list:** when an enum has fields, constructors, or methods following the constants, terminate the constant list with `;`.
3. **`private final` fields:** each object holds its own values and cannot change after initialization. Data can be read via getters, with no setters provided.
4. **Constructor invariant validation:** ensures every constant created has a valid code and label.
5. **Instance methods:** `getCode()`, `isTerminal()`, and `canTransitionTo(...)` operate on a specific constant; `this` inside `canTransitionTo` is the current state.
6. **Static methods:** `fromCode(...)` looks up a constant by external code and is not tied to any specific constant.

Usage example:

~~~java
OrderStatus current = OrderStatus.fromCode("PAY");

System.out.println(current);              // PAID
System.out.println(current.getCode());    // PAY
System.out.println(current.getLabel());   // Đã thanh toán
System.out.println(current.isTerminal()); // false

boolean allowed = current.canTransitionTo(OrderStatus.SHIPPED);
System.out.println(allowed);              // true

System.out.println(
    OrderStatus.COMPLETED.canTransitionTo(OrderStatus.CREATED)
); // false
~~~

This approach groups **status-related data and rules** in one type, keeping service classes from repeating scattered conditional chains. However, large workflows with multiple actors, permissions, and time-based conditions may need a dedicated service class or state machine model; you should not force all application logic into an enum.

## 3. Rules for Enum Constructors

Enum constructors have different constraints from regular classes:

| Rule | Practical Meaning |
|---|---|
| Constructors cannot be declared `public` or `protected` | Only constants defined inside the enum are valid instances |
| Can be written as `private` or without a modifier | Constructors cannot be called from outside the enum |
| Cannot use `new OrderStatus(...)` | Java automatically creates the instances corresponding to the constants |
| Enum implicitly extends `java.lang.Enum` | Cannot `extends` another class |
| Enum can `implements` interfaces | Can provide shared behavioral contracts |
| Constructors can be overloaded | Constants can use different valid parameter sets |
| Constants are initialized in declaration order | Should not rely on initialization details to trigger side effects |

Example of constructor overloading:

~~~java
enum RetryPolicy {
    NONE(0),
    QUICK(2, 100),
    CAUTIOUS(3, 500);

    private final int maxRetries;
    private final int delayMillis;

    RetryPolicy(int maxRetries) {
        this(maxRetries, 0);
    }

    RetryPolicy(int maxRetries, int delayMillis) {
        if (maxRetries < 0 || delayMillis < 0) {
            throw new IllegalArgumentException("Tham số không hợp lệ");
        }
        this.maxRetries = maxRetries;
        this.delayMillis = delayMillis;
    }

    public int getMaxRetries() {
        return maxRetries;
    }

    public int getDelayMillis() {
        return delayMillis;
    }
}
~~~

`NONE(0)` calls the single-parameter constructor, which delegates using `this(maxRetries, 0)`. Other constants call the two-parameter constructor directly. This design works well when multiple constants share clear default values.

**Note on initialization order:** enum objects are created before most programmer-declared `static` fields. Enum constructors and instance initializers cannot directly reference a `static` field of the same enum unless it is a *constant variable*. Do not attempt to fetch entries from a `static` lookup map inside a constructor. Build the lookup map after the constants have been initialized.

## 4. Why Prefer `private final` Fields?

An enum constant has **a single representative object per constant name per class load**, but that does not automatically make its internal state immutable.

Example to avoid:

~~~java
enum Environment {
    PRODUCTION;

    private int requestCount;

    public void increaseRequestCount() {
        requestCount++;
    }
}
~~~

`Environment.PRODUCTION` here holds mutable state shared across all callers. `requestCount++` also suffers from data races when multiple threads call it concurrently. An enum object is not the right place to hold a counter for a request, session, or user.

Recommended design:

- `private final` fields holding fixed configuration data, attributes, or properties specific to the constant.
- Primitives, `String`, and other immutable objects whenever possible.
- A separate component to manage changing state, such as a service, an `AtomicInteger` counter, or a business object with a clear lifecycle.

`final` only prevents reassigning the reference; it does **not** automatically protect the contents of a mutable `List` or `Map`. If an enum holds such a collection, you must make a defensive copy and expose an unmodifiable view, or choose an appropriate immutable structure.

## 5. Instance Methods: Keeping Behavior Close to Data

In the `OrderStatus` example, `isTerminal()` returns a stored attribute; `canTransitionTo(...)` expresses a rule that varies by status. These are two common method types:

- **Attribute accessors:** `getCode()`, `getLabel()`, `isTerminal()`. Used when reading fixed data for display, logging, or mapping.
- **Business behavior:** `canTransitionTo(...)`. Used when each value has its own meaning and rule; this is often cleaner than having callers repeat `switch` statements on the enum.

Comparison:

~~~java
// Logic ở nơi sử dụng: dễ bị nhân bản nếu nhiều chỗ đều cần kiểm tra.
boolean canShip = current == OrderStatus.PAID;

// Logic gắn với enum: nơi sử dụng chỉ hỏi quy tắc đã được định nghĩa.
boolean allowed = current.canTransitionTo(OrderStatus.SHIPPED);
~~~

Methods can return different values depending on the constant without overriding `toString()` or relying on `ordinal()`. If transition conditions also depend on information outside the enum (access permissions, account balance, delivery date), pass the required information explicitly or let a service class coordinate the processing.

## 6. Each Constant Can Implement Its Own Behavior

When constants have different algorithms, Java lets you declare an abstract method in the enum and implement it individually in each constant's body.

~~~java
enum MatchMode {
    EXACT {
        @Override
        public boolean matches(String text, String query) {
            return text.equals(query);
        }
    },
    PREFIX {
        @Override
        public boolean matches(String text, String query) {
            return text.startsWith(query);
        }
    },
    CONTAINS {
        @Override
        public boolean matches(String text, String query) {
            return text.contains(query);
        }
    };

    public abstract boolean matches(String text, String query);
}
~~~

Usage:

~~~java
MatchMode mode = MatchMode.PREFIX;

System.out.println(mode.matches("Java 5 và hiện đại", "Java")); // true
System.out.println(
    MatchMode.EXACT.matches("Java", "java")
); // false: so sánh phân biệt chữ hoa/chữ thường
~~~

In this example, `text` and `query` are required to be non-`null`. If these come from external input, validate them before calling or clearly define a `null`-handling policy.

This pattern eliminates long `switch` statements when each constant truly has a distinct algorithm. On the other hand, if the logic is complex or requires multiple external dependencies, using an interface and standalone strategy classes may be more appropriate. For a small, fixed set of options, constant-specific methods remain concise and type-safe.

**Distinguishing the two situations:** if constants only differ in a configuration value, fields and a constructor are sufficient; if constants need to execute different algorithms, consider overriding a method inside each constant.

## 7. Static Methods: Lookup and Input Conversion

`valueOf(String)` is generated by the compiler for every enum, but it only matches **the exact constant name**:

~~~java
OrderStatus a = OrderStatus.valueOf("PAID");
System.out.println(a == OrderStatus.PAID); // true

// OrderStatus.valueOf("PAY");  // IllegalArgumentException
// OrderStatus.valueOf("paid"); // IllegalArgumentException
~~~

Meanwhile, `fromCode("PAY")` in our example accepts the **business code** stored in the `code` field. Clearly distinguish these two kinds of data:

| Component | Example | Used For |
|---|---|---|
| `name()` | `"PAID"` | Java constant name, useful in source code and diagnostics |
| `getCode()` | `"PAY"` | Business code defined by the system |
| `getLabel()` | `"Đã thanh toán"` | Illustrative label used for display |
| `valueOf("PAID")` | `OrderStatus.PAID` | Converting an exact constant name to an enum |
| `fromCode("PAY")` | `OrderStatus.PAID` | Converting a business code to an enum |

Several design notes:

1. `valueOf` is case-sensitive; it does not automatically trim whitespace, change case, or match against labels.
2. For invalid input, `valueOf` throws `IllegalArgumentException`; for a `null` name, it throws `NullPointerException`. A custom `fromCode` method can choose to throw an error or return a different result type, but this must be clearly documented.
3. Persistent storage or APIs should use codes with a stable contract. If `name()` is used as the storage code, renaming a constant can break old data. `ordinal()` is even less suitable as an identifier.
4. The Vietnamese labels in the example are simple presentation data. Multilingual applications typically map from an enum code to i18n resources rather than hardcoding every language inside the enum.

**When there are many constants and frequent lookups**, you can replace the `values()` loop with a `Map<String, OrderStatus>` initialized once in the `static` section of the enum. The map must be built after the constant list, keyed by `code`, and must check for duplicate codes:

~~~java
// Ví dụ phần bổ sung cho enum OrderStatus;
// thay implementation fromCode dạng vòng lặp khi thật sự cần.
private static final java.util.Map<String, OrderStatus> BY_CODE =
    buildCodeIndex();

private static java.util.Map<String, OrderStatus> buildCodeIndex() {
    java.util.Map<String, OrderStatus> result =
        new java.util.HashMap<String, OrderStatus>();

    for (OrderStatus status : values()) {
        if (result.put(status.getCode(), status) != null) {
            throw new IllegalStateException("Mã enum bị trùng: " + status.getCode());
        }
    }
    return java.util.Collections.unmodifiableMap(result);
}

// Trong phiên bản sử dụng bản đồ, thay fromCode cũ bằng phương thức này:
public static OrderStatus fromCode(String code) {
    OrderStatus result = BY_CODE.get(code);
    if (result == null) {
        throw new IllegalArgumentException("Mã trạng thái không tồn tại: " + code);
    }
    return result;
}
~~~

The snippet above is a **replacement** for part of the `OrderStatus` enum and must not be added alongside the old `fromCode`, as the two methods would have identical signatures. `Collections.unmodifiableMap` prevents other code from modifying the lookup table after creation. For enums with only a few constants, the loop in the full example is usually simple enough and easy to maintain.

## 8. Built-in Methods Java Provides for Enums

Alongside custom-defined methods, an enum has familiar methods from `java.lang.Enum` and compiler-generated methods.

| Method | Effect | What to Avoid |
|---|---|---|
| `OrderStatus.values()` | Gets an array of all constants in declaration order | Do not treat array positions as business codes |
| `OrderStatus.valueOf(String)` | Looks up by exact constant name | Do not use instead of `fromCode` when input is a custom code |
| `status.name()` | Gets the declared name, e.g., `"PAID"` | Renaming constants can affect data relying on this name |
| `status.ordinal()` | Gets the zero-based position (`0`) | Do not store in a DB or send as an interchange code |
| `status.toString()` | String representation; defaults to `name()` | Do not assume this is a stable identifier if overridden |
| `status.compareTo(other)` | Compares by declaration order | Do not infer business priority order without explicit definition |
| `status.getDeclaringClass()` | Gets the enum class declaring the constant | Use only when reflection/type manipulation is actually needed |
| `status.equals(other)` | Compares enum identity | No need to override; enums do not allow overriding `equals` |

Example:

~~~java
for (OrderStatus status : OrderStatus.values()) {
    System.out.println(
        status.name() + " => " + status.getCode()
    );
}

System.out.println(OrderStatus.CREATED.ordinal()); // 0
System.out.println(OrderStatus.PAID.ordinal());    // 1
~~~

Positions `0` and `1` only reflect the current order in source code. Inserting a new constant in the middle can shift the `ordinal()` of subsequent constants. Therefore, store a stable `code` when integrating systems.

`toString()` can be overridden for display, but care is needed because logging or frameworks may rely on its output. Separating `getLabel()` from `name()` and `getCode()` usually helps avoid confusing presentation with identity.

## 9. Comparison, `switch`, and `null` Checking

Because each enum constant is a unique object for that name, **`==` is the natural way to compare two enum values of the same type**.

~~~java
OrderStatus status = OrderStatus.PAID;

if (status == OrderStatus.PAID) {
    System.out.println("Có thể chuẩn bị giao hàng");
}

OrderStatus unknown = null;
System.out.println(unknown == OrderStatus.PAID); // false, an toàn

// unknown.equals(OrderStatus.PAID); // NullPointerException
~~~

`Enum.equals` already compares identity, so using `equals` here offers no extra benefit. `==` also handles `null` references without needing a method call.

`switch` on enums has also existed since Java 5:

~~~java
static String nextAction(OrderStatus status) {
    if (status == null) {
        throw new IllegalArgumentException("Trạng thái không được null");
    }

    switch (status) {
        case CREATED:
            return "Chờ thanh toán";
        case PAID:
            return "Chuẩn bị giao";
        case SHIPPED:
            return "Theo dõi vận chuyển";
        case COMPLETED:
            return "Đóng đơn";
        case CANCELLED:
            return "Kết thúc do hủy";
        default:
            throw new IllegalStateException("Trạng thái chưa hỗ trợ");
    }
}
~~~

In `case`, write `PAID` directly, not `OrderStatus.PAID`. When adding a new constant, review related `switch` statements to avoid missing behavior. Modern Java adds *switch expressions* and better exhaustiveness checking in certain cases, yet this enum `switch` usage remains completely valid.

## 10. Combining Enums with Collections

When keys or set elements are enums, Java provides two specialized structures since Java 5:

- `EnumSet<E>`: a set of constants of one enum type; suitable for representing allowed status groups or permissions.
- `EnumMap<K,V>`: a map with enum keys; suitable for storing configuration, metrics, or mappings by status type.

~~~java
import java.util.EnumMap;
import java.util.EnumSet;

class OrderOverview {
    static void demo() {
        EnumSet<OrderStatus> finished =
            EnumSet.of(OrderStatus.COMPLETED, OrderStatus.CANCELLED);

        System.out.println(finished.contains(OrderStatus.COMPLETED)); // true

        EnumMap<OrderStatus, Integer> counts =
            new EnumMap<OrderStatus, Integer>(OrderStatus.class);
        counts.put(OrderStatus.CREATED, 12);
        counts.put(OrderStatus.PAID, 5);

        Integer paidCount = counts.get(OrderStatus.PAID);
        System.out.println(paidCount); // 5
    }
}
~~~

`EnumSet` and `EnumMap` are usually compact and efficient for enum data. Their iteration order is the enum declaration order; that is not a long-term business ordering guarantee. In multithreaded applications, these structures are **not thread-safe by default**; appropriate synchronization must be chosen if multiple threads modify them concurrently.

If a group of statuses is modeled with a fixed `EnumSet`, avoid letting external code modify the shared set. You can create a copy when returning data to callers or use an unmodifiable structure as part of the API contract.

## 11. Common Mistakes

| Mistake | Why It Is Dangerous | How to Handle |
|---|---|---|
| Storing `ordinal()` in a database | Inserting/reordering constants changes values | Store a meaningful, stable `code` |
| Calling `valueOf` on an external code like `"PAY"` | `valueOf` only accepts the constant name `"PAID"` | Create `fromCode` and define handling for invalid values |
| Putting a mutable counter in an enum field | All callers share the object, easily causing race conditions | Move mutable state to a service or dedicated object |
| Getter directly returns a mutable collection | Callers can mutate global data | Use immutable data / defensive copies |
| Putting heavy integration logic in an enum constructor | Class initialization becomes unpredictable, risking static-order bugs | Keep constructors simple, only assigning values and validating invariants |
| Using `toString()` as a storage contract | Display names can change | Separate `getCode()` and `getLabel()` |
| Turning every business branch into a method inside the enum | Enum becomes bloated and coupled to many services | Keep logic tied to each constant; move complex tasks to dedicated classes |

Additionally, enums are not suitable for value sets continuously modified by administrators or runtime data configuration. When new statuses must be created without recompiling the application, a database table or another model may be more appropriate.

## 12. Practice Exercises

### Exercise 1 — Writing an Enum with Fields and a Constructor

Create `TicketPriority` with three constants: `LOW`, `MEDIUM`, `HIGH`. Each constant has `code` equal to `"L"`, `"M"`, `"H"` respectively and `targetHours` equal to `72`, `24`, `4` respectively. Requirements:

1. `private final` fields.
2. Constructor checks `targetHours > 0`.
3. Getters for both fields.
4. Method `isUrgent()` returning `true` when `targetHours <= 4`.
5. `fromCode(String)` to convert an external code into a constant.

**Sample solution:**

~~~java
enum TicketPriority {
    LOW("L", 72),
    MEDIUM("M", 24),
    HIGH("H", 4);

    private final String code;
    private final int targetHours;

    TicketPriority(String code, int targetHours) {
        if (code == null || code.length() == 0 || targetHours <= 0) {
            throw new IllegalArgumentException("Ưu tiên không hợp lệ");
        }
        this.code = code;
        this.targetHours = targetHours;
    }

    public String getCode() {
        return code;
    }

    public int getTargetHours() {
        return targetHours;
    }

    public boolean isUrgent() {
        return targetHours <= 4;
    }

    public static TicketPriority fromCode(String code) {
        for (TicketPriority value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        throw new IllegalArgumentException("Mã ưu tiên không tồn tại: " + code);
    }
}
~~~

### Exercise 2 — Predict the Output

~~~java
OrderStatus state = OrderStatus.fromCode("CMP");

System.out.println(state == OrderStatus.COMPLETED);
System.out.println(state.isTerminal());
System.out.println(state.canTransitionTo(OrderStatus.PAID));
System.out.println(OrderStatus.valueOf("COMPLETED").getCode());
~~~

**Answer:** `true`, `true`, `false`, and `CMP` respectively. `fromCode("CMP")` returns the `COMPLETED` constant itself; this is a terminal state so it cannot transition further. `valueOf("COMPLETED")` looks up by constant name, and `getCode()` then returns the business code.

### Exercise 3 — Design Question

If an application stores `OrderStatus.PAID.ordinal()` in an orders table, what happens when a new constant is added before `PAID`? If multilingual display is required, should all English, Vietnamese, and Japanese translations be placed as fields in each constant?

**Guidance:** the `ordinal()` position will change, which can cause old data to be misinterpreted. Store a stable code and establish migration rules when changing the contract. For multilingual applications, keep the enum code stable and let the presentation layer use translation resources or i18n keys.

## 13. Takeaways for Designing Enums in Modern Java

A good enum describes a **meaningful finite set of values**, keeps fixed attributes with `private final`, uses constructors to establish valid state, and adds methods for behavior genuinely tied to the constants. When behavior differs significantly, individual constants can implement an abstract method; when only data differs, fields and constructors are sufficient.

In application code, prefer `==` to compare enums, `EnumSet`/`EnumMap` when working with enum-based collections, `name()` when the declared name is needed, and a dedicated `code` when a stable data contract is required. Do not rely on `ordinal()` for storage, and do not turn enums into holders of mutable global state.
