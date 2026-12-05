# Enum, UUID, BigDecimal, and Choosing the Right Representation

## Objectives

After this lesson, you will be able to:

- Explain why Enum, UUID, and BigDecimal require careful consideration when stored as properties in Neo4j.
- Choose a stable representation for enums instead of relying on constant ordinals.
- Store UUIDs as strings and convert back and forth with the Java UUID type.
- Store BigDecimal accurately using decimal strings or scaled integers.
- Register custom converters in Spring Data Neo4j and choose representations suited to queries, indexes, and business requirements.

## 1. Neo4j Properties and Java Data Types

Java has many rich data types, whereas the Neo4j property model only supports a specific set of value types. Common types include strings, booleans, integer and floating-point numbers, several date/time types, durations, points, and corresponding arrays. A property cannot arbitrarily store any Java object.

Therefore, when a domain model uses Enum, UUID, or BigDecimal, you must decide the actual value type written to the node. Spring Data Neo4j (SDN) uses a conversion system to convert between Java types and property types supported by the Neo4j Driver.

For example, an invoice might contain:

~~~java
public class Invoice {
    private OrderStatus status;
    private UUID externalId;
    private BigDecimal total;
}
~~~

The types above have strong semantics in Java:

- OrderStatus restricts status to a valid set of values.
- UUID provides an identifier with an extremely low collision probability.
- BigDecimal represents exact decimal numbers, suitable for money and decimal calculations.

However, they are not native property types like String, Long, or Boolean. Explicit conversion is required so data is stored stably and read back with its intended meaning.

## 2. Enum: Storing Stable Business Codes

Enums typically represent a finite set of choices, such as order status, account type, or priority level.

~~~java
public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}
~~~

A common storage approach is converting the enum to a string. Example:

~~~text
(:Order {
    orderId: "order-100",
    status: "PAID"
})
~~~

Strings are easy to read when inspecting data directly with Cypher. However, if stored by Java constant name, renaming a constant can affect stored data. If stored by ordinal (positions 0, 1, 2), adding or reordering constants can give old records a different meaning.

### Using Stable Codes Instead of Ordinals

You can attach a dedicated business code to each constant:

~~~java
public enum OrderStatus {
    PENDING("pending"),
    PAID("paid"),
    CANCELLED("cancelled");

    private final String code;

    OrderStatus(String code) {
        this.code = code;
    }

    public String getCode() {
        return code;
    }

    public static OrderStatus fromCode(String code) {
        for (OrderStatus status : values()) {
            if (status.code.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException("Unknown order status: " + code);
    }
}
~~~

The codes pending, paid, and cancelled are treated as part of the data schema. Java constant names can be refactored while keeping stored codes intact. If a code itself must change, treat it as a data change and plan a migration for existing nodes.

### Registering Converters for Enum

SDN supports custom conversions via Neo4jConversions. You can write writing and reading converters:

~~~java
@WritingConverter
public class OrderStatusWriteConverter
        implements Converter<OrderStatus, String> {

    @Override
    public String convert(OrderStatus source) {
        return source.getCode();
    }
}
~~~

~~~java
@ReadingConverter
public class OrderStatusReadConverter
        implements Converter<String, OrderStatus> {

    @Override
    public OrderStatus convert(String source) {
        return OrderStatus.fromCode(source);
    }
}
~~~

The writing converter turns the enum into a code string. The reading converter receives the string from Neo4j and restores the corresponding enum. Separating both directions keeps conversion semantics explicit, especially when multiple Java types are converted to strings.

If data may contain status codes newer than the current application version, fromCode may need a compatibility strategy such as an UNKNOWN value, or the application must reject reading it to detect unsupported data. Choose the behavior according to business requirements; do not silently map an unrecognized code to another valid status.

## 3. UUID: Storing Standard Identifier Strings

UUID is a 128-bit identifier type provided in Java by java.util.UUID. Neo4j has no separate scalar property of type UUID. The most interoperable representation is storing UUID as a standard string.

Example:

~~~text
(:Customer {
    customerId: "cust-100",
    externalId: "550e8400-e29b-41d4-a716-446655440000"
})
~~~

The string produced by UUID.toString() has the standard format of hex character groups separated by hyphens. When reading, UUID.fromString() converts the string back to the UUID type.

Writing converter:

~~~java
@WritingConverter
public class UuidWriteConverter
        implements Converter<UUID, String> {

    @Override
    public String convert(UUID source) {
        return source.toString();
    }
}
~~~

Reading converter:

~~~java
@ReadingConverter
public class UuidReadConverter
        implements Converter<String, UUID> {

    @Override
    public UUID convert(String source) {
        return UUID.fromString(source);
    }
}
~~~

In the domain entity, the property can still use UUID:

~~~java
@Node("Customer")
public class Customer {

    @Id
    private String customerId;

    private UUID externalId;

    private String displayName;
}
~~~

Here customerId is the application-managed node identifier, while externalId is a UUID stored as a string through a converter. Distinguishing these two roles prevents confusing an external system's UUID with the technical identifier of the node.

### When Should UUID Strings Be Used?

UUID strings are suitable when:

- IDs need to be passed across REST APIs, messages, or logs.
- Lookups are performed using equality comparisons.
- You want to read and inspect data directly in Cypher.
- Identifiers need to be shared across multiple services or systems.

You can create an index or uniqueness constraint on the UUID property if business rules require fast lookups and disallow duplicates. Ensure data is normalized to a single format; do not mix standard UUID strings with arbitrarily formatted strings.

Do not use UUID strings as numeric values for chronological sorting. Standard UUIDs do not guarantee business-meaningful time ordering; if creation timestamps are needed, store a separate temporal property.

## 4. BigDecimal: Preserving Decimal Precision

BigDecimal is commonly used for money, taxes, rates, and quantities requiring exact decimal precision control.

~~~java
BigDecimal total = new BigDecimal("1250.75");
~~~

Construct values from decimal strings or from an exact decimal source. Avoid constructing from double when precision must be preserved, because double's binary approximation error may already exist before the value enters BigDecimal.

Neo4j has integer and floating-point types, but no native property with arbitrary-precision and arbitrary-scale decimal semantics like BigDecimal. Converting to double can lose precision in certain calculations. Therefore, choose the representation based on data requirements.

### Approach 1: Storing BigDecimal as a String

Writing converter:

~~~java
@WritingConverter
public class BigDecimalWriteConverter
        implements Converter<BigDecimal, String> {

    @Override
    public String convert(BigDecimal source) {
        return source.toPlainString();
    }
}
~~~

Reading converter:

~~~java
@ReadingConverter
public class BigDecimalReadConverter
        implements Converter<String, BigDecimal> {

    @Override
    public BigDecimal convert(String source) {
        return new BigDecimal(source);
    }
}
~~~

Node example:

~~~text
(:Invoice {
    invoiceId: "inv-001",
    total: "1250.7500"
})
~~~

toPlainString() preserves the decimal representation without scientific notation. When read back via the BigDecimal(String) constructor, the decimal value is restored without going through double.

Advantages:

- Preserves exact decimal value and the scale represented in the string.
- Suitable for decimal numbers with large precision or varying scale.
- Easy to inspect directly in Neo4j.

Limitations:

- The property is a string, so comparisons, sorting, and range filtering lack numeric semantics.
- Cannot be added or summed directly as a numeric property without conversion.
- Requires standardizing string formatting and data normalization.

If queries frequently filter by value ranges or compute sums, strings may not be the most convenient representation.

### Approach 2: Storing a Scaled Integer

If business rules have a fixed scale, such as currency always using two decimal places, you can convert the value to an integer in minor units.

Example:

~~~java
BigDecimal amount = new BigDecimal("1250.75");

long amountMinor = amount
    .movePointRight(2)
    .longValueExact();
~~~

The result is 125075 cents. The node can be stored as:

~~~text
(:Invoice {
    invoiceId: "inv-001",
    amountMinor: 125075,
    currency: "USD",
    amountScale: 2
})
~~~

When reading back:

~~~java
BigDecimal amount = BigDecimal.valueOf(amountMinor, 2);
~~~

longValueExact() throws an error if the value after shifting the decimal point cannot be represented exactly as a 64-bit integer. This helps detect values that exceed bounds or have more decimal digits than the specified scale instead of silently rounding.

This approach is beneficial when you need:

- Comparing monetary amounts in arithmetic order.
- Range filtering.
- Sorting or aggregating using numeric operations.
- Creating an index on the integer property.

Scale and currency units must be tracked according to business rules. Do not assume all currencies have two decimal places. For data with variable scale, store the scale alongside the value or use a clearly defined monetary model. Also check long limits; very large numbers can exceed the 64-bit range.

### Approach 3: Storing double When Approximation Is Acceptable

If a value is only for approximate calculations, such as certain ranking scores or scientific measurements not requiring exact decimals, double can be used.

~~~java
double score = bigDecimal.doubleValue();
~~~

This is not an appropriate choice for balances, prices, taxes, or calculations requiring exact reconciliation. When converting BigDecimal to double, some decimal values cannot be represented exactly in binary form.

## 5. Registering Custom Conversions in Spring Data Neo4j

Converters can be registered centrally via a Neo4jConversions bean. Example:

~~~java
@Configuration
public class Neo4jConversionConfiguration {

    @Bean
    Neo4jConversions neo4jConversions() {
        return new Neo4jConversions(List.of(
            new OrderStatusWriteConverter(),
            new OrderStatusReadConverter(),
            new UuidWriteConverter(),
            new UuidReadConverter(),
            new BigDecimalWriteConverter(),
            new BigDecimalReadConverter()
        ));
    }
}
~~~

Converters must reside in a compiled application package and import the right types:

- Converter from org.springframework.core.convert.converter.
- @ReadingConverter and @WritingConverter from org.springframework.data.convert.
- Neo4jConversions from org.springframework.data.neo4j.core.convert.
- List from java.util.

This configuration illustrates how to register bidirectional converters. Check the API and custom conversion configuration mechanism for your SDN version; if the application already has a Neo4jConversions bean, add converters to the existing configuration instead of creating conflicting beans.

### Applying Converters to Entities

Once converters are registered, entities can use expressive Java types:

~~~java
@Node("Invoice")
public class Invoice {

    @Id
    private String invoiceId;

    private OrderStatus status;

    private UUID externalId;

    private BigDecimal total;
}
~~~

When writing, SDN converts each property using the registered converter. When reading, the corresponding converter turns the property value back into the Java type. For example, a node might contain:

~~~text
(:Invoice {
    invoiceId: "inv-001",
    status: "paid",
    externalId: "550e8400-e29b-41d4-a716-446655440000",
    total: "1250.75"
})
~~~

Remember that the converter determines the actual stored type. If total is converted to a string, Cypher sees a string; if stored as an integer in minor units, Cypher sees an integer.

## 6. Choosing a Representation Based on Query Requirements

There is no single best storage approach for all data types. Consider how the application reads and updates properties.

| Java Type | Suggested Representation | When Suitable | Things to Note |
|---|---|---|---|
| Enum | Stable string code | Finite statuses, types, categories | Do not use ordinal; manage code changes |
| UUID | Standard string | External IDs, cross-service references | No native UUID property; standardize format |
| BigDecimal | String | Arbitrary precision/scale, prioritizing exact storage and reading | Arithmetic queries are inconvenient |
| BigDecimal | Scaled Long | Money with fixed scale, needing filtering/sorting/aggregation | Manage scale, currency, and integer limits |
| BigDecimal | Double | Quantities accepting approximation | Subject to binary representation errors |

Some questions to ask before choosing:

1. Does the data need to preserve every decimal digit?
2. Do queries need greater-than, less-than comparisons, or summation?
3. Does the value have a fixed scale or vary per record?
4. Might enum codes be renamed or added over time?
5. Is the UUID shared with other systems?
6. Does the property need an index or uniqueness constraint?

For example, order statuses are typically filtered by equality, so string codes fit well. UUIDs are usually looked up by equality, making standard strings easy to use. Invoice totals often require summation and range filtering; if all invoices share the same scale, scaled integers are usually more convenient than strings.

## 7. Cypher Queries Based on Stored Property Type

The storage approach directly affects query syntax.

With enums stored as strings:

~~~cypher
MATCH (o:Order {status: "paid"})
RETURN o.orderId, o.status
~~~

With UUIDs stored as strings:

~~~cypher
MATCH (c:Customer {
    externalId: "550e8400-e29b-41d4-a716-446655440000"
})
RETURN c
~~~

With BigDecimal stored as strings, equality queries work:

~~~cypher
MATCH (i:Invoice {total: "1250.75"})
RETURN i
~~~

However, string comparison is not equivalent to numeric comparison. For example, lexicographical order of "100" and "20" does not reflect arithmetic order. If you need to filter totals above a threshold, a scaled integer representation is more convenient:

~~~cypher
MATCH (i:Invoice)
WHERE i.amountMinor > 100000
RETURN i.invoiceId, i.amountMinor
ORDER BY i.amountMinor DESC
~~~

For integers in minor units, the application needs to know the scale to display the monetary amount properly. If nodes have different scales, you cannot compare amountMinor directly across them without normalizing to the same unit.

## 8. Common Conversion Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Reading enum fails | String in the graph no longer matches current constants or codes | Use stable codes, handle legacy and unknown codes |
| Enum changes meaning after adding a constant | Stored by ordinal | Switch to string codes and migrate data |
| UUID fails to convert | Property is not a valid UUID string or converter is unregistered | Inspect data and reading converter |
| BigDecimal loses precision | Converted through double | Use string or scaled integer |
| Comparing monetary amounts gives wrong results | BigDecimal stored as string but queried as number | Switch to scaled integer or normalize in application layer |
| Converter is not invoked | Conversions bean not configured or source/target types mismatch | Check Neo4jConversions, annotations, and converter types |
| Legacy data cannot be read after changing converter | Property format changed without migrating data | Deploy temporary backward-compatible converter or planned migration |

When changing the representation of an existing property in the database, plan a migration. For example, if an enum was previously stored as "PAID" and is now changed to "paid", the new converter may fail to read old records unless both formats are supported during the transition period.

## 9. Hands-On: Storing Invoices with Enum, UUID, and BigDecimal

Suppose an invoice management system has the following requirements:

- Invoice status only accepts PENDING, PAID, CANCELLED.
- Each invoice has a UUID used to exchange data with the payment system.
- Total amount must keep exact two decimal digits and support range filtering.

It can be designed as follows:

~~~java
@Node("Invoice")
public class Invoice {

    @Id
    private String invoiceId;

    private OrderStatus status;

    private UUID paymentReference;

    private Long totalMinor;

    private String currency;

    public Invoice(
            String invoiceId,
            OrderStatus status,
            UUID paymentReference,
            BigDecimal total,
            String currency) {

        this.invoiceId = invoiceId;
        this.status = status;
        this.paymentReference = paymentReference;
        this.totalMinor = total.movePointRight(2).longValueExact();
        this.currency = currency;
    }

    public BigDecimal getTotal() {
        return BigDecimal.valueOf(totalMinor, 2);
    }
}
~~~

In this example:

- status is converted to a stable string code.
- paymentReference is converted to a standard UUID string.
- totalMinor stores the integer multiplied by 100.
- currency specifies the monetary unit.

An illustrative node:

~~~text
(:Invoice {
    invoiceId: "inv-001",
    status: "paid",
    paymentReference: "550e8400-e29b-41d4-a716-446655440000",
    totalMinor: 125075,
    currency: "USD"
})
~~~

Query to find paid invoices with total over 1,000 currency units:

~~~cypher
MATCH (i:Invoice)
WHERE i.status = "paid"
  AND i.currency = "USD"
  AND i.totalMinor > 100000
RETURN i.invoiceId, i.totalMinor, i.currency
ORDER BY i.totalMinor DESC
~~~

In real applications, ensure all invoices are normalized to the appropriate scale for their currency before comparing. This example uses scale 2 for illustration; do not apply it mechanically to every currency or every business case.

Self-check:

1. Why should enums not be stored using ordinals?
2. Why are UUIDs usually stored as strings?
3. If you need to compare and sum monetary amounts, why is a scaled integer usually more convenient than a string?
4. What issue does longValueExact() help detect?
5. What are the different responsibilities of a reading converter and a writing converter?

## Conclusion

Enum, UUID, and BigDecimal are useful Java types, but they must be converted into property types Neo4j can store. Enums should use stable string codes instead of ordinals; UUIDs can be stored as standard strings; BigDecimal should be represented as strings when arbitrary decimals must be preserved, or as scaled integers when arithmetic queries with a controlled scale are needed.

Spring Data Neo4j allows registering bidirectional converters through Neo4jConversions. Choose representations based on data accuracy, queries, indexes, and schema evolution requirements; when changing stored formats, ensure old data remains readable or goes through a planned migration.
