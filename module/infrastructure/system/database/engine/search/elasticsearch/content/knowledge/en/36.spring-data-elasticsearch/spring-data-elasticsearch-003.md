# Mapping Entities with @Document, @Field, and Converters

Spring Data Elasticsearch maps a Java object into a JSON document stored in Elasticsearch and converts returned documents back into objects. This mechanism is based on entity metadata and the central `MappingElasticsearchConverter` class.

The `@Document`, `@Id`, and `@Field` annotations describe the index, identifier, and mapping of each property. When data types in the domain model do not match the storage types, Spring Data provides two conversion approaches: shared converters registered in `ElasticsearchCustomConversions`, or a converter applied to a single property via `@ValueConverter`.

Designing the mapping correctly from the start ensures queries have appropriate data types, avoids unintended dynamic mappings, and keeps data consistently readable. This lesson belongs to the **Spring Data Elasticsearch** chapter of the DATABASE_ENGINE_SEARCH_ELASTICSEARCH module; examples use a product catalog to illustrate entities, field mappings, date formats, nested objects, and custom conversions.

## 1. Object and document mapping flow

When saving an entity, Spring Data Elasticsearch reads class metadata, converts each property into a type Elasticsearch understands, and produces a JSON document. When reading, the converter performs the reverse direction to reconstruct the domain object.

~~~mermaid
flowchart LR
    A["Java entity"] --> B["Entity metadata"]
    B --> C["MappingElasticsearchConverter"]
    C --> D["Custom conversions"]
    D --> E["Elasticsearch JSON document"]
    E --> F["Index / _source"]
    F --> G["Elasticsearch response"]
    G --> H["MappingElasticsearchConverter"]
    H --> I["Java entity"]
~~~

`MappingElasticsearchConverter` is responsible for:

- Reading entity annotations and metadata.
- Translating property names into field names in the document.
- Converting Java data types into serializable data types.
- Applying custom converters during reads and writes.
- Handling type hints for aggregate roots and polymorphic types.
- Mapping query results back into entities.

Because mappings are used during writes, reads, and some query-processing operations, the converter is part of the persistence model. Do not treat annotations merely as a way to rename JSON fields.

## 2. Declaring entities with @Document and @Id

`@Document` marks a class as an entity that can be stored in Elasticsearch. The most important attribute is `indexName`, specifying the target index. SpEL expressions or property placeholders can be used when the index name depends on configuration.

`@Id` marks the property serving as the document identifier and is used as the Elasticsearch `_id`. In current Spring Data Elasticsearch, `storeIdInSource` defaults to `true`, so the ID is also written into `_source`; you can set `@Document(storeIdInSource = false)` if you do not want to store this duplicate in `_source`.

Basic entity example:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "products")
public class ProductDocument {

    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @Field(type = FieldType.Text)
    private String name;

    public ProductDocument() {
    }

    public ProductDocument(String id, String sku, String name) {
        this.id = id;
        this.sku = sku;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }
}
~~~

Commonly used `@Document` attributes:

| Attribute | Meaning |
|---|---|
| `indexName` | Index name or expression determining the index |
| `createIndex` | Allows Spring Data to create the index during repository bootstrap; defaults to true |
| `dynamic` | Dynamic mapping policy for the document |
| `writeTypeHint` | Controls writing the `_class` type hint |
| `storeIdInSource` | Controls storing the ID inside `_source` |
| `alwaysWriteMapping` | Allows writing mappings during repository bootstrap even if the index already exists |

If the index is managed by templates, migrations, or infrastructure deployment workflows, you can set `createIndex = false` and create the index separately using `IndexOperations`. This ensures mappings are controlled before the application starts writing data.

~~~java
@Document(indexName = "products", createIndex = false)
public class ProductDocument {
    // Entity properties
}
~~~

`createIndex = false` does not mean the entity will not be saved. It only disables automatic index creation during bootstrap; the index must already exist before the application writes documents.

### Type hints and @TypeAlias

Spring Data writes a type hint to the `_class` field on aggregate roots by default. The type hint tells the converter which class to instantiate, especially when a property is typed as an interface, `Object`, or uses a polymorphic model.

The fully qualified class name can be replaced with an alias:

~~~java
@Document(indexName = "customers")
@TypeAlias("customer")
public class CustomerDocument {

    @Id
    private String id;

    private String name;
}
~~~

The written document may contain:

~~~json
{
  "_class": "customer",
  "id": "c-100",
  "name": "Nguyen An"
}
~~~

When using manual configuration and reading documents with `@TypeAlias` right away, include those entities in the mapping context's initial entity set so the alias is recognized.

Do not disable type hints arbitrarily. With polymorphic data, omitting `_class` can prevent Spring Data from reconstructing the correct type or reading the document. Only disable it when an existing index has a `strict` mapping that disallows `_class`, and the application has an alternative way to determine the type.

## 3. Choosing field types with @Field

`@Field` describes the name and type of a property in the Elasticsearch mapping. If `type` is not declared, Spring Data uses `FieldType.Auto`: it does not write a specific field mapping and lets Elasticsearch apply dynamic mapping when the first document is indexed.

Common types:

| Elasticsearch Type | Purpose |
|---|---|
| `Text` | Content requiring an analyzer for full-text search |
| `Keyword` | Exact matching, filtering, sorting, and aggregations |
| `Long`, `Integer`, `Short`, `Byte` | Integers |
| `Double`, `Float`, `Scaled_Float` | Floating-point numbers |
| `Boolean` | True/false values |
| `Date`, `Date_Nanos` | Points in time |
| `Object` | Standard object |
| `Nested` | Array of objects requiring field relationships within each element to be preserved |
| `Ip` | IP addresses |
| `@GeoPoint`, `GeoPoint`, and `GeoJson` types | Spatial data; `@GeoPoint` marks geo-point, GeoJSON types map to geo-shape |
| `Flattened` | Objects with many dynamic keys needing mapping cost control |

### Distinguishing text and keyword

Use `Text` for content requiring tokenization, such as product names or descriptions. Use `Keyword` for SKUs, statuses, emails, or values requiring exact matching.

~~~java
@Field(type = FieldType.Text, analyzer = "standard")
private String description;

@Field(type = FieldType.Keyword)
private String status;
~~~

If `Text` is used for a field that needs exact matching or aggregations, queries may not behave as intended. Conversely, using `Keyword` for long-form content prevents full-text search from performing expected word analysis.

### Renaming fields in the document

By default, property `productName` maps to field `productName`. A storage name can be specified explicitly:

~~~java
@Field(name = "product_name", type = FieldType.Text)
private String productName;
~~~

An application-wide `FieldNamingStrategy` can be configured, for example converting all properties to snake_case. A name declared directly in `@Field(name = "...")` overrides the naming strategy for that property.

When renaming an existing field, inspect existing mappings and legacy data. Spring Data does not automatically rename fields in already indexed documents.

### Multi-field: supporting both full-text and exact match

A string may need to be full-text searched while also being used for sorting/aggregations. Use `@MultiField` to define a main field along with one or more subfields.

~~~java
@MultiField(
    mainField = @Field(type = FieldType.Text, analyzer = "standard"),
    otherFields = {
        @InnerField(suffix = "keyword", type = FieldType.Keyword)
    }
)
private String name;
~~~

The corresponding Elasticsearch mapping has the general form:

~~~json
{
  "name": {
    "type": "text",
    "analyzer": "standard",
    "fields": {
      "keyword": {
        "type": "keyword"
      }
    }
  }
}
~~~

Use `name` for match queries and `name.keyword` for term queries, sorting, or terms aggregations. A multi-field does not create two Java properties; it creates multiple ways to index the same value.

### Analyzers and normalizers

`@Field` can declare `analyzer`, `searchAnalyzer`, and `normalizer`. The analyzer must be defined in the index settings before creating the index. The annotation only references the analyzer name; it does not install plugins or create tokenizers/filters automatically.

~~~java
@Field(
    type = FieldType.Text,
    analyzer = "product_text",
    searchAnalyzer = "product_search"
)
private String description;

@Field(type = FieldType.Keyword, normalizer = "lowercase_normalizer")
private String brand;
~~~

If changing the analyzer of an existing field, you cannot just update the annotation and expect old terms to be re-analyzed automatically. You must create a new index with the new mapping/settings and reindex the data.

## 4. Mapping dates and times

Properties of type `TemporalAccessor` or `java.util.Date` need to be mapped as `FieldType.Date` or have an appropriate custom converter.

~~~java
@Field(type = FieldType.Date)
private Instant createdAt;
~~~

When no format is declared, Spring Data uses the default formats `date_optional_time` and `epoch_millis`. To define a custom format, use `format` and `pattern`.

~~~java
@Field(
    type = FieldType.Date,
    format = {},
    pattern = "dd.MM.uuuu"
)
private LocalDate businessDate;
~~~

When using only a custom pattern, set `format = {}` to omit the default formats. Use `uuuu` for the year instead of `yyyy` in custom date formats.

Choose the temporal type according to business semantics:

- `Instant`: an absolute point on the timeline, suitable for event timestamps.
- `OffsetDateTime`: a point in time with a known offset.
- `LocalDate`: a calendar date without time or time zone.
- `LocalDateTime`: local date and time, which does not identify an absolute instant without a time zone.

Default converters for some local temporal types may rely on the JVM's default time zone. If data is written across multiple time zones or moved across environments, specify the time zone explicitly or register a custom converter. Do not store `LocalDateTime` and assume Elasticsearch can automatically infer the original time zone.

## 5. Mapping objects, collections, and nested types

An object property can be mapped as `Object` or `Nested`. These two types have different query semantics.

With `Object`, fields of objects inside an array are flattened by Elasticsearch. This can cause conditions on two fields to accidentally match across two different elements. Use `Nested` when the relationship between fields within each array element must be preserved.

Example:

~~~java
public class ProductVariant {

    @Field(type = FieldType.Keyword)
    private String color;

    @Field(type = FieldType.Keyword)
    private String size;

    @Field(type = FieldType.Double)
    private double price;
}

@Document(indexName = "products", createIndex = false)
public class ProductDocument {

    @Id
    private String id;

    @Field(type = FieldType.Nested)
    private List<ProductVariant> variants;
}
~~~

When using `Nested`, queries must use a nested query on path `variants` to preserve the relationship between `color`, `size`, and `price`. Choosing `Nested` carries higher storage and query costs than standard objects; use it only when data semantics require it.

Spring Data also maps collections and maps based on element metadata. Keys of a `Map` must be `String` so they can be represented as field names in a JSON document.

### Range types

Spring Data Elasticsearch supports range fields such as `Integer_Range`, `Long_Range`, `Date_Range`, and other range types. `Range<T>` can be used:

~~~java
@Field(type = FieldType.Integer_Range)
private Range<Integer> validAge;
~~~

Or use a class with properties named `gte`, `gt`, `lte`, and `lt` matching the range to store. Supported element types include numbers and certain temporal types specified in the Spring Data documentation.

## 6. Controlling which properties are read and written

Not every property in a domain object should be stored in Elasticsearch. Spring Data provides annotations to control mapping direction:

| Annotation | Written to Elasticsearch | Read from document |
|---|---:|---:|
| Default | Yes | Yes |
| `@Transient` | No | No |
| `@ReadOnlyProperty` | No | Yes |
| `@WriteOnlyProperty` | Yes | No |

Example of a property used only inside the application:

~~~java
@Transient
private String displayLabel;
~~~

Example of a property computed from a runtime field or generated by another process:

~~~java
@ReadOnlyProperty
@Field(type = FieldType.Keyword)
private String normalizedStatus;
~~~

Example of a computed property that only needs to be written to the index:

~~~java
@WriteOnlyProperty
@Field(type = FieldType.Keyword)
private String searchKey;
~~~

`@ReadOnlyProperty` does not mean Elasticsearch forbids updating the field. It only controls the converter when Spring Data writes the entity. Similarly, `@WriteOnlyProperty` is not a security mechanism to hide data from users with index read permissions.

A computed property can be mapped from a getter instead of a field. In this case, the getter requires `@Field`, `@AccessType(AccessType.Type.PROPERTY)`, and `@WriteOnlyProperty`:

~~~java
@Field(type = FieldType.Keyword)
@WriteOnlyProperty
@AccessType(AccessType.Type.PROPERTY)
public String getSearchKey() {
    return sku + "-" + status;
}
~~~

## 7. Type hints and polymorphic mapping

Spring Data writes `_class` for aggregate roots by default so it knows which Java type to reconstruct. For nested objects with a concrete declared type, a type hint usually does not need to be written. If a property is declared as `Object`, an interface, or has a runtime value differing from the declared type, a type hint may be needed to determine the actual type.

`@TypeAlias` allows using a stable name instead of a fully-qualified class name:

~~~java
@TypeAlias("product")
@Document(indexName = "products")
public class ProductDocument {
    // ...
}
~~~

If packages or class names are refactored, aliases reduce the document's coupling to Java class names. However, when reading legacy data, the application must know which class that alias maps to. Include aliased entities in the initial entity set when using manual mapping configuration.

Disable type hints only when the existing index mapping rejects `_class` and the application does not rely on polymorphic mapping. Before disabling, inspect existing data and test reading documents back through repositories/operations.

## 8. When do you need a custom converter?

Spring Data already includes default converters for many common Java types, including JSR-310 types. Do not create a new converter just to transform a type that is already supported.

Custom converters are useful when:

- The domain model uses value objects such as `EmailAddress`, `PhoneNumber`, or `Money`.
- The storage format differs from the Java type, such as storing an enum code instead of the enum name.
- A legacy system requires a custom date or number format.
- Multiple entities share a single conversion rule.
- Only one property needs a special representation without changing other properties of the same type.

There are two scopes:

| Mechanism | Scope of application | Registration |
|---|---|---|
| Spring `Converter<S, T>` | By source/target type pair in the conversion service | `ElasticsearchCustomConversions` |
| `PropertyValueConverter` via `@ValueConverter` | Only the annotated property | Declare the class on the property |

Choose a global converter when all properties of the same type need a single shared representation. Choose a property converter when only one field needs a special rule or two properties of the same type have different formats.

## 9. Registering shared converters with ElasticsearchCustomConversions

Spring Data requires explicit converter registration. Converters are not automatically scanned and registered merely because their classes lie under component scan. This prevents a converter from unexpectedly affecting every conversion operation in the application.

### Value object EmailAddress example

Suppose the domain model uses an `EmailAddress` type, while Elasticsearch stores the value as a string:

~~~java
public record EmailAddress(String value) {

    public EmailAddress {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Email must not be blank");
        }
    }
}
~~~

Write-direction converter:

~~~java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public class EmailAddressWriteConverter
        implements Converter<EmailAddress, String> {

    @Override
    public String convert(EmailAddress source) {
        return source.value();
    }
}
~~~

Read-direction converter:

~~~java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public class EmailAddressReadConverter
        implements Converter<String, EmailAddress> {

    @Override
    public EmailAddress convert(String source) {
        return new EmailAddress(source);
    }
}
~~~

Registering the two converters:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.elasticsearch.core.convert.ElasticsearchCustomConversions;

@Configuration
public class ElasticsearchConversionConfiguration {

    @Bean
    ElasticsearchCustomConversions elasticsearchCustomConversions() {
        return new ElasticsearchCustomConversions(List.of(
            new EmailAddressWriteConverter(),
            new EmailAddressReadConverter()
        ));
    }
}
~~~

With self-managed Java configuration based on `ElasticsearchConfiguration`, you can override the `elasticsearchCustomConversions()` method and return the same `ElasticsearchCustomConversions` type. When using Spring Boot auto-configuration, declare this bean so the configured mapping converter picks up the custom conversions.

When the property is written, `EmailAddress` becomes a string. When reading the document, the string is converted into `EmailAddress`. `@WritingConverter` and `@ReadingConverter` clearly specify the conversion direction.

### Why distinguish read and write directions?

If both source and target are types that the conversion service can handle natively, Spring Data cannot always infer which direction a converter is meant for. For example, `Converter<String, Long>` can be ambiguous without declaring intent.

Use `@ReadingConverter` and `@WritingConverter` to restrict the direction of application. Avoid registering the same converter bidirectionally when the conversion logic is not symmetric.

Converters must preserve data meaning. If `EmailAddress` is normalized to lowercase on write, explicitly decide whether reading needs to return the original value or the canonical value. Do not silently alter data if domain logic depends on casing.

## 10. Applying a converter to a single property with @ValueConverter

`@ValueConverter` attaches a class implementing `PropertyValueConverter` onto a property. This converter runs only for the annotated property, not for all properties of the same type.

Example domain value object:

~~~java
public record PhoneNumber(String value) {

    public PhoneNumber {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Phone number must not be blank");
        }
    }
}
~~~

Property converter:

~~~java
import org.springframework.data.elasticsearch.core.mapping.PropertyValueConverter;

public final class PhoneNumberValueConverter
        implements PropertyValueConverter {

    public PhoneNumberValueConverter() {
    }

    @Override
    public Object write(Object value) {
        PhoneNumber phoneNumber = (PhoneNumber) value;
        return phoneNumber.value();
    }

    @Override
    public Object read(Object value) {
        return new PhoneNumber((String) value);
    }
}
~~~

Attaching the converter to the entity:

~~~java
@ValueConverter(PhoneNumberValueConverter.class)
@Field(type = FieldType.Keyword)
private PhoneNumber supportPhone;
~~~

For standard converter classes, a no-arg constructor is required so Spring Data can instantiate it. `write` converts the Java property to the Elasticsearch value; `read` converts the Elasticsearch value to the Java property. The `PropertyValueConverter` contract requires non-null input and return values; null handling is performed at the mapping layer before invoking the converter.

`@ValueConverter` fits property-specific representations. If multiple fields of type `PhoneNumber` must all be stored in the same format, a global converter is usually easier to manage.

## 11. How do converters affect queries?

When using Spring Data mapping, converters do not only take effect when serializing entities. `MappingElasticsearchConverter` can also update field paths and query values according to property metadata.

For example, an entity has Java property `supportPhone` while the document stores it as field `support_phone`. If a query is built using property metadata through a Spring Data abstraction, the mapping layer can translate field names and values according to configuration.

For queries written directly with Elasticsearch field names or using raw JSON/native queries, use the exact field name and format stored in the index. Do not assume every query string is automatically converted like an entity property.

Practical rules:

- Use the Java property name when a Spring Data query API accepts domain property paths and applies mapping metadata.
- Use the Elasticsearch field name when writing queries directly against the actual mapping.
- Inspect the generated query when custom field names or property converters are used.
- For converters used in range/filter/sort operations, ensure the converted values preserve comparison semantics.

For example, a `PhoneNumber` stored as a keyword string can use a term query on `support_phone` with the canonicalized phone number. Do not pass an unconverted `PhoneNumber` object into a raw JSON query.

## 12. Combining annotations and converters in one entity

Consolidated example for the product catalog:

~~~java
import java.time.Instant;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.annotations.InnerField;
import org.springframework.data.elasticsearch.annotations.MultiField;
import org.springframework.data.elasticsearch.annotations.TypeAlias;
import org.springframework.data.elasticsearch.annotations.ValueConverter;

@Document(indexName = "products", createIndex = false)
@TypeAlias("product")
public class ProductDocument {

    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @MultiField(
        mainField = @Field(type = FieldType.Text, analyzer = "standard"),
        otherFields = {
            @InnerField(suffix = "keyword", type = FieldType.Keyword)
        }
    )
    private String name;

    @Field(type = FieldType.Double)
    private double price;

    @Field(type = FieldType.Keyword)
    private String status;

    @Field(type = FieldType.Date)
    private Instant createdAt;

    @Field(type = FieldType.Nested)
    private List<ProductVariant> variants;

    @Field(type = FieldType.Keyword)
    private EmailAddress contactEmail;

    @ValueConverter(PhoneNumberValueConverter.class)
    @Field(type = FieldType.Keyword)
    private PhoneNumber supportPhone;

    @Transient
    private String displayLabel;

    // Constructors, getters and setters
}
~~~

This example combines:

- `@Document`: target index.
- `@TypeAlias`: stable type hint.
- `@Id`: document ID.
- `@Field`: keyword, double, date, and nested types.
- `@MultiField`: name supporting both full-text and exact matching.
- Global converter: `EmailAddress` stored as a string.
- `@ValueConverter`: only the `supportPhone` property uses a dedicated converter.
- `@Transient`: `displayLabel` is neither written to nor read from Elasticsearch.

A document may be stored as:

~~~json
{
  "_class": "product",
  "id": "product-100",
  "sku": "BK-100",
  "name": "City Bicycle",
  "price": 12500000.0,
  "status": "ACTIVE",
  "createdAt": "2026-11-20T08:30:00Z",
  "variants": [
    {
      "color": "black",
      "size": "M"
    },
    {
      "color": "blue",
      "size": "L"
    }
  ],
  "contactEmail": "support@example.com",
  "supportPhone": "+842812345678"
}
~~~

`_id` remains the Elasticsearch metadata identifier; with the default `storeIdInSource = true`, the ID property also appears inside `_source`. Actual field names may differ from the example if the entity uses `@Field(name = "...")` or a `FieldNamingStrategy`.

## 13. Creating indices and mappings from entity metadata

Annotations only describe mapping metadata. For Elasticsearch to actually have the mapping, the index must be created with that mapping or the mapping must be pushed to an existing index.

When using `ElasticsearchOperations`, indices and mappings can be created explicitly:

~~~java
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.IndexOperations;

public class ProductIndexInitializer {

    private final ElasticsearchOperations operations;

    public ProductIndexInitializer(ElasticsearchOperations operations) {
        this.operations = operations;
    }

    public void initialize() {
        IndexOperations indexOperations =
            operations.indexOps(ProductDocument.class);

        if (!indexOperations.exists()) {
            indexOperations.create();
            indexOperations.putMapping(indexOperations.createMapping());
        }
    }
}
~~~

`createMapping()` generates a mapping document based on entity metadata. `putMapping()` sends the mapping to Elasticsearch. If the index already exists, this snippet does not automatically alter that index's mapping.

During repository bootstrap, `@Document(createIndex = true)` allows Spring Data to create the index automatically based on configuration and metadata. When managing indices via migrations or templates, use `createIndex = false` and invoke a separate index creation workflow.

You can inspect the mapping in Elasticsearch:

~~~http
GET /products/_mapping
~~~

If the index was created previously with a different mapping, compare the actual mapping against the annotations. Annotations are not a migration engine and do not automatically resolve every discrepancy in an existing index.

## 14. Changing mappings and reindex strategies

Elasticsearch does not allow arbitrarily changing the type of a field that has already been created. For example, if field `price` is already `keyword`, changing the annotation to `double` does not turn existing data into numbers.

When a schema change is required:

1. Inspect the current mapping via `GET /index/_mapping`.
2. Compare it with the desired mapping generated from the entity.
3. Determine whether the change can be added directly or requires a new index.
4. Create a new index with the new mapping/settings.
5. Reindex the data and check for conversion errors.
6. Run verification queries and reconcile document counts.
7. Switch the alias or traffic to the new index according to plan.
8. Keep a rollback plan until stability is confirmed.

Some additive changes can be applied via Put Mapping, but changing types, analyzers, or field structures typically requires reindexing. If a converter is changed without reindexing, new documents may have a different format from old documents; the reader must handle both formats or the data must be normalized.

## 15. Common mapping errors

| Symptom | Possible cause | How to check and fix |
|---|---|---|
| Field appears automatically with an unexpected type | `FieldType.Auto` and dynamic mapping | Check `_mapping`, declare `@Field(type = ...)` before writing |
| Exact match finds nothing | Querying a `text` field or analyzer alters tokens | Use a `keyword` subfield and term query |
| Aggregation on text field throws an error | Aggregation on a `text` field without fielddata | Use a `keyword` multi-field |
| Date parse exception | Annotation pattern does not match payload | Align `@Field(format/pattern)` with actual data |
| Cannot read back polymorphic entity | Missing or unrecognized `_class`/`@TypeAlias` | Check type hints and the initial entity set |
| Document rejected when mapping is strict | Converter writes an undeclared extra field | Declare the field in the mapping or adjust type hints by design |
| Converter does not run | Converter not registered or property lacks `@ValueConverter` | Check `ElasticsearchCustomConversions` bean and mapping metadata |
| Converter runs in the wrong direction | Native source/target types are ambiguous | Add `@ReadingConverter` or `@WritingConverter` |
| Entity read fails on constructor | Spring Data cannot find a suitable constructor | Use a single constructor, `@PersistenceConstructor`, or a record |
| Query uses wrong field name | Java property differs from field name in index | Use a mapping-aware query or the actual Elasticsearch field name |
| Entity field missing in document | Property has `@Transient` or read/write configuration | Check property-control annotations |

### Dynamic mapping is not always safe

If every new field is allowed to appear automatically, a field naming typo or malformed JSON payload can create a huge number of mapping fields. For well-structured schemas, declare explicit types and consider an appropriate dynamic policy.

`@Document(dynamic = Dynamic.STRICT)` can be used when Elasticsearch should reject undeclared fields. Only enable strict after declaring every field that the application or converters will write. If converters emit extra fields, the mapping must allow those fields.

### Do not use @Transient in place of security

`@Transient` only controls property mapping. It does not remove existing fields from the index and does not prevent other users from querying data directly if they have Elasticsearch permissions. Read/write access control must be enforced in Elasticsearch security and at the application layer.

## 16. Testing mappings and converters

Mapping tests should verify both conversion directions, not merely check that annotations are present.

A basic test cycle:

1. Create the index from entity metadata or a mapping fixture.
2. Save an entity containing regular properties, value objects, nested objects, and dates.
3. Read the raw document via `_source` to verify field names, types, and formats.
4. Read the entity back via `ElasticsearchOperations` or a repository.
5. Compare round-tripped properties with the original values.
6. Run term/full-text/date/nested queries to confirm the mapping has the right semantics.
7. Test invalid inputs to verify converters and mappings reject them properly.
8. Test against an existing index with an older mapping to ensure the application does not accidentally assume annotations migrate schemas automatically.

Service-level round-trip test example:

~~~java
ProductDocument saved = operations.save(product);

ProductDocument loaded = operations.get(
    saved.getId(),
    ProductDocument.class
);

assertThat(loaded).isNotNull();
assertThat(loaded.getContactEmail()).isEqualTo(product.getContactEmail());
assertThat(loaded.getSupportPhone()).isEqualTo(product.getSupportPhone());
assertThat(loaded.getCreatedAt()).isEqualTo(product.getCreatedAt());
~~~

The assertions above require domain objects to implement proper equality. For timestamps with different precision between Java and Elasticsearch, compare at the stored precision rather than asserting exact equality if the format drops fractional seconds.

## 17. Design principles for entities and converters

- Choose Elasticsearch field types based on how queries and aggregations will use them, not solely on the Java type.
- Use `Text` for full-text, `Keyword` for exact matches, sorting, and aggregations.
- Use multi-fields when a single value needs multiple indexing representations.
- Declare date formats explicitly and standardize time zones.
- Use `Nested` only when queries need to preserve relationships between fields within each element.
- Register converters explicitly; use directional annotations when needed.
- Use `@ValueConverter` when a conversion belongs only to a single property.
- Ensure converters can read legacy data if a format has already been deployed.
- Do not change mapping types in an existing index merely by editing annotations.
- Manage mappings as versioned schemas with a reindexing plan.
- Check type hints when using interfaces, `Object`, or polymorphic domain models.
- Keep converters pure, deterministic, and round-trippable; avoid network calls or external mutable state.

## 18. Implementation checklist

- [ ] Annotate entities with `@Document` and declare `indexName`.
- [ ] Choose `createIndex` to match the schema management workflow.
- [ ] Mark the ID with `@Id`.
- [ ] Declare `@Field(type = ...)` for critical fields instead of relying on dynamic mapping.
- [ ] Use `@MultiField` for text needing both full-text and exact matching.
- [ ] Verify analyzers and normalizers exist in index settings.
- [ ] Define consistent date formats and time zones.
- [ ] Choose `Object` or `Nested` according to query semantics.
- [ ] Decide whether `@TypeAlias` and type hints are needed.
- [ ] Use `@Transient`, `@ReadOnlyProperty`, and `@WriteOnlyProperty` for their intended purposes.
- [ ] Register global converters via `ElasticsearchCustomConversions`.
- [ ] Attach `@ReadingConverter`/`@WritingConverter` when conversion direction is ambiguous.
- [ ] Use `@ValueConverter` for property-specific conversions.
- [ ] Test converters in both write and read directions.
- [ ] Create the index mapping before writing data.
- [ ] Compare actual mappings against entity metadata.
- [ ] Have a reindexing plan when changing field types, analyzers, or representations.
- [ ] Test round-trip behavior and queries against the target Elasticsearch version.

## References

- [Spring Data Elasticsearch: Elasticsearch Object Mapping](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/object-mapping.html)
- [Spring Data Elasticsearch: Custom Conversions](https://docs.spring.io/spring-data/elasticsearch/reference/data-commons/custom-conversions.html)
- [Spring Data Elasticsearch API: MappingElasticsearchConverter](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/convert/MappingElasticsearchConverter.html)
- [Spring Data Elasticsearch API: ElasticsearchCustomConversions](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/convert/ElasticsearchCustomConversions.html)
- [Spring Data Elasticsearch API: @Document](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/annotations/Document.html)
- [Spring Data Elasticsearch API: @ValueConverter](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/annotations/ValueConverter.html)
- [Spring Data Elasticsearch API: PropertyValueConverter](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/mapping/PropertyValueConverter.html)
- [Elasticsearch: Mapping](https://www.elastic.co/docs/manage-data/data-store/mapping)
- [Elasticsearch: Dynamic mapping](https://www.elastic.co/docs/manage-data/data-store/mapping/dynamic-mapping)
