# Reading and Writing CSV and XML with Dedicated Modules and Explicit Contracts

Jackson can work with many data formats beyond JSON. When an application needs to exchange tabular data, the CSV module provides `CsvMapper` and `CsvSchema`; when it needs documents with element hierarchies, attributes, and namespaces, the XML module provides `XmlMapper` along with specialized annotations. Both modules leverage Jackson Databind to map data to Java objects, yet the underlying data models of CSV and XML differ substantially.

CSV generally represents a flat table of headers and rows. It has no universal standard for data types, nulls, nested objects, or schemas. Therefore, a CSV contract must explicitly specify column names, ordering, delimiter, quoting, encoding, per-value formatting, and how missing data is handled.

XML represents a tree of elements, attributes, text, namespaces, and potentially mixed content. `XmlMapper` maps most common XML structures to POJOs, yet XML is not identical to a JSON object. An XML contract must define the root element, namespace URIs, attributes vs. elements, collection wrappers, element ordering when required by XSD, and null conventions.

The overarching rule is: **define the contract first, configure the mapper to match that contract, and test both reading and writing independently**. Never let producers and consumers rely on an implicitly inferred schema and treat a passing round-trip as proof of compatibility.

## 1. The Two Modules and Their Roles

| Module | Artifact | Primary Mapper | Data Model |
|---|---|---|---|
| CSV | `jackson-dataformat-csv` | `CsvMapper` | Table of columns and rows |
| XML | `jackson-dataformat-xml` | `XmlMapper` | Tree of elements, attributes, and text |

Maven dependencies using the Jackson BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>...</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.dataformat</groupId>
        <artifactId>jackson-dataformat-csv</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.dataformat</groupId>
        <artifactId>jackson-dataformat-xml</artifactId>
    </dependency>
</dependencies>
~~~

Gradle Kotlin DSL:

~~~kotlin
dependencies {
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-csv")
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-xml")
}
~~~

Use a BOM or dependency constraints to align CSV/XML modules with Jackson core, annotations, and databind from the same release line. Never upgrade a single dataformat module independently without verifying compatibility.

The XML module also relies on the StAX API and an implementation to parse/generate XML. Depending on runtime and dependency sets, the application may use the JDK's StAX or an implementation like Woodstox. Check your dependency tree and production configuration, especially when requiring specific parser features or security limits.

## 2. What Is a Data Contract?

A data contract is an agreement between producer and consumer on how data is represented and interpreted. For CSV and XML, the contract must specify more than Java class names.

A contract should specify:

- Format and contract version.
- Encoding, typically UTF-8.
- Document or record structure.
- Exact field/column names.
- Data types and wire representations.
- Required, optional, nullable, and default fields.
- Handling of unknown fields/columns.
- Rules for date/time, decimals, and booleans.
- Escaping, quoting, and whitespace rules.
- Error reporting on malformed data.
- Compatibility policies when adding, removing, or changing fields.

CSV has no mandatory self-describing schema. XML may come with an XSD, yet an XSD alone is insufficient when the application also enforces business rules such as currencies, permissions, or value domains.

## 3. When to Choose CSV vs. When to Choose XML?

| Requirement | CSV | XML |
|---|---|---|
| Exporting tabular data | Very suitable | Possible, though more verbose |
| Exchanging with spreadsheets | Common | Less convenient |
| Data with nested objects | Needs flattening or custom conventions | Represented naturally |
| Attributes and namespaces | No equivalent concept | Supported |
| Standardized schema | Requires custom contract | Can use XSD |
| Comments and mixed content | No equivalent structure | Supported by XML, though `XmlMapper` is not a round-trip editor |
| Large record datasets | Readable line-by-line/record-by-record | Processable via StAX/token streaming |
| Legacy system integration | Common for tabular import/export | Common in enterprise integration |

Pick the format matching the protocol and real consumers. Do not switch a JSON API to CSV just because CSV looks lighter if payloads have nesting, polymorphism, or rich metadata.

## 4. Reading and Writing CSV with `CsvMapper`

`CsvMapper` is a mapper tailored for CSV, exposing a databind API similar to `ObjectMapper`. `CsvSchema` describes columns, headers, and format rules.

~~~java
import com.fasterxml.jackson.dataformat.csv.CsvMapper;
import com.fasterxml.jackson.dataformat.csv.CsvSchema;

CsvMapper csvMapper = new CsvMapper();
~~~

Example flat DTO:

~~~java
public record OrderCsvRow(
    @JsonProperty("order_id") String orderId,
    @JsonProperty("customer_name") String customerName,
    @JsonProperty("total") BigDecimal total,
    @JsonProperty("currency") String currency
) {}
~~~

CSV contract:

~~~csv
order_id,customer_name,total,currency
ORD-100,An Nguyen,125.50,VND
ORD-101,Binh Tran,90.00,VND
~~~

Explicit schema:

~~~java
CsvSchema schema = CsvSchema.builder()
    .addColumn("order_id")
    .addColumn("customer_name")
    .addColumn("total")
    .addColumn("currency")
    .build()
    .withHeader();
~~~

Reading one record:

~~~java
OrderCsvRow row = csvMapper
    .readerFor(OrderCsvRow.class)
    .with(schema)
    .readValue(input);
~~~

Writing one record:

~~~java
csvMapper.writer(schema).writeValue(output, row);
~~~

The schema explicitly defines columns and order. `@JsonProperty` maps Java properties to contracted column names.

## 5. CSV Headers and Dynamic Schemas

When an external CSV file carries headers, an empty schema with header mode lets `CsvMapper` read column names from the first line:

~~~java
CsvSchema readSchema = CsvSchema.emptySchema().withHeader();

MappingIterator<OrderCsvRow> rows = csvMapper
    .readerFor(OrderCsvRow.class)
    .with(readSchema)
    .readValues(input);
~~~

Reading row-by-row:

~~~java
try (MappingIterator<OrderCsvRow> rows = csvMapper
        .readerFor(OrderCsvRow.class)
        .with(readSchema)
        .readValues(input)) {

    while (rows.hasNextValue()) {
        OrderCsvRow row = rows.nextValue();
        process(row);
    }
}
~~~

This helps when column order varies while header names remain stable. However, it does not mean every header should be blindly accepted. Consumers still need to verify:

- Required headers are present.
- No duplicate headers exist.
- No out-of-contract columns exist under strict policies.
- Column names match spelling and casing per contract.
- Columns have not swapped meanings merely by shifting position.

If headers come from untrusted sources, validate headers before processing data rows. You can enforce strict explicit schemas as supported by your module version or verify headers in a dedicated step.

## 6. Why You Should Not Only Infer Schemas from DTOs

`CsvMapper` can infer a schema from a class:

~~~java
CsvSchema schema = csvMapper
    .schemaFor(OrderCsvRow.class)
    .withHeader();
~~~

This is handy for internal exports or when the DTO itself defines the CSV contract. Yet inferred schemas can shift due to:

- Property ordering from introspection or annotations.
- Naming strategies.
- Field/record component changes.
- Newly added getters.
- Mix-in annotations.
- Jackson or module version changes.

For external protocols, define `CsvSchema` explicitly and test against fixed CSV fixtures. Even if using `schemaFor()`, write tests pinning published headers and column ordering.

## 7. Customizing Delimiters, Quotes, and Line Endings

CSV does not have a single separator style. Some systems use commas, others use semicolons or tabs. Contracts must specify this clearly.

Schema example:

~~~java
CsvSchema schema = CsvSchema.builder()
    .addColumn("order_id")
    .addColumn("customer_name")
    .addColumn("total")
    .addColumn("currency")
    .build()
    .withHeader()
    .withColumnSeparator(';')
    .withQuoteChar('"')
    .withLineSeparator("\r\n");
~~~

Output may look like:

~~~csv
order_id;customer_name;total;currency
ORD-100;"An Nguyen";125.50;VND
ORD-101;"Binh Tran";90.00;VND
~~~

Schema configuration methods can vary across module versions. Use the APIs from your project's Jackson CSV release line and guard with real fixtures.

Rules to align on:

- Column separator.
- Quote character.
- Escape character.
- Line ending (LF or CRLF).
- Whether headers are included.
- Whether whitespace is preserved or trimmed.
- Quoting rules for fields containing delimiters, quotes, or newlines.
- Whether a BOM is allowed at the start of the file.

Never split CSV lines using `String.split(",")`. A field can legitimately contain commas, quotes, or newlines when properly quoted/escaped.

## 8. CSV Is a Flat Table: Handling Nested Objects

CSV lacks nested objects or arrays like JSON. If a DTO has structure:

~~~java
public record Address(String city, String street) {}

public record Customer(
    String id,
    String name,
    Address address
) {}
~~~

do not assume `CsvMapper` will produce a portable representation for `address`. CSV consumers generally expect a flat table.

Design a dedicated row DTO:

~~~java
public record CustomerCsvRow(
    String customerId,
    String customerName,
    String addressStreet,
    String addressCity
) {}
~~~

Mapping from domain model to row model:

~~~java
CustomerCsvRow toCsvRow(Customer customer) {
    return new CustomerCsvRow(
        customer.id(),
        customer.name(),
        customer.address().street(),
        customer.address().city()
    );
}
~~~

Reverse mapping must also be explicit:

~~~java
Customer fromCsvRow(CustomerCsvRow row) {
    Address address = new Address(
        row.addressCity(),
        row.addressStreet()
    );

    return new Customer(
        row.customerId(),
        row.customerName(),
        address
    );
}
~~~

A row DTO acts as an adapter for the CSV contract. It allows domain models to change without accidentally altering column names or file structure.

To represent child lists, decide explicitly among: one row per child with repeated parent keys, multiple CSV files linked by ID, or a column carrying a separately specified sub-format. Never shove JSON into a CSV column without documenting that column's encoding and schema.

## 9. Value Rules in CSV

CSV normally stores values as text. Target Java types govern how Jackson parses values, yet the contract must define semantics.

| Business Type | Example Wire Value | Rules to Lock Down |
|---|---|---|
| Identifier | `000123` | Keep as `String`; preserve leading zeros |
| Integer | `42` | Value range and overflow |
| Decimal | `125.50` | Decimal separator, scale, and rounding |
| Boolean | `true` | Whether `TRUE`, `yes`/`no`, `1`/`0` are accepted |
| Date | `2026-11-12` | Pattern and timezone if any |
| Timestamp | `2026-11-12T08:30:00Z` | ISO format, UTC vs. offset |
| Enum | `PAID` | Wire codes and unknown values |
| Null | Explicit convention | Distinguish null from empty string |
| Empty | Empty string | Means clear, unknown, or empty value |

Never rely on the machine's default locale to parse decimals or dates. A cell containing `1,234` can mean different things depending on locale and delimiter. Contracts should fix decimal points to `.` or another explicit format.

### 9.1. Null, Missing, and Empty in CSV

CSV has no universal standard distinguishing `null` from empty strings. An empty cell may be interpreted as:

- Empty string value.
- `null` value.
- Missing field.
- Default value per import policy.

To distinguish `null` from empty strings, agree on a sentinel such as `\N` or a reserved token, and configure `CsvSchema` null value handling if supported by your module version. Sentinels must be escaped when they appear as literal data.

Never assume an empty cell always means `null`. Maintain fixtures covering blank cells, quoted empties, sentinels, missing columns, and short rows.

### 9.2. Date/Time and Decimals

If CSV data includes timestamps, use a fixed format like ISO-8601 with explicit timezones. You can use `JavaTimeModule` or custom serializers/deserializers depending on how `CsvMapper` and your module version handle those types.

For `BigDecimal`, decide whether scale is part of the contract. `125.50` and `125.5` are numerically equal yet have different scales. If scale matters in reports or finance, test the exact lexical representation emitted.

## 10. Reading Many CSV Rows Record-by-Record

For large files, use `MappingIterator` instead of reading everything into a `List`:

~~~java
CsvSchema schema = CsvSchema.emptySchema().withHeader();

try (MappingIterator<OrderCsvRow> rows = csvMapper
        .readerFor(OrderCsvRow.class)
        .with(schema)
        .readValues(input)) {

    while (rows.hasNextValue()) {
        OrderCsvRow row = rows.nextValue();
        validate(row);
        importOne(row);
    }
}
~~~

`MappingIterator` reads sequentially record-by-record. However, memory can still climb if `importOne()` retains every row in a collection. Process in batches, persist to a database, or emit events incrementally.

For large datasets, limit:

- File size.
- Column count.
- Row count.
- Field length.
- Batch size.
- Processing time.
- Maximum allowed errors before aborting.

Decide row error handling: abort the entire file, skip bad rows with reporting, or route them to an error file. That is part of the import contract.

## 11. Writing Many CSV Rows

Use `SequenceWriter` to write row-by-row:

~~~java
CsvSchema schema = CsvSchema.builder()
    .addColumn("order_id")
    .addColumn("customer_name")
    .addColumn("total")
    .addColumn("currency")
    .build()
    .withHeader();

ObjectWriter writer = csvMapper.writer(schema);

try (SequenceWriter rows = writer.writeValues(output)) {
    for (OrderCsvRow row : orderRows) {
        rows.write(row);
    }
}
~~~

This avoids building a giant CSV `String` prior to writing. It works cleanly with cursor-based or batched exports.

If the data source is a database cursor, ensure both cursor and output stream close properly. If writing fails mid-way, the file may be incomplete; write to a temporary file and rename upon completion when atomicity is needed.

## 12. Validating CSV Headers and Schema Evolution

CSV files are typically read by column name or column position. The two behave differently:

- Header-based: column order can shift if consumers map by name.
- Position-based: column order is a mandatory part of the contract.

When evolving schemas:

| Change | Risk | Mitigation |
|---|---|---|
| Adding optional trailing column | Position-based consumers may misread | Version or unknown-column rule |
| Renaming a column | Name-based consumers miss the field | Keep alias/import adapter or bump version |
| Reordering columns | Position-based consumers shift columns | Keep order or release new version |
| Removing a column | Older consumers lose required data | Deprecation and migration |
| Changing decimal/date format | Parse failures or precision loss | Contract versioning and fixtures |
| Changing null sentinel | Null misread as empty/literal string | Version and test historical data |

Never add columns to production files without knowing how consumers handle unknown headers. Some ignore them, some fail, and some read positionally and map data to the wrong fields.

## 13. XML with `XmlMapper`

The XML module provides `XmlMapper`, an extension of Jackson Databind for reading/writing XML:

~~~java
import com.fasterxml.jackson.dataformat.xml.XmlMapper;

XmlMapper xmlMapper = new XmlMapper();
~~~

Reading XML:

~~~java
OrderXml order = xmlMapper.readValue(xml, OrderXml.class);
~~~

Writing XML:

~~~java
String xml = xmlMapper.writeValueAsString(order);
~~~

`XmlMapper` reuses many Jackson annotations such as `@JsonProperty`, `@JsonIgnore`, `@JsonInclude`, and custom serializers/deserializers, while adding XML-specific annotations.

XML has root elements, child elements, attributes, namespaces, and text nodes. Therefore, XML DTOs must describe how each property appears in the document.

## 14. Root Elements and XML Properties

Use `@JacksonXmlRootElement` to specify the root element name:

~~~java
@JacksonXmlRootElement(localName = "order")
public class OrderXml {
    // Properties and accessors
}
~~~

Use `@JacksonXmlProperty` to name elements or attributes:

~~~java
public class OrderXml {

    @JacksonXmlProperty(isAttribute = true, localName = "id")
    private String id;

    @JacksonXmlProperty(localName = "customer")
    private String customer;

    public OrderXml() {
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getCustomer() {
        return customer;
    }

    public void setCustomer(String customer) {
        this.customer = customer;
    }
}
~~~

XML output looks like:

~~~xml
<order id="ORD-100">
    <customer>An Nguyen</customer>
</order>
~~~

Attributes and elements are not semantically interchangeable. Do not switch from an attribute to an element just because the Java property keeps the same name.

## 15. Collection Wrappers in XML

XML often represents collections using a wrapper element enclosing items:

~~~xml
<order>
    <lines>
        <line>
            <sku>SKU-1</sku>
            <quantity>2</quantity>
        </line>
        <line>
            <sku>SKU-2</sku>
            <quantity>1</quantity>
        </line>
    </lines>
</order>
~~~

Declare wrapper and item names explicitly:

~~~java
public class OrderXml {

    @JacksonXmlElementWrapper(localName = "lines")
    @JacksonXmlProperty(localName = "line")
    private List<OrderLineXml> lines;

    // Constructor/accessors
}
~~~

If the contract requires items repeated directly under the parent without a wrapper:

~~~java
@JacksonXmlElementWrapper(useWrapping = false)
@JacksonXmlProperty(localName = "line")
private List<OrderLineXml> lines;
~~~

Default wrapper settings may differ from consumer expectations. Always declare explicitly and keep XML fixtures to verify output structure.

## 16. Attributes, Text, and Elements

An XML element can contain:

- Attributes: metadata inside the opening tag.
- Child elements: nested elements.
- Text content: character data inside the element.
- Mixed content: text interleaved with child elements.

Jackson XML supports these annotations:

| Annotation | Role |
|---|---|
| `@JacksonXmlRootElement` | Root element name and namespace |
| `@JacksonXmlProperty` | Element, namespace, or attribute name |
| `@JacksonXmlElementWrapper` | Collection wrapper |
| `@JacksonXmlText` | Maps a property to the element's text content |

Text content example:

~~~java
public class DescriptionXml {

    @JacksonXmlText
    private String value;

    public DescriptionXml() {
    }

    public String getValue() {
        return value;
    }

    public void setValue(String value) {
        this.value = value;
    }
}
~~~

XML:

~~~xml
<description>Priority shipment</description>
~~~

Complex mixed content — such as text interleaved among multiple child elements — does not always map naturally onto POJOs. When preserving exact text/element ordering, comments, or processing instructions, consider StAX/DOM or specialized XML tools rather than forcing everything into DTOs.

## 17. Namespaces in XML

A namespace URI is part of an XML name. A prefix is just a changeable alias.

Example:

~~~xml
<ord:order xmlns:ord="urn:example:orders" id="ORD-100">
    <ord:customer>An Nguyen</ord:customer>
</ord:order>
~~~

Namespaces can be configured:

~~~java
@JacksonXmlRootElement(
    localName = "order",
    namespace = "urn:example:orders"
)
public class OrderXml {

    @JacksonXmlProperty(
        localName = "customer",
        namespace = "urn:example:orders"
    )
    private String customer;

    // Constructor/accessors
}
~~~

In tests, prefer verifying namespace URIs and local names rather than depending on specific prefixes chosen by the generator. Two documents using different prefixes with the same namespace URI can be XML-semantically equivalent.

If schemas use multiple namespaces, declare each property explicitly and test against real partner documents.

## 18. XML Element Ordering

In XML, child element ordering can be enforced by an XSD `sequence`. If consumers require ordering, declare it explicitly via property ordering or equivalent serialization controls:

~~~java
@JsonPropertyOrder({
    "id",
    "customer",
    "lines"
})
@JacksonXmlRootElement(localName = "order")
public class OrderXml {
    // Properties
}
~~~

Property order becomes part of the output contract when XSD or consumers mandate a specific sequence. Never rely on accidental field order in classes or reflection.

If order carries no semantic weight in the schema, tests should verify structure and values rather than raw XML string comparison.

## 19. Typed XML Attributes and Elements

XML represents nearly all values as lexical text. Jackson binds text into Java types based on target types and serializers/deserializers.

Example:

~~~xml
<product id="P-100">
    <price>125.50</price>
    <available>true</available>
    <release-date>2026-11-12</release-date>
</product>
~~~

DTO:

~~~java
@JacksonXmlRootElement(localName = "product")
public class ProductXml {

    @JacksonXmlProperty(isAttribute = true, localName = "id")
    private String id;

    @JacksonXmlProperty(localName = "price")
    private BigDecimal price;

    @JacksonXmlProperty(localName = "available")
    private boolean available;

    @JacksonXmlProperty(localName = "release-date")
    private LocalDate releaseDate;

    // Constructor/accessors
}
~~~

If using Java Time, register a `JavaTimeModule` compatible with your Jackson version. Date/time formats in XML must be explicitly defined; never depend on default JVM locales or timezones.

For `BigDecimal`, define decimal points, scale, and rounding. For enums, define wire values rather than assuming Java enum names remain the contract long-term.

## 20. XML Null, Missing, and Empty Elements

The following representations carry different semantics:

~~~xml
<customer>
    <name>An</name>
</customer>
~~~

~~~xml
<customer>
    <name></name>
</customer>
~~~

~~~xml
<customer>
    <name/>
</customer>
~~~

An XML schema can also use `xsi:nil`:

~~~xml
<customer xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
    <name xsi:nil="true"/>
</customer>
~~~

Do not assume `XmlMapper` preserves every distinction among missing, empty, and `xsi:nil` matching business rules. Behavior depends on Java types, annotations, module version, and parser/databind configuration.

If the contract must distinguish:

- Absent element.
- Empty element.
- Whitespace-only element.
- Nil element.
- Element with value.

create separate fixtures for each case and verify both deserialized objects and emitted XML. Custom deserializers or XML adapters may be needed if semantics go beyond default mapping.

## 21. XSD and Validation

`XmlMapper` performs data binding. It does not automatically replace validating documents against an XSD.

When an XML contract includes an XSD, validate documents against the schema at the boundary before business processing, or after generating XML prior to publishing.

Example using JAXP:

~~~java
SchemaFactory schemaFactory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);

schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

Schema schema = schemaFactory.newSchema(xsdSource);

Validator validator = schema.newValidator();
validator.validate(new StreamSource(new StringReader(xml)));
~~~

XSD can validate:

- Root element and namespace.
- Required elements/attributes.
- Sequence element ordering.
- Lexical data types.
- Min/max occurrences.
- Enumerations and patterns.
- Schema nillable/default/fixed rules.

XSD does not replace business validation. For example, a currency code may match the pattern yet be unsupported in a specific business context.

When loading external XSDs, restrict external schema access and import/include sources. Never allow validators to fetch arbitrary network schemas unless explicitly permitted by policy.

## 22. XML Security: DTDs and External Entities

XML parsers can support DTDs and external entities. When processing untrusted XML, configure parsers to disable unnecessary features to reduce XXE risks and unintended resource access.

Example StAX input factory configuration:

~~~java
XMLInputFactory inputFactory = XMLInputFactory.newFactory();

inputFactory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
inputFactory.setProperty(
    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
    false
);
~~~

Then pass the configured input factory into `XmlFactory`/`XmlMapper` using the API supported by your Jackson XML version:

~~~java
XmlFactory xmlFactory = XmlFactory.builder()
    .xmlInputFactory(inputFactory)
    .build();

XmlMapper xmlMapper = new XmlMapper(xmlFactory);
~~~

Builder methods and constructor signatures can vary across release lines. If a StAX implementation lacks support for a security property, never silently ignore it and parse untrusted data; verify equivalent hardening settings or switch to a controlled implementation.

Beyond XXE, bound:

- Document size.
- Element nesting depth.
- Node/record counts.
- Text length.
- Parse time.
- Decompressed size.
- Schema import/include and external resources.

Never enable DTDs or external entities just because a legacy file asks for them without thoroughly evaluating and controlling the document source.

## 23. CSV Security and Spreadsheet Formula Injection

CSV exports are often opened in spreadsheets. A cell starting with characters such as `=`, `+`, `-`, or `@` may be interpreted by spreadsheets as a formula rather than plain text, depending on the spreadsheet application.

Example user-supplied data:

~~~csv
customer_name,note
An Nguyen,=HYPERLINK("https://example.invalid","open")
~~~

If exporting untrusted data for spreadsheets, enforce an anti-formula-injection policy. You can prefix/escape risky values per consumer conventions, though this alters representation and must be applied intentionally to spreadsheet exports.

Never alter machine-to-machine CSV data if the contract demands verbatim values. Separate spreadsheet-targeted exports from system protocol CSVs.

Always properly quote/escape delimiters, quotes, and newlines. Never concatenate strings to generate CSV, as that breaks structure or introduces injection bugs.

## 24. Streaming with XML

`XmlMapper` can read from an `InputStream`:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    OrderXml order = xmlMapper.readValue(input, OrderXml.class);
}
~~~

Writing to an `OutputStream`:

~~~java
try (OutputStream output = Files.newOutputStream(path)) {
    xmlMapper.writeValue(output, order);
}
~~~

However, `readValue(InputStream, LargeDocument.class)` still builds the entire target object graph. If XML contains millions of records and you only need per-record processing, use StAX streaming or appropriate parser APIs instead of binding the whole document.

Jackson XML builds on StAX at the parser/generator layer. You can create an `XMLStreamReader` from `XMLInputFactory` and use `XmlMapper` to read individual subtrees/elements as needed; check exact APIs against your module version and test carefully because cursor positioning after binding is critical.

For tight memory control, stream XML record-by-record via StAX, validate at the boundary, and map each record into a DTO. Never retain all records in a `List` when streaming.

## 25. Streaming with CSV

`CsvMapper` supports sequential reading via `MappingIterator` and sequential writing via `SequenceWriter`. This is usually the simplest option for large tables.

~~~text
CSV file
   |
   v
CsvMapper + CsvSchema
   |
   v
MappingIterator<RowDto>
   |
   +--> validate row
   |
   +--> process row
   |
   +--> record error
~~~

Reading record-by-record:

~~~java
try (MappingIterator<OrderCsvRow> rows = csvMapper
        .readerFor(OrderCsvRow.class)
        .with(CsvSchema.emptySchema().withHeader())
        .readValues(input)) {

    while (rows.hasNextValue()) {
        OrderCsvRow row = rows.nextValue();
        process(row);
    }
}
~~~

Writing record-by-record:

~~~java
try (SequenceWriter rows = csvMapper
        .writer(schema)
        .writeValues(output)) {

    for (OrderCsvRow row : source) {
        rows.write(row);
    }
}
~~~

Streaming avoids holding the whole table in memory, though the application must still control error counts, batch sizes, and source resources.

## 26. Spring Integration for CSV and XML

Spring MVC has a dedicated XML converter in the Jackson ecosystem, such as `MappingJackson2XmlHttpMessageConverter` on Jackson 2 stacks. The converter must be registered and configured with an appropriate `XmlMapper`.

CSV is typically not auto-supported like JSON across all Spring Boot setups. You can write a custom converter or handle file import/export at the service boundary using `CsvMapper`.

XML converter example:

~~~java
@Bean
MappingJackson2XmlHttpMessageConverter xmlConverter(
        XmlMapper xmlMapper) {
    return new MappingJackson2XmlHttpMessageConverter(xmlMapper);
}
~~~

Exact APIs and packages vary across Spring Framework/Spring Boot major versions. Verify registered converters, `Content-Type`, and `Accept` negotiation.

Common media types:

| Format | Common `Content-Type` |
|---|---|
| CSV | `text/csv; charset=UTF-8` |
| XML | `application/xml` |

Never send CSV bytes under `Content-Type: application/json` or XML text under a non-contracted `Content-Type`. If an endpoint supports multiple representations, client and server must agree on `Accept`/`Content-Type`, status codes, and errors for unsupported formats.

## 27. Testing CSV Contracts

Keep independent CSV fixtures in test resources:

~~~csv
order_id,customer_name,total,currency
ORD-100,"An Nguyen",125.50,VND
ORD-101,"Binh, Tran",90.00,VND
~~~

Read test:

~~~java
@Test
void readsCsvFixtureWithQuotedDelimiter() throws Exception {
    CsvSchema schema = CsvSchema.emptySchema().withHeader();

    List<OrderCsvRow> rows;
    try (MappingIterator<OrderCsvRow> iterator = csvMapper
            .readerFor(OrderCsvRow.class)
            .with(schema)
            .readValues(fixtureInput)) {

        rows = iterator.readAll();
    }

    assertEquals(2, rows.size());
    assertEquals("Binh, Tran", rows.get(1).customerName());
    assertEquals(new BigDecimal("90.00"), rows.get(1).total());
}
~~~

Write tests should compare output against fixtures or re-parse with an independent schema:

~~~java
String csv = csvMapper.writer(schema).writeValueAsString(row);
~~~

Never only assert round-trips with the same mapper. Producer and consumer could consistently misinterpret headers or null semantics in the exact same way.

Cases to test:

- Exact header names and ordering.
- Missing or extra columns.
- Duplicate headers.
- Fields containing delimiters, quotes, or newlines.
- Unicode and UTF-8.
- Empty strings, null sentinels, and missing values.
- Blank lines and truncated rows.
- Date/time, decimals, and booleans.
- Oversized fields or wrong column counts.
- Formula injection if exporting for spreadsheets.

## 28. Testing XML Contracts

Keep independent XML fixtures:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<order xmlns="urn:example:orders" id="ORD-100">
    <customer>An Nguyen</customer>
    <lines>
        <line>
            <sku>SKU-1</sku>
            <quantity>2</quantity>
        </line>
    </lines>
</order>
~~~

Read test:

~~~java
@Test
void readsXmlFixtureWithNamespaceAndWrappedCollection() throws Exception {
    OrderXml order = xmlMapper.readValue(xmlFixture, OrderXml.class);

    assertEquals("ORD-100", order.getId());
    assertEquals("An Nguyen", order.getCustomer());
    assertEquals(1, order.getLines().size());
    assertEquals("SKU-1", order.getLines().get(0).getSku());
}
~~~

Write tests:

- Parse output XML with an XML parser.
- Assert root local name and namespace URI.
- Assert attributes and child elements.
- Assert wrapper and item elements.
- Assert element order when XSD requires it.
- Validate output against XSD if the contract includes a schema.
- Avoid coupling to prefixes or indentation unless contracted.

Additional tests:

- Missing, empty, and `xsi:nil` elements.
- Unknown elements/attributes.
- Wrong namespace URI.
- Malformed or truncated XML.
- DTD/external entity rejection.
- Text containing escapable characters.
- Unicode.
- Lexical date/time and decimal formats.
- Empty collections and multi-element collections.

## 29. Independent Bidirectional Testing

A round-trip:

~~~java
T source = sample();
String document = mapper.writeValueAsString(source);
T restored = mapper.readValue(document, targetType);
assertEquals(source, restored);
~~~

only proves that the same configuration's serializer and deserializer understand each other. It does not prove documents conform to partner specs or published XSDs.

Maintain:

1. Fixtures supplied by consumers/partners or contract reviews to test reading.
2. Independent expected documents to test writing.
3. Schema validation if XSD exists.
4. Error tests and compatibility tests against older document versions.
5. Integration tests through real HTTP/file/message boundaries.

For CSV, fixtures must pin headers, delimiters, quotes, line endings, and null representations. For XML, fixtures must pin namespaces, root, attributes/elements, and collection wrappers.

## 30. Version Management and Schema Evolution

Both CSV and XML require versioning. Never assume adding fields is always backward compatible.

Version via:

- Filenames or transport metadata.
- Separate CSV header/schema version.
- Version attributes or elements in XML.
- Endpoint/media type versioning.
- Outer message envelopes wrapping documents.

When modifying contracts, classify changes:

| Change | CSV | XML |
|---|---|---|
| Adding optional field | Can break positional consumers | Can break XSD sequence or strict consumers |
| Renaming field | Changes header | Changes element/attribute name |
| Changing type | Changes lexical value | Changes text/type/schema |
| Changing null semantics | Empty cells/sentinels change | Empty/nil/missing change |
| Changing order | Can break position-based readers | Can break XSD sequence |
| Changing namespace | Not applicable | Changes element identity |

Retain fixtures from old versions and test that newer consumers read them if backward compatibility is required. Never drop columns or elements until knowing which consumers still depend on them.

## 31. Common Mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Splitting CSV on commas | Fails to handle quotes/newlines | Use `CsvMapper`/`CsvSchema` |
| Using `schemaFor()` for public contracts | Schema depends on model introspection | Define explicit schemas and fixtures |
| Reordered headers corrupt data | Consumer maps by column position | Map by header or lock contract order |
| Empty cells unexpectedly treated as null | CSV lacks standardized null | Define sentinels and test |
| Nested DTO lacks stable CSV representation | CSV is a flat table | Use flat row DTOs and explicit flattening |
| Decimals/dates depend on locale | Unspecified lexical formats | Lock decimal/date/time formats |
| CSV export vulnerable to formula injection | Untrusted cells executed by spreadsheets | Escape policy for spreadsheet exports |
| Wrong XML root name | Root not explicitly declared | `@JacksonXmlRootElement` |
| List gets unexpected wrapper | Relied on default collection wrapping | Explicit `@JacksonXmlElementWrapper` |
| Attribute becomes element | Missing `isAttribute=true` | Declare XML property role |
| Hardcoded assertions on namespace prefix | Confused prefix with namespace identity | Assert URI and local name |
| Wrong XML output order | Property order undefined | `@JsonPropertyOrder` when schema requires |
| Mixed content dropped | Forcing complex XML into POJOs | Use StAX/DOM or XML-specific models |
| XSD left unvalidated | Confused databind with schema validation | Validate separately with `Validator` |
| XML parser allows external entities | Missing StAX hardening | Disable DTDs/external entities |
| Round-trip passes yet partner fails | Both sides share wrong assumptions | Independent fixtures and schema validation |
| Reading huge files into a `List` | Materializing all records | `MappingIterator` or StAX streaming |

## 32. Workflow for Building CSV/XML Contracts

1. Identify consumers and exchange purposes.
2. Choose CSV for flat tables or XML for element/namespace trees as needed.
3. Define wire contracts independent of Java DTOs.
4. Lock down encoding, media types, and versions.
5. For CSV, lock headers, column order, delimiters, quotes, line endings, and null sentinels.
6. For XML, lock root, namespace URIs, attributes/elements, wrappers, ordering, and XSD.
7. Build dedicated DTO adapters for each format.
8. Use explicit `CsvMapper`/`CsvSchema` or `XmlMapper`/XML annotations.
9. Configure hardened parsers and size limits.
10. Define validation, unknown-field, and error policies.
11. Use `MappingIterator`/`SequenceWriter` or StAX for large data.
12. Write independent fixtures for both reading and writing.
13. Test schema evolution and older document versions.
14. Test via real HTTP, file, or message adapters.
15. Store contracts, fixtures, and versions alongside releases.

## 33. Principles to Keep

- CSV and XML are distinct data models; never force one shared mapping onto both.
- Use `jackson-dataformat-csv` with `CsvMapper` and `CsvSchema`.
- Use `jackson-dataformat-xml` with `XmlMapper` and XML annotations.
- Align dataformat modules with Jackson core/databind via BOM or constraints.
- Define CSV headers, column order, delimiters, quotes, and null semantics explicitly.
- Use flat row DTOs for CSV; flatten nested objects with intentional adapters.
- Never split CSV manually with `String.split()`.
- Specify fixed wire formats for dates/times, decimals, booleans, and identifiers.
- Enforce separate formula-injection policies for spreadsheet-targeted CSV exports.
- Define XML roots, namespace URIs, attributes/elements, and collection wrappers.
- Use namespace URIs as identity, never depending on prefixes.
- Use XSD validation when contracts require XML schemas.
- Do not assume `XmlMapper` preserves comments, mixed content, or the full XML infoset.
- Disable DTDs/external entities when processing untrusted XML.
- Distinguish `readValue(InputStream, DTO)` from record-by-record processing; use `MappingIterator` or StAX when streaming.
- Test independent bidirectional fixtures, schema validation, and compatibility.

Reading and writing CSV and XML with their dedicated modules lets Jackson reuse databind while respecting each format's characteristics. `CsvMapper` needs an explicit `CsvSchema` to keep columns and text rules stable; `XmlMapper` needs explicit annotations and namespaces to produce exact element/attribute trees. When contracts are defined independently of DTOs, backed by real fixtures, validation, and security policies, producers and consumers can exchange data reliably even as internal Java models evolve.
