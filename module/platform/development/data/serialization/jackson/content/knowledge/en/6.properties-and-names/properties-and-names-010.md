# Distinguishing Ignoring a Single Property vs. Ignoring All Unrecognized Properties

When Jackson reads JSON to create a Java object, there are two scenarios that are easily confused:

- JSON contains a property that the Java model recognizes, yet the application intentionally wants to ignore that property.
- JSON contains a property that the Java model does not recognize, such as a new field added by a sending system or a misspelled field name.

Jackson provides distinct mechanisms for these two situations. `@JsonIgnore` is used to ignore a specified property. `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES` determines how unrecognized input properties are handled. In addition, `@JsonIgnoreProperties(ignoreUnknown = true)` allows a single Java type to tolerate unknown fields without changing the policy of the entire mapper.

Properly distinguishing these mechanisms helps the application both control which data to exclude and avoid accidentally masking misspelled field names or data that violates the API contract.

## 1. What are recognized properties and unrecognized properties?

Suppose the application has a Java type:

```java
public class Customer {
    private String name;
    private String email;
    private String internalNote;

    public Customer() {}

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getInternalNote() {
        return internalNote;
    }

    public void setInternalNote(String internalNote) {
        this.internalNote = internalNote;
    }
}
```

Jackson Databind performs introspection to find properties through fields, getters, setters, creators, and annotations according to mapper visibility and configuration. With standard configuration, `name`, `email`, and `internalNote` can all be recognized.

The following JSON contains all three known properties:

```json
{
  "name": "An",
  "email": "an@example.com",
  "internalNote": "Imported from legacy system"
}
```

If JSON also includes `loyaltyLevel`, yet `Customer` has no matching property, accessor, or extra-data handler for it, then `loyaltyLevel` is an unrecognized property for the target type.

```json
{
  "name": "An",
  "email": "an@example.com",
  "loyaltyLevel": "GOLD"
}
```

A field name can also become unrecognized even when the class has a very similar field. For example, JSON sends `eamil` while Java has `email`. Similarly, a private field may exist in the class yet not be detected by Jackson due to visibility or property settings. Therefore, "unrecognized" depends on the property model Jackson constructs, not simply on whether a field name is visible in source code.

## 2. Ignoring a specific property with @JsonIgnore

`@JsonIgnore` marks a property to be ignored during JSON mapping. This mechanism fits when the application knows exactly which property should not participate in data exchange.

For example, `internalNote` is internal information and does not belong to `Customer`'s JSON contract:

```java
import com.fasterxml.jackson.annotation.JsonIgnore;

public class Customer {
    private String name;
    private String email;

    @JsonIgnore
    private String internalNote;

    public Customer() {}

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getInternalNote() {
        return internalNote;
    }

    public void setInternalNote(String internalNote) {
        this.internalNote = internalNote;
    }
}
```

For a property merged by Jackson from field and accessors, the annotation on the field is evaluated during introspection. When serializing, `internalNote` is not written to JSON. When deserializing, a JSON value named `internalNote` is also ignored under ignore rules.

Example input:

```json
{
  "name": "An",
  "email": "an@example.com",
  "internalNote": "Do not expose this field"
}
```

Jackson still reads `name` and `email`; `internalNote` is a property marked to be ignored, so that value is not assigned to the property. This is a different case from a field name that is completely unrecognized.

### 2.1. @JsonIgnore takes effect in both directions

By default, `@JsonIgnore` means ignoring the property during both serialization and deserialization. If you only want a property to be accepted on input yet not emitted to JSON, consider:

```java
@JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
private String password;
```

If you only want a property emitted in responses without accepting values from JSON, you can use `READ_ONLY`. These two options differ from `@JsonIgnore`, which excludes the property from mapping under ignore rules.

`@JsonIgnore` does not remove the field from the Java object and does not erase data from the database. It only controls how Jackson handles the property when converting JSON. If sensitive data has already been loaded into the object, the application still must protect it in memory, logs, storage, and other processing flows.

## 3. Ignoring all unrecognized properties with FAIL_ON_UNKNOWN_PROPERTIES

`DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES` controls how Jackson reacts when input JSON has a property that cannot be mapped onto the target type.

In standalone Jackson Databind, this feature is enabled by default. When enabled and there is no other mechanism handling unknown properties, Jackson throws `UnrecognizedPropertyException` upon encountering an unrecognized field.

For example, `Customer` has no `loyaltyLevel` property:

```json
{
  "name": "An",
  "email": "an@example.com",
  "loyaltyLevel": "GOLD"
}
```

If using a strict mapper:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

Customer customer = mapper.readValue(json, Customer.class);
```

Jackson will fail with an error because `loyaltyLevel` is unrecognized. This is helpful when input data must strictly match the agreed contract, or when you want to catch typos in field names early.

### 3.1. Disabling the feature to ignore unknown properties on a mapper

If the application must stay compatible with systems that frequently add new fields, you can disable the feature:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

Customer customer = mapper.readValue(json, Customer.class);
```

Then, unrecognized properties during deserialization are ignored rather than failing the read operation. Recognized properties like `name` and `email` continue to map normally.

This setting has mapper-wide scope: deserialization operations using the mapper under that configuration will be affected. Therefore, think carefully before disabling the feature globally. If only one type or one integration flow needs to tolerate unknown fields, a narrower scope is easier to control.

Note: frameworks such as Spring Boot may configure `ObjectMapper` differently from a mapper created with `new ObjectMapper()`. Do not deduce application behavior from library defaults without checking the actual mapper.

## 4. Ignoring unknown properties for a single type with @JsonIgnoreProperties

If only one DTO needs to accept unrecognized fields, you can use `@JsonIgnoreProperties(ignoreUnknown = true)`:

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public class PartnerCustomer {
    private String name;
    private String email;

    public PartnerCustomer() {}

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

This annotation tells Jackson to ignore unrecognized properties when deserializing `PartnerCustomer`. Other Java types continue following the mapper's unknown-property policy unless they have their own configuration.

For example, a partner might add `loyaltyLevel`, `segment`, or `sourceSystem` fields over time. An integration DTO marked `ignoreUnknown = true` can keep reading while skipping fields the application does not yet use.

`ignoreUnknown = true` does not mean every property of the class is ignored. Already-recognized properties like `name` and `email` still map normally. The annotation also does not alter serializing the object to JSON; this flag's purpose is handling unrecognized properties in the deserialization direction.

### 4.1. Ignoring specific property names with JsonIgnoreProperties

`@JsonIgnoreProperties` also has a form specifying a list of property names:

```java
@JsonIgnoreProperties({"internalNote", "legacyCode"})
public class CustomerView {
    private String name;
    private String internalNote;
    private String legacyCode;
}
```

This list specifies particular property names to ignore per the annotation. It differs from `ignoreUnknown = true`, which accepts any input name that the target type does not recognize.

Some annotation attributes such as `allowGetters` or `allowSetters` can adjust directional handling for listed properties. If using those options, clarify whether the goal is ignoring only on read or only on write. Do not confuse the list of ignored property names with the policy for ignoring all unknown fields.

## 5. Comparing three common mechanisms

| Mechanism | Target Affected | Primary Processing Direction | Scope |
| --- | --- | --- | --- |
| `@JsonIgnore` | One designated property | Ignored in both serialization and deserialization per ignore rules | Property in the model |
| `FAIL_ON_UNKNOWN_PROPERTIES` | Unrecognized input properties | Deserialization only; fails when enabled, ignores when disabled | Mapper or reader using the feature |
| `@JsonIgnoreProperties(ignoreUnknown = true)` | All unrecognized input properties for the annotated type | Deserialization only for unknown properties | Annotated Java type |
| `@JsonIgnoreProperties({"a", "b"})` | Properties with the listed names | Per ignore rules; tunable via `allowGetters`/`allowSetters` | Annotated Java type |

Example with JSON:

```json
{
  "name": "An",
  "internalNote": "private",
  "loyaltyLevel": "GOLD"
}
```

Suppose `Customer` has a `name` property, an `internalNote` property marked `@JsonIgnore`, and no `loyaltyLevel` property:

- `name` is recognized and mapped normally.
- `internalNote` is recognized yet ignored per the annotation.
- `loyaltyLevel` is unrecognized. How it is handled depends on `FAIL_ON_UNKNOWN_PROPERTIES`, the `ignoreUnknown` annotation, an any-setter, or related handlers.

Thus, `@JsonIgnore` is not a general way to accept all new fields from clients; and disabling `FAIL_ON_UNKNOWN_PROPERTIES` is not a way to exclude a specific internal property from JSON.

## 6. When to be strict, when to be lenient?

### 6.1. Stay strict when the input contract must be controlled

Strict mode fits when:

- Internal APIs require clients to send the exact agreed schema.
- Payloads are critical business commands where one misspelled field could cause data to be misinterpreted.
- You want to detect clients sending wrong fields or incompatible contract versions early.
- Data enters financial systems, orders, or workflows needing tight checks.

For example, a client sends `amout` instead of `amount`. If unknown properties are ignored, the monetary value might not be assigned as expected and errors only surface later in business steps. Strict mode catches field-name mistakes right at the ingestion boundary.

### 6.2. Be lenient when forward compatibility is needed

Ignoring unknown fields can fit when:

- The application uses only a subset of data from a partner.
- Source systems routinely add fields that older consumers do not need to know about.
- DTOs are explicitly designed to read only the fields the application cares about.
- Integration contracts stipulate that consumers must ignore unsupported fields.

However, leniency carries the risk of hiding typos or unexpected schema changes. If ignoring unknown properties, put logging, metrics, or contract checks in the appropriate layer to detect important changes.

## 7. Do not want to discard unknown data? Collect it

Sometimes the application does not want to fail, yet also does not want to discard unknown fields. In that case, `@JsonAnySetter` can collect remaining properties into a map.

```java
import com.fasterxml.jackson.annotation.JsonAnySetter;
import com.fasterxml.jackson.databind.JsonNode;

import java.util.LinkedHashMap;
import java.util.Map;

public class ExtensibleCustomer {
    private String name;
    private final Map<String, JsonNode> additionalProperties = new LinkedHashMap<>();

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    @JsonAnySetter
    public void addAdditionalProperty(String key, JsonNode value) {
        additionalProperties.put(key, value);
    }

    public Map<String, JsonNode> getAdditionalProperties() {
        return additionalProperties;
    }
}
```

With JSON containing `loyaltyLevel`, Jackson maps `name` to the known property and passes the unknown field into `additionalProperties`. The application can store, log, or process those extension fields later.

`@JsonAnySetter` is a concrete unknown-property handling mechanism. When an appropriate any-setter is present, fields accepted by it are no longer treated as unhandled to throw errors under `FAIL_ON_UNKNOWN_PROPERTIES`. Thus, this is a helpful option when contracts permit extensions and consumers need to retain extra data.

## 8. Scoping configuration to a mapper or reader

If only one ingestion flow needs to ignore unknown fields, you do not have to disable the feature on a shared mapper:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;

ObjectMapper mapper = new ObjectMapper();

// Default reader remains strict per mapper configuration.
ObjectReader strictReader = mapper.readerFor(Customer.class)
        .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

// Only this reader ignores unrecognized properties.
ObjectReader tolerantReader = mapper.readerFor(PartnerCustomer.class)
        .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

`ObjectReader` is an immutable configuration for the deserialization direction. `with(...)` and `without(...)` return a new reader without toggling features on the original mapper. This is useful when an application has multiple input contracts with varying strictness levels.

If `PartnerCustomer` is already annotated with `@JsonIgnoreProperties(ignoreUnknown = true)`, the annotation also expresses the policy right on the DTO type. Choose the configuration style matching your application architecture: annotation when the policy belongs to the type; reader when the policy depends on the processing flow; mapper when it is the shared default.

## 9. Notes when using with Spring Boot

Spring Boot typically configures `ObjectMapper` and integrates it with HTTP message converters. Unknown-property behavior in an API therefore depends on the application's actual mapper, Spring Boot configuration properties, and registered customizers/modules.

When an endpoint behaves differently from a standalone test snippet, check:

1. Which converter the controller uses to read the request's `Content-Type`.
2. Which mapper that converter uses.
3. Whether the mapper has `FAIL_ON_UNKNOWN_PROPERTIES` enabled or disabled.
4. Whether the DTO has `@JsonIgnoreProperties(ignoreUnknown = true)` or `@JsonAnySetter`.
5. Whether a naming strategy or annotation prevents a seemingly known field from actually being recognized.

Do not just add `@JsonIgnore` to fix an error from an unknown JSON field. First determine whether that field is a known property that should be excluded, or out-of-model data that should fail, be ignored, or be collected.

## 10. Key takeaways

- `@JsonIgnore` ignores a specific already-recognized property; by default it affects both serialization and deserialization.
- `FAIL_ON_UNKNOWN_PROPERTIES` decides how Jackson handles input properties it does not recognize: fails when enabled, skips when disabled.
- `@JsonIgnoreProperties(ignoreUnknown = true)` lets a single DTO type skip unknown fields during deserialization without relaxing the entire mapper.
- `@JsonIgnoreProperties({"fieldA", "fieldB"})` lists specific property names to ignore; it does not mean ignoring all unrecognized names.
- `@JsonAnySetter` lets you collect unknown properties instead of discarding them.
- Strict mode helps catch contract errors and typos; lenient mode supports compatibility with extensible data, yet can mask input mistakes.

When designing DTOs, classify each case: a known property you do not want exchanged, a property outside the model, or an extension property that must be retained. Choosing the right mechanism for each case gives the API clear, maintainable behavior.
