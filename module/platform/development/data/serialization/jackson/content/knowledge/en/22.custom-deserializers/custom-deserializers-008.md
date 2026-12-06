# Customizing How Map Keys Are Read

In JSON, objects are represented as pairs of property names and values. Property names are always strings, even when a Java application wants to use another type as a Map key such as `LocalDate`, `UUID`, an enum, or a custom identifier type.

Jackson has a dedicated mechanism for converting JSON field names into Java keys: `KeyDeserializer`. This mechanism is distinct from the deserializer used to read Map values. When round-tripping is needed—meaning both reading and writing the same key format—you also need to configure a key serializer on the JSON output side.

This lesson covers how to write a `KeyDeserializer`, attach it to a Map via annotations or a module, handle malformed keys, and coordinate with a key serializer.

## 1. Why Do Map Keys Need a Separate Deserializer?

Suppose Java has a Map using dates as keys:

```java
Map<LocalDate, BigDecimal> balances;
```

A JSON object cannot directly use a JSON number or JSON object as a field name. Its keys are always strings:

```json
{
  "12-11-2026": 1250.00,
  "13-11-2026": 980.50
}
```

The application wants to convert the strings `"12-11-2026"` and `"13-11-2026"` into `LocalDate` to use as Map keys.

Jackson handles the two parts independently:

- **Key:** the JSON field name is converted into the Java key type by a key deserializer.
- **Value:** the JSON value is converted into the Java value type by a regular value deserializer.

Diagram:

```text
JSON object
{
  "12-11-2026": 1250.00
}
       |
       +---- field name "12-11-2026"
       |             |
       |             v
       |       KeyDeserializer
       |             |
       |             v
       |       LocalDate(2026-11-12)
       |
       +---- field value 1250.00
                     |
                     v
              BigDecimal deserializer
                     |
                     v
                 BigDecimal
       |
       v
Map<LocalDate, BigDecimal>
```

Without a custom key deserializer, Jackson uses the default key deserializer matching the key type. For `LocalDate`, the Java Time module typically supports the default ISO format such as `2026-11-12`; other formats like `12-11-2026` require custom rules.

## 2. What Is KeyDeserializer?

In Jackson Databind 2.x, `KeyDeserializer` resides in the package:

```java
com.fasterxml.jackson.databind.KeyDeserializer
```

It is an abstract class with the primary method:

```java
public abstract Object deserializeKey(
    String key,
    DeserializationContext ctxt
) throws IOException;
```

Jackson calls this method with the JSON field name as a String. The method returns the object to be used as the key in the Map.

A key deserializer needs to:

1. Receive the field name string.
2. Validate its format.
3. Convert the string into the Java key type.
4. Report a clear mapping error if the string is invalid.

General example:

```java
public class CustomKeyDeserializer extends KeyDeserializer {
    @Override
    public Object deserializeKey(
            String key,
            DeserializationContext ctxt) throws IOException {

        // Parse key into the required Java type.
        return parseKey(key);
    }
}
```

Unlike `JsonDeserializer<T>`, this method does not receive a `JsonParser` parameter. Jackson has already read the JSON field name and passes the key string to `deserializeKey()`. Therefore, never call `nextToken()` inside a key deserializer to read the following value.

## 3. Example: Reading LocalDate Keys in dd-MM-yyyy Format

Suppose an API uses dates in `dd-MM-yyyy` format, while Java uses `LocalDate`.

Input JSON:

```json
{
  "12-11-2026": 1250.00,
  "13-11-2026": 980.50
}
```

Target type:

```java
Map<LocalDate, BigDecimal> balances;
```

Writing the key deserializer:

```java
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.KeyDeserializer;

import java.io.IOException;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.Locale;

public final class LocalDateKeyDeserializer extends KeyDeserializer {
    private static final DateTimeFormatter FORMATTER =
        DateTimeFormatter.ofPattern("dd-MM-uuuu", Locale.ROOT)
            .withResolverStyle(ResolverStyle.STRICT);

    @Override
    public Object deserializeKey(
            String key,
            DeserializationContext ctxt) throws IOException {

        try {
            return LocalDate.parse(key, FORMATTER);
        } catch (DateTimeParseException ex) {
            throw ctxt.weirdKey(
                LocalDate.class,
                key,
                "Expected date in dd-MM-yyyy format"
            );
        }
    }
}
```

Key points to note:

- The formatter is created once as `static final`; `DateTimeFormatter` is immutable and thread-safe.
- Use `uuuu` to parse proleptic year with strict resolver. Under strict patterns, `yyyy` is year-of-era and may require an era; `uuuu` fits better for this example.
- `ResolverStyle.STRICT` rejects nonexistent dates such as 31-02-2026.
- `ctxt.weirdKey(...)` creates a mapping error tied to the key type and input value.

If you want localized error messages, you can adjust the message text. Do not return null or a default date when a key is malformed, as that can cause multiple entries to collide ambiguously.

## 4. Attaching a Key Deserializer with @JsonDeserialize

If only one Map property needs a custom key format, use `@JsonDeserialize(keyUsing = ...)`:

```java
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.Map;

public class DailyBalances {
    @JsonDeserialize(keyUsing = LocalDateKeyDeserializer.class)
    private Map<LocalDate, BigDecimal> balances;

    public Map<LocalDate, BigDecimal> getBalances() {
        return balances;
    }

    public void setBalances(Map<LocalDate, BigDecimal> balances) {
        this.balances = balances;
    }
}
```

Reading JSON:

```java
ObjectMapper mapper = new ObjectMapper()
    .registerModule(new JavaTimeModule());

DailyBalances result = mapper.readValue(
    """
    {
      "balances": {
        "12-11-2026": 1250.00,
        "13-11-2026": 980.50
      }
    }
    """,
    DailyBalances.class
);

LocalDate date = LocalDate.of(2026, 11, 12);
BigDecimal amount = result.getBalances().get(date);
```

Result:

```text
date   = 2026-11-12
amount = 1250.00
```

The `keyUsing` annotation applies only to the keys of that Map property. It does not alter how `BigDecimal` values are deserialized, nor does it affect other Maps in the application.

If the property has a complex generic type, Jackson still uses the generic type to determine the value type and key type; `keyUsing` replaces only the key-reading mechanism.

## 5. Registering a Key Deserializer with SimpleModule

When multiple Maps across the application share the same key type and formatting rules, you can register the deserializer for the key type in a module:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.module.SimpleModule;

import java.time.LocalDate;

SimpleModule module = new SimpleModule();
module.addKeyDeserializer(
    LocalDate.class,
    new LocalDateKeyDeserializer()
);

ObjectMapper mapper = new ObjectMapper()
    .registerModule(new JavaTimeModule())
    .registerModule(module);
```

Once registered, Maps with `LocalDate` keys can use the registered key deserializer.

Difference between the two approaches:

| Approach | Scope | When Appropriate |
|---|---|---|
| `@JsonDeserialize(keyUsing = ...)` | One Map property | Only one field has a special format |
| `SimpleModule.addKeyDeserializer(...)` | Maps with that key type using the mapper/module | Shared rule across the application |

If a key type has multiple formats across different APIs, a property-level annotation keeps the impact localized. If registering globally for `LocalDate`, consider other places expecting default ISO format. When both the Java Time module and a custom module register key handlers for the same type, module registration order/precedence can affect the outcome; verify with a test on the actual mapper.

## 6. Key Deserializers and Value Deserializers Are Different

The `@JsonDeserialize` annotation has multiple attributes for different positions:

| Attribute | Applies To | Example |
|---|---|---|
| `using` | The entire property | Custom deserializer for the whole Map |
| `keyUsing` | Map keys | Field name string to LocalDate |
| `contentUsing` | Values/elements inside a container | JSON value to a custom type |

Example of a Map with `LocalDate` keys and a custom `Money` value type:

```java
@JsonDeserialize(
    keyUsing = LocalDateKeyDeserializer.class,
    contentUsing = MoneyDeserializer.class
)
private Map<LocalDate, Money> balances;
```

In this case:

- `LocalDateKeyDeserializer` reads field names such as `12-11-2026`.
- `MoneyDeserializer` reads the corresponding JSON value.
- Jackson combines both results to create entries in the Map.

If you attach a custom deserializer to `contentUsing` when your goal is converting field names, Jackson will not invoke it for keys. Conversely, `keyUsing` does not process objects/numbers on the value side.

## 7. Map Keys Are Identifiers, Not Arbitrary JSON Values

JSON objects only have string field names. Therefore, a custom key deserializer always receives a string, even when the final Java type is:

- `UUID`
- `LocalDate`
- `YearMonth`
- Enum
- A value object like `AccountKey`
- A business code or composite key

Example Map using UUID:

```json
{
  "550e8400-e29b-41d4-a716-446655440000": {
    "status": "ACTIVE"
  }
}
```

The key can be converted with:

```java
UUID id = UUID.fromString(key);
```

Jackson already includes key deserializers for many common types. Customization is only needed when the input format differs from standard conventions, has aliases, needs normalization, or requires custom validation.

For custom key types, design the class to be immutable and implement stable `equals()`/`hashCode()`. Maps rely on these two methods to identify keys; if a key mutates after being inserted into a Map, entry lookups may stop working properly.

## 8. Example: Composite AccountKey

A Map key can consist of multiple parts, such as tenant and account:

```text
tenant-a:account-17
```

Value object definition:

```java
public record AccountKey(String tenant, String account) {
    public AccountKey {
        if (tenant == null || tenant.isBlank()) {
            throw new IllegalArgumentException("tenant is required");
        }
        if (account == null || account.isBlank()) {
            throw new IllegalArgumentException("account is required");
        }
    }

    public static AccountKey parse(String raw) {
        int separator = raw.indexOf(':');

        if (separator <= 0 || separator == raw.length() - 1) {
            throw new IllegalArgumentException(
                "Expected tenant:account"
            );
        }

        if (raw.indexOf(':', separator + 1) >= 0) {
            throw new IllegalArgumentException(
                "Key must contain exactly one separator"
            );
        }

        return new AccountKey(
            raw.substring(0, separator),
            raw.substring(separator + 1)
        );
    }

    public String toWireKey() {
        return tenant + ":" + account;
    }
}
```

Key deserializer:

```java
public final class AccountKeyDeserializer extends KeyDeserializer {
    @Override
    public Object deserializeKey(
            String key,
            DeserializationContext ctxt) throws IOException {

        try {
            return AccountKey.parse(key);
        } catch (IllegalArgumentException ex) {
            throw ctxt.weirdKey(
                AccountKey.class,
                key,
                ex.getMessage()
            );
        }
    }
}
```

DTO:

```java
public class AccountBalances {
    @JsonDeserialize(keyUsing = AccountKeyDeserializer.class)
    private Map<AccountKey, BigDecimal> balances;

    public Map<AccountKey, BigDecimal> getBalances() {
        return balances;
    }

    public void setBalances(Map<AccountKey, BigDecimal> balances) {
        this.balances = balances;
    }
}
```

JSON:

```json
{
  "balances": {
    "tenant-a:account-17": 250.00,
    "tenant-b:account-22": 900.00
  }
}
```

After deserialization, keys have structured types in Java:

```java
AccountKey key = new AccountKey("tenant-a", "account-17");
BigDecimal balance = result.getBalances().get(key);
```

A record automatically generates `equals()` and `hashCode()` from its components, so two AccountKeys with the same tenant/account look up the same entry in the Map.

## 9. Configuring a Key Serializer for Round-Tripping

A key deserializer only controls reading JSON into Java. When serializing a Map, Jackson must convert Java keys back into JSON field names.

If you only customize the deserializer, the default key serializer may emit a different format from the input. For example, reading `12-11-2026` into LocalDate and writing it back out might emit `2026-11-12` by default.

To preserve the same wire format, write a key serializer:

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.JsonSerializer;
import com.fasterxml.jackson.databind.SerializerProvider;

import java.io.IOException;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public final class LocalDateKeySerializer extends JsonSerializer<LocalDate> {
    private static final DateTimeFormatter FORMATTER =
        DateTimeFormatter.ofPattern("dd-MM-uuuu", Locale.ROOT);

    @Override
    public void serialize(
            LocalDate value,
            JsonGenerator gen,
            SerializerProvider serializers) throws IOException {

        gen.writeFieldName(FORMATTER.format(value));
    }
}
```

Crucial point: a key serializer must write a **field name** using `gen.writeFieldName(...)`. Do not use `gen.writeString(...)`, because a Map key sits in the property-name position of a JSON object rather than being a standalone JSON value.

Attach both directions:

```java
@JsonDeserialize(keyUsing = LocalDateKeyDeserializer.class)
@JsonSerialize(keyUsing = LocalDateKeySerializer.class)
private Map<LocalDate, BigDecimal> balances;
```

Or register both in a module:

```java
SimpleModule module = new SimpleModule();

module.addKeyDeserializer(
    LocalDate.class,
    new LocalDateKeyDeserializer()
);

module.addKeySerializer(
    LocalDate.class,
    new LocalDateKeySerializer()
);
```

Then round-tripping can preserve the format:

```json
{
  "balances": {
    "12-11-2026": 1250.00
  }
}
```

The key serializer and key deserializer are two independent components. If an API only needs to read legacy data while always emitting a new canonical format, you can customize the deserializer and keep the default serializer. Decide based on the output contract.

## 10. Format Errors and Mapping Messages

Invalid keys should be rejected with contextual messages. For example:

```json
{
  "balances": {
    "31-02-2026": 1250.00
  }
}
```

This date does not exist. The deserializer should throw a mapping error instead of silently adjusting it to another date.

Handling pattern:

```java
try {
    return LocalDate.parse(key, FORMATTER);
} catch (DateTimeParseException ex) {
    throw ctxt.weirdKey(
        LocalDate.class,
        key,
        "Expected a real calendar date in dd-MM-yyyy format"
    );
}
```

Jackson can wrap the error in a `JsonMappingException` subclass and append the path to the Map property. At the API layer, translate the error into an appropriate validation response; do not return stack traces or internal details to the client.

Do not:

- Return null for malformed keys.
- Substitute a default date for an invalid key.
- Skip invalid entries and report success if the contract requires the entire Map to be valid.
- Catch all exceptions and throw a generic error that loses context.

## 11. Key Normalization and Key Collision Risk

Two different key strings can become the same Java key after parsing or normalization.

For example, if a deserializer accepts both uppercase and lowercase for a case-insensitive code:

```json
{
  "acct-a": 100,
  "ACCT-A": 200
}
```

Both may be normalized into the same key `AccountKey("acct-a")`. The Map holds only one entry for that key; the later value may overwrite the earlier one.

Similarly, if a date deserializer accepts multiple formats, two different field names can represent the same date.

A policy must be chosen:

- Accept only one canonical form.
- Reject non-canonical keys.
- Detect collisions after parsing and report an error if two keys map to the same Java key.

Parser-level duplicate field detection catches verbatim duplicate JSON names, but does not automatically detect two different strings normalized by a custom deserializer into the same Java key. If collisions must be rejected, a custom Map deserializer or an extra check before inserting entries into the Map may be necessary.

## 12. Key Deserializers Do Not Handle Null Map Keys

In a JSON object, field names are always strings. JSON has no null field name. Therefore, `KeyDeserializer.deserializeKey(...)` is not a mechanism for reading a JSON null into a Map key.

Distinguish between:

- An entry's JSON value can be `null`.
- An object's field/key name is still a string.
- A Java Map may allow null keys depending on implementation, yet JSON objects have no direct syntactic representation for a null key in normal syntax.

On the serialization side, null Map keys go through a separate null key serializer. That is a different mechanism from the regular key serializer attached with `@JsonSerialize(keyUsing = ...)`.

If business logic genuinely needs a key with a null state, change the schema—for instance, represent the Map as an array of objects with `key` and `value` fields, or use another data structure that represents that state clearly.

## 13. Testing a Key Deserializer

Test valid keys, malformed keys, and round-tripping if the application needs to emit the same wire format.

JUnit example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.databind.module.SimpleModule;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.Map;

class LocalDateMapKeyTest {
    private final ObjectMapper mapper = createMapper();

    private static ObjectMapper createMapper() {
        SimpleModule keyModule = new SimpleModule();
        keyModule.addKeyDeserializer(
            LocalDate.class,
            new LocalDateKeyDeserializer()
        );

        return JsonMapper.builder()
            .addModule(keyModule)
            .build();
    }

    @Test
    void readsCustomDateKeys() throws Exception {
        Map<LocalDate, BigDecimal> balances = mapper.readValue(
            """
            {
              "12-11-2026": 1250.00
            }
            """,
            mapper.getTypeFactory().constructMapType(
                Map.class,
                LocalDate.class,
                BigDecimal.class
            )
        );

        assertEquals(
            new BigDecimal("1250.00"),
            balances.get(LocalDate.of(2026, 11, 12))
        );
    }

    @Test
    void rejectsInvalidDateKey() {
        assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(
                """
                {"31-02-2026": 1250.00}
                """,
                mapper.getTypeFactory().constructMapType(
                    Map.class,
                    LocalDate.class,
                    BigDecimal.class
                )
            )
        );
    }
}
```

The test uses the same custom key deserializer registered for `LocalDate`. If checking exact message text, verify against your project's Jackson version; message wording may vary across versions.

## 14. When Should You Use a Custom Key Deserializer?

| Scenario | Approach |
|---|---|
| Key is a regular String | Use default key deserializer |
| Key is UUID or enum in standard format | Check Jackson's default support first |
| LocalDate key using a non-ISO format | Custom `KeyDeserializer` |
| Key is a value object or composite identifier | Custom `KeyDeserializer` |
| One property has a custom format | `@JsonDeserialize(keyUsing = ...)` |
| Multiple Maps share the same key rule | Register via `SimpleModule.addKeyDeserializer` |
| Must emit the same key format when serializing | Add the corresponding key serializer |
| Must handle invalid keys or collisions per business rules | Custom Map deserializer or additional validation |

Do not write a custom deserializer just to convert a String key into a String. Use default mechanisms whenever Jackson already supports the type and format. Custom code should be reserved for genuinely custom formats or rules.

## 15. Takeaways

- JSON field names are always strings; Jackson uses `KeyDeserializer` to convert them into Java key types.
- `deserializeKey(String key, DeserializationContext ctxt)` receives the field name string already decoded by the parser.
- Use `@JsonDeserialize(keyUsing = ...)` to configure a single Map property or `SimpleModule.addKeyDeserializer` for a shared key type.
- `keyUsing` handles Map keys; `contentUsing` handles Map values/container elements; `using` can replace the deserializer for the entire property.
- A key deserializer does not read value tokens and never calls `nextToken()`.
- Key serializer on the write side is a separate component; use `gen.writeFieldName(...)` to write the key name.
- A custom key deserializer does not automatically guarantee format-preserving round-trips; add a key serializer if the output contract requires it.
- Validate formats and reject invalid keys; do not substitute null or default values.
- Watch out for two distinct key strings normalizing into the same Java key and causing overwrites in the Map.
- Null Map keys, null Map values, and regular key serializers are three separate scenarios.
