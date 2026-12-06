# Distinguishing Deterministic Formatting from JSON Canonicalization for Signing or Hashing

When serializing the same Java data multiple times, an application sometimes wants to obtain the exact same JSON string or byte sequence. This requirement often arises when generating snapshot tests, cache keys, checksums, hashes, or digital signatures. However, **deterministic serialization** and **JSON canonicalization** are two different concepts.

Jackson can be configured to produce deterministic output within a specific environment: sorting properties, sorting map keys, fixing date/time formats, defining null rules, encoding, and number formatting. That approach reduces unnecessary differences between serialization runs. However, it does not automatically guarantee that output complies with a canonical JSON standard shared across languages and libraries.

If JSON bytes are used as input to a digital signature or data-meaningful hash, a clearly specified canonicalization algorithm is required, such as **JSON Canonicalization Scheme (JCS), RFC 8785**. Enabling property sorting on `ObjectMapper` should not be mistaken for having JCS.

## 1. Why Can the Same Data Produce Multiple JSON Strings?

JSON permits multiple ways of writing the same data structure. Example:

```json
{"id":101,"name":"An","active":true}
```

```json
{
  "active": true,
  "name" : "An",
  "id": 101
}
```

Both documents have the same fields and values, yet differ in property order, whitespace, and newlines. Computing SHA-256 directly over the bytes of each string yields different hashes.

Other differences can also alter the bytes:

- Object properties are written in different orders.
- A `Map` uses an unstable iteration order, such as `HashMap` across mutations or runtimes.
- A `Set` is serialized as an array with unspecified element order.
- One write uses pretty printing while another uses compact JSON.
- Date/time values depend on timezone, locale, or timestamp configuration.
- `null` values are included once and omitted another time.
- Decimals are written as `1.0`, `1.00`, or different exponent forms.
- Custom serializers depend on current time, machine configuration, or iteration order.
- Encodings and character escaping policies differ.

Therefore, to hash or sign data with stable meaning, first define which bytes actually belong to the contract.

## 2. What Is Deterministic Serialization?

Deterministic serialization is establishing a set of rules so that the same object and configuration produce the same output within a defined environment.

For example, an application may specify:

- POJO properties are written in a fixed order.
- Map entries are sorted by key.
- Ordered collections keep their order; `Set`s must be sorted before writing.
- JSON is always compact, with no formatting whitespace.
- Dates/times use a clearly specified ISO-8601 format and timezone.
- Consistent `null` writing policy.
- Numbers and types are serialized using the same serializer/version.
- Output bytes always use UTF-8.

When these factors are controlled, Jackson output can be stable within the same application version, JDK, Jackson version, and configuration. This is useful for snapshot tests, internal cache keys, or checksums of already defined output.

However, stability within one application does not equal canonical compliance under an independent standard. Two systems using Jackson and another JSON library can still produce different bytes for the same JSON data model.

## 3. Configuring Jackson for Deterministic Output

Jackson has several features to control output ordering and formatting. The example below creates a mapper with property ordering, map ordering, and compact JSON:

```java
import com.fasterxml.jackson.databind.MapperFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper stableMapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .enable(MapperFeature.SORT_PROPERTIES_ALPHABETICALLY)
        .enable(SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS)
        .disable(SerializationFeature.INDENT_OUTPUT)
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .build();
```

Key settings:

- `MapperFeature.SORT_PROPERTIES_ALPHABETICALLY`: sorts POJO properties alphabetically when Jackson builds property order.
- `SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS`: instructs serializers to sort map entries by key.
- `SerializationFeature.INDENT_OUTPUT`: disables pretty printing so no formatting whitespace is added.
- `SerializationFeature.WRITE_DATES_AS_TIMESTAMPS`: disables numeric/array timestamps to use Java Time serializer date/time strings.
- `JavaTimeModule`: provides support for `java.time` types such as `Instant`, `LocalDateTime`, and `OffsetDateTime`.

These features must be configured before the mapper is put into use and kept consistent across serialization sites.

### 3.1. Sorting POJO Properties

You can use `@JsonPropertyOrder` to declare an explicit order for a DTO:

```java
@JsonPropertyOrder({"id", "name", "createdAt"})
public record UserSnapshot(
        long id,
        String name,
        Instant createdAt
) {
}
```

This is a good choice when output order is part of an internal format or fixture. If using `SORT_PROPERTIES_ALPHABETICALLY`, order is determined by property name. If using `@JsonPropertyOrder`, order is declared per that type's contract. Avoid leaving conflicting ordering policies without reason.

### 3.2. Sorting Map Keys

`HashMap` is not a good choice when output requires stable ordering. You can enable `ORDER_MAP_ENTRIES_BY_KEYS` or use a sorted map:

```java
Map<String, Integer> counts = new TreeMap<>();
counts.put("pending", 3);
counts.put("active", 10);
counts.put("closed", 2);

String json = stableMapper.writeValueAsString(counts);
```

With `String` keys, `TreeMap`'s natural order is stable and easy to understand. If a map uses custom keys or a custom key serializer, define ordering according to the contract's key representation; do not assume every key type is naturally comparable or sorted according to canonical JSON rules.

### 3.3. Sorting Unordered Collections

JSON arrays are always ordered. If serializing a `Set`, the Set's iteration order may be unstable. Convert it to a list and sort by business rules before serializing:

```java
List<String> sortedRoles = roles.stream()
        .sorted()
        .toList();

String json = stableMapper.writeValueAsString(sortedRoles);
```

Do not arbitrarily sort a list that carries business order, as doing so changes data semantics. Normalize order only when the contract defines the elements as an unordered set.

### 3.4. Fixing Nulls, Dates/Times, Numbers, and Custom Serializers

Property order alone is not enough to guarantee stable output. The application must decide explicitly:

- Whether to write or omit null fields.
- Whether dates/times use UTC, source offset, or a regional ZoneId.
- Whether timestamps use seconds, milliseconds, or ISO-8601 strings.
- Whether `BigDecimal` keeps its scale or is normalized under a dedicated rule.
- Whether custom serializers depend on locale, timezone, system clock, environment variables, or iteration order.
- Whether strings use the same encoding and escaping policy.

For instance, if the contract requires all null fields to appear, configure inclusion accordingly before using the mapper:

```java
stableMapper.setSerializationInclusion(JsonInclude.Include.ALWAYS);
```

If the contract requires omitting nulls, use `NON_NULL` consistently rather than letting each service choose on its own. `@JsonInclude` annotations on classes/properties can create overrides, so verify those overrides are part of the contract.

For dates and times, pick suitable representation types and configure timezone explicitly. For example, `Instant` can be written as a UTC ISO string; `OffsetDateTime` can keep its offset; `ZonedDateTime` needs a policy on retaining or dropping ZoneId. Never rely on the host machine's default timezone.

In custom serializers, avoid calling `LocalDateTime.now()`, `Locale.getDefault()`, `ZoneId.systemDefault()`, or iterating a `HashSet` directly if those affect output. If they are business data, pass them into the object and format them per an explicit contract.

## 4. Obtaining Stable Byte Output from Jackson

Hashes and digital signatures operate on bytes, not directly on Java object concepts. After configuring the mapper, obtain output bytes with an explicit encoding:

```java
byte[] stableBytes = stableMapper.writeValueAsBytes(snapshot);
```

`writeValueAsBytes(...)` produces UTF-8 JSON bytes. If using `writeValueAsString(...)`, explicitly encode the string to UTF-8 before hashing:

```java
byte[] stableBytes = stableMapper.writeValueAsString(snapshot)
        .getBytes(StandardCharsets.UTF_8);
```

Never use `String.length()` as the byte count for hashing or signing. `String.length()` counts UTF-16 code units; the UTF-8 byte count can differ, especially for non-ASCII characters.

You can verify repeatability within the same environment with a test:

```java
byte[] first = stableMapper.writeValueAsBytes(snapshot);
byte[] second = stableMapper.writeValueAsBytes(snapshot);

assertArrayEquals(first, second);
```

This test confirms that the same object/configuration yields identical bytes in the test run. It does not prove the output complies with JCS or matches bytes generated by another language.

## 5. What Is JSON Canonicalization?

Canonicalization is the process of transforming a JSON value into a single unique byte representation according to a published set of rules. The goal is for documents sharing the same JSON data model to produce the same canonical bytes, even if the original inputs differed in whitespace or object property ordering.

A canonical JSON standard must specify at least:

- How whitespace is handled.
- Object property ordering.
- String escaping and Unicode encoding.
- Number representation.
- Handling of duplicate property names and invalid data.
- Output byte encoding.

If two systems adhere to the same canonicalization standard, they can independently produce identical bytes for the same JSON data model and use those bytes for hashes or digital signatures.

## 6. JSON Canonicalization Scheme (JCS), RFC 8785

JCS is specified in RFC 8785. It is a widely used JSON canonicalization standard defining how to produce a stable JSON representation based on I-JSON constraints and ECMAScript-compatible serialization rules.

Key characteristics of JCS:

1. Output contains no unnecessary formatting whitespace.
2. Property names in objects are sorted lexicographically by UTF-16 code units; this is not locale-based sorting.
3. Strings are escaped according to the JSON/ECMAScript rules specified by the standard.
4. Numbers are serialized according to ECMAScript rules for IEEE-754 binary64 numbers.
5. Arrays preserve element order.
6. JSON objects must not contain duplicate property names.
7. Output is UTF-8 bytes.

JCS does not automatically normalize Unicode to NFC/NFD. Two strings that look identical yet have different code point sequences can still yield different canonical bytes. If business rules require Unicode normalization, define and perform that step as part of the contract before canonicalization; do not normalize arbitrarily as it can alter data.

### 6.1. Example of Property Order and Whitespace

Two inputs:

```json
{"b":2,"a":1}
```

```json
{
  "a": 1,
  "b": 2
}
```

canonicalize under JCS to the same form:

```json
{"a":1,"b":2}
```

Whitespace is stripped and properties are sorted by the standard's rules. Computing a hash over the canonical bytes yields the same digest for both inputs.

### 6.2. Number Rules Matter Significantly

JCS uses ECMAScript/IEEE-754 binary64 number representation rules. That means canonicalization is not a mechanism for preserving arbitrary Java decimal formats.

For example, `BigDecimal` can preserve scale and decimal precision that `double` cannot represent accurately. Integers exceeding the exact precision range of IEEE-754 binary64 can also be rounded if converted through that numeric type. For long identifiers, account numbers, or decimals requiring exact precision, consider representing them as strings in the JSON contract if the standard/consumer requires JCS.

Do not convert `BigDecimal` to `double` just "to look like JCS" without considering precision loss. Clearly define which JSON data types and numeric limits the contract permits before canonicalizing.

### 6.3. Duplicate Property Names Must Be Rejected

JSON text can contain duplicate field names under permissive parsers, for example:

```json
{"role":"user","role":"admin"}
```

Different consumers may keep the first value, keep the last value, or reject it. A canonicalizer cannot produce reliable cross-system results if input has such ambiguous meaning. JCS relies on the constraint of no duplicate property names; applications should detect and reject duplicates before canonicalization.

## 7. Why Jackson Property Sorting Is Not JCS

Jackson can sort properties and map keys, but JCS specifies far more than field ordering:

| Aspect | Jackson Deterministic Config | JCS (RFC 8785) |
|---|---|---|
| POJO property order | Can sort alphabetically or via `@JsonPropertyOrder` | Requires sorting by UTF-16 code units |
| Map keys | Can sort via `ORDER_MAP_ENTRIES_BY_KEYS` | Sorts property names per standard rules |
| Whitespace | Can disable pretty printing | Requires omitting unnecessary whitespace |
| Numbers | Follows serializer and Java/Jackson type | Follows ECMAScript number serialization, IEEE-754 binary64 |
| String escaping | Follows Jackson generator/configuration | Follows JCS/ECMAScript rules |
| Duplicate properties | Depends on parser/settings and object construction | Canonicalization input must have no duplicate names |
| Unicode normalization | Not an automatic mapper goal | JCS does not perform Unicode normalization |
| Cross-language compatibility | Depends on implementation/version | Standard rules independent of implementation |

Even if a simple payload produces the same output under Jackson and JCS, that does not prove equivalence for all data. Divergences can appear on large numbers, decimals, Unicode characters, custom serializers, key order, or dates/times.

Therefore, if a contract requires RFC 8785, use a verified JCS implementation. Jackson can still handle parsing and DTO processing, while the step generating canonical bytes must strictly follow RFC 8785.

## 8. Standard Workflow for Hashing JSON by Data Meaning

If the goal is to treat two JSON documents with the same data model as identical content, the workflow is typically:

```text
JSON input bytes
       |
       v
Parse and validate input
       |
       +--> Reject duplicate property names
       +--> Check Unicode and number bounds
       +--> Validate schema/contract if needed
       |
       v
JCS canonicalization (RFC 8785)
       |
       v
Canonical UTF-8 bytes
       |
       v
Cryptographic hash (e.g., SHA-256)
       |
       v
Digest bytes / hex
```

The example below uses `jcsCanonicalizer` as a placeholder describing a canonicalization library. This is **not a Jackson API**; replace it with the RFC 8785 implementation chosen by your project:

```java
byte[] canonicalBytes = jcsCanonicalizer.canonicalize(inputJsonBytes);

byte[] digest = MessageDigest.getInstance("SHA-256")
        .digest(canonicalBytes);

String hexDigest = HexFormat.of().formatHex(digest);
```

Do not compute SHA-256 directly on the raw JSON string if you want to ignore whitespace/property-order differences. The hash must be computed over canonical bytes produced by the same standard.

## 9. Workflow for Digitally Signing JSON

Digital signatures also require an exact input byte sequence. If sender and receiver may see the same JSON with different whitespace or property ordering, both sides must canonicalize under the same standard before signing and verifying.

General flow:

```text
Sender                                 Receiver
---------                              ---------
JSON data                              Received JSON data
   |                                           |
   v                                           v
JCS canonicalize                       JCS canonicalize
   |                                           |
   v                                           v
Canonical bytes                        Canonical bytes
   |                                           |
   v                                           v
Sign with private key                  Verify with public key
   |                                           ^
   v                                           |
Signature -------------------------------+     |
```

Example with Ed25519:

```java
byte[] canonicalBytes = jcsCanonicalizer.canonicalize(inputJsonBytes);

Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
signer.update(canonicalBytes);
byte[] signatureBytes = signer.sign();
```

On the verification side, parse and canonicalize the received JSON using the same rules, then:

```java
byte[] receivedCanonicalBytes =
        jcsCanonicalizer.canonicalize(receivedJsonBytes);

Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(publicKey);
verifier.update(receivedCanonicalBytes);

boolean valid = verifier.verify(signatureBytes);
```

If one side uses Jackson compact JSON while the other uses JCS, the signature will not match. Both sides must use the same canonicalization algorithm, the same input validation rules, and the same byte encoding.

Digital signatures also require managing private keys, algorithms, key rotation, signer identity, and algorithm metadata. Canonicalization only defines the signed bytes; it does not replace those security requirements.

## 10. Alternative Option: Signing the Exact Received JSON Bytes

Not every system needs to sign by data-model meaning. Some contracts want to verify **the exact bytes sent**, including whitespace, property order, and escaping.

In that case, sign the received payload bytes directly:

```java
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
signer.update(originalPayloadBytes);
byte[] signatureBytes = signer.sign();
```

When verifying, use the exact same bytes. If a gateway parses JSON and re-serializes it, the bytes change and the signature becomes invalid even though the data model may be identical.

The two models differ:

| Model | Signed Bytes | Behavior When Only Whitespace/Order Changes |
|---|---|---|
| Sign original bytes | Original payload bytes | Signature changes / fails verification |
| Sign canonical JSON | Standardized canonical bytes | Signature still verifies if canonical data model is unchanged |

Choose one model in the contract and communicate it clearly to all participants. Do not mix both models in the same flow.

## 11. Validating Input Before Canonicalization

Canonicalization is not business validation. Before generating canonical bytes, the application must decide which inputs are accepted.

Common checks needed:

- JSON is syntactically valid with exactly one root value.
- No duplicate property names exist.
- Field names and strings have valid Unicode per standard requirements.
- Numbers are within the range supported by the canonicalizer/contract.
- Schema has the right types and required fields.
- Sensitive fields or server-only fields are not supplied by users.
- Dates/times, money, and identifiers have clearly defined representations.

Jackson can enable strict duplicate detection while parsing:

```java
JsonFactory strictFactory = JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .build();

ObjectMapper parserMapper = new ObjectMapper(strictFactory)
        .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

JsonNode tree = parserMapper.readTree(inputJsonBytes);
```

This is a useful parsing/validation step. It does not perform JCS itself. After parsing, an RFC 8785-compliant canonicalizer is still needed to produce canonical bytes.

If the canonicalizer has its own parser/validator that already enforces required constraints, follow that implementation's API and limits. Do not permissively parse into `JsonNode` and assume duplicate keys were caught: under default settings, duplicate information may already be lost when fields are inserted into the tree.

## 12. Data Edge Cases Requiring Special Attention

### 12.1. BigDecimal and High-Precision Numbers

Java `BigDecimal` preserves decimal digits and scale. JCS uses the IEEE-754 binary64 numeric model and ECMAScript representation. If data requires exact decimal precision, such as monetary amounts, agree on the representation in the schema. Decimal strings with a defined grammar can be used if the contract needs exact digit preservation.

### 12.2. Large Integers and Identifiers

Long IDs should generally not be treated as numeric quantities for arithmetic. If values exceed the exact integer range representable in binary64, represent identifiers as JSON strings in the contract. This avoids canonicalizers or consumers converting numbers and losing digits.

### 12.3. Unicode and Visually Identical Strings

Accented characters can be represented as a single precomposed code point or as a base character plus combining marks. They may render identically yet have different bytes. JCS does not normalize them to one form. If the system needs to treat both spellings as equivalent, specify Unicode normalization at the business layer and apply it consistently before canonicalizing.

### 12.4. Dates/Times and Timezones

JCS sees dates/times only as JSON strings. It does not understand that `2026-11-12T09:30:00Z` and `2026-11-12T16:30:00+07:00` represent the same instant. If the application wants those values treated as equivalent when hashing, normalize them to the same schema representation before canonicalization, such as a UTC ISO string. If the source offset is data that must be preserved, do not normalize it away arbitrarily.

### 12.5. Omitted Fields or Default Values

Canonicalization does not decide whether `null`, an absent field, and a field with a default value have the same meaning. `{"enabled":false}`, `{"enabled":null}`, and `{}` are three distinct JSON structures. Define the contract before hashing or signing.

## 13. Why You Should Not Write a Custom Canonicalizer with a Few Jackson Features

A canonicalizer must handle many small details accurately that can affect signatures:

- Property order following exact standard rules, independent of locale.
- Sorting names with non-ASCII characters by UTF-16 code units.
- String escaping and control characters per standard rules.
- Number serialization consistent with IEEE-754/ECMAScript.
- Correct handling of `-0`, exponents, and numeric boundaries per standard.
- Rejecting duplicate property names and invalid Unicode data.
- Accurate UTF-8 output.

Merely enabling `SORT_PROPERTIES_ALPHABETICALLY`, `ORDER_MAP_ENTRIES_BY_KEYS`, and disabling `INDENT_OUTPUT` does not cover these rules completely. Partial custom implementations can produce output that looks plausible yet is incompatible with other implementations, causing signatures to be valid on the sender yet fail on the receiver.

If the contract requires RFC 8785, choose a JCS library tested for RFC compliance, pin its version, and run the standard's test vectors. Jackson can continue handling Databind, DTOs, and validation; the canonicalizer handles generating canonical bytes.

## 14. Testing Stability and Canonicalization

Separate tests for the two goals.

### 14.1. Testing Deterministic Jackson Output

This test verifies that the same object and mapper produce identical bytes:

```java
byte[] first = stableMapper.writeValueAsBytes(snapshot);
byte[] second = stableMapper.writeValueAsBytes(snapshot);

assertArrayEquals(first, second);
```

Include fixtures with:

- Maps with entries inserted in different orders.
- Sets with different iteration orders.
- Nulls and optional fields.
- Strings with Unicode, quotes, and control characters.
- Large integers and decimals.
- Dates/times with offsets/zones.

### 14.2. Testing JCS with Test Vectors

For a canonicalizer, verify that inputs differing in whitespace and property order yield identical canonical bytes:

```java
byte[] first = jcsCanonicalizer.canonicalize(
        "{\"b\":2,\"a\":1}".getBytes(StandardCharsets.UTF_8)
);

byte[] second = jcsCanonicalizer.canonicalize(
        "{ \"a\" : 1, \"b\" : 2 }".getBytes(StandardCharsets.UTF_8)
);

assertArrayEquals(first, second);
```

This illustrates a placeholder canonicalizer API, not a Jackson API. In your project, replace it with the real API of your RFC 8785 library and run the full test vectors of the library/standard.

Additionally, test cases that must be rejected: duplicate properties, out-of-range numbers, invalid Unicode, trailing tokens, and schema violations.

## 15. Approach Selection Table

| Purpose | Appropriate Approach |
|---|---|
| Snapshot tests within the same project | Deterministic Jackson configuration, noting version/configuration |
| Internal cache keys from DTOs | Define byte contract; use deterministic serialization, or canonicalization if cross-system compatibility is needed |
| File/payload byte checksum | Hash original bytes directly |
| Hashing by JSON data-model meaning | Canonicalize using a standard like JCS, then hash canonical bytes |
| Digital signature ignoring whitespace/property order | Canonicalize using an agreed standard, then sign canonical bytes |
| Signature verifying exact request bytes | Sign and verify exact original payload bytes |
| RFC 8785 required | Use a JCS implementation; do not substitute Jackson property sorting |

## 16. Key Takeaways

Deterministic serialization means configuring Jackson so the same object/configuration yields consistent output within a defined runtime and version. You can use property ordering, map ordering, collection ordering, compact output, null policies, date/time policies, number formatting, and UTF-8 to reduce differences.

Canonicalization means normalizing JSON into a single unique byte representation under a published specification. For JCS (RFC 8785), rules cover whitespace, property sorting by UTF-16 code units, string escaping, ECMAScript/IEEE-754 number serialization, duplicate-name constraints, and UTF-8. Jackson sorting does not automatically produce JCS.

If hashing or signing original bytes, use the exact received bytes and ensure they are not re-serialized. If hashing or signing by JSON meaning, canonicalize using the same standard on both creator and verifier sides, then hash/sign the canonical UTF-8 bytes themselves. Always specify numeric precision, Unicode, dates/times, nulls, and schemas explicitly; never write a stripped-down canonicalizer for security-critical data.
