# Dates, times, and decimal numbers

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events help modules communicate through event contracts. When an event is externalized to a broker or another system, the data must cross a serialization boundary. The two groups of values most prone to distortion are dates/times and decimal numbers: timestamps can shift due to timezones or lose precision, while monetary amounts can be rounded when a consumer parses a JSON number into a floating-point type.

A reliable event contract must clearly specify data types, formats, timezones, precision, and rounding rules. Producer and consumer need to share the exact same meaning for every field, even when written in different languages or on different platforms.

## 1. Serialization is part of the event contract

Serialization converts an in-application object into a representation that can be transmitted over a transport, typically JSON. Consumers deserialize that representation into the data types they use. Example business event:

~~~java
public record PaymentCaptured(
    UUID eventId,
    Instant occurredAt,
    BigDecimal amount,
    String currencyCode
) {}
~~~

The Java types in the object do not automatically guarantee external consumers understand the meaning correctly. The contract must specify:

- **eventId** is the stable identifier of the same event across all retries.
- **occurredAt** is an absolute point in time, represented in UTC.
- **amount** is an exact decimal number, with rules on scale and rounding.
- **currencyCode** is a currency code following an agreed standard, such as ISO 4217.

Example JSON illustrating a contract using an ISO-8601 timestamp and amount as a decimal string:

~~~json
{
  "eventId": "7f90c6e0-5e1f-4c8c-9a72-2df2c7d74e2a",
  "occurredAt": "2026-11-25T13:30:45.123Z",
  "amount": "1234.50",
  "currencyCode": "USD"
}
~~~

In this example, **amount** is a JSON string to preserve its decimal representation and scale. Another contract might use a JSON number or an integer in minor units, but must publish that choice and require consumers to handle it accurately.

In Spring Modulith, the **@Externalized** annotation marks an event to be externalized and provides the target logic. Converting the object to JSON or another format belongs to the integration/transport used by the application. Therefore, verify the actual serializer used by the outbound adapter; configuring an ObjectMapper has no effect if the adapter uses a different mapper.

## 2. Representing dates and times accurately

Java provides multiple date/time types in java.time. Choose a type based on business meaning, not merely the desired formatting:

| Java type | Meaning | Suitable cases |
|---|---|---|
| **Instant** | An absolute point on the UTC timeline | Time an event occurred, payment recorded, status updated |
| **OffsetDateTime** | Date and time with a UTC offset | Need to retain the offset provided by the sending source |
| **ZonedDateTime** | Date and time tied to a timezone and regional rules | Regional scheduling such as **Asia/Ho_Chi_Minh** |
| **LocalDate** | A calendar date, without time or timezone | Birth date, invoice date, effective date |
| **LocalDateTime** | Local date and time, without an offset | Opening hours or local time not yet bound to a timezone |
| **Duration** | An amount of elapsed time | Processing duration or wait time |

For an event recording something that happened, **Instant** is usually appropriate. **LocalDateTime** does not identify a single point in time: the same value 2026-11-25T09:00:00 can refer to different instants in different timezones.

If business logic needs to store a local time, such as an appointment at a branch, send both the date/time and the timezone ID. An offset like +07:00 only indicates the difference at that instant; a timezone ID such as **Asia/Ho_Chi_Minh** also carries historical and regional daylight-saving rules. For calendar dates such as due dates, use **LocalDate** and do not attach Z or a timezone implicitly.

### Using ISO-8601 and UTC for event timestamps

An **Instant** can be represented by an ISO-8601 string with the Z suffix:

~~~java
Instant occurredAt = Instant.now();

String serialized = DateTimeFormatter.ISO_INSTANT.format(occurredAt);
// Example: 2026-11-25T13:30:45.123Z
~~~

Consumers can parse it back:

~~~java
Instant occurredAt = Instant.parse("2026-11-25T13:30:45.123Z");
~~~

Do not serialize event timestamps as locale-dependent strings like 25/11/2026 20:30. Consumers in another locale may misinterpret or fail to parse them. Also do not drop the offset and expect consumers to guess the timezone.

If the contract uses epoch timestamps, specify whether the unit is seconds, milliseconds, or microseconds. Some systems use integer epoch seconds, while some APIs use milliseconds. The same number with different units can produce timestamps off by a factor of a thousand. ISO-8601 is generally more readable and less ambiguous for event contracts.

### Configuring Jackson

With Jackson, support for java.time types is usually provided by the Java Time module. Spring Boot typically auto-configures the mapper and corresponding module when the right dependency is present. Common configuration to serialize dates/times as strings rather than numeric timestamps:

~~~yaml
spring:
  jackson:
    serialization:
      write-dates-as-timestamps: false
    time-zone: UTC
~~~

The configuration above applies to the Jackson mapper managed by Spring Boot. If an externalization adapter uses a separate serializer, configure the adapter's mapper according to the same contract. Do not create new mappers ad hoc in individual listeners because different mappers can produce different payloads.

When manual configuration is needed in an application without auto-configuration, you can register **JavaTimeModule**:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
~~~

This is an example mapper configuration. In a Spring Boot application, prefer using the shared configured ObjectMapper bean and injecting it into the integration rather than creating another inconsistent mapper.

## 3. Specifying timestamp precision

**Instant** in Java supports precision down to nanoseconds, yet not every system preserves that precision. Database columns, brokers, serializers, or consumers may only store milliseconds or microseconds. If a producer sends nanoseconds while a consumer stores only milliseconds, the fractional part will be truncated or rounded.

Examples:

| Source value | Precision |
|---|---|
| **2026-11-25T13:30:45Z** | Seconds |
| **2026-11-25T13:30:45.123Z** | Milliseconds |
| **2026-11-25T13:30:45.123456Z** | Microseconds |
| **2026-11-25T13:30:45.123456789Z** | Nanoseconds |

The contract should lock down maximum precision and behavior when a component does not support that precision. If the system only needs milliseconds, you can normalize before building the payload:

~~~java
Instant normalized = occurredAt.truncatedTo(ChronoUnit.MILLIS);
~~~

Do not normalize arbitrarily if business logic requires strict ordering or higher precision. When event ordering is needed, timestamps should not be the sole mechanism: two events can share the same timestamp or clocks across instances can skew. Use per-aggregate sequence/version numbers or a dedicated ordering mechanism if required by business rules.

## 4. Why use BigDecimal for decimal numbers

**double** and **float** use binary floating-point representation. Many common decimal numbers cannot be represented exactly in finite binary form. For example:

~~~java
System.out.println(0.1 + 0.2);
// May print 0.30000000000000004
~~~

For currency, taxes, rates, or quantities requiring decimal accuracy, use **BigDecimal**:

~~~java
BigDecimal first = new BigDecimal("0.1");
BigDecimal second = new BigDecimal("0.2");

BigDecimal total = first.add(second);
// 0.3
~~~

Construct **BigDecimal** from decimal strings or exact decimal sources. Avoid **new BigDecimal(0.1)** because the double value is already approximated before being converted to BigDecimal.

~~~java
BigDecimal amount = new BigDecimal("1234.50");
~~~

**BigDecimal** preserves the decimal value along with its scale. 1234.50 and 1234.5 have the same numerical value but different scales. Some contracts need to preserve scale to indicate significant decimal digits; others care only about value. Decide explicitly whether to normalize scale.

## 5. Choosing how to serialize decimals

JSON has a number type, yet does not mandate that consumers use an exact decimal type. A JavaScript consumer may parse a JSON number into an IEEE-754 Number; for large numbers or many significant digits, the value can be rounded.

Three common representations:

| Representation | Example | Advantages and limits |
|---|---|---|
| JSON number | **"amount": 1234.50** | Natural in JSON; consumers must use an exact decimal type, not parse as floating point |
| JSON string | **"amount": "1234.50"** | Preserves exact digits and scale; consumers must parse per contract |
| Integer minor unit | **"amountMinor": 123450** | Easy to represent exactly as integers; requires defining currency exponent and integer limits |

For financial data crossing multiple languages, representing decimals as strings is generally a clear choice. If choosing JSON numbers, require consumers to use exact decimal types such as **BigDecimal** or an equivalent decimal library. Never let one side treat it as decimal while the other automatically converts it to double.

### Serializing BigDecimal as a JSON string

You can declare the representation directly on the field with Jackson:

~~~java
import com.fasterxml.jackson.databind.annotation.JsonSerialize;
import com.fasterxml.jackson.databind.ser.std.ToStringSerializer;

public record PaymentCaptured(
    UUID eventId,
    Instant occurredAt,
    @JsonSerialize(using = ToStringSerializer.class)
    BigDecimal amount,
    String currencyCode
) {}
~~~

With this serializer, **BigDecimal("1234.50")** is written as the string "1234.50" in JSON. Verify the serializer used by the externalization adapter and test the actual payload, since the annotation only takes effect if the adapter serializes the object using a Jackson setup that honors it.

If using a dedicated DTO for the external contract, you can convert explicitly:

~~~java
public record PaymentCapturedPayload(
    String eventId,
    String occurredAt,
    String amount,
    String currencyCode
) {
    static PaymentCapturedPayload from(PaymentCaptured event) {
        return new PaymentCapturedPayload(
            event.eventId().toString(),
            DateTimeFormatter.ISO_INSTANT.format(event.occurredAt()),
            event.amount().toPlainString(),
            event.currencyCode()
        );
    }
}
~~~

**toPlainString()** produces a decimal representation without scientific/exponent notation. This is helpful when the contract expects strings like 0.000001 instead of 1E-6. Do not call **stripTrailingZeros()** if scale is meaningful to business logic or the contract.

## 6. Scale, rounding, and currency

Not every calculation yields a result with the business-expected scale. Dividing two **BigDecimal** values can produce a non-terminating decimal, so you must specify both scale and rounding mode:

~~~java
BigDecimal taxRate = new BigDecimal("0.10");
BigDecimal subtotal = new BigDecimal("19.99");

BigDecimal tax = subtotal
    .multiply(taxRate)
    .setScale(2, RoundingMode.HALF_UP);
~~~

Choose the rounding mode according to business rules or accounting regulations. **HALF_UP**, **HALF_EVEN**, **DOWN**, and **CEILING** have different meanings; do not let each module choose its own rounding behavior independently.

Currency also affects scale. Do not assume every currency has two decimal places. For example, currencies are commonly represented with 0, 2, or 3 decimal places. If using integer minor units, the contract must specify the exponent per currency. If using decimal strings, the contract should still define valid scales or how to handle digits exceeding currency rules.

Transmit amount and currency as two independent fields:

~~~json
{
  "amount": "1234.50",
  "currencyCode": "USD"
}
~~~

Do not send locale-formatted strings like 1.234,50 € or USD 1,234.50 in the amount field. Thousands separators, decimal separators, and currency symbols vary by locale. Consumers should parse machine-readable values and format them for the UI themselves.

## 7. A complete event contract

The following example combines UTC timestamps and decimal strings:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import com.fasterxml.jackson.databind.annotation.JsonSerialize;
import com.fasterxml.jackson.databind.ser.std.ToStringSerializer;
import org.springframework.modulith.events.Externalized;

@Externalized("billing.payment-captured.v1")
public record PaymentCaptured(
    UUID eventId,
    UUID paymentId,
    Instant occurredAt,
    @JsonSerialize(using = ToStringSerializer.class)
    BigDecimal amount,
    String currencyCode
) {}
~~~

Corresponding JSON payload:

~~~json
{
  "eventId": "7f90c6e0-5e1f-4c8c-9a72-2df2c7d74e2a",
  "paymentId": "d78e11d9-bae8-42bb-a1a5-9d2e0c2dbdd8",
  "occurredAt": "2026-11-25T13:30:45.123Z",
  "amount": "1234.50",
  "currencyCode": "USD"
}
~~~

This contract defines the event ID, absolute timestamp, decimal string, and currency code. Changing the format—such as switching amount from a string to a JSON number or changing the timestamp from ISO-8601 to epoch milliseconds—is a contract change that requires versioning or a compatibility rollout strategy.

## 8. Schema evolution and consumer compatibility

An event may be consumed by multiple modules or external systems. When changing field types or formats, the producer must account for consumers running older versions.

Guidelines:

- Add new fields only when old consumers can ignore unknown fields or the schema allows optional fields.
- Never change **occurredAt** from ISO-8601 to epoch without versioning the contract.
- Never change **amount** from string to number within the same version if consumers rely on the string type.
- Never alter scale or rounding semantics without clear notice.
- Never reuse an old field name for a different meaning.
- Keep the event ID stable across retries or replays.

If an incompatible change is needed, create a new version of the contract or target, such as **billing.payment-captured.v2**. New consumers can be deployed first, producers transitioned gradually according to plan, and the old version retired only after backlogs and old consumers have been handled.

## 9. Testing serialization and round-trips

Testing objects in memory is not sufficient. You must serialize into payloads and deserialize using the exact contract consumers actually use. Key checks:

1. **Timestamp:** parse back into Instant and verify the same instant after precision normalization.
2. **Timezone:** payload contains Z or an explicit offset; no locale-dependent date strings.
3. **Precision:** verify timestamps do not lose fractional precision beyond the promised precision.
4. **Decimal:** verify "1234.50" preserves digits and scale per contract.
5. **Edge values:** test very large numbers, negative numbers if valid, numbers with many decimal digits, and zero.
6. **Rounding:** test results right at rounding boundaries according to the chosen rounding mode.
7. **Cross-language:** use representative consumers or schema validators to verify field types and parsing.
8. **Externalization path:** inspect the payload actually sent by the integration to the broker/endpoint, not only an isolated mapper.

Example Jackson test for timestamps and decimal strings:

~~~java
@Test
void serializesTimestampAndDecimalAccordingToContract() throws Exception {
    PaymentCaptured event = new PaymentCaptured(
        UUID.fromString("7f90c6e0-5e1f-4c8c-9a72-2df2c7d74e2a"),
        UUID.fromString("d78e11d9-bae8-42bb-a1a5-9d2e0c2dbdd8"),
        Instant.parse("2026-11-25T13:30:45.123Z"),
        new BigDecimal("1234.50"),
        "USD"
    );

    String json = objectMapper.writeValueAsString(event);
    JsonNode payload = objectMapper.readTree(json);

    assertEquals(
        "2026-11-25T13:30:45.123Z",
        payload.get("occurredAt").asText()
    );
    assertEquals("1234.50", payload.get("amount").asText());
    assertTrue(payload.get("amount").isTextual());
}
~~~

This is a contract test example; **objectMapper** should be configured identically to the application's externalization path. If the adapter uses a different serializer, tests must go through the adapter or transport test to catch discrepancies.

## 10. Common mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Using **LocalDateTime** for global event timestamps | Consumers lack timezone to determine the instant | Use **Instant** or send explicit offset/timezone |
| Using locale-dependent date/time strings | Fails to parse consistently across environments | Use ISO-8601 |
| Not publishing epoch units | Timestamp off between seconds and milliseconds | Specify units clearly in the schema |
| Using **double** for money | Accumulated decimal rounding errors | Use **BigDecimal** |
| Using **new BigDecimal(double)** | Carries approximation error from double into decimal | Construct from strings or exact decimal sources |
| Letting consumers parse JSON numbers as floating point | Loss of significant digits | Use an exact decimal type or decimal string |
| Omitting scale and rounding rules | Modules compute different monetary results | Lock down scale, currency, and rounding mode |
| Configuring a mapper unused by the adapter | Actual payload differs from tests | Verify the serializer of the actual externalization path |

## 11. Checklist for event serialization

Before publishing an event contract, confirm:

- Timestamps are represented by **Instant**, **OffsetDateTime**, or the calendar date type matching business semantics.
- Timestamps use ISO-8601 or epoch; if epoch, units are explicitly documented.
- Timezone/offset is preserved and normalized properly.
- Timestamp precision is agreed among producer, transport, and consumer.
- Decimals use **BigDecimal**, without passing through **float** or **double**.
- The contract specifies JSON number, decimal string, or integer minor units.
- Scale, rounding mode, and currency code are defined.
- The Jackson mapper used by the externalization adapter is configured and tested.
- Format changes are compatible with old consumers or introduce a new version.
- Event IDs and correlation metadata remain stable across retries and replays.

Accurate serialization keeps business meaning intact when an event leaves a module and passes through different systems. By standardizing timestamps, decimals, currencies, and schemas right in the contract, Spring Modulith modules can exchange events reliably without depending on platform-specific timezones, locales, or numeric representations.
