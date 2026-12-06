# Testing Re-Importability and Interoperability with External Tools

A YAML or CSV file written by Jackson is not guaranteed to work in another system. A file might read back fine using the same mapper that wrote it yet fail in Python, pandas, Excel, LibreOffice, an ETL tool, or a partner's parser. Causes usually lie in details that isolated serialization tests do not check: CSV headers, column order, YAML scalar types, null and empty strings, delimiters, quoting, encoding, date/time formatting, numeric precision, and unknown-field rules.

Therefore, testing YAML/CSV must treat **re-importability and interoperability with external consumers as part of the data contract**. Round-trip tests catch cases where Jackson cannot read its own output; interoperability tests verify that external tools interpret the file with the same meaning; compatibility tests ensure model or library changes do not silently break previously published files.

This lesson explains how to build those tests with Jackson YAML and CSV, how to verify values without depending on unstable textual formatting, how to create realistic fixtures for external tools, and common edge cases that are often missed.

## 1. What does a round-trip test verify?

A basic round-trip has two steps:

1. Serialize a Java object into YAML or CSV.
2. Deserialize the written content back into the Java type.

~~~text
Java object
    |
    | Jackson serialize
    v
YAML / CSV bytes
    |
    | Jackson deserialize
    v
Restored Java object
    |
    | Compare semantic values
    v
Assertions
~~~

Example:

~~~java
String yaml = yamlMapper.writeValueAsString(original);
User restored = yamlMapper.readValue(yaml, User.class);

assertEquals(original.getId(), restored.getId());
assertEquals(original.getName(), restored.getName());
~~~

Round-trip tests can uncover:

- Properties omitted from output.
- Written field names not matching names expected by the reader.
- Incorrectly converted numbers or dates/times.
- Enums that fail to deserialize.
- Null and empty values getting confused.
- CSV schemas omitting or swapping columns.
- Collections/maps represented in ways the consumer cannot parse.
- Mismatched serialization and deserialization configurations.

However, a round-trip only proves that one mapper can read its own output under the same configuration. It does not prove the output follows CSV dialects or YAML semantics used by external tools.

## 2. Distinguishing round-trip, interoperability, and compatibility

These three test types have different objectives:

| Test type | Question to answer | Example |
|---|---|---|
| Round-trip | Can Jackson read back the data Jackson just wrote? | Object → CSV → Object |
| Interoperability | Do other tools understand the file with the right meaning? | Jackson CSV → pandas DataFrame |
| Compatibility | Are older files and newer models still compatible? | Previous version fixture → current DTO |

A solid test suite should cover all three when YAML/CSV crosses system boundaries.

### 2.1. Why round-trip tests can create a false sense of security

Suppose producer and consumer share a CSV schema whose column order violates the external contract. Jackson writes with that schema and Jackson reads back with that exact schema; the test passes. Yet a partner using header names or the published column order misreads the data.

Similarly, YAML can be read back by Jackson while another YAML library interprets scalars such as `yes`, `no`, `on`, and `off` differently. An internal round-trip test will not detect that discrepancy.

Thus, verify output with at least one independent consumer when files are exchanged outside the application.

## 3. Building stable test fixtures

A fixture is a sample YAML/CSV file stored with tests to represent a published contract.

A good fixture should:

- Use realistic data without containing real secrets or personal information.
- Cover normal values and edge cases.
- Have a clearly defined encoding, typically UTF-8.
- Document line-ending and CSV header rules if part of the contract.
- Have a purposeful name, such as `payments-v1.csv` or `user-config-v2.yaml`.
- Be loaded from classpath or test resources instead of being rebuilt solely as inline strings in every test.
- Have clear provenance and version if produced by an external system.

Example directory structure:

~~~text
src/test/resources/
  fixtures/
    yaml/
      user-config-v1.yaml
      user-config-null-values.yaml
    csv/
      payments-v1.csv
      payments-empty-fields.csv
      payments-quoted-fields.csv
~~~

Fixtures help verify files already existing in production. When models or Jackson are upgraded, tests catch regressions if the application can no longer read older formats.

### 3.1. Fixtures are contracts, not arbitrary snapshots

Do not update a fixture merely to make a test pass after changing a serializer. Before changing a fixture, determine whether the change is:

- An implementation bug fix that preserves the contract.
- An intentional contract change.
- A formatting change that leaves semantic values unchanged.
- A change that breaks backward compatibility with older consumers.

If the contract changes, apply versioning and a migration plan instead of overwriting old fixture files.

## 4. Testing YAML round-trips with Jackson

Jackson YAML resides in the `jackson-dataformat-yaml` module. A mapper can be created with YAMLFactory:

~~~java
ObjectMapper yamlMapper = new ObjectMapper(new YAMLFactory());
~~~

If models use `java.time` types, register JavaTimeModule as with Jackson Databind:

~~~java
ObjectMapper yamlMapper = JsonMapper.builder(new YAMLFactory())
        .addModule(new JavaTimeModule())
        .build();
~~~

Depending on the Jackson version, builder overloads may differ; you can use `new ObjectMapper(new YAMLFactory())` and register modules before using the mapper.

DTO:

~~~java
public class UserConfig {
    private String id;
    private String displayName;
    private boolean enabled;
    private List<String> roles;

    public UserConfig() {
    }

    public UserConfig(
            String id,
            String displayName,
            boolean enabled,
            List<String> roles
    ) {
        this.id = id;
        this.displayName = displayName;
        this.enabled = enabled;
        this.roles = roles;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public boolean isEnabled() {
        return enabled;
    }

    public void setEnabled(boolean enabled) {
        this.enabled = enabled;
    }

    public List<String> getRoles() {
        return roles;
    }

    public void setRoles(List<String> roles) {
        this.roles = roles;
    }
}
~~~

Test:

~~~java
@Test
void shouldRoundTripYaml() throws Exception {
    ObjectMapper mapper = new ObjectMapper(new YAMLFactory());

    UserConfig original = new UserConfig(
            "U-100",
            "An",
            true,
            List.of("reader", "operator")
    );

    String yaml = mapper.writeValueAsString(original);
    UserConfig restored = mapper.readValue(yaml, UserConfig.class);

    assertEquals(original.getId(), restored.getId());
    assertEquals(original.getDisplayName(), restored.getDisplayName());
    assertEquals(original.isEnabled(), restored.isEnabled());
    assertEquals(original.getRoles(), restored.getRoles());
}
~~~

The test compares values after parsing. It does not require YAML output to match an exact indentation, quote style, or property layout like a rigid string snapshot, unless those details are part of a published contract.

## 5. Testing YAML with external fixtures

A YAML fixture may come from Python, a configuration tool, or an operator. Read the fixture using the current mapper:

~~~java
@Test
void shouldReadExternalYamlFixture() throws Exception {
    ObjectMapper mapper = new ObjectMapper(new YAMLFactory());

    try (InputStream input = getClass()
            .getResourceAsStream("/fixtures/yaml/user-config-v1.yaml")) {

        assertNotNull(input);

        UserConfig config = mapper.readValue(input, UserConfig.class);

        assertEquals("U-100", config.getId());
        assertEquals("An", config.getDisplayName());
        assertTrue(config.isEnabled());
    }
}
~~~

This is a consumer test: Jackson must read a file generated elsewhere, not a file serialized earlier in the same test.

If a fixture was exported from an external system, store an original verbatim copy in test resources. Avoid regenerating the fixture using Jackson during test setup, because doing so stops testing differences between producers.

## 6. YAML scalars can be interpreted differently

YAML is a format with typed scalars, yet scalar recognition rules can differ by specification version and parser library.

Commonly confused values:

~~~yaml
enabled: yes
disabled: no
mode: on
version: 0012
date: 2025-01-02
code: 000123
empty: ""
nothing: null
~~~

One tool may treat `yes/no/on/off` as booleans per older YAML rules, while another treats them as strings. Values starting with 0 may be parsed as numbers or lose leading zeros. Date-like scalars may be parsed as date objects instead of strings.

If a field is an identifier, postal code, account number, or code with leading zeros, quote it explicitly:

~~~yaml
postalCode: "00123"
accountCode: "00004567"
enabledText: "yes"
releaseLabel: "2025-01-02"
~~~

If a field is truly a boolean or number, use the properly typed scalar:

~~~yaml
enabled: true
retryCount: 3
~~~

### 6.1. Testing data types after reading

Do not merely assert that the output string contains a value. Verify actual Java types and values:

~~~java
@Test
void shouldPreserveIdentifierWithLeadingZeros() throws Exception {
    String yaml = """
            accountCode: "00004567"
            """;

    AccountConfig config = mapper.readValue(yaml, AccountConfig.class);

    assertEquals("00004567", config.getAccountCode());
}
~~~

If the field is declared as String, this test ensures leading zeros are not dropped by a producer writing unquoted scalars or a consumer inferring numbers.

### 6.2. Null and empty in YAML

YAML can represent null using `null`, `~`, or certain empty scalar forms depending on context. A quoted empty string is a different value:

~~~yaml
nickname: null
description: ""
~~~

In a DTO, null and empty string can carry distinct business meanings. Keep fixtures for both and assert them separately:

~~~java
assertNull(config.getNickname());
assertEquals("", config.getDescription());
~~~

Do not assume every YAML tool preserves these semantics if fields are unquoted or if an external tool's schema applies default values.

## 7. YAML aliases, anchors, and tags

YAML supports anchors and aliases to reuse nodes:

~~~yaml
defaults: &defaults
  retries: 3
  timeoutSeconds: 10

serviceA:
  <<: *defaults
  name: alpha
~~~

Not every YAML parser or tool supports merge keys identically. Jackson YAML, SnakeYAML, and other tools can differ by version and configuration. For broadly exchanged files, consider avoiding parser-dependent features like merge keys or complex anchors.

YAML also has explicit tags. Tags can denote special types, and some libraries permit custom constructors. Do not accept arbitrary tags or object construction from untrusted YAML. Use explicit models, restrict required tags, and check parser configuration for the SnakeYAML version used by Jackson YAML.

Interoperability tests should include fixtures with anchors/aliases if allowed by the contract, or confirm the application rejects them if unsupported.

## 8. YAML and field changes over time

An older configuration file may omit new properties. When reading, Jackson leaves Java defaults or initializer values depending on object creation and binding.

Example:

~~~java
public class ServiceConfig {
    private String name;
    private int retries = 3;

    // Getter/setter
}
~~~

Old fixture:

~~~yaml
name: worker
~~~

If the `retries` property is absent, tests should confirm the intended default:

~~~java
assertEquals(3, config.getRetries());
~~~

Conversely, if a new property is mandatory, perform explicit validation after binding or use an appropriate creator/required property configuration. Do not let missing critical fields silently turn into `0`, `false`, or null.

### 8.1. Unknown YAML properties

If YAML contains a new field unknown to an older DTO, behavior depends on `FAIL_ON_UNKNOWN_PROPERTIES` and corresponding annotations/configuration.

There are three strategies:

- Strict: reject unknown fields to detect mismatched file versions.
- Tolerant: ignore unknown fields so older consumers can read a subset.
- Preserve: store unknown fields in a Map/JsonNode-like structure for round-trip or forwarding.

Tests must verify the chosen policy. If unknown-property failure is disabled, add tests proving unknown fields do not corrupt known data.

## 9. CSV requires an explicit schema

CSV does not carry rich type metadata like YAML. A file is usually just text rows and columns, so consumers need to know:

- Column names.
- Column order.
- Delimiter.
- Quote character and escaping.
- Whether a header exists.
- Encoding and line-ending rules.
- Null/empty representation.
- Data type of each column.

Jackson CSV provides CsvMapper and CsvSchema to describe structure.

Example flat model:

~~~java
public class PaymentRow {
    private String id;
    private BigDecimal amount;
    private String currency;
    private String status;

    public PaymentRow() {
    }

    // Getters and setters
}
~~~

Schema:

~~~java
CsvMapper csvMapper = new CsvMapper();

CsvSchema schema = CsvSchema.builder()
        .addColumn("id")
        .addColumn("amount")
        .addColumn("currency")
        .addColumn("status")
        .setUseHeader(true)
        .build();
~~~

Writing multiple records:

~~~java
StringWriter output = new StringWriter();
try (SequenceWriter sequence = csvMapper.writer(schema)
        .writeValues(output)) {
    sequence.writeAll(rows);
}

String csv = output.toString();
~~~

Reading by header:

~~~java
CsvSchema readSchema = CsvSchema.emptySchema().withHeader();

try (MappingIterator<PaymentRow> iterator =
        csvMapper.readerFor(PaymentRow.class)
                .with(readSchema)
                .readValues(csv)) {

    List<PaymentRow> restored = iterator.readAll();
}
~~~

With a header-enabled schema, column names in the file map to properties. If the contract mandates fixed column order, test both the header and output order.

## 10. Testing CSV round-trips

Example test:

~~~java
@Test
void shouldRoundTripCsvWithHeader() throws Exception {
    CsvMapper mapper = new CsvMapper();

    CsvSchema schema = CsvSchema.builder()
            .addColumn("id")
            .addColumn("amount")
            .addColumn("currency")
            .addColumn("status")
            .setUseHeader(true)
            .build();

    PaymentRow first = payment(
            "P-001",
            new BigDecimal("125.50"),
            "VND",
            "PAID"
    );

    PaymentRow second = payment(
            "P-002",
            new BigDecimal("80.00"),
            "USD",
            "PENDING"
    );

    StringWriter output = new StringWriter();
    try (SequenceWriter sequence = mapper.writer(schema)
            .writeValues(output)) {
        sequence.writeAll(List.of(first, second));
    }
    String csv = output.toString();

    CsvSchema readSchema = CsvSchema.emptySchema().withHeader();

    List<PaymentRow> restored;
    try (MappingIterator<PaymentRow> iterator =
            mapper.readerFor(PaymentRow.class)
                    .with(readSchema)
                    .readValues(csv)) {
        restored = iterator.readAll();
    }

    assertEquals(2, restored.size());
    assertEquals("P-001", restored.get(0).getId());
    assertEquals(0, new BigDecimal("125.50")
            .compareTo(restored.get(0).getAmount()));
    assertEquals("VND", restored.get(0).getCurrency());
    assertEquals("PAID", restored.get(0).getStatus());
}
~~~

With `BigDecimal`, use compareTo if scale is not part of the contract. If scale matters—for example, monetary amounts must always have two decimal places—assert scale separately or check output string representation.

### 10.1. Headers are part of the contract

A header like:

~~~csv
id,amount,currency,status
~~~

differs from:

~~~csv
amount,id,status,currency
~~~

If consumers map by header, order may not affect binding yet can still matter to tools reading strictly by position. If a file has no header, column order becomes mandatory.

Tests should verify the exact header written:

~~~java
String firstLine = csv.lines().findFirst().orElseThrow();

assertEquals("id,amount,currency,status", firstLine);
~~~

Use an exact assertion like this only when delimiter, line ending, and header order are locked in the contract.

## 11. CSV quoting and escaping

CSV must properly handle values containing:

- Delimiters, such as commas.
- Quote characters.
- Newline characters.
- Leading/trailing spaces.
- Unicode.
- Empty strings.

Example data:

~~~text
id=P-003
description=Transfer, urgent
note=Customer said "send today"
comment=Line one
Line two
~~~

CSV must quote fields containing delimiters, quotes, or newlines. Quotes inside a field are typically escaped by doubling:

~~~csv
id,description,note
P-003,"Transfer, urgent","Customer said ""send today"""
~~~

Do not concatenate strings with commas manually:

~~~java
String line = id + "," + description + "," + note;
~~~

That corrupts records if description contains commas or newlines. Use CsvMapper/CsvSchema so the serializer handles quoting per the chosen dialect.

### 11.1. Testing special characters

~~~java
@Test
void shouldRoundTripQuotedCsvFields() throws Exception {
    PaymentRow row = payment(
            "P-003",
            new BigDecimal("10.00"),
            "USD",
            "Transfer, urgent; note: \"send today\""
    );

    StringWriter output = new StringWriter();
    try (SequenceWriter sequence = csvMapper.writer(schema)
            .writeValues(output)) {
        sequence.write(row);
    }
    String csv = output.toString();

    List<PaymentRow> restored = readPayments(csv);

    assertEquals(
            "Transfer, urgent; note: \"send today\"",
            restored.get(0).getStatus()
    );
}
~~~

This example uses the status field to illustrate text with commas and quotes; in a real model, place it in an appropriate description column. The key is round-trip testing the exact value with special characters, rather than only asserting that quotes appear in output.

### 11.2. Newlines inside a CSV field

CSV allows fields with newlines if properly quoted. Therefore, physical line count in a file does not necessarily equal record count. Do not count records by calling split("\\n") or reading lines of text and treating each line as a CSV row.

Use a quote-aware CSV parser to read records. If the application needs streaming, use MappingIterator or an equivalent parser instead of splitting strings on newlines.

## 12. Null and empty in CSV

CSV has no universal standard null type. A blank cell can mean:

- A null value.
- An empty string.
- No data.
- Value not yet provided.
- Value to keep as default.

Two representations:

~~~csv
id,note
P-001,
P-002,""
~~~

may be interpreted differently by different tools. Some parsers treat both as empty strings; some pipelines treat unquoted blanks as null or missing.

If distinguishing null from empty is necessary, define an explicit convention, for example:

- Use an escaped sentinel and guarantee it does not collide with valid values.
- Add a separate null-status column.
- Use a format with clearer null semantics such as YAML/JSON when the contract must preserve the distinction.
- Specify that empty always equals null or always equals empty string, and test it.

Do not rely on the default behavior of a spreadsheet or ETL tool to infer null semantics for the whole system.

## 13. CSV and data types

CSV typically reads every cell as text before the application converts to target types. This creates points that need testing.

### 13.1. Large integers

Some spreadsheet tools automatically convert long digit strings into scientific notation or round precision. If a column is an identifier, treat it as a string, not a number.

Example:

~~~csv
accountCode
000012345678901234
~~~

If consumers auto-infer numeric types, leading zeros can be stripped and digits altered. For IDs, postal codes, account numbers, and product codes, declare the column as text in external tool import processes.

### 13.2. Decimals and decimal separators

Some environments use a dot as the decimal separator, while others use a comma. Comma-delimited CSV can conflict with locales using commas for decimals.

Specify:

- Is the decimal separator always a dot, or locale-dependent?
- Are grouping separators present?
- How are negative numbers represented?
- Are trailing zeros preserved?
- Do consumers auto-parse using machine locale?

For machine-to-machine exchange files, using canonical representation without grouping separators improves compatibility. Check decimals with BigDecimal rather than double to avoid binary rounding errors.

### 13.3. Dates and times

CSV has no date/time type. A temporal column requires an agreed format, typically ISO-8601:

~~~csv
id,createdAt
P-001,2025-01-02T10:15:30Z
~~~

If only a local date/time without timezone is present, define the timezone or semantics explicitly. Never let consumers guess the timezone based on the machine opening the file.

For java.time types, register JavaTimeModule when needed and configure a uniform format. Interoperability tests should read fixtures exported by external tools to verify accepted formats.

## 14. CSV column order and header evolution

Adding a new property to a DTO does not necessarily change the CSV schema as expected. With an explicit CsvSchema, only declared columns are written.

This can be an advantage because the wire format does not silently shift when Java fields are added. However, it also means new fields will not appear unless the schema is updated.

Manage schemas as versioned contracts:

~~~text
payments-v1.csv
id,amount,currency,status

payments-v2.csv
id,amount,currency,status,channel
~~~

When an old consumer reads a new file:

- If header-enabled and unknown columns are ignored, it can continue reading a subset.
- If strict on unknown columns, it should reject and request the matching version.
- Without headers, inserting a column mid-file shifts all subsequent columns.

Do not change column order in headerless files without incrementing the version.

## 15. CSV with nested objects or collections

CSV is a two-dimensional table and does not directly represent object graphs like YAML/JSON. When a DTO has nested objects:

~~~java
public class Customer {
    private String id;
    private String name;
}

public class Order {
    private String id;
    private Customer customer;
    private List<OrderLine> lines;
}
~~~

choose a convention:

1. Flatten into columns like `customerId`, `customerName`.
2. For one order with multiple lines, emit one row per line, repeating order-level columns.
3. Split into multiple CSV files with linking keys.
4. Pack nested values into a JSON string in one column if consumers support it and the contract allows.

Do not assume CsvMapper automatically converts nested graphs into a relational schema suited for every tool. Design dedicated export DTOs for CSV rather than serializing complex persistence entities directly.

### 15.1. One row per record or one row per child?

Consider an order with multiple lines. A table might look like:

~~~csv
orderId,customerId,lineSku,quantity
ORD-1,CUS-1,SKU-1,2
ORD-1,CUS-1,SKU-2,1
~~~

Consumers interpret each row as an order line, with order/customer repeated on each row. Document the table's grain: whether a row represents an order, an order line, a customer, or an event.

Without defining grain, consumers may double-count orders or sum amounts multiple times.

## 16. Interoperating with Python and pandas

pandas is a common consumer of CSV. Example of reading a file:

~~~python
import pandas as pd

df = pd.read_csv(
    "payments.csv",
    dtype={
        "id": "string",
        "currency": "string",
        "status": "string"
    }
)
~~~

Specifying explicit dtypes keeps identifiers as strings. Letting pandas auto-infer types can turn columns into numbers or other types based on sample rows.

When writing back:

~~~python
df.to_csv(
    "payments-export.csv",
    index=False,
    encoding="utf-8"
)
~~~

`index=False` avoids adding an index column outside the original schema. Encoding must be aligned with the consumer. If pandas writes its default index, Jackson may encounter an unexpected extra column.

### 16.1. Two-way testing between Jackson and pandas

An interoperability test workflow can look like:

~~~text
Java fixture objects
       |
       v
Jackson CsvMapper writes payments.csv
       |
       v
Python pandas reads payments.csv
       |
       v
Assertions on columns, dtypes and values
       |
       v
pandas writes payments-export.csv
       |
       v
Jackson CsvMapper reads payments-export.csv
       |
       v
Assertions on restored DTOs
~~~

Python tests should verify:

- Column names and order.
- Row count.
- Dtypes of IDs and decimals.
- Null/empty behavior.
- Values with commas, quotes, and Unicode.
- Absence of extra index columns.

Java tests should read files exported by pandas using the same schema contract. If the build environment lacks Python/pandas, run interoperability tests in a separate pipeline or use fixtures produced by a pinned pandas version.

### 16.2. CSV is not a spreadsheet workbook

A .csv file does not store cell types, number formats, formulas, column widths, or styles like .xlsx. Excel may infer types when opening CSV, yet displaying properly on one machine does not prove the bytes in the file preserved exact values.

If consumers need column types, formulas, or display formatting, consider XLSX instead of CSV.

## 17. Interoperating with Excel and LibreOffice

Spreadsheets commonly exhibit automatic behaviors:

- Recognizing dates by locale.
- Converting codes with leading zeros into numbers.
- Rounding long numbers.
- Interpreting decimals via locale separators.
- Auto-detecting different delimiters.
- Adding or altering quotes/line endings upon saving.
- Automatically creating hyperlinks or formulas from content.

If a user opens and performs Save As CSV, the file may change encoding, delimiter, or data types compared to the original file.

For files exchanged with spreadsheet users:

- Provide import instructions specifying encoding, delimiter, and dtype.
- Do not rely on double-clicking for auto-detection.
- Keep IDs and codes as text.
- Define locale and decimal format clearly.
- Test files saved back from supported spreadsheet versions.

### 17.1. CSV formula injection

If untrusted data is exported to CSV and opened in a spreadsheet, cells starting with characters like `=`, `+`, `-`, or `@` may be interpreted as formulas depending on the tool and configuration.

Example user-submitted value:

~~~csv
name
=HYPERLINK("https://example.invalid","open")
~~~

When opened in a spreadsheet, the cell may be evaluated as a formula rather than text. This is the CSV formula injection risk.

If CSV is meant to be opened in spreadsheets, enforce a safe export policy for untrusted text. Some systems prepend an apostrophe or transform values under specific rules, though handling varies by spreadsheet and can alter data upon re-import. Distinguish:

- Machine-to-machine CSV must preserve raw data intact.
- Human-opened spreadsheet CSV must mitigate formula execution risk.

Provide two separate export profiles rather than silently altering all CSVs.

## 18. Encoding, BOM, and line endings

A file with valid content can still be misread by external tools due to encoding or line endings.

### 18.1. UTF-8

Lock UTF-8 in the contract and read/write files with an explicit charset:

~~~java
try (Writer writer = Files.newBufferedWriter(
        path,
        StandardCharsets.UTF_8
); SequenceWriter sequence = csvMapper.writer(schema).writeValues(writer)) {
    sequence.writeAll(rows);
}
~~~

When reading:

~~~java
try (Reader reader = Files.newBufferedReader(
        path,
        StandardCharsets.UTF_8
)) {
    List<PaymentRow> rows = readRows(reader);
}
~~~

Do not use the machine's default charset. The same file can decode differently between Windows, Linux, or containers.

### 18.2. UTF-8 BOM

Some spreadsheet tools export UTF-8 CSV with a BOM to aid encoding detection. Some parsers treat the BOM as the first character of the header, turning the first column name into `﻿id` instead of `id`.

If compatibility with BOM-emitting tools is needed, test explicitly. Handle the BOM at the byte/reader boundary before passing content into CsvMapper. Do not unconditionally strip BOM characters mid-file or modify all string fields.

### 18.3. LF and CRLF

Tools may write LF or CRLF. CSV parsers should handle line endings per supported dialect. If the contract mandates CRLF, inspect output bytes; if consumers accept both, test both fixtures.

Do not use `String.split("\\n")` to count records because quoted fields can contain valid newlines.

## 19. Testing CSV schemas with and without headers

With a header, column names map to properties:

~~~csv
id,amount,currency,status
P-001,125.50,VND,PAID
~~~

Use:

~~~java
CsvSchema schema = CsvSchema.emptySchema().withHeader();
~~~

If the file has no header:

~~~csv
P-001,125.50,VND,PAID
P-002,80.00,USD,PENDING
~~~

the consumer must use a schema with fixed column order:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("id")
        .addColumn("amount")
        .addColumn("currency")
        .addColumn("status")
        .build();
~~~

Tests must guarantee producer and consumer use the same column order. For headerless files, there is no reliable way to infer columns solely from data when values are text or share similar formats.

### 19.1. Duplicate or missing headers

Headers can become corrupted through spreadsheet edits, for example:

~~~csv
id,amount,amount,status
~~~

Or missing columns:

~~~csv
id,amount,status
~~~

Decide how strict the consumer should be. If the schema requires currency, tests must confirm missing columns are rejected or defaulted per published policy. Do not let null/default values appear without validation.

## 20. Testing real files instead of only in-memory strings

Some bugs surface only when writing and reading bytes:

- Unexpected encoding.
- BOM at start of file.
- Differing line endings.
- Truncated files.
- Writer not flushed/closed.
- Incorrect path or permissions.
- Consumer reading a file before producer finishes.

File test:

~~~java
@Test
void shouldWriteAndReadCsvFileAsUtf8() throws Exception {
    Path file = tempDir.resolve("payments.csv");

    CsvMapper mapper = new CsvMapper();

    CsvSchema schema = CsvSchema.builder()
            .addColumn("id")
            .addColumn("amount")
            .addColumn("currency")
            .setUseHeader(true)
            .build();

    List<PaymentRow> payments = List.of(
            payment("P-001", new BigDecimal("125.50"), "VND", "PAID")
    );

    try (Writer writer = Files.newBufferedWriter(
            file,
            StandardCharsets.UTF_8
    ); SequenceWriter sequence = mapper.writer(schema).writeValues(writer)) {
        sequence.writeAll(payments);
    }

    try (Reader reader = Files.newBufferedReader(
            file,
            StandardCharsets.UTF_8
    )) {
        CsvSchema readSchema = CsvSchema.emptySchema().withHeader();

        List<PaymentRow> restored;
        try (MappingIterator<PaymentRow> iterator =
                mapper.readerFor(PaymentRow.class)
                        .with(readSchema)
                        .readValues(reader)) {
            restored = iterator.readAll();
        }

        assertEquals(1, restored.size());
        assertEquals("P-001", restored.get(0).getId());
    }
}
~~~

This test verifies the file was closed and read back from the filesystem. It still does not replace interoperability testing with external consumers.

## 21. Compatibility testing when changing Jackson or DTOs

Upgrading Jackson, SnakeYAML, Woodstox, or the CSV module can alter parsing/generation details. Changing DTOs can also affect property names, defaults, enums, and schemas.

Maintain versioned fixtures:

~~~text
fixtures/
  yaml/
    config-v1.yaml
    config-v2.yaml
  csv/
    payments-v1.csv
    payments-v2.csv
~~~

Tests should confirm:

- Current DTOs read older file versions per compatibility policy.
- Current serializers emit the published version format.
- Older consumers can read subsets if the contract requires backward compatibility.
- New enums or unknown values have explicit behavior.
- New fields have valid defaults or are marked required.
- New columns appear in the right position and header.
- No properties disappear accidentally after refactoring.

If format changes are incompatible, bump the contract version and provide a migration/converter. Do not use snapshot tests to hide breaking changes.

## 22. Testing property order and textual output

In YAML, property order should generally not carry semantic meaning unless an external consumer specifically requires it. YAML mappings fundamentally should not be used as business-ordered sequences. If output order matters for reviews or legacy tools, configure and test separately.

In CSV, column order has direct meaning when files lack headers and typically remains part of the agreement even with headers. Test header order and row order if consumers depend on them.

Do not snapshot-compare entire YAML text if indentation, quote style, or line endings are not contractual. Instead:

- Parse YAML output into DTOs or trees and compare values.
- Assert specific textual details that genuinely matter separately.
- For CSV, verify headers, delimiters, quoting, record count, and parsed values.
- Keep byte fixtures when testing encoding/BOM/line endings.

## 23. Testing unknown fields and forward compatibility

When a producer adds a new field, older consumers can:

- Reject the file.
- Ignore the field.
- Preserve the unknown field.
- Read a subset and continue.

Each choice involves trade-offs.

Example YAML with a new field:

~~~yaml
id: U-100
name: An
newPreference:
  theme: dark
~~~

Example CSV with a new column:

~~~csv
id,name,newPreference
U-100,An,dark
~~~

For headered CSV, consumers can map known columns and ignore unknown columns depending on schema/configuration. For headerless files, inserting a column shifts subsequent column positions. Hence, headers ease evolution yet do not solve all compatibility issues.

Tests must use the exact unknown-field configuration used in production. Do not enable tolerant mode merely to make tests pass if the contract mandates strict schemas.

## 24. Separating export models from persistence models

A database entity can contain lazy relationships, internal fields, audit metadata, or complex object graphs. Serializing entities directly to YAML/CSV can produce unstable outputs and leak unintended fields.

Create explicit export DTOs:

~~~java
public class PaymentExportRow {
    private String paymentId;
    private String accountCode;
    private BigDecimal amount;
    private String currency;
    private String createdAt;
}
~~~

An export DTO specifies:

- Column names and order.
- Date/time formats.
- Decimal rules.
- Null representation.
- Fields permitted to be shared with partners.
- File version.

When external schemas change, only the export DTO and mapping need adjustment, without forcing changes to persistence models.

## 25. YAML and CSV test matrix

A practical matrix may include:

| Group | YAML | CSV |
|---|---|---|
| Round-trip | Object → YAML → Object | Rows → CSV → Rows |
| External fixture | Files from Python/config tools | Files from pandas/Excel/ETL |
| Encoding | UTF-8, BOM if supported | UTF-8, BOM, CRLF/LF |
| Scalar/type | Booleans, numbers, date-like strings | Decimals, integers, text IDs |
| Null/empty | null, empty string, missing | Blank cells, quoted empty, sentinels |
| Special characters | Unicode, quotes, colons, multiline scalars | Delimiters, quotes, newlines, Unicode |
| Schema evolution | New/missing/unknown fields | New headers, missing columns, reordering |
| Security | Tags, aliases, parser limits for untrusted input | Formula injection, oversized fields |
| Compatibility | Older version fixtures | Older CSV versions |
| External consumer | Independent YAML parser | pandas, spreadsheets, or ETL tools |

Not every project must test every row. Select tests based on actual consumers and data risks.

## 26. Common mistakes

**Testing only Jackson reading back its own output.** This does not prove external tools share the same semantics. Maintain independent fixtures or interoperability tests.

**Comparing YAML using exact string equality.** Quote style, indentation, or property order can change while data remains equivalent. Parse and compare values unless textual formatting is contractual.

**Letting spreadsheets auto-infer IDs as numbers.** Leading zeros or long digits can be lost. Specify text dtype on import.

**Failing to lock CSV headers and column order.** Consumers may read the wrong fields or fail to map columns to properties.

**Splitting CSV manually by newline or comma.** Quoted fields can contain delimiters and newlines. Use a CSV parser.

**Assuming blank cells are always null.** CSV has no universal null semantics. Define a convention and test it.

**Not testing decimals/locales.** Commas and dots can be interpreted differently across environments.

**Not testing BOM and line endings.** Leading headers can pick up a BOM; some consumers are sensitive to CRLF/LF.

**Writing nested objects directly to CSV without defined grain.** Flatten, split tables, or use a JSON column per contract.

**Reusing the same persistence DTO for all exports.** Internal fields or lazy relationships can leak into output. Use export DTOs.

**Updating old fixtures after every change without review.** This can hide breaking changes. Keep versioned fixtures and verify migrations.

**Ignoring formula injection.** CSV opened in spreadsheets can evaluate untrusted text as formulas.

## 27. Workflow for implementing re-importability testing

When building YAML/CSV exchanges:

1. Identify consumers: internal Jackson, Python/pandas, spreadsheets, ETL, or partner systems.
2. Lock format contracts: encoding, line endings, headers, column order, nulls, dates, decimals, and schema versions.
3. Create dedicated export DTOs/schemas; do not arbitrarily serialize persistence entities.
4. Write round-trip tests for YAML/CSV.
5. Obtain fixtures from external consumers/producers and test reading them.
6. If Jackson-generated files go to external tools, test that tool reading real fixtures.
7. If external tools rewrite files, test Jackson reading those tool-exported files.
8. Verify special characters, null/empty, leading zeros, decimals, and dates/times.
9. Retain older version fixtures to test compatibility.
10. Inspect actual bytes: UTF-8, BOM, CRLF/LF, and properly closed files.
11. Run tests against supported Jackson and external tool versions.
12. Update fixtures or schema versions only when contract changes are approved.

## 28. Conclusion

YAML/CSV testing must go beyond calling serialize and deserialize with the same mapper. Round-trip tests confirm Jackson preserves values in both directions; fixture tests verify the application can read existing files; interoperability tests confirm external tools interpret headers, scalars, encoding, nulls, dates, decimals, and quoting under the same contract; compatibility tests protect legacy files when models or libraries evolve.

With YAML, watch how parsers resolve scalars, nulls, anchors, aliases, and tags. With CSV, lock column schemas, headers, delimiters, quoting, line endings, and null rules because the format lacks full type metadata. Specifically, IDs with leading zeros must be preserved as text, and files opened in spreadsheets must be evaluated for formula injection risk. With independent fixtures, clear export DTOs, and testing against real consumers, files produced by Jackson become far more reliable across tool boundaries.

## References

- [Jackson Dataformat YAML](https://github.com/FasterXML/jackson-dataformats-text/tree/2.x/yaml)
- [Jackson Dataformat CSV](https://github.com/FasterXML/jackson-dataformats-text/tree/2.x/csv)
- [Jackson YAML — YAMLFactory API](https://javadoc.io/doc/com.fasterxml.jackson.dataformat/jackson-dataformat-yaml/latest/com/fasterxml/jackson/dataformat/yaml/YAMLFactory.html)
- [Jackson CSV — CsvMapper API](https://javadoc.io/doc/com.fasterxml.jackson.dataformat/jackson-dataformat-csv/latest/com/fasterxml/jackson/dataformat/csv/CsvMapper.html)
- [Jackson CSV — CsvSchema API](https://javadoc.io/doc/com.fasterxml.jackson.dataformat/jackson-dataformat-csv/latest/com/fasterxml/jackson/dataformat/csv/CsvSchema.html)
- [pandas — read_csv](https://pandas.pydata.org/docs/reference/api/pandas.read_csv.html)
- [pandas — DataFrame.to_csv](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.to_csv.html)
- [OWASP CSV Injection](https://owasp.org/www-community/attacks/CSV_Injection)
- [YAML 1.2.2 Specification](https://yaml.org/spec/1.2.2/)
