# Custom Converters for Value Objects and Specialized Data Types

## 1. Problem Statement: Java Objects and BSON Do Not Always Match

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications learn to access NoSQL storage models including document (MongoDB), key-value (Redis), wide-column (Cassandra), and graph (Neo4j). With **Spring Data MongoDB**, many Java types map automatically to BSON; however, certain **value objects** and specialized types require explicit storage contracts.

Suppose a commerce application has the type:

```java
record Money(String currency, long minorUnits) {}
```

A product price is `new Money("VND", 125000L)`. The application does not want two disconnected Java properties `priceCurrency` and `priceAmount` because together they must form a valid value. Yet when saving to MongoDB, the team wants documents shaped like:

```json
{
  "_id": "p-42",
  "tenantId": "shop-7",
  "name": "Tai nghe",
  "price": {
    "currency": "VND",
    "minorUnits": 125000
  },
  "supportEmail": "help@example.test"
}
```

This seemingly simple requirement raises several design decisions:

- Should `Money` be stored as an embedded document or a scalar?
- What should happen when reading a document missing `currency` or having a wrong `minorUnits` type?
- Should `EmailAddress` be stored as a plain String?
- If legacy data uses `amount` instead of `minorUnits`, who handles backward-compatible reading?
- Will queries and indexes still rely on the path `price.minorUnits`?
- If a converter silently swaps numeric types, can monetary precision be lost?

**Custom converters** let you explicitly define how conversions occur between Java types and MongoDB storage representations. They are not the default tool for every class: first understand built-in mapping, BSON capabilities, and converter scope.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish default **object mapping** from Spring Data MongoDB **custom read/write conversion**.
2. Write `Converter<S, T>` implementations with `@WritingConverter` and `@ReadingConverter` for value objects.
3. Register converters via `MongoCustomConversions` and verify actual BSON data.
4. Make sound choices for `BigDecimal`/`Decimal128`, UUIDs, dates/times, enums, and specialized data types.
5. Design schema compatibility, null/missing handling, validation, and assess query/index impact.
6. Test round-trip behavior, migrations, malformed data, and correctness in Java applications using Spring Data MongoDB.

## 2. Where Do Converters Sit in the Spring Data MongoDB Pipeline?

Spring Data MongoDB typically uses `MappingMongoConverter` together with mapping metadata, `MongoMappingContext`, and conversion infrastructure to translate between Java entities and BSON. The MongoDB Java Driver handles wire communication and BSON types; Spring Data provides the mapping layer on top.

```mermaid
flowchart LR
    A[Java entity + value objects] --> B[Spring Data mapping]
    B --> C{Matching converter?}
    C -->|Yes| D[Custom WritingConverter]
    C -->|No| E[Default mapping]
    D --> F[Document / BSON-compatible value]
    E --> F
    F --> G[(MongoDB collection)]
    G --> H[BSON via Java Driver]
    H --> I[Spring Data mapping/conversion]
    I --> J[Custom ReadingConverter or default mapping]
    J --> K[Java entity / DTO]
```

This diagram is a logical model; exact details of MongoDB Driver codecs, mapping context, and conversion services can coordinate differently by type and version. Most importantly, **converters operate within the configured Spring Data mapping scope**.

For example, calling `mongoTemplate.save(entity)` invokes registered converters. Calling the **MongoDB Java Driver directly** via `MongoCollection<Document>` does not automatically know about custom converters configured in `MongoCustomConversions`. Never mix both write paths while expecting identical schemas.

### 2.1. Different Levels of Customization

| Mechanism | Role | When to Use |
|---|---|---|
| Default mapping | Maps Java properties to document fields, maps nested objects | Domain object structure matches BSON |
| `@Field`, `@Id`, mapping annotations | Renames fields, controls certain types/metadata | Only field names, ID, or target BSON type need control |
| `@Field(targetType = ...)` | Requests a supported target BSON type | E.g., BigDecimal stored as Decimal128 |
| `@WritingConverter` | Defines Java value → BSON-compatible representation | Money → Document, EmailAddress → String |
| `@ReadingConverter` | Defines BSON representation → Java value | Document → Money, String → EmailAddress |
| `MongoCustomConversions` | Registers converters with mapping infrastructure | When one or more types require custom storage formats |
| MongoDB Driver Custom Codec | Converts BSON at the driver/codec layer | When working directly with the driver or needing codec-level control |
| Custom repository/query | Controls access paths and queries | When mapping is not the primary issue |

**Converters do not replace indexes, transactions, or authorization.** Storing `Money` as a document does not auto-create an index on `price.minorUnits`, and encoding an email does not provide cryptographic security.

### 2.2. Do Not Write a Converter When an Annotation Suffices

For example, the domain wants field name `unit_price` instead of Java name `price`:

```java
import org.springframework.data.mongodb.core.mapping.Field;

class ProductFields {
    @Field("unit_price")
    Money price;
}
```

Renaming a field usually only needs `@Field`. Writing a converter for all of `ProductFields` merely to rename a field complicates mapping and bypasses benefits like mapping metadata, nested fields, and `@Id` handling.

A Java value object with ordinary properties can also be mapped by Spring Data as an embedded document **without a custom converter**. Custom converters become valuable when you need a **non-default storage representation**, legacy schema compatibility, strict validation rules, or specialized formats.

## 3. Distinguishing the Two Conversion Directions

Separate clearly:

- **Writing:** `Money → Document`: controls how a value object is stored into BSON fields.
- **Reading:** `Document → Money`: reconstructs a value object from stored data.

In Spring Data, converters can declare direction via:

```java
import org.springframework.data.convert.WritingConverter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.core.convert.converter.Converter;
```

These annotations help the framework understand **conversion intent**, especially for type pairs where both sides could look like storage/native types.

### 3.1. Separating Annotations and Implementation

```java
@WritingConverter
final class EmailToString implements Converter<EmailAddress, String> {
    @Override
    public String convert(EmailAddress value) {
        return value.value();
    }
}

@ReadingConverter
final class StringToEmail implements Converter<String, EmailAddress> {
    @Override
    public EmailAddress convert(String source) {
        return new EmailAddress(source);
    }
}
```

The snippet shows **conversion direction**; `EmailAddress` will be defined completely shortly. Converters must be **registered** with `MongoCustomConversions`; merely creating the class or adding `@WritingConverter` does not guarantee Spring Data automatically discovers and applies it.

### 3.2. Why Explicit Direction Matters

With `Money → Document`, the domain type and BSON representation are quite distinct. With `String → EmailAddress`, String is a native type used everywhere. Registering converters without clear direction can cause framework type-classification surprises during mapping or query conversion.

Rules:

1. Attach `@WritingConverter`/`@ReadingConverter` for the exact direction.
2. Never create global "String → String" converters that alter every field's data.
3. Never register multiple converters for the same source/target pair with differing semantics and rely on accidental ordering.
4. When a converter can affect multiple entity types, test **every place using that type**.

## 4. Designing the Value Object Before Writing the Converter

A solid converter starts with clear **Java type contracts** and **BSON contracts**.

### 4.1. Avoiding Floating-Point Errors in Monetary Types

A value object can store money in **minor units** instead of `double`. For example, VND typically uses dong as the minor unit; USD uses cents. Rounding rules and decimal places depend on the currency and business domain.

```java
import java.util.Currency;
import java.util.Objects;

record Money(String currency, long minorUnits) {
    Money {
        Objects.requireNonNull(currency, "currency");
        Currency.getInstance(currency); // Validates ISO 4217 code.
        // Do not forbid negative values here: refunds/adjustments may allow them.
        // Place price >= 0 rules in specific use cases.
    }
}

record EmailAddress(String value) {
    EmailAddress {
        Objects.requireNonNull(value, "value");
        value = value.trim();
        if (value.isEmpty() || value.indexOf('@') <= 0) {
            throw new IllegalArgumentException("Invalid email address");
        }
        // Minimal example check only; production email validation
        // requires domain-appropriate rules.
    }
}
```

Java record compact constructors normalize/validate data before the object can exist. Custom reading converters can leverage constructors to **reject invalid stored data**, preventing half-valid value objects from entering business logic.

### 4.2. Defining the BSON Contract

Pick a readable, queryable structure:

```json
{
  "price": {
    "currency": "VND",
    "minorUnits": 125000
  },
  "supportEmail": "help@example.test"
}
```

Rules:

- `currency` must be a valid currency code String per system standards.
- `minorUnits` must be stored as **BSON Int64** when backed by Java `long`; never accidentally convert it to Double.
- `supportEmail` is a BSON String, avoiding an unnecessarily wrapped document when a scalar suffices.
- Never conflate `null`, missing fields, empty Strings, and 0.
- Keeping `price.currency` and `price.minorUnits` queryable is an explicit schema design choice.

**Trade-off:** a compact representation like `"125000|VND"` saves a few bytes but makes filtering, sorting, range queries, and migrations much harder. Value objects clarify the domain, while BSON representations must still serve real access patterns.

## 5. Writing a Bidirectional Converter for `Money`

Assuming Spring Boot 3.x, a compatible Spring Data MongoDB version, and Java 17+. This example uses `org.springframework.core.convert.converter.Converter` and `org.bson.Document`. No Spring Data annotations are needed on the domain `Money` class.

### 5.1. Writing Converter: `Money → Document`

```java
import org.bson.Document;
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;
import java.util.Objects;

@WritingConverter
final class MoneyWriteConverter implements Converter<Money, Document> {
    @Override
    public Document convert(Money source) {
        Objects.requireNonNull(source, "source");
        return new Document("currency", source.currency())
            .append("minorUnits", source.minorUnits());
    }
}
```

Property-level result:

```javascript
// The price field written from Money:
price: {
  currency: "VND",
  minorUnits: NumberLong("125000")
}
```

In `mongosh`, `NumberLong` indicates BSON Int64; plain JSON does not distinguish Int32 from Int64 with a single numeric literal. The converter writes a Java `long`, so verify actual BSON types when integrating across multiple languages/drivers.

**Why not write `money.toString()`?** A record's `toString()` is a debug string, not a stable serialization contract. Refactoring field names or formatting could render previously written strings unparseable.

### 5.2. Reading Converter: `Document → Money`

```java
import org.bson.Document;
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
final class MoneyReadConverter implements Converter<Document, Money> {
    @Override
    public Money convert(Document source) {
        Object rawCurrency = source.get("currency");
        if (!(rawCurrency instanceof String currency)) {
            throw new IllegalArgumentException(
                "Money.currency must be a string");
        }

        Object rawUnits = source.get("minorUnits");
        long units;
        if (rawUnits instanceof Long number) {
            units = number;
        } else if (rawUnits instanceof Integer number) {
            // Accepts legacy data that previously used BSON Int32.
            units = number.longValue();
        } else {
            throw new IllegalArgumentException(
                "Money.minorUnits must be BSON integer");
        }
        return new Money(currency, units);
    }
}
```

This converter is **fail-fast**: it does not silently parse String `"125000"` into a number or truncate Double `125000.99` into a Long. Accepting Int32 on read is an explicit compatibility policy; writes always produce Int64. If data comes from external sources, emit read-error metrics and handle bad records via inspection/migration rather than logging entire sensitive documents.

### 5.3. Why Are Both Directions Needed?

If you only have a writing converter:

```text
Money(VND, 125000)
    --MoneyWriteConverter-->
{ currency: "VND", minorUnits: Int64(125000) }
```

MongoDB stores the expected structure, yet when reading `Money` back, default mapping might fail to reconstruct it under the same rules or handle missing data differently than expected.

If you only have a reading converter, default mapping on write may emit different field names/BSON types. **Both converters must share one contract**; round-trip tests are mandatory.

## 6. Scalar Value Object: `EmailAddress ↔ String`

A String-wrapping value object keeps validation rules in domain code, while the MongoDB schema stays a plain String for querying, indexing, and reading by other tools.

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;
import org.springframework.data.convert.ReadingConverter;

@WritingConverter
final class EmailWriteConverter
        implements Converter<EmailAddress, String> {
    @Override
    public String convert(EmailAddress value) {
        return value.value();
    }
}

@ReadingConverter
final class EmailReadConverter
        implements Converter<String, EmailAddress> {
    @Override
    public EmailAddress convert(String value) {
        return new EmailAddress(value);
    }
}
```

Points to consider:

- **Domain:** Java code receives a validated `EmailAddress`, not an arbitrary String.
- **Persistence:** BSON String is compact and directly indexable/queryable.
- **Reading legacy data:** an empty or invalid String makes the constructor throw; use a migration strategy instead of uncontrolled "auto-fixing".
- **Normalization:** avoid lowercasing the entire email without considering local-part rules and domain conventions; if business logic searches emails case-insensitively, define a **separate** normalized lookup key and matching uniqueness policy.

Value objects do not encrypt sensitive data. If encryption is required, implement a dedicated encryption/key-management strategy. A converter turns `EmailAddress` into String without adding storage-level protection.

## 7. Registering Converters with `MongoCustomConversions`

Define a bean in Spring configuration:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.core.convert.MongoCustomConversions;

@Configuration
class MongoConversionConfiguration {
    @Bean
    MongoCustomConversions mongoCustomConversions() {
        return new MongoCustomConversions(List.of(
            new MoneyWriteConverter(),
            new MoneyReadConverter(),
            new EmailWriteConverter(),
            new EmailReadConverter()
        ));
    }
}
```

When using standard Spring Boot auto-configuration/Spring Data MongoDB, this bean integrates into the converter infrastructure used by `MongoTemplate` and repositories. If a project **manually builds `MappingMongoConverter`, `MongoTemplate`, or `MongoDatabaseFactory`** in custom configuration, ensure the custom conversions bean is wired in.

**Important:** do not create a standalone `ConversionService` and assume it applies to MongoDB mapping. The dedicated registration point in Spring Data MongoDB is `MongoCustomConversions` and the converter/adapter setup for your version. Overloads/builder APIs can vary between Spring Data MongoDB 3.x and 4.x, so check active dependencies when bringing code into a real project.

### 7.1. Should Converters Also Be `@Component` Beans?

Putting `@Component` on a `Converter` implementation creates a Spring bean, yet **not every converter bean automatically becomes a MongoDB custom converter in all configurations**. Explicit registration in `MongoCustomConversions` is transparent, reviewable, and testable.

Do not both register an instance explicitly in the list and also feed the same class into another auto-discovery mechanism without understanding converter precedence. When two converters collide on the same source/target pair, selection becomes unpredictable and fragile across framework upgrades.

### 7.2. Preserving Default Conversions

Spring Data MongoDB includes built-in converters and type metadata for common types like Strings, numbers/dates, ObjectIds, or native BSON types. Custom configuration should never replace `MappingMongoConverter` with a bare instance lacking mapping context, type mapper, driver codec configuration, or default converters.

When using auto-configuration, prefer **extending at the right hook via `MongoCustomConversions`**. In heavily customized setups, verify basic entities, IDs, dates/times, enums, and nested properties after integration.

## 8. Applying Converters to a Real Entity

Define an entity stored in collection `catalog_products`:

```java
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.MongoId;
import org.springframework.data.mongodb.core.mapping.FieldType;

@Document("catalog_products")
record CatalogProduct(
    @MongoId(FieldType.STRING) String id,
    String tenantId,
    String name,
    Money price,
    EmailAddress supportEmail
) {}
```

The example uses `@MongoId(FieldType.STRING)` to store string IDs explicitly as Strings. This avoids ambiguity if default ID mapping converts 24-character hex strings into BSON ObjectIds. Never mix String and ObjectId `_id`s in the same dataset while expecting ID queries to always match.

Writing with `MongoTemplate`:

```java
import org.springframework.data.mongodb.core.MongoTemplate;

CatalogProduct product = new CatalogProduct(
    "p-42",
    "shop-7",
    "Tai nghe",
    new Money("VND", 125000L),
    new EmailAddress("help@example.test")
);

mongoTemplate.save(product);

CatalogProduct restored =
    mongoTemplate.findById("p-42", CatalogProduct.class);

if (restored == null) {
    throw new IllegalStateException("Product not found after save");
}

if (!product.price().equals(restored.price())) {
    throw new IllegalStateException("Money round-trip mismatch");
}
```

This assumes `mongoTemplate` is configured with a MongoDB connection and custom conversions bean, and the collection allows reads/writes. Java records expose a canonical constructor for Spring Data reconstruction; mutable entities use different constructor-selection and property-access rules.

**Never inspect only the Java object after reading back.** A pair of converters can both have matching bugs and still pass a Java round-trip. Inspect **actual raw BSON** to verify the persisted schema matches the contract.

### 8.1. Inspecting Raw Data with the MongoDB Driver

```java
import com.mongodb.client.model.Filters;
import org.bson.Document;

Document raw = mongoTemplate.getCollection("catalog_products")
    .find(Filters.eq("_id", "p-42"))
    .first();

if (raw == null) {
    throw new IllegalStateException("Raw document not found");
}

Object rawPrice = raw.get("price");
if (!(rawPrice instanceof Document priceDocument)) {
    throw new IllegalStateException("price must be a BSON document");
}

Object rawUnits = priceDocument.get("minorUnits");
if (!(rawUnits instanceof Long) || !rawUnits.equals(125000L)) {
    throw new IllegalStateException("price.minorUnits must be Int64");
}

if (!(raw.get("supportEmail") instanceof String)) {
    throw new IllegalStateException("supportEmail must be BSON String");
}
```

Reading via `getCollection(...)` returns raw `Document` objects: that tests the driver representation, **not meaning the Java Driver invokes `MoneyReadConverter`**. Any query in examples needs proper permission/tenant scoping in production APIs.

### 8.2. Nulls, Missing Fields, and Wrong Data Types

Suppose a legacy document lacks `price`:

```json
{
  "_id": "p-legacy",
  "tenantId": "shop-7",
  "name": "Sản phẩm cũ",
  "supportEmail": "legacy@example.test"
}
```

Mapping may supply `null` for `price` depending on entity/constructor rules and stored data. **The `Document → Money` converter cannot validate a `Document` that does not exist**, because it only runs when a non-null source value is present. If `price` is mandatory in the domain, you must:

- Enforce validation in constructors/entities or application services.
- Define permitted defaults **per business rules**, never silently treating missing `price` as 0.
- Provide migrations or quarantine/rejection handling for invalid legacy records.

Similarly, a document with `price.currency` but missing `minorUnits` must fail reading or follow a defined compatibility policy. Never swallow errors and return `Money("VND", 0)`, which turns corrupt data into a zero price.

## 9. Queries and Indexes Change with BSON Representation

When `Money` is stored as an embedded document, useful query fields include:

```javascript
db.catalog_products.find({
  tenantId: "shop-7",
  "price.currency": "VND",
  "price.minorUnits": { $gte: NumberLong("100000") }
});
```

With Spring Data:

```java
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

Query query = Query.query(
    Criteria.where("tenantId").is("shop-7")
        .and("price.currency").is("VND")
        .and("price.minorUnits").gte(100000L));

List<CatalogProduct> results =
    mongoTemplate.find(query, CatalogProduct.class);
```

**Note:** how Spring Data mapping translates field paths and query values can depend on custom conversion/type metadata. Once `Money` is treated as a custom-converted type, do not assume the framework inspects every nested property for queries/aggregations/projections like a normal embedded entity. Inspect actual generated commands and align with **stored BSON paths**; for highly specialized types, native queries or specific APIs may be needed.

Indexes matching the query can be created explicitly:

```java
import org.springframework.data.domain.Sort.Direction;
import org.springframework.data.mongodb.core.index.Index;

mongoTemplate.indexOps("catalog_products").ensureIndex(
    new Index()
        .on("tenantId", Direction.ASC)
        .on("price.currency", Direction.ASC)
        .on("price.minorUnits", Direction.ASC)
);
```

This illustrates an index supporting tenant/currency equality and price range queries; real effectiveness must be verified via execution plans (`explain`), cardinality, sorts, and workload. **Converters do not create indexes.** Furthermore, annotations placed inside a value object treated as a custom-converted type may not be processed like nested mapped entities during automatic index creation.

### 9.1. Comparing Whole Value Objects vs. Field Queries

If a query compares `price = new Money("VND", 125000L)` directly, Spring Data can convert the value to a Document using the writing converter. However, **whole-document equality** in MongoDB also depends on field structure and order. When filtering by range or equality on one attribute, prefer querying directly on stable BSON fields.

If you change the representation from:

```json
{"price":{"currency":"VND","minorUnits":125000}}
```

to:

```json
{"price":{"ccy":"VND","units":125000}}
```

then **indexes, queries, aggregations, migrations, and all reading services** may need updates. A converter does not make MongoDB equate two different field names.

## 10. Specialized Types: BigDecimal, Decimal128, UUID, and ObjectId

Not every specialized type needs a custom converter. Often the MongoDB Driver and Spring Data already support what is needed—you just have to **pick the right representation**.

### 10.1. BigDecimal and BSON Decimal128

Monetary values or decimal measurements should not be stored as `double` when exact decimal comparison is required. MongoDB supports BSON `Decimal128`; Spring Data MongoDB lets you request that target type via annotation:

```java
import java.math.BigDecimal;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;
import org.springframework.data.mongodb.core.mapping.FieldType;

@Document("invoice_lines")
class InvoiceLine {
    @Field(targetType = FieldType.DECIMAL128)
    private BigDecimal unitPrice;

    // Constructors, getters, and other fields omitted.
}
```

For such a property, you generally **do not need** a custom `Converter<BigDecimal, Decimal128>` just to use Decimal128. Use the annotation and verify the actual BSON value.

Notes:

- Decimal128 has finite exponent bounds and **finite precision** (up to 34 significant decimal digits). Not every `BigDecimal` can be represented without error or adjustment.
- `scale`, precision, rounding, and negative-value rules belong to the business contract. Converters must never silently round.
- If legacy documents stored numbers as Strings or Doubles, **changing an annotation does not migrate old data**. Test mixed-type reading and controlled conversion policies.
- Int64 `minorUnits` fits well when amounts fit within `long` and the minor unit is fixed. Decimal128 fits problems needing fractional decimals or wider numeric ranges. Standardize choices across reading/writing services.

Native driver example with Decimal128:

```java
import java.math.BigDecimal;
import org.bson.types.Decimal128;

BigDecimal amount = new BigDecimal("1250.75");
Decimal128 bsonValue = new Decimal128(amount);
BigDecimal restored = bsonValue.bigDecimalValue();
```

This snippet illustrates the BSON type and **does not require registering Spring Data converters** when using native driver APIs.

### 10.2. UUID: Binary Subtypes and Consistent Representation

MongoDB provides BSON Binary with subtypes; UUIDs historically had different **legacy representations** across drivers and languages. A Java `java.util.UUID` may require configuring `UuidRepresentation` on the MongoDB Java Driver depending on version:

```java
import com.mongodb.MongoClientSettings;
import org.bson.UuidRepresentation;

MongoClientSettings settings = MongoClientSettings.builder()
    .uuidRepresentation(UuidRepresentation.STANDARD)
    // Connection, credentials, TLS, etc. must be configured
    // appropriately from environment; snippet illustrates representation only.
    .build();
```

Do not write a UUID → String converter merely because you are unsure about subtype errors. First inspect whether existing stored data is Binary UUID or String, check driver version, Java codecs, and external readers. **Changing the client's representation setting does not convert old documents** and can even decode legacy binary UUIDs incorrectly.

Choosing to store UUIDs as Strings for cross-language readability is a **schema decision** impacting index size, queries, and migrations. If choosing Binary subtype 4, keep it consistent across all services.

### 10.3. ObjectId and Domain Identifiers

`ObjectId` is a BSON type natively supported by the driver and Spring Data. It is not synonymous with business IDs like `OrderId` or `ProductCode`.

Two approaches:

1. Use `ObjectId` or String under `@Id`/`@MongoId` policies supported by the framework, without custom converters if unnecessary.
2. Use a value object like `ProductCode(String value)` when the domain enforces formatting/uniqueness; pick String or another BSON type via an **intentional** converter.

Crucial point: when migrating from String to ObjectId, `_id` queries must use **the matching BSON type**. An ObjectId-shaped string stored as String will not match a BSON ObjectId. Never mix representations in one collection without a migration plan.

## 11. Dates, Times, and Timezones: When One BSON Date Is Not Enough

BSON Date stores instants in milliseconds since the Unix epoch; it does not retain timezone names or the nanosecond precision Java `Instant` can hold. For many use cases, storing a single `Instant` is sufficient without a custom converter.

However, if the domain must retain **both the instant and the IANA timezone** to compute future schedules in a user's local timezone, a single BSON Date cannot carry all of that meaning.

For example, an appointment modeled as Java `ZonedDateTime` stored as:

```json
{
  "appointmentAt": {
    "utcInstant": {"$date": "2026-11-29T03:30:00Z"},
    "zoneId": "Asia/Ho_Chi_Minh"
  }
}
```

In that JSON, `{"$date": ...}` is **Extended JSON** illustrating a BSON Date, not a literal nested `$date` document you manually build. The MongoDB Driver stores `java.util.Date` as a BSON Date.

### 11.1. Converter for `ZonedDateTime`

```java
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.Date;
import org.bson.Document;
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;
import org.springframework.data.convert.ReadingConverter;

@WritingConverter
final class ZonedDateTimeWriteConverter
        implements Converter<ZonedDateTime, Document> {
    @Override
    public Document convert(ZonedDateTime source) {
        return new Document("utcInstant", Date.from(source.toInstant()))
            .append("zoneId", source.getZone().getId());
    }
}

@ReadingConverter
final class ZonedDateTimeReadConverter
        implements Converter<Document, ZonedDateTime> {
    @Override
    public ZonedDateTime convert(Document source) {
        Object instantValue = source.get("utcInstant");
        Object zoneValue = source.get("zoneId");
        if (!(instantValue instanceof Date date)
                || !(zoneValue instanceof String zoneId)) {
            throw new IllegalArgumentException(
                "Invalid ZonedDateTime BSON representation");
        }
        return ZonedDateTime.ofInstant(
            date.toInstant(), ZoneId.of(zoneId));
    }
}
```

This is a **custom representation choice**, not a Spring Data default. If used, register the converter pair in `MongoCustomConversions` and test DST/timezone edge cases per business rules.

Limitations to document:

- `Date.from(Instant)` truncates timestamps to BSON Date's **millisecond precision**. Never promise nanosecond round-trips.
- `ZoneId` preserves the zone name, yet regional DST rules can change with the environment's timezone database.
- Storing only an offset like `+07:00` loses regional zone rules like `Asia/Ho_Chi_Minh`; they are not equivalent for future schedules in DST regions.
- If the application only needs timestamps for auditing or ordering, `Instant` or BSON Date is usually simpler.
- When querying by real time, index `appointmentAt.utcInstant` instead of lexicographically comparing timezone strings.

### 11.2. `LocalDateTime` Often Lacks Context

`LocalDateTime` **carries no timezone or offset**. Never blindly assume client `LocalDateTime` values are UTC. If Spring Data/driver conversions depend on the JVM's default timezone or codec, changing host configuration can persist the same domain value as a different instant.

Pick clear rules:

| Need | Type / Representation to Consider |
|---|---|
| Absolute event timestamp | `Instant` → BSON Date |
| Calendar date without time-of-day | `LocalDate` with a contracted representation |
| Appointment in user's timezone | `ZonedDateTime` or object with local time + ZoneId + DST policy |
| Nanoseconds matter | Dedicated representation or extra field; not BSON Date alone |

Custom converters must specify **exactly what is lost or preserved**, rather than just making Java objects "save without errors".

## 12. Multi-Version Data and Backward-Compatible Reading Converters

A long-running system can accumulate multiple stored versions of the same value object:

```javascript
// Legacy data (v1):
price: { currency: "VND", amountMinor: NumberInt(125000) }

// New data (v2):
price: { currency: "VND", minorUnits: NumberLong("125000") }
```

During rolling upgrades, the new application version must handle existing v1 documents. Changing only the writing converter to write the new field breaks older reading converters that only expect `minorUnits`.

### 12.1. Reading Both Versions While Writing One Version

One strategy is updating **the single registered `MoneyReadConverter`**:

```java
@ReadingConverter
final class MoneyReadConverter implements Converter<Document, Money> {
    @Override
    public Money convert(Document source) {
        String currency = source.getString("currency");
        if (currency == null) {
            throw new IllegalArgumentException("Missing currency");
        }

        boolean hasNewField = source.containsKey("minorUnits");
        boolean hasOldField = source.containsKey("amountMinor");
        if (hasNewField == hasOldField) {
            // Both present or both missing: ambiguous schema.
            throw new IllegalArgumentException("Ambiguous money schema");
        }

        Object raw = hasNewField
            ? source.get("minorUnits")
            : source.get("amountMinor");

        final long minorUnits;
        if (raw instanceof Long value) {
            minorUnits = value;
        } else if (raw instanceof Integer value) {
            minorUnits = value.longValue();
        } else {
            throw new IllegalArgumentException("Invalid minor units type");
        }
        return new Money(currency, minorUnits);
    }
}
```

This code **replaces** the reading converter from section 5. **Never register two `Converter<Document, Money>` instances concurrently** hoping the framework chooses based on document contents.

Rejecting documents that contain both fields is an explicit policy to prevent conflicting data. If a project wants to prefer v2 when both exist, document that explicitly and clean up legacy fields. Never replace missing fields with 0.

### 12.2. Safe Migration Workflow

A standard workflow:

1. **Inventory:** measure v1/v2 document counts and invalid records; identify non-Java consumers reading the schema.
2. **Expand reader:** deploy readers supporting both v1 and v2 across all relevant services.
3. **Write v2:** switch writing converters to the new representation once all readers are compatible.
4. **Backfill:** update v1 documents to v2 incrementally via a checkpointed, rate-limited, idempotent job with error metrics.
5. **Verify:** compare counts, sample data, index/query plans, and read-flow correctness.
6. **Contract:** remove v1 read support only after confirming no writers or readers depend on it.

Remember application rollbacks: an older application version might **fail to read newly written v2 data**. Rollouts must account for bidirectional compatibility between versions, especially when multiple Java instances run concurrently.

### 12.3. Limits of "Stuffing Migrations Inside Converters"

Reading converters should be **pure**—never execute database update/migration writes inside `convert(...)`:

- Reads acquire side effects, becoming unpredictable when a document is read multiple times.
- Risks recursion, deadlocks, or conflicts if the converter calls repositories.
- Can trigger unexpected transactions/permission failures on read-only paths.
- Hard to test and monitor migration progress.

Let converters **interpret** legacy schemas and return value objects; run **dedicated migration jobs** to update the database, then retire legacy support on schedule.

## 13. Converters Are Not the Place for Every Entity Behavior

A registered custom converter can have wider blast radius than a single repository method. Before writing a converter for a **large entity**, ask whether a narrower tool fits better.

### 13.1. Comparing with Entity Callbacks and Mapping Events

| Tool | Appropriate Scope | Example |
|---|---|---|
| Custom read/write converter | Translating **data types** and BSON representation | Money ↔ Document |
| `@Field`/`@MongoId` | Property and identifier mapping | `product_code` field or String ID |
| Spring Data entity callback | Preparing/validating entities at mapping lifecycle hooks | Populating audit metadata or pre-convert/save validation per contract |
| Domain service | Business logic and invariants | Reject negative prices or unsupported currencies |
| Repository/template query | Optimizing/filtering/sorting/aggregating data | Querying on `price.currency` and `price.minorUnits` |
| Migration job | Updating existing data in database | Renaming `amountMinor` to `minorUnits` |
| Driver Codec | Driver-level conversion when using native driver directly | Handling a POJO directly outside Spring Data mapping |

**Converters should have small, deterministic responsibilities.** A `Money` converter must never make HTTP exchange-rate calls, read dynamic per-request config, generate random UUIDs, or query other repositories for extra data. Such behavior causes identical BSON to yield different Java values depending on timing, complicating batches/migrations and debugging.

### 13.2. Why Not Convert the Entire Root Entity to "Control Everything"?

Writing a `Converter<CatalogProduct, Document>` for the whole entity can force you to manually take over:

- Mapping `_id` and ObjectId/String types.
- `@Version`/optimistic locking and audit metadata as used by the framework.
- Field naming, nested mapping, type aliases, and discriminators like `_class` if polymorphism is used.
- Newly added properties on the entity.
- Projection/partial entity reads.
- Queries referencing mapped properties and field-level updates.

A minor change to `Money` would ripple across all of `CatalogProduct`. **Prefer value-object-scoped converters** when only a value object's representation needs customization. If there is a compelling reason to convert an entire entity, test every mapping responsibility the framework no longer handles automatically.

### 13.3. Do Not Equate Spring Data Converters with Jackson

REST applications typically have two serialization layers:

```mermaid
flowchart TD
    A[HTTP JSON request/response] --> B[Jackson / API DTO]
    B --> C[Application domain]
    C --> D[Spring Data MongoDB converters]
    D --> E[(MongoDB BSON)]
```

A `Money → Document` converter registered in `MongoCustomConversions` **does not control Jackson HTTP JSON**. Conversely, a `@JsonCreator` or `JsonSerializer` does not make Spring Data MongoDB store your desired BSON schema.

For example:

```json
{
  "price": {
    "amount": "125000",
    "currency": "VND"
  }
}
```

may be the **HTTP API DTO JSON** presenting decimal strings to clients, while MongoDB stores `price.minorUnits` as Int64. Separating the two contracts lets the API evolve without forcing MongoDB schema migrations, provided mapping/application layers convert explicitly.

## 14. Security, Performance, and Failure Modes of Converters

### 14.1. Should Converters Encrypt Data?

You can write a converter turning a value object into ciphertext, yet **real cryptographic safety cannot be judged from the Converter interface alone**. You also need:

- Key management and rotation; never hardcode keys inside converters.
- Distinguishing randomized encryption from deterministic/queryable encryption and implications for filters/indexes.
- Ciphertext authentication/integrity, algorithm versioning, and old-key migration.
- Preventing plaintext leakage into logs, exceptions, and backups.
- Evaluating MongoDB Client-Side Field Level Encryption / Queryable Encryption where suitable instead of rolling custom crypto.

If the goal is simply hiding `supportEmail` from API responses, that is an **authorization/projection** concern, not a reason to write a "fake encryption" converter using Base64. Base64 encoding is not encryption.

### 14.2. Thread Safety and Conversion Overhead

Converters are typically singleton beans invoked repeatedly across concurrent requests. Therefore:

- Keep them **stateless** or holding only concurrency-safe dependencies.
- Never store per-request state in mutable converter fields.
- Never use unsynchronized shared `SimpleDateFormat` instances or arbitrary mutable cache maps.
- Never perform network I/O or database queries inside `convert(...)`.
- Keep conversion deterministic and cheap; for potentially large values, evaluate memory allocations and BSON size.

A complex converter can run across **thousands of documents** when `find` returns a large page. Heavy object allocations, parsing, or decryption raise CPU, GC, and p95 latency. If native BSON types already satisfy requirements, prefer default mapping or annotations to reduce risk.

### 14.3. Classifying Conversion Errors

| Situation | How the Application Should Handle |
|---|---|
| BSON data missing required field | Data/migration error or validation error; never substitute 0 silently |
| Money field stored as Double instead of Int64/Decimal128 | Reject or migrate under approved arithmetic rules |
| Invalid currency code | Emit metric, quarantine/repair; never swap silently to another currency |
| Unreadable legacy binary UUID | Identify old representation/schema, migrate, and test |
| ZonedDateTime with invalid ZoneId | Reject data or run audited repair workflow |
| Invalid client-submitted data | Validate before write; return appropriate input error |
| Post-deploy converter bug | Roll back or fix via migration workflow; never ad-hoc "patch" production data recklessly |

Spring Data may wrap converter errors in mapping/conversion framework exceptions. **Never return raw stack traces from controllers** or dump entire BSON documents. Log minimal diagnostic metadata such as logical entity, field path, schema version, error category, and a safe ID for remediation.

### 14.4. Converters Can Affect Other Flows

A `Money` value object may appear across Product, Order, Invoice, and Promotion. Registering a `Money ↔ Document` converter pair applies **by data type**, not "only to `Product.price`". Changing the representation impacts every entity holding `Money`.

If two collections need **two different representations of `Money`** (e.g., Product uses `minorUnits` while a legacy archive uses String), never write a global converter trying to guess "which collection is being read" via thread-locals or ambient context. Better approaches:

1. Standardize on a shared schema wherever possible.
2. Introduce a **distinct wrapper type** for the legacy format, e.g., `LegacyMoneyValue`.
3. Use a separate DTO/adapter to read legacy data.
4. Migrate the data instead of maintaining complex dual-format code forever.

## 15. Testing Converters: From Unit Tests to Actual BSON

Testing a converter merely via `converter.convert(...)` is necessary but insufficient. You must prove **Spring Data registered and actually uses the converter** when saving/reading documents, while queries and indexes work properly.

### 15.1. Unit Tests for the Money Converter Pair

```java
import static org.junit.jupiter.api.Assertions.*;
import org.bson.Document;
import org.junit.jupiter.api.Test;

class MoneyConverterUnitTest {
    @Test
    void writesInt64AndReadsTheSameMoney() {
        Money input = new Money("VND", 125000L);
        Document stored = new MoneyWriteConverter().convert(input);

        assertEquals("VND", stored.getString("currency"));
        assertInstanceOf(Long.class, stored.get("minorUnits"));
        assertEquals(125000L, stored.getLong("minorUnits"));
        assertEquals(input, new MoneyReadConverter().convert(stored));
    }

    @Test
    void rejectsFloatingPointMoney() {
        Document invalid = new Document("currency", "VND")
            .append("minorUnits", 125000.75);

        assertThrows(IllegalArgumentException.class,
            () -> new MoneyReadConverter().convert(invalid));
    }
}
```

**Note:** the test above targets `MoneyReadConverter` from section 5. If you replaced it with the v1/v2 version from section 12, unit tests must align with the new rules; add tests for v1, both fields present, and both fields missing.

### 15.2. Integration Test with Spring Data MongoDB

Example using a Spring Boot test slice, JUnit 5, and a **dedicated test MongoDB instance**:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.UUID;
import org.bson.Document;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.mongo.DataMongoTest;
import org.springframework.context.annotation.Import;
import org.springframework.data.mongodb.core.MongoTemplate;

@DataMongoTest
@Import(MongoConversionConfiguration.class)
class MongoValueObjectIntegrationTest {
    @Autowired MongoTemplate mongoTemplate;

    @Test
    void roundTripsThroughSpringDataAndActualBson() {
        String id = "conversion-" + UUID.randomUUID();
        CatalogProduct product = new CatalogProduct(
            id, "shop-7", "Tai nghe",
            new Money("VND", 125000L),
            new EmailAddress("help@example.test"));

        try {
            mongoTemplate.save(product);

            Document stored = mongoTemplate
                .getCollection("catalog_products")
                .find(new Document("_id", id)).first();
            assertNotNull(stored);
            Document price = (Document) stored.get("price");
            assertEquals("VND", price.getString("currency"));
            assertInstanceOf(Long.class, price.get("minorUnits"));
            assertEquals("help@example.test",
                stored.getString("supportEmail"));

            CatalogProduct restored =
                mongoTemplate.findById(id, CatalogProduct.class);
            assertNotNull(restored);
            assertEquals(product.price(), restored.price());
            assertEquals(product.supportEmail(), restored.supportEmail());
        } finally {
            mongoTemplate.getCollection("catalog_products")
                .deleteOne(new Document("_id", id));
        }
    }
}
```

Executing this test requires Spring Boot test dependencies and a configured MongoDB instance, provided by Testcontainers or test infrastructure; `@DataMongoTest` itself **does not guarantee** a live MongoDB server. Never run this against production databases. When an application configures multiple databases/custom factories, verify the test slice imports the production `MongoCustomConversions` and mapping setup.

### 15.3. Essential Test Matrix

| Test Group | Case | Expectation |
|---|---|---|
| Round-trip | Money → MongoDB → Money | Currency and minorUnits preserved |
| BSON contract | Java long value | Field stored as BSON Int64, not String/Double |
| Scalar wrapper | EmailAddress | Field stored as BSON String, read back as value object |
| Missing/null | Missing price, price = null | Behavior defined and validated |
| Invalid type | minorUnits = Double/String | Explicit failure, no silent rounding |
| Legacy | `amountMinor` Int32 in v1 | Reader compatible when migration policy active |
| Ambiguous | Both `minorUnits` and `amountMinor` present | Follows chosen policy, does not silently guess |
| Large values | Long near bounds, Decimal128 precision | No overflow/precision loss beyond contract |
| UUID | STANDARD Binary and legacy types | Behavior distinguished by schema/driver |
| Timezone | DST boundary, nanos, different ZoneIds | Precision and timezone match contract |
| Query/index | Filter by price fields | BSON command/path and explain match expectations |
| Schema upgrade | New writer + old/modern reader | Rollout does not unexpectedly break old readers |
| Concurrency | Multiple threads mapping Money | Stateless converter, consistent outcomes |
| Unmapped path | Native driver reading/writing `Document` | Understands `MongoCustomConversions` does not auto-run natively |

### 15.4. Testing Real Legacy Data Failures

In addition to unit tests, directly seed a legacy document via the MongoDB Driver (bypassing Spring Data mapping):

```java
Document legacy = new Document("_id", "legacy-42")
    .append("tenantId", "shop-7")
    .append("name", "Legacy product")
    .append("price", new Document("currency", "VND")
        .append("amountMinor", 125000))
    .append("supportEmail", "help@example.test");

mongoTemplate.getCollection("catalog_products").insertOne(legacy);

// After registering the MoneyReadConverter supporting v1:
CatalogProduct restored =
    mongoTemplate.findById("legacy-42", CatalogProduct.class);
// Expected: restored.price().minorUnits() == 125000.
```

Run only against an isolated test database, clean up afterward, and ensure the reader uses the v1/v2 version from section 12. If the reader still accepts only `minorUnits`, **failing with a conversion error is the right expectation**, not an "intermittent" bug.

## 16. Design Workflow and Pre-Deployment Checklist

When introducing a new domain type, follow this sequence:

```mermaid
flowchart TD
    A[Domain type to persist] --> B{Are BSON/default mapping sufficient?}
    B -->|Yes| C[Choose default mapping / annotations]
    B -->|No| D[Specify BSON schema and semantics]
    D --> E[Write Reading + Writing converters]
    E --> F[Register MongoCustomConversions]
    F --> G[Unit + integration + BSON type tests]
    G --> H{Legacy data or external readers?}
    H -->|Yes| I[Expand reader + migration + rollout]
    H -->|No| J[Measure queries/indexes and operate]
    I --> J
```

### 16.1. Key Decisions

| Question | Example Answer |
|---|---|
| What invariants does the domain need? | Money always has valid currency, never `double` |
| What is the BSON representation? | `{currency: String, minorUnits: Int64}` |
| Is there a built-in conversion? | BigDecimal can use `@Field(targetType = DECIMAL128)` |
| How are missing/null cases handled? | Missing minorUnits is a data error, never treated as 0 |
| Who owns the schema across services? | Product service owns the BSON contract; consumers follow versions |
| Does the converter apply globally? | Every property of type Money passes through the converter pair |
| Do queries/indexes change? | Index `(tenantId, price.currency, price.minorUnits)` |
| Must legacy data stay readable? | Reader v1/v2, writer v2 only, monitored backfill |
| Is the Native Driver used? | Only in isolated adapters adhering to the same BSON schema |
| Which tests guarantee correctness? | Java round-trip + raw BSON + query/index + legacy |

### 16.2. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Writing converters for every domain class | Loses default mapping benefits, increases maintenance | Customize only types needing special representations |
| Registering converters without direction annotations | Framework may infer wrongly or hit ambiguity | Explicitly annotate `@ReadingConverter`/`@WritingConverter` |
| Testing only `new MoneyWriteConverter().convert(...)` | Doesn't prove Spring Data uses converter in MongoTemplate | Test with MongoCustomConversions and real MongoDB |
| Using Double for money without rounding rules | Precision drift / type mismatch after conversion | Use minorUnits or Decimal128 per domain |
| Converting missing fields to 0 | Hides corrupt data, corrupts totals | Validate, migrate, or quarantine |
| Two `Document → Money` converters registered | Ambiguous converter selection | Single reader with version-discrimination rules |
| Calling external services inside converters | Entity reads/writes trigger network I/O or side effects | Move logic to application services/workflows |
| Assuming converters run in native MongoCollection | Two write paths produce divergent schemas | Use Spring Data mapping or dedicated codecs/adapters |
| Changing BSON schema without updating queries/indexes | Queries miss data or indexes go unused | Manage schemas and access paths together |
| Testing only Java round-trips | Symmetrically broken writer and reader still "match" | Inspect raw BSON types and cross-service reads |
| Base64-encoding in converter as "security" | Plaintext trivially decoded, no key management | Design real encryption aligned with threat model |
| Migrating DB inside reading converter | Side effects on read, hard to retry and control | Separate migration job and temporary backward-compatible reader |

### 16.3. Before Expanding to Other NoSQL Stores

This module covers MongoDB, Redis, Cassandra, and Neo4j, yet **Spring Data MongoDB custom converters are specific to Spring Data MongoDB**:

- **Redis:** String/hash/JSON serialization and Spring Data Redis serializers have their own contracts and limits.
- **Cassandra:** CQL types, driver codecs, user-defined types, and Spring Data Cassandra mapping do not automatically use `MongoCustomConversions`.
- **Neo4j:** property types, custom conversions, and entity/relationship mapping follow separate rules and do not store embedded BSON Documents.
- **MongoDB:** BSON representations, Spring Data mapping, and driver codecs must be understood together.

**Never copy a `Converter<Money, Document>` to Redis/Cassandra/Neo4j expecting it to work.** What is shared across stores is **Money's domain rules**, while storage/serialization contracts are defined per store's capabilities.

## 17. Practical Exercises and Self-Check Questions

### Exercise 1 — Value Object for Product Codes

The domain has `ProductCode(String value)` with rules:

- Not null/blank.
- Uppercase letters, digits, and hyphens only.
- Stored in BSON as String.

Requirements:

1. Write record `ProductCode` enforcing the rules.
2. Write `@WritingConverter Converter<ProductCode, String>`.
3. Write `@ReadingConverter Converter<String, ProductCode>`.
4. Register both converters in `MongoCustomConversions`.
5. Write a test reading a legacy document with a blank code and explain why it should fail rather than substituting a default code.

### Exercise 2 — Money and Indexes

Collection `catalog_products` stores `tenantId`, `price`, `name`. Requirement: list products priced from 100,000 to 500,000 VND.

1. Propose a BSON representation for `Money`; explain why Double is not used.
2. Write a query on `tenantId`, `price.currency`, and `price.minorUnits` range.
3. Propose a compound index and show how `explain` checks documents/keys examined.
4. If money were stored as BSON String `"125000|VND"`, how would range querying change?
5. If a product has `price = null`, how should the list API handle it per business contract?

### Exercise 3 — Reading Two Schemas Concurrently

MongoDB holds two formats:

```javascript
// V1
{ price: { currency: "VND", amountMinor: NumberInt(125000) } }

// V2
{ price: { currency: "VND", minorUnits: NumberLong("125000") } }
```

1. Update **one** `MoneyReadConverter` to accept v1/v2.
2. Define rules when both fields are present or both are missing.
3. Write pseudo-code for a checkpointed, idempotent migration job.
4. Plan a rollout allowing two application versions to read transitional data.
5. Propose metrics tracking % of v1 documents and safe criteria for removing the v1 branch.

### Exercise 4 — UUID, Decimal128, and ZonedDateTime

An application writes:

- `paymentId: UUID`.
- `amount: BigDecimal`.
- `scheduledAt: ZonedDateTime`.

Tasks:

1. Distinguish which fields should use native/annotations vs. which may need custom converters.
2. Identify target BSON types for each field.
3. Specify precision/scale requirements for money and temporal precision.
4. Write a test for data stored under a legacy binary UUID subtype and describe migration—not just changing client settings.
5. For appointments in DST regions, explain why storing only an offset or `LocalDateTime` loses required business info.

### Exercise 5 — Picking the Right Conversion Layer

A system requires:

1. HTTP returns money as `{"amount":"1250.75","currency":"USD"}`.
2. MongoDB stores Money as `{"currency":"USD","minorUnits":125075}`.
3. Redis caches a minimal JSON String.
4. Cassandra stores amount using a chosen CQL type.
5. Neo4j stores only a `priceMinorUnits` property for graph queries.

Assign responsibility for each representation across: Jackson/API DTO, application domain, `MongoCustomConversions`, Redis serializer, CQL codec/mapping, and graph adapter. Explain why **a single converter cannot replace all layers with identical semantics**.

### Self-Check Questions

1. How do `MappingMongoConverter` and `MongoCustomConversions` differ in role?
2. When is default mapping enough without custom converters?
3. Why should a converter pair be registered with explicit read/write directions?
4. Is a `Converter<Money, Document>` invoked automatically by the MongoDB Java Driver when using `MongoCollection<Document>`?
5. Why should you test raw BSON types rather than only Java round-trips?
6. Why should a strict Money reader reject Double rather than casting to Long?
7. What cases does `@Field(targetType = FieldType.DECIMAL128)` solve?
8. Why does `UuidRepresentation.STANDARD` not automatically fix existing legacy UUIDs?
9. Why cannot `ZonedDateTime` be fully reconstructed from a single BSON Date if timezone rules must be kept?
10. When a converter writes an embedded document, what happens to index and query paths?
11. Why must you not register two readers both accepting Document and returning Money?
12. During rolling schema upgrades, why deploy compatible readers before switching writers?
13. Why is a custom converter the wrong place to write migration updates back to the database?
14. How many entities can a global `Money` converter affect?
15. Why does Jackson's `@JsonSerializer` not replace Spring Data MongoDB's `@WritingConverter`?
16. If two NoSQL stores both persist `Money`, what can be shared and what must be implemented separately?

**Key Takeaways:** Spring Data MongoDB provides default mapping for many Java types, so use **custom converters only when an explicit BSON conversion contract is needed**. Define value objects with invariants, choose representations supporting queries/indexes, write symmetrical `@WritingConverter` and `@ReadingConverter` classes, and register them via `MongoCustomConversions`. For BigDecimal, UUID, or temporal types, check native types/annotations first to avoid unnecessary customization. When changing representations, treat **legacy schemas, queries, indexes, and rollouts** as real data changes. Test **Java objects, actual BSON, queries, and multi-version data** together; never treat a single passing round-trip as sufficient proof of system correctness.
