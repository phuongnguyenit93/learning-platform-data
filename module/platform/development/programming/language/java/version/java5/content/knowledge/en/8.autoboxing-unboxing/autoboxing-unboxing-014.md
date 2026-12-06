# Choosing Primitives vs. Wrappers Based on Data Contracts

## 1. Problem to solve

In Java, a quantity value can be represented using `int` or `Integer`; a status flag can be `boolean` or `Boolean`. These two forms share the same **normal value** domain but differ in their **data contract**: a primitive type always holds a value, whereas a wrapper class is a reference that can carry `null`. Java 5 introduced *autoboxing* and *unboxing* to convert conveniently between the two groups of types, yet automatic conversion does not erase that difference.

In the `JAVA_VERSION_JAVA5` module, this knowledge connects directly to generics, collections, standard APIs, and data handling in modern Java applications. Making the right decision must start from the meaning of data at each boundary: whether a field is required or optional, which values are valid, when missing data is an error, and how the consumer will handle `null`.

After this lesson, you can:

- Choose primitive or wrapper based on requirement status, `null` possibility, usage pattern, and conversion cost.
- Distinguish **not provided**, **has value**, **value equal to 0/false**, and **sent `null`**, when the contract requires it.
- Identify where Java automatically performs boxing/unboxing and avoid `NullPointerException`, erroneous comparisons, or unnecessary allocation costs.
- Design data-transfer classes, domain classes, and collection APIs according to a consistent rule.

## 2. What do primitives and wrappers represent?

| Primitive type | Corresponding wrapper | Example meaning in contract |
| --- | --- | --- |
| `byte` | `Byte` | Small integer value; wrapper can indicate no value yet |
| `short` | `Short` | Integer value in narrow range; wrapper can be `null` |
| `int` | `Integer` | Quantity, order/index, counter |
| `long` | `Long` | Integer ID, epoch timestamp, large counter |
| `float` | `Float` | Approximate floating-point number; consider precision requirements |
| `double` | `Double` | Approximate floating-point number used in calculations |
| `char` | `Character` | A UTF-16 code unit; not equivalent to an arbitrary Unicode character |
| `boolean` | `Boolean` | True/false flag; wrapper can represent unknown state |

**Primitive types** store values within the type's domain directly. Primitive fields receive default values such as `0` or `false` when default-initialized in an object; local variables must be assigned before being read. Primitives never contain `null`.

**Wrapper classes** such as `Integer` and `Boolean` are immutable objects. A variable of a wrapper type is a reference, and therefore can be `null`. `null` denotes the absence of a reference; whether its business meaning is "unknown", "not entered", "not applicable", or "invalid" must be defined by the contract.

~~~java
int quantity = 0;          // Có giá trị hợp lệ về mặt kiểu: 0
Integer supplied = null;   // Chưa có giá trị Integer
boolean enabled = false;   // Một giá trị boolean xác định
Boolean approved = null;   // Chưa có kết luận true/false
~~~

**Key point:** `0` is not synonymous with `null`; `false` is not synonymous with `null`. For example, inventory quantity equal to `0` is a fact, whereas a quantity not yet synchronized from an external source is unknown data. Merging both into `0` will corrupt reports and business decisions.

## 3. Selection rules based on data contracts

There is no rule to "always use primitives" or "always use wrappers". Identify data constraints first before choosing a type.

| Situation | Usually appropriate choice | Reason |
| --- | --- | --- |
| Value always exists once object is valid, e.g. validated order quantity | `int`, `long`, `boolean` | Compact object state and no need to check `null` on every use |
| Input data may be missing or data source permits `NULL` | `Integer`, `Long`, `Boolean` | Preserves distinction between an actual value and no value |
| Required API field, but need to **detect omitted field** during request parsing | Wrapper paired with required check | `int` might receive default `0` depending on decoder, losing the absence signal |
| Element of `List`, value of `Map`, or generic type argument | Wrapper class, e.g. `List<Integer>` | Ordinary generics require reference types; `List<int>` cannot be used |
| Computational loops, large numeric arrays, processing many elements | Primitives, `int[]`, `long[]`, `IntStream`/`LongStream` when suitable | Reduces object count and boxing operations |
| A numeric result that may not exist | `OptionalInt`/`OptionalLong`/`OptionalDouble` for suitable return types, or clear API convention | Explicitly represents absence without boxing every value in a wrapper |
| Counter updated from multiple threads | `AtomicInteger`/`AtomicLong` or suitable synchronization solution | Immutable wrappers and boxing do not make increment thread-safe |
| Currency or decimal quantities needing exactness | `BigDecimal` with specified precision/scale/rounding | Both `double` and `Double` have binary representation error |

The choices in the table are design guidelines, not substitutes for specific library/framework requirements. For example, an ORM may dictate different mapping rules; the database contract (`NULL`/`NOT NULL`) and how the ORM handles it must align with the Java type.

### 3.1. Required fields

When business requirements state "a valid order always has quantity 1 or more", a domain object should store `int quantity` **after validation**. This turns the required-field rule into an object invariant, preventing `null` from propagating through internal processing code.

However, at the data ingestion boundary (JSON, forms, databases, messages), using `Integer` may be necessary to know when an input field is missing. After validation, convert to `int`. Using `int` directly on a DTO risks overlooking a missing field if the decoder assigns default `0`; exact behavior depends on the decoder and configuration.

### 3.2. Optional or unknown fields

`Boolean newsletterConsent` can have three states: `true` (agreed), `false` (declined), `null` (not answered yet). If `boolean` is used, the unanswered state easily turns into `false`. Choose `Boolean` only when the third state genuinely carries meaning and every usage handles it.

In practice, three states may still be insufficient. With a partial-update API (PATCH), **field absent**, **field present with `null`**, and **field present with a value** may be three distinct operations. A single `Integer` property typically cannot distinguish "absent" from "sent `null`" after decoding. Field-presence metadata, a dedicated status type, or the framework's patch mechanism is needed.

### 3.3. Types and business constraints are two separate layers

`int` guarantees a 32-bit integer, **not** that it is positive. `Integer` guarantees that if non-`null` the data lies in the `int` range, **not** that the field is present. Neither automatically enforces constraints like "greater than 0", "does not exceed stock", or "customer ID must exist".

Before designing a DTO or entity, write down the contract in terms of: **is it required**, **is `null` allowed**, **what value range is valid**, **does missing field differ from sending `null`**, and **where is the value validated**.

## 4. Designing clear boundaries: wrappers at input, primitives in the domain

For example, an order-line creation API receives a required quantity greater than 0. The code below accepts a wrapper value at the input boundary, then converts it into a domain object with the invariant `quantity > 0`.

~~~java
public final class OrderQuantity {
    private final int value;

    private OrderQuantity(int value) {
        this.value = value;
    }

    public static OrderQuantity fromInput(Integer rawQuantity) {
        if (rawQuantity == null) {
            throw new IllegalArgumentException("quantity is required");
        }

        int quantity = rawQuantity.intValue(); // Unboxing có chủ đích sau kiểm tra
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        return new OrderQuantity(quantity);
    }

    public int getValue() {
        return value;
    }
}

class OrderQuantityDemo {
    public static void main(String[] args) {
        Integer quantityFromRequest = null; // Dữ liệu bên ngoài chưa cung cấp
        // OrderQuantity.fromInput(quantityFromRequest) sẽ từ chối rõ ràng.
        OrderQuantity valid = OrderQuantity.fromInput(Integer.valueOf(3));
        int quantityForCalculation = valid.getValue();
        System.out.println(quantityForCalculation);
    }
}
~~~

In a real application, a DTO may be a class with an `Integer quantity` field and JSON mapping; boundary checks can use Bean Validation such as `@NotNull` and `@Min(1)` (when the validation library is actually enabled). Those annotations do not replace guarding invariants when constructing domain objects via other paths.

Benefits of this design:

1. At the system boundary, missing data can be distinguished from `0` to return an appropriate input error.
2. After validation, calculations use `int` and no longer need `null` checks.
3. The rule "quantity must be positive" has one enforcement point instead of being duplicated in scattered places.

Do not overuse primitives for every ID or numeric field. For example, a database-generated ID may not exist **before persistence**: `Long id = null` makes sense on an object receiving/saving data. Once the ID is guaranteed to exist, an API returning `long` or a dedicated value type may be clearer. Those are two different contract stages.

## 5. Where do boxing and unboxing occur?

*Autoboxing* converts a primitive to a wrapper; *unboxing* extracts the primitive value from a wrapper. The compiler can insert conversions in assignments, parameter passing, return values, arithmetic operations, comparisons, and conditional expressions.

~~~java
int base = 7;
Integer boxed = base;       // Autoboxing: về bản chất tương tự Integer.valueOf(base)
int restored = boxed;       // Unboxing: tương tự boxed.intValue()

Integer extra = 2;
int total = base + extra;   // extra được unbox để cộng
boolean enough = extra > 1; // extra được unbox để so sánh với int
~~~

When a wrapper is `null`, any unboxing requiring a primitive value throws `NullPointerException`.

~~~java
Integer missing = null;

// int a = missing;             // NullPointerException
// int b = missing + 1;         // NullPointerException
// boolean c = missing > 0;     // NullPointerException
// boolean d = missing == 0;    // NullPointerException

int safe = (missing != null) ? missing.intValue() : 0;
~~~

The last line is **only appropriate** if the contract states that "no value" must be replaced with `0`. If a missing value is an error or a distinct state, using a default value will mask the error. When input is required, it is better to report an explicit error before unboxing.

An easily missed case is the ternary operator: combining a primitive `int` branch with an `Integer` branch can cause the expression to unbox the wrapper branch.

~~~java
boolean chooseDefault = false;
Integer maybe = null;
// int result = chooseDefault ? 1 : maybe; // NPE khi chọn nhánh maybe
~~~

To preserve the "may have no value" meaning, specify the output type and branch explicitly, rather than letting automatic coercion decide the contract.

## 6. Value comparison: do not confuse equality with same object

For two primitives like `int a` and `int b`, the `==` operator compares values. For two wrappers like `Integer a` and `Integer b`, `==` compares **references** when both operands are reference types. Cached values in certain boxing cases can make a reference comparison look right, yet it is not a value-comparison contract an application should rely on.

~~~java
Integer left = Integer.valueOf(1000);
Integer right = Integer.valueOf(1000);

boolean sameObject = (left == right);     // So sánh tham chiếu; không dùng kiểm tra giá trị
boolean sameValue = left.equals(right);   // true
~~~

If `null` is possible, `left.equals(right)` can still throw `NullPointerException` when `left == null`. Use `Objects.equals(left, right)` (modern Java) for null-handling value comparison:

~~~java
import java.util.Objects;

Integer a = null;
Integer b = null;
boolean bothMissing = Objects.equals(a, b); // true
~~~

`Objects.equals(null, null)` returns `true`, which does not mean two records missing data should be treated as equivalent in business logic. Comparison rules must still be defined by the contract.

## 7. Collections and generics: wrappers are necessary

Ordinary generics in Java use reference types as type arguments. Therefore:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> quantities = new ArrayList<>();
quantities.add(3);            // Boxing int thành Integer
int first = quantities.get(0); // Unboxing Integer thành int
// List<int> invalid;          // Không hợp lệ
~~~

A `List<Integer>` can hold `null` elements if the implementation allows it. Do not assume every collection accepts `null`: several modern Java collections or factories reject this value. For example, `List.of(null)` throws `NullPointerException`.

With `Map<K, Integer>`, the result of `map.get(key)` can be `null` when the key is not found or when the implementation permits mapping a key to `null`. If the contract must distinguish the two cases, additionally check `containsKey(key)` or use an appropriate data structure.

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> stock = new HashMap<>();
stock.put("A", 0);

Integer known = stock.get("A");   // 0: mặt hàng A có tồn kho bằng 0
Integer unknown = stock.get("B"); // null: chưa có ánh xạ cho B

if (unknown == null) {
    // Xử lý tình huống chưa có dữ liệu, không tự suy diễn là hết hàng.
}
~~~

If processing large numeric datasets without needing objects, primitive arrays like `int[]` are usually preferable to `Integer[]` or `List<Integer>`. Stream operations supporting primitives such as `IntStream`, `LongStream`, and `DoubleStream` (APIs added after Java 5, still applicable today) also help avoid unnecessary boxing.

## 8. Execution cost and common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "`Integer` is always better because it is an object." | Wrappers are needed when the contract allows `null` or an API requires reference types; primitives are usually better for required data and bulk computation. |
| "Autoboxing makes primitives and wrappers completely equivalent." | Conversion only makes syntax more convenient; `null`, reference comparison, and boxing cost still exist. |
| "An `int` field always guarantees the client sent a number." | Decoders may assign `0` to missing fields; presence must be validated if the contract requires it. |
| "`Integer` automatically protects against null errors." | A wrapper can be `null` and throw NPE when unboxed, used in operations, or having methods called on a null reference. |
| "Changing `int` to `Integer` fixes overflow bugs." | Both have the same 32-bit value range; checking overflow requires checked arithmetic or an appropriately wider type. |
| "Changing `int` to `Integer` makes `++` thread-safe." | `Integer` is immutable; read, increment, and write-back remain non-atomic. For shared counters, consider `AtomicInteger`, `LongAdder`, or synchronization. |

Boxing can create or reuse objects depending on values and execution. In large loops, many-element datasets, or hot processing paths, wrappers can consume extra memory, add dereferences, and increase work for the garbage collector. Therefore:

- Use primitives for computational variables and numeric arrays when `null` is not needed.
- Keep wrappers at collection/generic boundaries, nullable APIs, or database layers when required by the contract.
- Evaluate with reliable profilers/benchmarks before detailed optimization; the compiler/JIT may optimize away some boxing.
- Do not create wrappers with legacy constructors like `new Integer(...)`; use autoboxing or `Integer.valueOf(...)` when a wrapper is needed explicitly.

Additionally, if receiving `Long` and needing to narrow to `int`, an unchecked cast can lose data:

~~~java
Long externalCount = Long.valueOf(3_000_000_000L);
// int truncated = externalCount.intValue(); // Mất phần giá trị cao
// int checked = Math.toIntExact(externalCount.longValue());
// Dòng trên ném ArithmeticException, tránh âm thầm cắt số.
~~~

`Math.toIntExact` has existed since Java 8 and is appropriate in modern Java. Choosing `Integer` or `int` does not replace range checking, precision checks, or business constraints.

## 9. Decision workflow when designing data fields

When adding a new field to a DTO, entity, public method, or domain model, you can follow these steps:

1. **Write down the meaning of the absent state.** Does the value always exist? If missing, is it an error, an "unknown" state, or a non-updating request?
2. **Identify data boundaries.** Does data arrive from HTTP/JSON, DB, messages, configuration, libraries, or in-memory computation? By what mechanism does that boundary distinguish "missing field" from `null`?
3. **Choose the boundary type.** Use a wrapper if `null` must be preserved; add a presence-tracking mechanism if an absent field must still be distinguished from explicit `null`.
4. **Validate before converting.** Check required status, valid range, units, permitted defaults; report errors with accurate causes.
5. **Choose the core type.** If invariants guarantee a value, use a primitive. If a "no value yet" state is valid business logic, keep an explicit optional representation.
6. **Review usage sites.** Check arithmetic, `==`, generics/collections, deserialization/serialization, DB `NULL`, numeric conversions, and concurrent code.

### Contract comparison examples

| Field | Contract | Reference design |
| --- | --- | --- |
| `OrderLine.quantity` | Required, positive integer after construction | `int` and validate in constructor/factory |
| `CreateOrderRequest.quantity` | Required, though client data may omit it | `Integer` at boundary, error on `null`, then convert to `int` |
| `Customer.newsletterConsent` | May not have been asked/answered yet | `Boolean` with explicit rules for all three states |
| `InventorySnapshot.lastKnownCount` | Source has not returned result means something different from 0 | `Integer` or a status type clearly expressing the reason |
| `Statistics.totalRequests` | Total count always exists, starts at 0 | `long`; use atomic/synchronization mechanisms when updated concurrently |
| `Price.amount` | Exact monetary amount in currency units | `BigDecimal` with specific rounding and scale rules |

## 10. Practice exercise

Suppose a service receives an order-creation message with a required `quantity` greater than 0, an optional `giftWrap` defaulting to `false`, and a `discountPercent` that may be "not yet determined". Decide the data types in the request-receiving class and in the business-processing class.

A verifiable approach:

- In the input DTO, `Integer quantity` helps detect missing quantity; in the validated domain object, use `int quantity`. If `quantity == null` or `quantity <= 0`, reject the request.
- For `giftWrap`, if the official contract states an omitted field means no gift wrap, normalize to `boolean giftWrap` after decoding. If distinguishing "not chosen" from "no" is needed, keep `Boolean` and handle the third state.
- For `discountPercent`, a wrapper such as `Integer` represents "no percentage yet" if percentages are integers; however, range checks (for example 0–100) are needed. If discounts require exact decimal percentages, use `BigDecimal` along with scale and rounding definitions.

Additional self-check: if the API switches to PATCH and wants to **ignore unsent fields**, **clear the value when `null` is sent**, and **update when a number is sent**, is a single `Integer` sufficient to represent all three states after decoding? The answer is **no** when "whether the field was present" information is lost; a mechanism representing field presence must be added.

## 11. Takeaways when adopting in projects

Choosing a data type is a decision about **contracts**, not merely syntax. Primitives fit data that always exists and is already validated; wrappers fit when a nullable reference is needed or when generics require it. Autoboxing/unboxing helps bridge the two worlds yet can silently introduce NPEs, comparison differences, and processing overhead. Convert at boundaries after validation, preserve the clear meaning of missing data, and apply consistent rules across APIs, domain models, and storage.
