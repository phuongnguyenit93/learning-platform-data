# Registering Converters Through Store Configuration Mechanisms

## 1. Objectives and Scope

In the **Data Conversion** chapter of the **Spring Data Commons** module, this lesson addresses a specific task: placing application-authored converters into the right data mapping infrastructure of the data store.

After this lesson, you should be able to:

- Distinguish a converter existing in the Spring container from a converter actually used by the store's mapper.
- Register the read and write directions at the extension point of MongoDB, JDBC, or R2DBC.
- Explain why conversion configuration also relates to data type metadata.
- Verify the persisted representation, read-back data, and query parameters passing through the right mapping path.
- Choose the store-specific mechanism when the same domain model is used across multiple technologies.

Repositories, CRUD, and derived queries provide a familiar operational interface. However, turning a Java property into BSON, a column value, or a type accepted by a driver belongs to the store module. A converter that works with one mapper is not automatically used by every repository in the application.

The examples use Java 17 or later to represent value objects with records. The three store configurations are **alternative options for their corresponding applications**; each example assumes the necessary dependencies, connection, and repository initialization for that store are already present. When applying them, verify API signatures against the Spring Data version managed by your project.

## 2. What Links Make Up Converter Registration?

Consider a `CustomerCode` property in the domain model, while the data store persists it as a string:

```text
Write direction:
CustomerCode("CUS-0042")
    -> write converter
    -> "CUS-0042"
    -> mapper and driver
    -> value in store

Read direction:
value in store
    -> driver returns String
    -> read converter
    -> CustomerCode("CUS-0042")
```

A complete configuration needs to connect three parts:

1. **Conversion logic:** implementing `Converter<S, T>` with an explicit type pair.
2. **Store's conversion set:** the converter is added to the configuration used by the store.
3. **Actual mapper:** the repository or template must use the mapper built from that configuration.

Merely creating `new CustomerCodeWriteConverter()` inside a service only completes the first part. Registering it in an isolated `DefaultConversionService` also only affects places using that conversion service instance.

In Spring Data Commons, `CustomConversions` stores conversion metadata, supports querying type pairs, and provides `SimpleTypeHolder`. Stores use variants such as `MongoCustomConversions`, `JdbcCustomConversions`, and `R2dbcCustomConversions`. The simple type set helps the mapper know which types can be treated as a single value instead of continuing to inspect internal properties. See [CustomConversions API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/convert/CustomConversions.html).

That is why registering in the store configuration usually carries broader significance than adding a function to an arbitrary conversion service.

## 3. Designing a Narrowly Scoped Converter Pair

### 3.1. Value Object and Storage Contract

Suppose a customer code has the format of three uppercase letters, a hyphen, and four digits. The application wants to store this exact string, preserving leading zeros.

```java
package com.example.data;

import java.util.Objects;

public record CustomerCode(String value) {

    public CustomerCode {
        Objects.requireNonNull(value, "CustomerCode must not be null");

        if (!value.matches("[A-Z]{3}-[0-9]{4}")) {
            throw new IllegalArgumentException(
                    "CustomerCode must have format AAA-0000");
        }
    }
}
```

The chosen storage representation is `String`. For MongoDB, that is a string value in a document; for a relational database, that might be a `VARCHAR(8)` column. This design differs from converting the code into a number because numbers drop leading zeros.

Before writing converters, determine:

| Decision | Example's contract |
| --- | --- |
| Domain type | `CustomerCode` |
| Intermediate storage type | `String` |
| Format | `AAA-0000` |
| Normalization on write | Do not automatically change case or trim whitespace |
| Malformed data on read | Throw an error instead of silently substituting |
| Missing or null value | Handled separately by property and mapping contract |

These decisions belong to the application's data design. Registering converters merely causes the mapper to enforce them.

### 3.2. Writing Converter

```java
package com.example.data;

import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class CustomerCodeWriteConverter
        implements Converter<CustomerCode, String> {

    @Override
    public String convert(CustomerCode source) {
        return source.value();
    }
}
```

### 3.3. Reading Converter

```java
package com.example.data;

import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class CustomerCodeReadConverter
        implements Converter<String, CustomerCode> {

    @Override
    public CustomerCode convert(String source) {
        return new CustomerCode(source);
    }
}
```

`@WritingConverter` marks the domain-to-storage-type direction; `@ReadingConverter` marks the opposite direction. These annotations help distinguish direction, especially when both source and target types are supported by the store. **They do not perform converter registration themselves.** The MongoDB documentation clearly describes the explicit registration requirement and direction distinction at [Custom Conversions](https://docs.spring.io/spring-data/mongodb/reference/mongodb/mapping/custom-conversions.html).

Converters here apply by **type pair**, not by property name. It does not mean "only convert the field named code." If a mapper uses this conversion pair, other matching `CustomerCode` properties can also be processed similarly.

Using a value object avoids creating a `String -> String` converter and accidentally altering many unrelated strings. When two properties of the same Java type need two different storage formats, consider separating domain types or using property-level conversion capabilities actually supported by that store and version.

By Spring `Converter` contract, when invoked through the conversion infrastructure, the source passed to `convert` is non-null and the implementation must be thread-safe. The two converters above hold no mutable state. See [Spring Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html).

Do not rely on this converter to catch every missing property case: the mapper may handle null or absent values before any conversion call occurs.

## 4. MongoDB: Registering via configureConverters

### 4.1. Store Java Configuration

For a configuration extending `AbstractMongoClientConfiguration`, the extension point is `configureConverters`. The example below assumes classes reside in the `com.example.data` package.

```java
package com.example.data;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.config.AbstractMongoClientConfiguration;
import org.springframework.data.mongodb.core.convert.MongoCustomConversions
        .MongoConverterConfigurationAdapter;
import org.springframework.data.mongodb.repository.config.EnableMongoRepositories;

@Configuration
@EnableMongoRepositories(basePackageClasses = CustomerRepository.class)
public class MongoDataConfig extends AbstractMongoClientConfiguration {

    @Override
    protected String getDatabaseName() {
        return "customer_demo";
    }

    @Override
    protected void configureConverters(
            MongoConverterConfigurationAdapter adapter) {

        adapter.registerConverter(new CustomerCodeWriteConverter());
        adapter.registerConverter(new CustomerCodeReadConverter());
    }
}
```

This extension point participates in the base configuration's creation of `MongoCustomConversions`. It fits when the application has chosen to manage MongoDB infrastructure via that configuration class. See [MongoConfigurationSupport.configureConverters](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/config/MongoConfigurationSupport.html).

The `registerConverter` method accepts a Spring `Converter` implementation; individual instances can be registered as shown in the example. See [MongoConverterConfigurationAdapter](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/convert/MongoCustomConversions.MongoConverterConfigurationAdapter.html).

The example focuses only on converter registration; MongoDB connection configuration must be provided according to the deployment environment. Do not copy this configuration class into an application that already has a custom mapper without verifying which mapper the repository actually uses.

### 4.2. Illustrative Entity and Repository

```java
package com.example.data;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("customers")
public record Customer(
        @Id String id,
        CustomerCode code,
        String displayName) {
}
```

```java
package com.example.data;

import java.util.Optional;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface CustomerRepository extends MongoRepository<Customer, String> {

    Optional<Customer> findByCode(CustomerCode code);
}
```

Saving through the repository:

```java
Customer saved = repository.save(
        new Customer(
                null,
                new CustomerCode("CUS-0042"),
                "Sample customer"));
```

Expected result in the business data portion of the document:

```json
{
  "code": "CUS-0042",
  "displayName": "Sample customer"
}
```

This is an illustrative excerpt; the actual document also has `_id` and may have other metadata depending on configuration. What to observe is that `code` has a string type, rather than becoming a nested document with a `value` field.

When reading back with `findById(saved.id())`, the `code` property needs to be reconstructed as `CustomerCode`. For `findByCode`, separately verify mapping of the parameter value to the storage representation; query capability depends on the execution path provided by the store module.

### 4.3. What If a Converter Needs Dependencies?

If a converter needs an immutable formatting policy object, let Spring create that object and pass it into the converter during registration. Do not use `new` if doing so skips required dependencies.

Whether created via constructor or bean, the converter still must appear in the converter set used by the store configuration. At the same time, keep conversion as a deterministic operation based on input data. Tasks such as making HTTP calls to look up customers or querying another repository should be designed at the business layer, rather than turning every property read into an unpredictable I/O flow.

## 5. JDBC: Adding Converters via userConverters

In an application using `AbstractJdbcConfiguration`, application converters can be supplied via `userConverters()`:

```java
package com.example.data;

import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jdbc.repository.config.AbstractJdbcConfiguration;

@Configuration
public class JdbcDataConfig extends AbstractJdbcConfiguration {

    @Override
    protected List<?> userConverters() {
        return List.of(
                new CustomerCodeWriteConverter(),
                new CustomerCodeReadConverter());
    }
}
```

This is the conversion extension; the application still needs JDBC infrastructure such as `DataSource` and data access beans according to the chosen initialization approach.

In this configuration style, prefer the `userConverters()` hook. The JDBC documentation explains that overriding `jdbcCustomConversions()` entirely can lose conversions contributed by the dialect if the application reconstructs the conversions set incompletely. See [JDBC Custom Conversions](https://docs.spring.io/spring-data/relational/reference/jdbc/mapping.html#jdbc.custom-converters).

For the `CustomerCode` example, design the column storing the code as an appropriate string type. Registering a converter does not create or alter the schema automatically:

```sql
-- Illustrates the code column only, not full table DDL.
code VARCHAR(8) NOT NULL
```

If unique constraints or indexes are needed for the customer code, those requirements must still be expressed in database design and migrations.

A common design mistake is having a writing converter return a type that the driver does not accept, and assuming registration alone is enough to fix it. You must check the entire path: output Java type, column SQL type, and driver binding capability. A JDBC-specific driver type does not automatically become a valid R2DBC type.

## 6. R2DBC: Adding Converters via getCustomConverters

With `AbstractR2dbcConfiguration`, the corresponding hook is `getCustomConverters()`. The example assumes an appropriate R2DBC driver is present and the `DEMO_R2DBC_URL` environment variable holds the connection URL.

```java
package com.example.data;

import io.r2dbc.spi.ConnectionFactories;
import io.r2dbc.spi.ConnectionFactory;
import java.util.List;
import java.util.Objects;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.r2dbc.config.AbstractR2dbcConfiguration;

@Configuration
public class R2dbcDataConfig extends AbstractR2dbcConfiguration {

    @Bean
    @Override
    public ConnectionFactory connectionFactory() {
        String url = Objects.requireNonNull(
                System.getenv("DEMO_R2DBC_URL"),
                "DEMO_R2DBC_URL is required");

        return ConnectionFactories.get(url);
    }

    @Override
    protected List<Object> getCustomConverters() {
        return List.of(
                new CustomerCodeWriteConverter(),
                new CustomerCodeReadConverter());
    }
}
```

This is the hook described by the [R2DBC Mapping Configuration](https://docs.spring.io/spring-data/relational/reference/r2dbc/mapping.html#r2dbc.mapping.configuration) documentation. The base configuration creates `R2dbcCustomConversions` for use with the mapper and mapping context; also see [AbstractR2dbcConfiguration](https://docs.spring.io/spring-data/r2dbc/docs/current/api/org/springframework/data/r2dbc/config/AbstractR2dbcConfiguration.html).

In this example, `String` output is chosen because it fits a string column and allows reusing conversion logic. For custom types such as JSON or geometry types provided by a driver, redesign the type pair based on the actual driver and dialect.

A converter remains a synchronous operation called by the mapper within the reactive pipeline. Do not return `Mono<String>` from a converter expected to produce a `String` column value, and do not call `block()` to complete I/O inside a converter. Any asynchronous processing needed should occur in the business pipeline before the save operation or after the read operation.

JDBC and R2DBC can persist to the same schema yet use different mappers and drivers. Configuring converters for JDBC does not register them for R2DBC.

## 7. Choosing the Right Mechanism and Configuration Scope

### 7.1. Extension Points Do Not Replace Each Other

| Where conversion is needed | Mechanism to consider | What to verify |
| --- | --- | --- |
| Request parameters or web data | Web layer `ConversionService` | Which configuration the controller is using |
| JSON request/response | Jackson configuration | Which `ObjectMapper` uses the serializer/deserializer |
| MongoDB document | `MongoCustomConversions` and MongoDB mapper | Template/repository points to the configured mapper |
| Spring Data JDBC data | `JdbcCustomConversions` | Dialect and driver conversions are preserved |
| Spring Data R2DBC data | `R2dbcCustomConversions` | Correct dialect, `ConnectionFactory`, and mapper |
| JPA entity property | Jakarta Persistence `AttributeConverter` | Persistence provider application rules |

The JPA row must be understood separately: `jakarta.persistence.AttributeConverter<X, Y>` converts entity attributes and underlying column representation values. How it applies involves `@Converter`, `@Convert`, or Jakarta Persistence mapping descriptors. It differs from Spring `Converter<S, T>` and does not use the MongoDB/JDBC/R2DBC hooks above. See [Jakarta Persistence AttributeConverter](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/AttributeConverter.html).

An application might need to convert the same value object across HTTP, JSON, and persistence. In that case, parsing/formatting rules can be shared in an appropriate domain component, while integration must be performed in each infrastructure layer.

### 7.2. Coordinating with Spring Boot

Before adding configuration, identify whether the application is currently:

1. Extending the store's base configuration class.
2. Relying on Spring Boot auto-configuration.
3. Manually creating templates, mapping contexts, or mappers.
4. Combining multiple connections or multiple stores.

The examples in this lesson favor the first case. With Spring Boot, exposing a conversions bean can be a supported customization point depending on the store and version; check the auto-configuration documentation for the version in use.

Avoid adding a base configuration class, a separate conversions bean, and a manually created mapper all at once just to see which one takes effect. Choose one clear initialization flow and verify the instance used at the end of that flow.

If manually creating a mapper, configure conversions and data type metadata according to the store's lifecycle before use. Placing a converter into a conversion service that the mapper does not reference will not change repository operations.

### 7.3. Multiple Stores and Multiple Mappers

Suppose `CustomerCode` is stored as a string in both MongoDB and PostgreSQL:

- The two converter classes can be reused because the input/output contract is identical.
- They must be registered independently in each store configuration.
- Each mapper, connection, and storage format must be tested independently.

If MongoDB uses a string while another store requires a multi-field structure, only reuse the domain rules that are genuinely shared. Sharing a repository interface or entity type does not produce the same mapping strategy.

A type-based converter generally has broad scope within the configured mapper. If two templates must persist the same domain type in two different formats, clearly separate their configurations and verify which template uses which set of conversions.

## 8. Verifying That Converters Have Taken Effect

The goal of verification is to prove the path from configuration to data, rather than merely proving the `convert` method returns the expected result.

### 8.1. Three Levels of Evidence

| Level | How to test | What it proves |
| --- | --- | --- |
| Logic | Call the converter directly with representative data | Parse/format contract |
| Infrastructure | Inspect conversions attached to the actual mapper | The type pair is configured in the right place |
| Integration | Save, inspect raw data, read back, and query | The specific persistence path uses the expected configuration |

Logic test example, assuming JUnit Jupiter:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class CustomerCodeConvertersTest {

    @Test
    void preservesCodeAcrossWriteAndRead() {
        var write = new CustomerCodeWriteConverter();
        var read = new CustomerCodeReadConverter();
        var original = new CustomerCode("CUS-0042");

        assertEquals("CUS-0042", write.convert(original));
        assertEquals(original, read.convert(write.convert(original)));
    }

    @Test
    void rejectsMalformedStoredValue() {
        var read = new CustomerCodeReadConverter();

        assertThrows(IllegalArgumentException.class,
                () -> read.convert("cus-42"));
    }
}
```

This is an example for learners to practice; it does not yet prove the store configuration is wired properly.

At the infrastructure level, APIs such as `hasCustomWriteTarget(CustomerCode.class, String.class)` and `hasCustomReadTarget(String.class, CustomerCode.class)` can assist in checking the conversions set. Be sure to retrieve **the instance attached to the active mapper**, because creating a new conversions set inside a test only proves that the new object has the converter.

### 8.2. Minimal Integration Scenario

With the chosen MongoDB configuration, testing can be organized as follows:

1. Save a new customer with code `CUS-0042` through the repository.
2. Use the driver's raw collection to read the document by the newly saved identifier.
3. Verify the `code` field has a BSON string type and the exact value.
4. Read back with `findById`, verifying `CustomerCode` is restored.
5. Call `findByCode(new CustomerCode("CUS-0042"))` and verify the result.
6. Insert a raw record with a malformed code and observe the error when reading through the mapper.

Using the raw driver in step 2 avoids reading data already converted back by the mapper, which could mask the actual format in the store.

For JDBC or R2DBC, replace the document inspection step with reading column values directly. Each scenario must run on its corresponding infrastructure; MongoDB results do not confirm JDBC or R2DBC behavior.

Do not generalize from `save` and `findById` to every query type. Derived queries, declared queries, template operations, manual SQL binding, and driver APIs may follow different processing paths. In particular, when binding parameters manually with the driver or writing custom row mappers, identify which conversions you are personally responsible for.

## 9. Diagnosing Common Errors

| Symptom | Cause to check | Direction to resolve |
| --- | --- | --- |
| Direct converter call works, repository still fails | Converter is not in the active store configuration | Inspect the conversions and mapper creation flow |
| Value object becomes nested structure | Mapper has not recognized custom write target or uses another mapper | Verify the type pair and actual mapper |
| Write works but reading fails | Missing read converter, wrong source type, or legacy data has different format | Check type returned by driver and read contract |
| Reading by identifier works, finding by code returns nothing | Query parameter lacks appropriate representation | Inspect the query mapping path separately |
| Multiple properties changed unexpectedly | Converter has an overly broad type pair | Use a value object or an appropriate property-level mechanism |
| Specialized type conversion breaks after customization | New conversions set dropped store/dialect contributions | Use additive hook or preserve foundational configuration |
| Only one template works | Templates use different mappers | Register in the right mapper for each template |
| New data reads fine, legacy data fails | Storage contract has changed | Design read compatibility or data migration |

A practical investigation order should proceed from the store/repository in use, to its mapper, conversions set, type pairs, and finally the actual value returned by the driver. This approach avoids editing the converter when the root cause lies in configuration wiring.

## 10. Changing a Converter Is Changing a Data Contract

Registering a new converter does not automatically convert existing records.

For example, previously a customer code was stored as `{ "value": "CUS-0042" }` in a nested document; now the writing converter produces the string `"CUS-0042"`. The two representations have different data types. A `String -> CustomerCode` reading converter cannot automatically read the nested document.

Before changing representations, decide:

- Does both the old and new format need to be read during a transition period?
- Is there a migration to bring legacy data to the same representation?
- Do existing queries and indexes still match the new data type?
- Do other applications reading the same data already support the new format?
- What criteria confirm that the data migration is complete?

For the example in this lesson, the desired contract is:

```text
read(write(CustomerCode("CUS-0042")))
    == CustomerCode("CUS-0042")

stored type
    == string according to store capabilities
```

The first condition verifies two-way consistency. The second condition verifies the mapping decision actually applied. If a converter intentionally normalizes data, restate the condition using the normalized value and check the impact on queries as well.

## 11. Practice Exercise

Choose **one** store you are learning and perform the steps sequentially:

1. Create `CustomerCode` along with the read/write converter pair above.
2. Register them using the exact hook of the chosen store.
3. Create an entity and repository suited to the store; add a query to find by code.
4. Save data, directly observe the representation in the store, and then read back via the repository.
5. Test codes with leading zeros, malformed data, and missing properties according to the application contract.
6. Unregister one direction in the practice environment, note the error, and then restore the configuration.
7. Explain which mapper the converters belong to and why a web-layer converter cannot replace that configuration.

The practice exercise is complete when you can point out **the registration point**, **the active mapper**, **the stored representation**, and **evidence of reading/writing through the repository**. This is the foundation for extending repository behavior while respecting the capabilities and specific mapping mechanisms of each data store.