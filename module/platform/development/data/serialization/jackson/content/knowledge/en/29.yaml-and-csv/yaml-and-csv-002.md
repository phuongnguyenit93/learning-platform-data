# Distinguishing YAML Data Types and Corresponding JSON Representations

YAML and JSON are both used to exchange structured data. A configuration file may be written in YAML for readability, and then read into objects by a Java application using Jackson. An API, on the other hand, typically receives or returns JSON. When working with both formats, it is important to understand that they can represent the same data semantics, yet their syntax, scalar type recognition, and format capabilities are not completely identical.

YAML has three basic node groups: **scalar**, **sequence**, and **mapping**. JSON has corresponding types: **string/number/boolean/null**, **array**, and **object**. However, YAML also has tags, anchors, aliases, block scalars, multiple ways to write scalars, and the ability to represent non-string keys. JSON has a small type set and stricter syntax. In particular, an unquoted YAML scalar may be recognized by a parser as a number, boolean, null, or a special type depending on the schema and parser version.

When converting YAML to JSON or binding YAML into Java with Jackson, it is important to determine the **intended data type**, not just look at the textual appearance. Use quotes when you want to guarantee a scalar is a string, choose Java types based on semantics, test with the exact Jackson/SnakeYAML version running in production, and do not assume every YAML construct can be represented verbatim in JSON.

## 1. Basic data structures of the two formats

YAML and JSON can describe the same data tree using three main structures:

| Meaning | YAML node | JSON equivalent | Example |
|---|---|---|---|
| A single value | Scalar | String, number, boolean, or null | Name, age, status |
| Ordered list | Sequence | Array | Server list |
| Set of key-value pairs | Mapping | Object | Application configuration |

YAML example:

~~~yaml
service:
  name: billing-api
  port: 8080
  enabled: true
  tags:
    - finance
    - internal
~~~

Corresponding JSON:

~~~json
{
  "service": {
    "name": "billing-api",
    "port": 8080,
    "enabled": true,
    "tags": [
      "finance",
      "internal"
    ]
  }
}
~~~

A YAML mapping corresponds to a JSON object; a YAML sequence corresponds to a JSON array; a YAML scalar is converted into one of the JSON scalar types. The same logical structure can have different presentations: YAML typically uses indentation and hyphens, while JSON uses curly braces, square brackets, and commas.

### 1.1. Mapping and object

A mapping contains key-value pairs. YAML allows writing in block style:

~~~yaml
database:
  host: db.internal
  port: 5432
~~~

Or flow style:

~~~yaml
database: {host: db.internal, port: 5432}
~~~

JSON only has object form with string keys:

~~~json
{
  "database": {
    "host": "db.internal",
    "port": 5432
  }
}
~~~

Key names in JSON must be enclosed in double quotes. YAML generally allows unquoted plain scalar keys. In typical objects, YAML keys are used like JSON property names; however, YAML also allows keys of other node types, which is a difference to keep in mind during conversion.

### 1.2. Sequence and array

A YAML sequence is an ordered list:

~~~yaml
regions:
  - ap-southeast-1
  - ap-southeast-2
  - eu-west-1
~~~

Corresponding JSON array:

~~~json
{
  "regions": [
    "ap-southeast-1",
    "ap-southeast-2",
    "eu-west-1"
  ]
}
~~~

Elements in a sequence/array can be scalars, mappings, or other sequences. YAML example:

~~~yaml
servers:
  - name: api-1
    port: 8080
  - name: api-2
    port: 8081
~~~

JSON:

~~~json
{
  "servers": [
    {"name": "api-1", "port": 8080},
    {"name": "api-2", "port": 8081}
  ]
}
~~~

Both formats support nested structures. Jackson can bind sequences into Lists/Sets/arrays and mappings into POJOs/Maps when the target type is provided.

## 2. YAML scalars are not always strings

A YAML scalar can be interpreted as multiple types. For example:

~~~yaml
name: An
age: 29
active: true
nickname: null
~~~

The intended semantics are usually name as a string, age as an integer, active as a boolean, and nickname as null. Corresponding JSON:

~~~json
{
  "name": "An",
  "age": 29,
  "active": true,
  "nickname": null
}
~~~

The key point is that YAML can use unquoted plain scalars, so the parser needs a schema to decide the type. JSON has syntax that distinguishes them clearly: strings always have double quotes; numbers have no quotes; booleans are true/false; null is null.

In YAML, the exact same character sequence can be interpreted differently depending on the YAML version, schema, or parser configuration. For example, words like yes/no/on/off were recognized as booleans in YAML 1.1, whereas the YAML 1.2 Core schema only recognizes true/false variants as booleans. A YAML 1.1-compatible parser may produce different results from a parser applying YAML 1.2.

**Practical rule:** if data must be a string, quote it; if data must be a number/boolean/null, use an unambiguous form and test the parser. Do not rely on editor syntax highlighting to conclude the actual type.

## 3. Strings in YAML and JSON

JSON has only one way to represent a string: enclose the content in double quotes and escape special characters.

~~~json
{
  "message": "Hello\nJackson",
  "quote": "He said \"hello\""
}
~~~

YAML has multiple scalar styles to represent strings.

### 3.1. Plain scalar

Plain scalars have no quotes:

~~~yaml
name: billing-api
description: Internal billing service
url: https://example.com/api
~~~

This syntax is concise and readable, but care is needed with strings whose content looks like a boolean, null, number, or YAML syntax. Certain characters in leading positions have syntactic meaning and cannot be used arbitrarily in plain scalars.

### 3.2. Single-quoted scalar

Single quotes keep most content literal. An inner single quote is written as two single quotes:

~~~yaml
message: 'It''s ready'
version: '0012'
switch: 'on'
~~~

The values version and switch are quoted to keep them as strings, independent of the parser's implicit typing rules.

### 3.3. Double-quoted scalar

Double quotes support escape sequences:

~~~yaml
message: "Line one\nLine two"
path: "C:\\apps\\billing"
quote: "He said \"hello\""
~~~

JSON also uses double quotes and escapes according to JSON syntax. Some escapes in YAML can be broader than JSON's escape set; therefore, you cannot always copy every double-quoted YAML scalar verbatim into JSON without conversion.

### 3.4. Literal block scalar: the | indicator

The | indicator preserves line breaks inside the block content:

~~~yaml
description: |
  Billing API
  Handles invoice creation.
  Publishes payment events.
~~~

The corresponding JSON must represent the content as a single string with newlines:

~~~json
{
  "description": "Billing API\nHandles invoice creation.\nPublishes payment events.\n"
}
~~~

Chomping rules like |-, |, and |+ affect the trailing newline. They do not create a new data type; the result is still a string.

### 3.5. Folded block scalar: the > indicator

The > indicator typically folds regular text lines into a single line separated by spaces:

~~~yaml
summary: >
  This service processes invoices
  and publishes payment events
  to downstream systems.
~~~

The resulting string is typically equivalent to:

~~~json
{
  "summary": "This service processes invoices and publishes payment events to downstream systems.\n"
}
~~~

Blank lines and deeper indentation have their own rules. If content needs to preserve exact line breaks, use literal style |; if you want readable paragraphs in YAML that are folded into lines, use folded style >.

### 3.6. When should strings be quoted?

Values that are easily misidentified as another type or have special meaning should be quoted:

~~~yaml
buildNumber: "00127"
featureCode: "NO"
release: "1.0"
dateLabel: "2026-11-12"
emptyText: ""
booleanWord: "false"
nullWord: "null"
~~~

If these values must be strings, quoting makes the intent clear. In particular, identifiers with leading zeros such as postal codes, account codes, or versions should not be left for the parser to infer as numbers.

## 4. Booleans: true/false and YAML schema differences

In JSON, booleans have only two lowercase literals:

~~~json
{
  "enabled": true,
  "maintenance": false
}
~~~

The YAML 1.2 Core schema also accepts true/false and corresponding case variants, whereas YAML 1.1 has broader implicit resolution, often including yes/no, on/off, and their case variants.

Ambiguous YAML example:

~~~yaml
featureA: yes
featureB: no
switch: on
legacyMode: off
~~~

Depending on the parser/schema, these scalars may be interpreted as booleans or strings. When converted to JSON, if they are interpreted as booleans, the result will be:

~~~json
{
  "featureA": true,
  "featureB": false,
  "switch": true,
  "legacyMode": false
}
~~~

If the actual intent is the strings yes/no/on/off, quote them:

~~~yaml
featureA: "yes"
featureB: "no"
switch: "on"
legacyMode: "off"
~~~

For configurations shared across multiple tools, do not rely on boolean words outside true/false. Use unquoted true/false for booleans; use quotes for strings.

## 5. Null, empty string, and absent fields

YAML has multiple ways to represent null. Common forms include:

~~~yaml
a: null
b: Null
c: NULL
d: ~
e:
f: ""
~~~

According to common schemas, a through e are null or empty values resolved to null; f is an empty string. The corresponding JSON result may be:

~~~json
{
  "a": null,
  "b": null,
  "c": null,
  "d": null,
  "e": null,
  "f": ""
}
~~~

It is necessary to distinguish:

| YAML | Common meaning | JSON |
|---|---|---|
| key: null | Null | "key": null |
| key: ~ | Null in common schemas | "key": null |
| key: | Empty plain scalar, usually resolves to null | "key": null |
| key: "" | Empty string | "key": "" |
| Key absent | Property not present | No member |

An absent field differs from a field with a null value. This is important when binding update requests: an omitted field may mean keep unchanged; null may mean clear or set to null. Both YAML and JSON can express that difference, but the Java DTO and null policy must be designed accordingly.

## 6. Integers: decimal, octal, and hexadecimal

JSON numbers use decimal syntax. JSON does not have hexadecimal or octal literals, does not allow a leading plus sign, and does not allow integers with arbitrary leading zeros.

Valid JSON:

~~~json
{
  "decimal": 12,
  "negative": -12,
  "hexAsText": "0xC",
  "octalAsText": "014"
}
~~~

YAML can support multiple integer forms depending on the schema:

~~~yaml
decimal: 12
hexadecimal: 0xC
octal: 0o14
~~~

Under the YAML 1.2 Core schema, the prefix 0x represents hexadecimal and 0o represents octal. Parsers following YAML 1.1 may have different octal rules, such as interpreting numbers starting with 0. Therefore, avoid number forms with leading zeros if you want identical results across parsers.

When converted to JSON, numbers are resolved to their numeric values and typically written in decimal:

~~~json
{
  "decimal": 12,
  "hexadecimal": 12,
  "octal": 12
}
~~~

If the string 0xC is a code or label, it must be quoted in YAML to keep it a string:

~~~yaml
registerCode: "0xC"
~~~

## 7. Floating-point, exponents, and special values

Both JSON and YAML can represent regular floating-point numbers:

~~~yaml
ratio: 0.75
scientific: 1.25e3
negative: -0.5
~~~

Corresponding JSON:

~~~json
{
  "ratio": 0.75,
  "scientific": 1250.0,
  "negative": -0.5
}
~~~

JSON has no standard literals for NaN or Infinity. YAML can support special scalars like .nan, .inf, and -.inf depending on schema/parser:

~~~yaml
notANumber: .nan
positiveInfinity: .inf
negativeInfinity: -.inf
~~~

These values have no corresponding number representation in standard JSON. When converting, choose an explicit policy: reject, convert to a sentinel string, or use null if the contract allows. Do not silently serialize them as JSON numbers because JSON does not define those literals.

If a field is a measurement or financial value, determine the appropriate Java type and precision. Jackson can bind numbers to Integer, Long, BigInteger, Double, or BigDecimal depending on the target type and configuration. Do not let YAML implicit resolution decide the Java type without testing.

## 8. Date and time: YAML can have timestamp tags, JSON only has scalars

JSON has no dedicated date/time type. Dates and times are typically represented as ISO-8601 strings:

~~~json
{
  "date": "2026-11-12",
  "instant": "2026-11-12T10:30:00Z"
}
~~~

YAML can write dates and times as plain scalars:

~~~yaml
date: 2026-11-12
instant: 2026-11-12T10:30:00Z
~~~

Some YAML parsers/schemas, especially YAML 1.1-compatible behavior, may recognize date-like scalars as timestamps instead of plain strings. Other parsers or schemas may leave them as strings. Jackson YAML also depends on how the YAML parser emits tokens and what target Java type is requested.

To make the contract clear and improve compatibility, dates and times can be quoted in YAML:

~~~yaml
businessDate: "2026-11-12"
occurredAt: "2026-11-12T10:30:00Z"
~~~

Then bind them into specific Java types using JavaTimeModule:

~~~java
import java.time.Instant;
import java.time.LocalDate;

public record EventConfig(
        LocalDate businessDate,
        Instant occurredAt
) {
}
~~~

~~~java
ObjectMapper mapper = new ObjectMapper(new YAMLFactory())
        .registerModule(new JavaTimeModule());
~~~

The Java type should reflect semantics: LocalDate is a date without timezone; Instant is an absolute point in time; LocalDateTime contains no offset/zone. An ISO-formatted string does not automatically carry the same semantics for every type.

## 9. Binary and byte data

YAML has the standard !!binary tag to represent binary data, typically using Base64:

~~~yaml
certificate: !!binary |
  SGVsbG8gSmFja3Nvbg==
~~~

JSON has no binary type. JSON contracts typically use a Base64 string:

~~~json
{
  "certificate": "SGVsbG8gSmFja3Nvbg=="
}
~~~

When binding into byte[] or wrapper types, verify Jackson's serializer/deserializer and the actual representation. Not every YAML tag is preserved as metadata in Java objects. If binary data is part of an API, document encoding, padding, size limits, and Base64 error handling.

## 10. Explicit YAML tags and JSON types

YAML can attach tags to specify the type or interpretation of a scalar/node. Some common standard tags:

| YAML tag | Meaning | JSON equivalent |
|---|---|---|
| !!str | String | JSON string |
| !!int | Integer | JSON number if within suitable range/precision |
| !!float | Floating-point | JSON number if finite |
| !!bool | Boolean | JSON true/false |
| !!null | Null | JSON null |
| !!seq | Sequence | JSON array |
| !!map | Mapping | JSON object when keys are suitable |
| !!binary | Binary | Usually a Base64 string |
| !!timestamp | Timestamp in supporting parsers/schemas | Usually an ISO string per contract |

Example of forcing a number-like value to be a string:

~~~yaml
accountCode: !!str 001234
~~~

Or specifying an integer:

~~~yaml
retryCount: !!int "12"
~~~

JSON has no corresponding syntactic tags. When converted to JSON, the resolved type is represented using basic JSON types. If the application needs to retain domain type information, use a discriminator field or an explicit schema rather than expecting YAML tags to carry over intact.

Custom tags such as !Money or !Customer do not automatically have JSON equivalents. They require a concrete application-level mapping rule, custom constructor/deserializer, or an explicitly schema'd JSON representation.

## 11. Mapping keys: YAML is more flexible than JSON

JSON objects require keys to be strings:

~~~json
{
  "1": "one",
  "true": "enabled"
}
~~~

YAML mappings can use non-string scalar keys:

~~~yaml
1: one
true: enabled
null: empty
~~~

YAML also allows keys to be sequences or mappings in certain complex structures:

~~~yaml
? [north, 1]
: primary

? [south, 2]
: secondary
~~~

A JSON object cannot keep such an array key directly because JSON keys must be strings. During conversion, keys must be normalized to strings or the structure transformed into an array of key-value pairs:

~~~json
[
  {
    "key": ["north", 1],
    "value": "primary"
  },
  {
    "key": ["south", 2],
    "value": "secondary"
  }
]
~~~

For application configuration YAML, use simple string keys. If keys truly have types, design a dedicated JSON representation and do not assume Jackson can bind arbitrary complex YAML mappings into a standard Map.

### 11.1. Map keys in Java

A Java property might be:

~~~java
Map<String, Integer> ports;
Map<Integer, String> labels;
Map<UUID, Config> configs;
~~~

Jackson uses the corresponding key deserializer to convert a mapping's field name to the key type. JSON still writes property names as strings, even when the Java key is Integer or UUID. When reading YAML, the YAML parser and Jackson YAML module must convert mapping keys into tokens suitable for databinding. If YAML uses keys that are not scalar strings, verify support in the specific parser and target type.

## 12. Anchors and aliases: YAML has references, JSON has no equivalent syntax

YAML supports anchors (&) and aliases (*) to reuse a node:

~~~yaml
defaults: &defaults
  timeout: 30
  retries: 3

serviceA:
  <<: *defaults
  endpoint: https://a.example.com

serviceB:
  <<: *defaults
  endpoint: https://b.example.com
~~~

Both serviceA and serviceB reuse the defaults configuration. The merge key syntax << is supported by many YAML parsers, but it is an extension/mechanism with historical differences across schemas/parsers; check the exact implementation in use.

JSON has no anchor/alias syntax. The corresponding JSON typically has to expand the data:

~~~json
{
  "defaults": {
    "timeout": 30,
    "retries": 3
  },
  "serviceA": {
    "timeout": 30,
    "retries": 3,
    "endpoint": "https://a.example.com"
  },
  "serviceB": {
    "timeout": 30,
    "retries": 3,
    "endpoint": "https://b.example.com"
  }
}
~~~

A YAML alias can represent multiple locations referencing the same node in the YAML representation graph. JSON only has a value tree; when converted to standard JSON, data is expanded into independent branches. Shared in-memory identity is not guaranteed to be preserved.

Do not confuse YAML aliases with Jackson's polymorphic type IDs or object identity mechanisms. If JSON needs to represent reference relationships, use IDs/links according to an explicit contract.

## 13. Multiple YAML documents in a single stream

YAML supports document markers:

~~~yaml
---
name: api
port: 8080
---
name: worker
port: 9090
...
~~~

A YAML stream can contain multiple documents. Standard JSON typically represents a single JSON value/document per text. If multiple JSON records are needed, systems usually use an array or a dedicated framing format such as NDJSON; NDJSON is a line convention, not a single JSON document.

Jackson YAML can work with YAML streams via appropriate sequence/iterator reading APIs. Choose an explicit API if a file contains multiple documents; do not assume a single readValue() call will automatically return the entire stream as a List as desired.

## 14. Full configuration comparison example

YAML:

~~~yaml
application:
  name: "billing-api"
  enabled: true
  retryCount: 3
  maxAmount: 1250.50
  optionalLabel: null
  releaseCode: "0012"
  businessDate: "2026-11-12"
  endpoints:
    - name: public
      url: https://api.example.com
    - name: internal
      url: https://billing.internal
  message: |
    Invoice processing
    is enabled.
~~~

Corresponding JSON:

~~~json
{
  "application": {
    "name": "billing-api",
    "enabled": true,
    "retryCount": 3,
    "maxAmount": 1250.50,
    "optionalLabel": null,
    "releaseCode": "0012",
    "businessDate": "2026-11-12",
    "endpoints": [
      {
        "name": "public",
        "url": "https://api.example.com"
      },
      {
        "name": "internal",
        "url": "https://billing.internal"
      }
    ],
    "message": "Invoice processing\nis enabled.\n"
  }
}
~~~

This example shows enabled is a boolean because YAML uses unquoted true; retryCount is an integer; maxAmount is a decimal number; optionalLabel is null; releaseCode remains a string because it is quoted; businessDate is quoted so the parser does not implicitly interpret a timestamp; endpoints is a sequence of mappings; message is a multiline string produced from a literal block scalar.

## 15. Reading YAML and JSON with Jackson

Jackson uses dataformat modules to support multiple input syntaxes. JSON typically uses the default ObjectMapper; YAML uses YAMLFactory from the jackson-dataformat-yaml artifact.

Maven dependencies should be managed on the same Jackson version using the BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>VERSION_FROM_PROJECT_BOM</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.dataformat</groupId>
        <artifactId>jackson-dataformat-yaml</artifactId>
    </dependency>
</dependencies>
~~~

The Jackson YAML module relies on a YAML parser (SnakeYAML in common Jackson YAML 2.x releases). The Jackson version and bundled parser affect schemas, tags, aliases, duplicate keys, and parser limits. Use a BOM to avoid mixing incompatible versions.

### 15.1. Reading YAML into a POJO

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.dataformat.yaml.YAMLFactory;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;

public record Endpoint(String name, String url) {
}

public record ApplicationConfig(
        String name,
        boolean enabled,
        int retryCount,
        BigDecimal maxAmount,
        String releaseCode,
        LocalDate businessDate,
        List<Endpoint> endpoints,
        String message
) {
}

ObjectMapper yamlMapper = new ObjectMapper(new YAMLFactory())
        .registerModule(new JavaTimeModule());

ApplicationConfig config = yamlMapper.readValue(
        yamlText,
        ApplicationConfig.class
);
~~~

The snippet illustrates binding YAML into defined Java types. In a real application, place records and imports in appropriate files. Jackson uses target types to convert tokens into Java fields. If YAML contains a string where an int is expected, the outcome depends on coercion configuration and the target type. Do not rely on broad coercion if the configuration is sensitive data or requires a strict schema.

### 15.2. Reading JSON with the corresponding mapper

~~~java
ObjectMapper jsonMapper = new ObjectMapper()
        .registerModule(new JavaTimeModule());

ApplicationConfig config = jsonMapper.readValue(
        jsonText,
        ApplicationConfig.class
);
~~~

The same DTO can be used for both YAML and JSON if both formats supply the same logical data types. However, separate testing is required because YAML scalar resolution differs from JSON syntax.

### 15.3. Converting YAML to JSON

One approach is to read YAML into Jackson's JSON tree and then serialize using a JSON mapper:

~~~java
JsonNode tree = yamlMapper.readTree(yamlText);
String jsonText = jsonMapper.writeValueAsString(tree);
~~~

This produces JSON corresponding to the structure understood by the YAML parser and Jackson tree model. It does not preserve YAML verbatim: comments, quote styles, indentation, anchors/aliases, tags, and number formatting may be lost or normalized.

If specific Java types need to be retained, read into a DTO and write out to JSON:

~~~java
ApplicationConfig config = yamlMapper.readValue(
        yamlText,
        ApplicationConfig.class
);

String jsonText = jsonMapper.writeValueAsString(config);
~~~

The DTO approach clarifies target types and validation. However, fields absent from the DTO may be ignored or trigger errors depending on configuration; choose an appropriate unknown-property policy.

## 16. YAML trees and JSON trees in Jackson

Jackson provides the Tree Model with classes like JsonNode, ObjectNode, and ArrayNode. Despite the name JsonNode, this tree can also be built from YAML via YAMLFactory:

~~~java
JsonNode root = yamlMapper.readTree(yamlText);

JsonNode enabled = root.path("application").path("enabled");
JsonNode endpoints = root.path("application").path("endpoints");

boolean isEnabled = enabled.asBoolean();
int endpointCount = endpoints.size();
~~~

The Tree Model is useful when input structure is dynamic or fields need inspection before binding into a DTO. However, JsonNode represents the token structure retained by Jackson; it is not a lossless representation of every YAML feature.

For example, YAML comments do not become properties in JsonNode. Anchors/aliases are usually resolved by the parser before the tree is built. YAML tags are not necessarily retained as metadata accessible through ordinary JsonNode APIs. Special types may be normalized or converted depending on the parser.

If the application needs to preserve comments, custom tags, or YAML style to edit a configuration file and write it back nearly verbatim, JsonNode is not a lossless round-trip tool. A dedicated YAML representation/model API is required, or source text must be stored and edited in a controlled manner.

## 17. Differences that can alter Java types

A YAML scalar can be parsed into a different token than what the file author intended. The table below describes cases requiring attention; exact results depend on the YAML version/schema and parser configuration.

| YAML scalar | Common intent | Risk | Clear way to write |
|---|---|---|---|
| yes / no | String or legacy boolean | A YAML 1.1 parser may resolve to boolean | Quote if string; use true/false if boolean |
| on / off | String or legacy boolean | May resolve to boolean under older schemas | Quote if string |
| 0012 | String code or number | May be parsed/coerced as number, losing leading zeros | "0012" |
| 0x10 | String code or hex number | May become integer 16 | "0x10" if a code |
| ~ | Symbol string or null | Usually resolves to null | "~" if string |
| (empty scalar) | Empty string or null | Usually resolves to null | "" if empty string |
| 2026-11-12 | Label string or date | Parser/schema may recognize timestamp | Quote if string desired |
| .nan / .inf | Special string or non-finite number | No corresponding JSON number | Quote or reject per contract |
| 1.25e3 | Number | May bind to numeric types with different precision | Explicitly choose BigDecimal/Double |

When an application depends on types, declare specific target Java types and test actual inputs. A YAML value that looks like a number does not necessarily belong in an Integer; a date that looks like a timestamp does not necessarily have to become a Date; a code made of digits is not necessarily a number.

## 18. Duplicate keys and mapping order

YAML mappings and JSON objects should not be treated at the data level as ordered key lists. Some parsers preserve insertion order for convenience, but consumers should not rely on key order to determine semantics.

Duplicate keys are another issue: YAML text can contain the same key multiple times. A parser might reject duplicates, keep the last value, or apply behavior depending on configuration/version. JSON has a similar issue at the parser level; the JSON RFC discourages duplicate member names, and behavior can vary across consumers.

YAML example:

~~~yaml
port: 8080
port: 9090
~~~

Do not use duplicate keys to override configuration. Express overrides through an explicit structure, multiple configuration files with defined load order, or a rule-based merge step. For critical inputs, configure the parser to detect duplicate keys if supported by the library and version.

## 19. YAML is not a fully equivalent superset of JSON in every application

YAML 1.2 was designed to be syntactically compatible with JSON to an appropriate degree, and valid JSON documents can also be read as YAML according to the specification. But that does not mean every YAML feature can be converted to JSON without losing information.

YAML capabilities with no corresponding syntactic representation in JSON include comments, anchors and aliases, explicit tags, block scalar styles and quote styles, non-string mapping keys, multiple documents in a single stream, and scalars resolved by a YAML schema outside JSON's type set.

When converting YAML to JSON, applications typically have to normalize these parts into a JSON tree: expanding aliases, converting keys to strings or key-value pair structures, converting tags to fields/strings per contract, and turning dates/binary into strings if needed.

## 20. Be cautious with YAML parsers and versions

The same YAML file may be processed differently by different parsers or versions, especially regarding implicit scalar typing, duplicate keys, merge keys, custom tags, and alias limits.

The Jackson YAML module uses an underlying YAML parser; therefore, behavior does not depend solely on Jackson annotations. Check:

- The version of jackson-dataformat-yaml in use.
- The version of SnakeYAML bundled or selected by dependency resolution.
- The YAML version/schema applied by the parser.
- Duplicate key policy.
- Alias policy and alias/depth limits.
- Which custom tags are permitted.
- Jackson coercion when tokens do not match Java types.

Do not upgrade SnakeYAML or the Jackson YAML module independently without checking dependency compatibility. Use the Jackson BOM for Jackson artifacts and manage transitive parser dependencies per the project version's guidance.

## 21. Choosing target Java types by data semantics

When binding YAML or JSON, the target Java type determines how Jackson interprets values. Common choices:

| Data meaning | Typically suitable Java type | Explicit YAML | JSON |
|---|---|---|---|
| Code with leading zeros | String | "001234" | "001234" |
| Count within int range | int / Integer | 12 | 12 |
| Large integer | long / BigInteger | 9000000000 | 9000000000 |
| Exact decimal value | BigDecimal | 1250.50 | 1250.50 |
| On/off toggle | boolean / Boolean | true | true |
| Optional value | Optional<T> or nullable type | null or missing field per contract | null or missing field |
| Calendar date | LocalDate | "2026-11-12" | "2026-11-12" |
| Absolute point in time | Instant | "2026-11-12T10:30:00Z" | "2026-11-12T10:30:00Z" |
| List | List<T> | sequence | array |
| Key-value configuration | Map<String,T> or DTO | mapping | object |

For money or decimals requiring precision, prefer BigDecimal over Double. For identifiers, prefer String even when composed solely of digits. For dates and times, use java.time types that express the right semantics and register JavaTimeModule when needed.

## 22. Testing YAML/JSON parity

If the same DTO can be loaded from both YAML and JSON, test that both representations yield the same Java values.

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.dataformat.yaml.YAMLFactory;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.time.LocalDate;

import static org.junit.jupiter.api.Assertions.*;

class YamlJsonParityTest {
    record AppConfig(
            String releaseCode,
            boolean enabled,
            int retries,
            BigDecimal limit,
            LocalDate businessDate
    ) {
    }

    private final ObjectMapper yamlMapper = new ObjectMapper(new YAMLFactory())
            .registerModule(new JavaTimeModule());

    private final ObjectMapper jsonMapper = new ObjectMapper()
            .registerModule(new JavaTimeModule());

    @Test
    void yamlAndJsonProduceEquivalentJavaValues() throws Exception {
        String yaml = """
                releaseCode: "0012"
                enabled: true
                retries: 3
                limit: 1250.50
                businessDate: "2026-11-12"
                """;

        String json = """
                {
                  "releaseCode": "0012",
                  "enabled": true,
                  "retries": 3,
                  "limit": 1250.50,
                  "businessDate": "2026-11-12"
                }
                """;

        AppConfig fromYaml = yamlMapper.readValue(yaml, AppConfig.class);
        AppConfig fromJson = jsonMapper.readValue(json, AppConfig.class);

        assertEquals(fromJson, fromYaml);
        assertEquals("0012", fromYaml.releaseCode());
        assertEquals(new BigDecimal("1250.50"), fromYaml.limit());
        assertEquals(LocalDate.parse("2026-11-12"), fromYaml.businessDate());
    }
}
~~~

This test demonstrates the parity goal: identical logical data must produce identical Java values. Add ambiguous scalar cases such as yes/no, leading zeros, null, empty strings, timestamps, and non-finite numbers according to the application's actual schema/parser.

If YAML and JSON intentionally have different input rules, it is not necessary to force them to look identical. In that case, document the separate formats and convert them into a normalized domain model at the application layer.

## 23. Safe workflow for converting YAML to JSON

When converting a YAML file to JSON, follow these steps:

1. **Read with an appropriate YAML parser:** use the Jackson YAML module or the YAML parser chosen for the project.
2. **Define the target schema/types:** do not let scalar implicit typing make unintended decisions.
3. **Quote ambiguous string values:** codes, versions, label dates, yes/no, on/off.
4. **Handle tags:** convert custom tags into a JSON representation with a clear schema or reject them.
5. **Normalize mapping keys:** ensure keys are strings or convert them to an array of key-value pairs.
6. **Expand aliases:** decide whether JSON accepts duplicated data or requires reference IDs.
7. **Choose a multi-document policy:** convert into an array or process each document separately.
8. **Bind/validate:** check types, ranges, required fields, and nested data.
9. **Serialize JSON:** use the JSON ObjectMapper with agreed number/date formats.
10. **Test round-trip/parity:** verify that Java values and JSON output match the contract.

## 24. Choosing representation by goal

| Goal | Recommended YAML | JSON equivalent |
|---|---|---|
| Configuration object | Block-style mapping | Object |
| Ordered list | Sequence with hyphens | Array |
| Regular string | Plain scalar if unambiguous | Quoted string |
| String with escape characters | Double-quoted scalar | Escaped string |
| Multiline text | Literal block scalar | String with escaped newlines |
| Auto-folded paragraph | Folded block scalar | Folded string |
| Integer/decimal | Unambiguous numeric scalar | JSON number |
| Boolean | true/false | true/false |
| Null | null or schema-supported null form | null |
| Code with leading zeros | Quoted string | JSON string |
| Date and time | Quoted ISO-8601 string to avoid implicit timestamps | JSON string |
| Binary | !!binary/Base64 if parser supports | Base64 string |
| Shared data | Anchor/alias if tools support | Expand value or use ID/link |
| Complex keys | Typed mapping keys | Array of key/value objects or normalized to string |

## 25. Conclusion

YAML and JSON can represent the same basic data structures: mappings correspond to objects, sequences correspond to arrays, and scalars correspond to strings, numbers, booleans, or null. The major difference lies in syntax and how parsers determine scalar types. YAML has plain scalars, multiple quote styles, block strings, tags, anchors/aliases, flexible mapping keys, and can contain multiple documents; JSON has strict syntax, object keys are always strings, and there is only a basic set of data types. Values like yes/no, on/off, leading zeros, null shorthands, date-like scalars, hexadecimal, or NaN/Infinity can be interpreted differently depending on the YAML version/schema/parser and not all have direct JSON equivalents.

When using Jackson YAML, manage the versions of jackson-dataformat-yaml and its underlying parser, choose clear target Java types, quote ambiguous scalars, and test on the exact runtime. If converting YAML to JSON, treat it as normalizing the data tree: tags, aliases, complex keys, binary, and multi-document streams need to be converted into a JSON representation with a concrete contract. This helps the same configuration yield predictable Java values and avoids errors caused by implicit typing or data loss when switching formats.
