# Using Stable Identifiers Instead of ordinal() in Data Exchange

## 1. Context and Objectives

`enum` was introduced in Java 5 to describe a finite, named, type-checked set of values. Internally within an application, `PaymentStatus.AUTHORIZED` is a clear value. But when a status is sent over HTTP/JSON, a message broker, a database, files, shared caches, or integration events, **the value written externally becomes a data contract between software versions**.

Within the `JAVA_VERSION_JAVA5` module, this lesson connects Java 5 enum characteristics with API and persistence design practices still used in modern Java. The core rule is to **assign each enum value an explicit, unique, stable interchange code**, rather than using the declaration position returned by `ordinal()`.

After this lesson, you will be able to:

- Explain the harm of persisting/transmitting `ordinal()` when enum constants are added, removed, or reordered.
- Distinguish the meaning of `ordinal()`, `name()`, `toString()`, and explicit codes such as `"authorized"`.
- Write bidirectional conversion between enums and interchange codes, detect duplicate codes, and handle `null`/unknown codes.
- Incorporate stable codes into JSON, DTOs, databases, and versioning plans.
- Design contract tests without depending on declaration order.

## 2. Why Is `ordinal()` Not an Interchange Code?

`ordinal()` is a method on `java.lang.Enum`. It returns **the zero-based index of the constant in the declaration list**, not a business ID.

~~~java
enum PaymentStatus {
    PENDING, AUTHORIZED, CAPTURED, CANCELED
}

// Bên trong một phương thức:
System.out.println(PaymentStatus.PENDING.ordinal());    // 0
System.out.println(PaymentStatus.AUTHORIZED.ordinal()); // 1
~~~

A new version needs to add a `REVIEWING` status:

~~~java
enum PaymentStatus {
    PENDING, REVIEWING, AUTHORIZED, CAPTURED, CANCELED
}
~~~

| Status | Original Ordinal | Ordinal After Addition |
| --- | ---: | ---: |
| `PENDING` | 0 | 0 |
| `REVIEWING` | Not present | 1 |
| `AUTHORIZED` | 1 | 2 |
| `CAPTURED` | 2 | 3 |
| `CANCELED` | 3 | 4 |

If the database previously stored `1` meaning `AUTHORIZED`, a new application using `PaymentStatus.values()[1]` will misread it as `REVIEWING`. Most worryingly, this mismatch can happen silently without throwing an error and flow straight into business logic.

Operations that break an ordinal contract include inserting a constant at the beginning or middle, changing declaration order, and removing a constant. Appending a constant only at the end usually leaves older indices unchanged in that specific edit, yet still creates a hidden constraint easily violated during maintenance.

~~~java
int outboundCode = status.ordinal();              // Tránh dùng cho API, DB, message
PaymentStatus parsed = PaymentStatus.values()[n]; // Tránh đọc dữ liệu bên ngoài theo chỉ số
~~~

The second read can also throw `ArrayIndexOutOfBoundsException` for out-of-range numbers. `ordinal()` remains a valid enum feature; what must be avoided is **turning declaration position into a durable identifier**. Do not assume every Java library serializes enums by ordinal by default: the actual mapping depends on the tool and its configuration.

## 3. Which Representation Should You Choose for a Long-Term Contract?

| Representation | Nature | Risk / Applicability |
| --- | --- | --- |
| `ordinal()` | Declaration position `0, 1, 2, ...` | **Unsuitable** for long-term storage or cross-service transmission |
| `name()` | Exact constant name, e.g., `"AUTHORIZED"` | Stable across reordering; breaks when renaming a constant |
| `toString()` | Defaults to `name()` but can be overridden | Easily changed to a display label; should not be used as a contract |
| Explicit `code` field | E.g., `"authorized"` or explicitly assigned fixed numbers | **Recommended** when decoupling external contracts from Java constant names/order |

`name()` is not always wrong: a system that commits never to rename constants can intentionally publish enum names as its data format. Still, a separate `code` allows refactoring constant names in source code while keeping exchanged strings intact. By contrast, `toString()` is typically for presentation and may change with the UI.

A code does not have to be a string. An enum like `AUTHORIZED(20)` can also be stable if `20` is **explicitly** assigned and never changed; completely different from `ordinal()`. Meaningful strings are usually easier to read in JSON and logs. Do not use translated labels like `"Đã chấp thuận"` as technical codes because labels may change across languages and products.

## 4. Pattern for an Enum with Immutable Codes and Reverse Lookup

The following example uses Java constructs that remain useful today: `final` fields, `for-each` loops, `Map`, and duplicate-code validation. Place this enum in `PaymentStatus.java`:

~~~java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

public enum PaymentStatus {
    PENDING("pending"),
    AUTHORIZED("authorized"),
    CAPTURED("captured"),
    CANCELED("canceled");

    private final String code;
    private static final Map<String, PaymentStatus> BY_CODE = buildIndex();

    PaymentStatus(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }

    public static PaymentStatus fromCode(String code) {
        if (code == null) {
            throw new IllegalArgumentException("Payment status code is required");
        }
        PaymentStatus result = BY_CODE.get(code);
        if (result == null) {
            throw new IllegalArgumentException("Unsupported payment status: " + code);
        }
        return result;
    }

    private static Map<String, PaymentStatus> buildIndex() {
        Map<String, PaymentStatus> index = new HashMap<>();
        for (PaymentStatus status : values()) {
            PaymentStatus previous = index.put(status.code, status);
            if (previous != null) {
                throw new IllegalStateException(
                    "Duplicate payment status code: " + status.code
                );
            }
        }
        return Collections.unmodifiableMap(index);
    }
}
~~~

Why each part exists:

1. `code` is a `final` field defined alongside each constant, never derived from position or constant name.
2. `fromCode()` checks for `null` and unknown codes, then decodes via the lookup map; never uses `values()[index]`.
3. `buildIndex()` rejects duplicate codes, since one code cannot simultaneously denote two states.
4. The lookup map is `static final`, built after the enum constants exist, and published in unmodifiable form via `Collections.unmodifiableMap`.

This code provides fast lookup when reading many records. For very small enums with infrequent conversions, a loop searching by `code` can also suffice; the important thing is **looking up by the published code**.

### Illustrating Sending and Receiving Data

~~~java
public final class PaymentExchangeExample {
    public static void main(String[] args) {
        PaymentStatus internal = PaymentStatus.AUTHORIZED;
        String wireCode = internal.code();           // "authorized"
        PaymentStatus restored = PaymentStatus.fromCode(wireCode);

        System.out.println(restored == PaymentStatus.AUTHORIZED); // true
    }
}
~~~

A JSON payload under this contract might look like:

~~~json
{
  "paymentStatus": "authorized"
}
~~~

**Note on serializers:** Adding a `code` field to an enum does not cause every JSON library to automatically use `code()`. For instance, a tool might default to writing `name()` as `"AUTHORIZED"`. The integration layer must map from the enum to `code()` when writing and from the string via `fromCode()` when reading. With Jackson, you can use `@JsonValue`/`@JsonCreator` depending on the library version or an appropriate serializer/deserializer; with other libraries, apply the equivalent mechanism. Always inspect the actual generated JSON.

## 5. Defining Code Rules as Part of the API

A stable code requires explicit commitments:

| Property | Rule |
| --- | --- |
| Unique | Two different constants never share the same `code` |
| Immutable meaning | Never reuse an old code for a different business state |
| Source-code independent | Never compute the code from `ordinal()`, display labels, or declaration order |
| Consistent syntax | Define case sensitivity, whitespace, and allowed character set |
| Published and tested | Provide payload examples, code lists, add/deprecate policies, and contract tests |
| Unknown-code policy | Is an unknown code an error, a reason to defer processing, or a transitional state? |

In the example, `fromCode("AUTHORIZED")` fails because the contract publishes lowercase `"authorized"`. Do not automatically lowercase inputs everywhere unless the specification requires it; doing so can mask sender bugs and create inconsistent interpretations across systems.

Do not confuse status codes with display descriptions. You can write a function turning a status into UI text, but a localized string like `"Đã thu tiền"` is not the canonical wire value for `CAPTURED`.

## 6. Handling `null`, Unknown Codes, and Data from Newer Versions

A status field might be missing, `null`, invalid, or contain a new code from an upgraded sender system. Categorize the scenario before choosing a response.

| Input Source | Appropriate Handling | What to Avoid |
| --- | --- | --- |
| Client sends an unsupported code to an input API | Reject with a clear validation error (usually HTTP 400) | Silently defaulting to `PENDING` |
| Internal data store record contains an unknown code | Report a data error, log for investigation, or quarantine | Treating it like a valid record |
| Older consumer receives a new code in an event | Per compatibility contract: store for later processing, quarantine, alert, or handle an unknown branch | Reinterpreting the new status as a known status with a different meaning |

The `fromCode(null)` pattern in Section 4 proactively rejects `null` because payment status is treated as mandatory. If a specific field is optional, handle it in the DTO/adapter per contract instead of forcing the entire `fromCode` API to accept `null`. In PATCH operations, **omitting a field** and **sending a field with `null`** can also carry different meanings; a single nullable enum type may not capture presence information.

Sometimes a forwarding system needs to preserve messages carrying a new code whose meaning it does not yet understand. In that case, keep **the raw code string** and the parsed status separately to avoid data loss from collapsing everything into an `UNKNOWN` constant. If `UNKNOWN` is used, strictly constrain processing limits: an unknown state must never pass through payment flows as a valid state.

## 7. Enum Evolution and Cross-Version Compatibility

Three common scenarios:

**Reordering constants.** With explicit codes, the payload `"authorized"` does not change. With ordinal-persisted data, numeric values can change meaning.

**Renaming a Java constant.** For example, `AUTHORIZED("authorized")` is changed to `APPROVED("authorized")`. External contracts using the code can still read/write `"authorized"`, though Java call sites referencing `PaymentStatus.AUTHORIZED` must still be updated. Data compatibility does not mean Java API source compatibility.

**Adding a new state.** For example, `REFUNDED("refunded")`. Older consumers may not understand `"refunded"` yet, even with a stable code format. Plan producer/consumer rollout order, unknown-code handling, or contract versioning policies. Pay special attention to `switch` logic that assumes all statuses are already known.

Another case is changing the meaning of an old code. If `"authorized"` meant "approved," do not silently redefine it to mean "captured"; create a new code for the new meaning and establish a retention/migration policy for historical data. **Never reuse a retired code for a different meaning.**

When legacy systems must be supported, an adapter can temporarily accept an alias like `"auth"` on input while always emitting the canonical `"authorized"` on output. Aliases must have a clear compatibility scope, be monitored, and be retired on schedule; do not turn them into two parallel business values.

## 8. Enums in Databases and Mapping Tools

| Storage Method | Example | Resilience to Change |
| --- | --- | --- |
| Store ordinal | `1` | Fragile when reordering/inserting constants |
| Store constant name `name()` | `"AUTHORIZED"` | Survives reordering; breaks on renaming |
| Store explicit code `code()` | `"authorized"` | Decouples data from Java constant names and order |

In Jakarta Persistence/JPA, `@Enumerated(EnumType.STRING)` persists the **constant name**, not a custom `code` field. If explicit codes are needed, use an appropriate converter/adapter (such as `AttributeConverter<PaymentStatus, String>`) to convert bidirectionally through `code()` and `fromCode()`. Avoid configuring multiple conflicting mapping mechanisms on the same attribute. Also verify your ORM's default mapping choice instead of assuming every library behaves the same.

If data is always required, you can use a `payment_status_code` column with `NOT NULL` and an appropriate value constraint. If the code list is shared across multiple systems, coordinate code and schema governance; never change a code merely to tidy up a Java constant name.

### Migrating from a Legacy Ordinal Column

Suppose historical data stored `0`, `1`, `2`, `3`. Migrate only when you know **the exact numbering scheme of the version that wrote the data**. For example, if verified in the historical version that `0=PENDING`, `1=AUTHORIZED`, `2=CAPTURED`, `3=CANCELED`, the corresponding official mapping is:

| Historical Ordinal | New Code |
| ---: | --- |
| 0 | `pending` |
| 1 | `authorized` |
| 2 | `captured` |
| 3 | `canceled` |

Implementation steps:

1. Verify enum history and actual production data. If multiple versions with different orderings ever existed, partition records by source/timestamp before migrating.
2. Add the code column and backfill according to the **verified historical** mapping table; do not take `values()[oldOrdinal]` from the new version and infer codes from it.
3. Audit row counts by status, out-of-range values, `NULL`s, and business inconsistencies; route unidentified records to a separate handling path.
4. Switch read/write paths to the code column using a reversible rollout plan; confirm all related services use the new format.
5. Drop the ordinal column only after verifying data, business behavior, and dependent applications.

If the meaning of stored numbers cannot be determined, do not guess just to finish the migration.

## 9. Testing Code Contracts

Tests should verify **the exact published codes** and behavior when receiving unknown data. Never write tests based on `ordinal()`, because such tests would change alongside the implementation.

~~~java
public final class PaymentStatusContractCheck {
    public static void main(String[] args) {
        if (!"authorized".equals(PaymentStatus.AUTHORIZED.code())) {
            throw new AssertionError("Published code changed");
        }
        if (PaymentStatus.fromCode("captured") != PaymentStatus.CAPTURED) {
            throw new AssertionError("Decode failed");
        }

        boolean rejected = false;
        try {
            PaymentStatus.fromCode("future-new-status");
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        if (!rejected) {
            throw new AssertionError("Unknown codes must be rejected");
        }
    }
}
~~~

In real projects, add round-trip tests for all codes, `null`, duplicate codes, JSON/DB conversion using the actual libraries in use, and reading data from other versions. Fixed-code tests catch accidental changes such as replacing `"authorized"` with `"approved"` without an approved contract change.

## 10. Practice Exercise

A delivery system currently uses the enum:

~~~java
enum DeliveryStatus {
    CREATED, PICKED_UP, IN_TRANSIT, DELIVERED
}
~~~

Service A persists `DeliveryStatus.ordinal()`, and Service B reads the integer from the database. A new version wants to add `RETURNED` and move `IN_TRANSIT` before `PICKED_UP`.

**Question:** Does `1` in legacy data retain its meaning? Assign codes to the statuses, define how the old system should handle `"returned"`, and describe the data checks needed before migration.

**Hint:** If the new list is `CREATED, IN_TRANSIT, PICKED_UP, DELIVERED, RETURNED`, `1` gets misinterpreted as `IN_TRANSIT` instead of `PICKED_UP`. Explicit codes are needed: `CREATED("created")`, `PICKED_UP("picked_up")`, `IN_TRANSIT("in_transit")`, `DELIVERED("delivered")`, `RETURNED("returned")`. The old receiver needs an unknown-code policy and must never default `"returned"` to `"delivered"`. Migration must use the enum-order mapping table from the exact versions that originally wrote the records.

## 11. Summary of Practice

Enums let programs represent finite value sets with type safety, whereas an **interchange code** is a contract living outside the source code. Define explicit, unique codes whose meanings stay constant over time; convert through adapters that reject or handle unknown codes properly; and verify JSON, databases, and versioning policies. `ordinal()` indicates declaration position and can shift when editing code, so never use it as a long-term identifier for APIs, events, or persistent data.
