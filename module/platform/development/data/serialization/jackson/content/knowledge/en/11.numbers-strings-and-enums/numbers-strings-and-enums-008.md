# Mapping Enums by Name and by Business Value

Enums in Java typically represent a finite set of states or choices, such as order statuses, payment methods, or user roles. When exchanging JSON data, Jackson must convert a JSON value into the right enum constant and write an enum constant as a corresponding JSON value.

There are two common representations:

- **By enum name**: JSON uses the constant name directly from the source code, such as `"PENDING"`, `"PAID"`.
- **By business value**: JSON uses a stable code defined by the contract, such as `"WAITING_PAYMENT"`, `"SETTLED"`, `"VOID"`.

Mapping by name is simple and suitable when the Java enum name itself serves as the JSON contract. Mapping by business code is useful when an API must remain stable even if Java constant names change, or when the exchange code differs from code naming conventions.

## 1. What is an enum and why does it need mapping?

An enum is a Java type defining a fixed set of constants:

~~~java
public enum OrderStatus {
    PENDING,
    CONFIRMED,
    SHIPPED,
    CANCELLED
}
~~~

A field can use an enum:

~~~java
public class Order {
    private String orderId;
    private OrderStatus status;

    public Order() {
    }

    public String getOrderId() {
        return orderId;
    }

    public void setOrderId(String orderId) {
        this.orderId = orderId;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public void setStatus(OrderStatus status) {
        this.status = status;
    }
}
~~~

Corresponding JSON may be:

~~~json
{
  "orderId": "ORD-1001",
  "status": "PENDING"
}
~~~

When serializing, Jackson converts an enum constant into a JSON value. When deserializing, Jackson looks up the enum constant matching the received value.

Mapping requires a clear rule. If the rule relies solely on the Java constant name, renaming a constant can affect the JSON contract. If a separate business code is used, source code can change internal names while keeping the exchange code stable.

## 2. Default enum mapping by name

### 2.1. Serialization by constant name

With a simple enum:

~~~java
public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}
~~~

Jackson Databind 2.x typically serializes an enum as its constant name:

~~~java
ObjectMapper mapper = new ObjectMapper();

String json = mapper.writeValueAsString(OrderStatus.PAID);
System.out.println(json);
~~~

Result:

~~~json
"PAID"
~~~

If the enum is an object property:

~~~java
Order order = new Order();
order.setOrderId("ORD-1001");
order.setStatus(OrderStatus.PAID);

String json = mapper.writeValueAsString(order);
~~~

The JSON looks like:

~~~json
{
  "orderId": "ORD-1001",
  "status": "PAID"
}
~~~

The Java constant name becomes a string value in JSON.

### 2.2. Deserialization by constant name

Jackson can read the corresponding string value back:

~~~java
OrderStatus status = mapper.readValue(
        "\"PAID\"",
        OrderStatus.class
);

System.out.println(status);
~~~

The result is the constant `OrderStatus.PAID`.

Under typical defaults, enum name matching is case-sensitive. For example, `"PAID"` matches `PAID`, whereas `"paid"` may not match unless case-insensitive configuration is enabled.

### 2.3. Advantages and limitations

Mapping by name is suitable when:

- Java constant names are already considered part of the JSON contract.
- Client and server agree on the naming convention.
- The enum set rarely changes and does not need separate exchange codes.
- Constant names are clear enough for other systems to understand.

The limitation of this approach is that source-code constant names are directly coupled to exchanged data. For example, renaming `PAID` to `PAYMENT_COMPLETED` will change the default JSON from `"PAID"` to `"PAYMENT_COMPLETED"`. Older clients may no longer be able to read the new data.

If the API is public or multiple systems consume the JSON, consider a stable business value instead of relying completely on constant names.

## 3. Do not confuse enum name with ordinal

Each enum constant has an ordinal, which is its declaration position starting from 0:

~~~java
public enum OrderStatus {
    PENDING,    // ordinal 0
    PAID,       // ordinal 1
    CANCELLED   // ordinal 2
}
~~~

By default, Jackson usually writes enums by name. However, Jackson can be configured to use the index via `SerializationFeature.WRITE_ENUMS_USING_INDEX`.

~~~java
ObjectMapper mapper = new ObjectMapper();
mapper.enable(SerializationFeature.WRITE_ENUMS_USING_INDEX);

String json = mapper.writeValueAsString(OrderStatus.PAID);
~~~

The value may be written as:

~~~json
1
~~~

Do not use ordinals as business codes in APIs or long-lived stored data. If a new constant is inserted into the middle of an enum, the ordinals of subsequent constants shift. When old data is read back, it may be interpreted as a different state.

For example, changing:

~~~java
public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}
~~~

to:

~~~java
public enum OrderStatus {
    PENDING,
    CONFIRMED,
    PAID,
    CANCELLED
}
~~~

shifts `PAID` from ordinal 1 to ordinal 2. A JSON document storing the number `1` previously may take on a different meaning after the code update.

Constant names or stable business codes are generally much safer than ordinals. If an existing API already uses indices, treat it as a versioned contract and manage changes carefully.

## 4. Mapping enums by business value

An enum can hold its own exchange code alongside the Java constant name:

~~~java
public enum PaymentStatus {

    PENDING("WAITING_PAYMENT"),
    PAID("SETTLED"),
    CANCELLED("VOID");

    private final String code;

    PaymentStatus(String code) {
        this.code = code;
    }

    public String getCode() {
        return code;
    }
}
~~~

Here:

| Java constant name | Business value |
|---|---|
| PENDING | WAITING_PAYMENT |
| PAID | SETTLED |
| CANCELLED | VOID |

The constant name describes how code organizes states. The business code is the value agreed upon with external systems.

Codes can be mapped using `@JsonValue`.

### 4.1. Using @JsonValue to write business codes

~~~java
public enum PaymentStatus {

    PENDING("WAITING_PAYMENT"),
    PAID("SETTLED"),
    CANCELLED("VOID");

    private final String code;

    PaymentStatus(String code) {
        this.code = code;
    }

    @JsonValue
    public String getCode() {
        return code;
    }
}
~~~

When serializing:

~~~java
String json = mapper.writeValueAsString(PaymentStatus.PAID);
~~~

Result:

~~~json
"SETTLED"
~~~

Instead of writing the constant name `PAID`, Jackson writes the value returned by the method annotated with `@JsonValue`.

For enums, Jackson 2.x can also use the `@JsonValue` value to look up the enum during deserialization, provided those values uniquely identify a single constant.

~~~java
PaymentStatus status = mapper.readValue(
        "\"SETTLED\"",
        PaymentStatus.class
);
~~~

The result is `PaymentStatus.PAID`.

This option is concise when an enum has a single unique JSON code and that code is used in both directions. Do not let multiple enum constants return the same `@JsonValue`, because reverse lookup from JSON to enum becomes ambiguous.

### 4.2. Using @JsonCreator to control the reading direction

When you need to support aliases, normalize casing, or throw an intentional error for unknown codes, you can use a factory method annotated with `@JsonCreator`.

~~~java
public enum PaymentStatus {

    PENDING("WAITING_PAYMENT"),
    PAID("SETTLED"),
    CANCELLED("VOID");

    private final String code;

    PaymentStatus(String code) {
        this.code = code;
    }

    @JsonValue
    public String getCode() {
        return code;
    }

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public static PaymentStatus fromCode(String value) {
        if (value == null) {
            return null;
        }

        return switch (value) {
            case "WAITING_PAYMENT", "PENDING" -> PENDING;
            case "SETTLED", "PAID" -> PAID;
            case "VOID", "CANCELLED" -> CANCELLED;
            default -> throw new IllegalArgumentException(
                    "Unknown payment status: " + value
            );
        };
    }
}
~~~

The factory method receives a JSON scalar value, looks it up, and returns the matching enum constant. The example above accepts both the current business code and the old name as aliases.

Using `@JsonCreator` allows the reading direction to be more flexible than the writing direction. Serialization still uses `@JsonValue` to emit only the canonical business code. As a result, the API can continue reading old aliases during a transition period while always writing one consistent value.

When the factory method throws `IllegalArgumentException`, Jackson typically wraps the error in a JSON mapping exception. The application can translate that error into an invalid-input response.

### 4.3. Using @JsonProperty on enum constants

Another approach is attaching the JSON name directly to each enum constant:

~~~java
public enum PaymentStatus {

    @JsonProperty("waiting_payment")
    PENDING,

    @JsonProperty("settled")
    PAID,

    @JsonProperty("void")
    CANCELLED
}
~~~

With Jackson 2.6 and later, `@JsonProperty` on enum constants can specify the value used in JSON. This approach fits when each constant has one fixed JSON name and requires no complex lookup logic.

Comparing the approaches:

| Approach | Strength | When to use |
|---|---|---|
| Default by enum name | Simple, no annotations required | The constant name itself is the JSON contract |
| @JsonProperty on constant | Declares the code next to the enum constant | Each constant has one fixed JSON name |
| @JsonValue | Writes the return value of a method; enum can reverse-lookup by that value | There is a code field or code computation |
| @JsonCreator | Explicitly controls lookup, aliases, and errors | Reading rules are more complex than writing rules |

Do not declare multiple overlapping mapping mechanisms on the same enum unless you clearly understand precedence and how Jackson merges metadata. Choose one primary strategy so code stays readable and easy to test.

## 5. Display values and business codes are two different concepts

Do not use a single display string for both the API and the user interface if that string may change by language or phrasing.

Example:

~~~java
public enum PaymentStatus {

    PENDING("WAITING_PAYMENT", "Đang chờ thanh toán"),
    PAID("SETTLED", "Đã thanh toán"),
    CANCELLED("VOID", "Đã hủy");

    private final String code;
    private final String label;

    PaymentStatus(String code, String label) {
        this.code = code;
        this.label = label;
    }

    public String getCode() {
        return code;
    }

    public String getLabel() {
        return label;
    }
}
~~~

The three components have distinct roles:

- The constant name `PENDING` is the identifier in source code.
- The code `WAITING_PAYMENT` is the stable exchange value with other systems.
- The label `Đang chờ thanh toán` is user-facing display text.

Labels may need translation into English or wording adjustments without altering the API. Business codes should remain stable across class renames or refactors.

If `@JsonValue` is placed on `getLabel()`, JSON may change depending on language or UI copy. Therefore, choose `getCode()` as the JSON value when the contract requires stable codes.

## 6. Handling letter casing and aliases

### 6.1. Accepting enum names case-insensitively

For default mapping by name, Jackson 2.x provides `MapperFeature.ACCEPT_CASE_INSENSITIVE_ENUMS` in supported versions:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .enable(MapperFeature.ACCEPT_CASE_INSENSITIVE_ENUMS)
        .build();
~~~

Then values like `"PAID"` and `"paid"` can both map to `OrderStatus.PAID`.

This configuration makes reading more flexible. It does not change the enum name Jackson writes during serialization by name. Verify the behavior on the exact Jackson version you use.

### 6.2. Accepting aliases via @JsonCreator

If an API needs to read both new codes and legacy values, a factory method can map multiple inputs to the same enum constant:

~~~java
@JsonCreator(mode = JsonCreator.Mode.DELEGATING)
public static PaymentStatus fromCode(String value) {
    if (value == null) {
        return null;
    }

    return switch (value.toUpperCase(Locale.ROOT)) {
        case "WAITING_PAYMENT", "PENDING" -> PENDING;
        case "SETTLED", "PAID" -> PAID;
        case "VOID", "CANCELLED" -> CANCELLED;
        default -> throw new IllegalArgumentException(
                "Unsupported payment status: " + value
        );
    };
}
~~~

Use `Locale.ROOT` when normalizing technical strings to avoid depending on the runtime machine's default locale. Do not use this normalization if business codes are case-sensitive under the contract.

Aliases help maintain compatibility during code migrations, but there should be a plan to retire old values if they are only temporarily supported. Serialization should emit a single canonical code.

## 7. Handling unknown enum values

When a client sends a value that does not exist in the enum, Jackson needs an explicit policy.

### 7.1. Default: raise an error

With an enum by name:

~~~java
public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}
~~~

JSON:

~~~json
{
  "status": "REFUNDED"
}
~~~

If `REFUNDED` is not an enum constant and no fallback is configured, Jackson typically throws an enum mapping error. This is a safe choice when unrecognized values must be detected.

### 7.2. Mapping unknown values to null

Jackson provides `DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_AS_NULL` in supported versions:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .enable(DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_AS_NULL)
        .build();
~~~

When encountering an unknown enum value, Jackson can return `null`.

This allows reading data containing new values that the current client does not yet understand, though it can mask typos or invalid data. For required properties, `null` may also cause errors to surface only later during validation.

### 7.3. Using a default constant with @JsonEnumDefaultValue

You can define a constant representing unknown values:

~~~java
public enum OrderStatus {

    PENDING,
    PAID,
    CANCELLED,

    @JsonEnumDefaultValue
    UNKNOWN
}
~~~

Then enable the feature:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .enable(
                DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE
        )
        .build();
~~~

When encountering an unrecognized enum value, Jackson can map it to `UNKNOWN`.

Only use a fallback when business logic has an explicit way to handle `UNKNOWN`. Do not treat `UNKNOWN` as `PAID` or as a state authorized to perform critical actions.

If multiple unknown-enum handling features are enabled simultaneously, read the precedence rules for your Jackson version. Choose one intentional policy to avoid unpredictable results.

## 8. Avoid using toString() as a business code

Jackson has features such as `WRITE_ENUMS_USING_TO_STRING` and `READ_ENUMS_USING_TO_STRING` to use `toString()` during enum writing/reading. However, `toString()` is often overridden for debugging or display purposes.

Example:

~~~java
public enum OrderStatus {
    PENDING,
    PAID;

    @Override
    public String toString() {
        return name().toLowerCase(Locale.ROOT);
    }
}
~~~

If `WRITE_ENUMS_USING_TO_STRING` is enabled, JSON may become `"paid"` instead of `"PAID"`. Later changing `toString()` to display a friendly label can accidentally alter the JSON contract.

If a business code is needed, use a `code` field with `@JsonValue` or `@JsonProperty`. If a display string is needed, use a separate method such as `getLabel()`.

## 9. Complete example with business codes

~~~java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonValue;
import com.fasterxml.jackson.databind.ObjectMapper;

public enum PaymentStatus {

    PENDING("WAITING_PAYMENT"),
    PAID("SETTLED"),
    CANCELLED("VOID");

    private final String code;

    PaymentStatus(String code) {
        this.code = code;
    }

    @JsonValue
    public String getCode() {
        return code;
    }

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public static PaymentStatus fromCode(String value) {
        if (value == null) {
            return null;
        }

        return switch (value) {
            case "WAITING_PAYMENT" -> PENDING;
            case "SETTLED" -> PAID;
            case "VOID" -> CANCELLED;
            default -> throw new IllegalArgumentException(
                    "Unknown payment status: " + value
            );
        };
    }
}
~~~

Usage:

~~~java
public class Payment {
    private String paymentId;
    private PaymentStatus status;

    public Payment() {
    }

    public String getPaymentId() {
        return paymentId;
    }

    public void setPaymentId(String paymentId) {
        this.paymentId = paymentId;
    }

    public PaymentStatus getStatus() {
        return status;
    }

    public void setStatus(PaymentStatus status) {
        this.status = status;
    }
}
~~~

~~~java
ObjectMapper mapper = new ObjectMapper();

Payment payment = new Payment();
payment.setPaymentId("PAY-100");
payment.setStatus(PaymentStatus.PAID);

String json = mapper.writeValueAsString(payment);
System.out.println(json);

Payment restored = mapper.readValue(json, Payment.class);
System.out.println(restored.getStatus());
System.out.println(restored.getStatus().getCode());
~~~

The JSON looks like:

~~~json
{
  "paymentId": "PAY-100",
  "status": "SETTLED"
}
~~~

When reading back, Jackson invokes the creator to map `SETTLED` to `PaymentStatus.PAID`. When writing, Jackson uses `@JsonValue` to emit `SETTLED`.

## 10. Testing enum mapping

Enums are part of the JSON contract, so test both directions.

### 10.1. Testing serialization

~~~java
@Test
void writesBusinessCodeInsteadOfEnumName() throws Exception {
    String json = mapper.writeValueAsString(PaymentStatus.PAID);

    assertEquals("\"SETTLED\"", json);
}
~~~

The test confirms that the API emits the business code rather than the Java constant name.

### 10.2. Testing deserialization

~~~java
@Test
void readsBusinessCodeIntoEnum() throws Exception {
    PaymentStatus status = mapper.readValue(
            "\"SETTLED\"",
            PaymentStatus.class
    );

    assertEquals(PaymentStatus.PAID, status);
}
~~~

### 10.3. Testing aliases if present

~~~java
@Test
void readsLegacyAlias() throws Exception {
    PaymentStatus status = mapper.readValue(
            "\"PAID\"",
            PaymentStatus.class
    );

    assertEquals(PaymentStatus.PAID, status);
}
~~~

Alias tests are only appropriate when the factory method intentionally supports legacy values.

### 10.4. Testing unknown values

~~~java
@Test
void rejectsUnknownBusinessCode() {
    assertThrows(
            JsonProcessingException.class,
            () -> mapper.readValue(
                    "\"CHARGEBACK_PENDING\"",
                    PaymentStatus.class
            )
    );
}
~~~

If the application opts for an `UNKNOWN` or `null` fallback, write tests matching that policy. Do not leave enum behavior accidentally dependent on untested defaults.

## 11. Choosing a strategy by contract type

| Scenario | Strategy to consider |
|---|---|
| Internal enum, stable constant names that are the JSON contract | Default by enum name |
| Public API, codes must stay stable across refactors | Business code with @JsonValue |
| Each enum constant has a static JSON name, no logic needed | @JsonProperty on constant |
| Aliases or input normalization needed | @JsonCreator factory method |
| Case differences must be accepted | ACCEPT_CASE_INSENSITIVE_ENUMS or normalization in creator |
| Clients must tolerate new enum values | UNKNOWN fallback or null per contract |
| Multilingual UI labels needed | Separate label method, not used as business code |
| Long-lived persisted data needed | Stable business code, avoid ordinal |

No single mapping approach fits every enum. Choose based on usage scope and the degree of contract stability required.

## 12. Principles to uphold

1. Use the enum name when the Java constant name is genuinely the JSON name the system intends to publish.
2. Use a stable business code when data is exchanged across multiple systems or stored long-term.
3. Do not use ordinals as status codes if declaration order might change.
4. Do not use `toString()` as a JSON contract if that method serves display/debugging.
5. Ensure each business code maps uniquely to one enum constant.
6. If aliases are supported, emit a single canonical value.
7. Explicitly define how unknown enum values are handled: error, null, or `UNKNOWN`.
8. Test serialization and deserialization along with alias/unknown cases.
9. When upgrading Jackson, re-verify the annotations and features in use for the target version.

Mapping enums by name suits simple models, while mapping by business value decouples internal identifiers from the data contract. Jackson supports both directions; the application must pick a clear, stable, and testable rule so JSON data does not change unintentionally as source code evolves.
