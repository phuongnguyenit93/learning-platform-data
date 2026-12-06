# Adjusting Property Order and Key Order When Stability Is Needed

A JSON object is defined as a collection of name/value pairs. According to JSON semantics, the order of properties in an object does not change the meaning of the data. However, when serializing with Jackson, field order can still affect human readability of files, Git diffs, snapshot tests, cache keys, or byte sequences sent to another system.

Three types of ordering must be distinguished:

- **POJO/record property order**: the order in which Java properties are written as JSON object fields.
- **Map key order**: the order in which entries in a Map are written as JSON properties.
- **ObjectNode property order**: the order of fields in an object belonging to Jackson's tree model.

Jackson has separate configurations for each case. You can specify order via annotations, enable global sorting, use ordered collections, or build trees in a deterministic sequence. However, stabilizing output via configuration is not the same as producing canonical JSON for digital signatures or hashing.

## 1. Why Care About Ordering When Serializing?

Consider two JSON objects:

~~~json
{
  "id": "U-100",
  "name": "Linh",
  "active": true
}
~~~

~~~json
{
  "active": true,
  "name": "Linh",
  "id": "U-100"
}
~~~

Both objects have the same set of properties and values. A standards-compliant JSON consumer must treat them as equivalent data, even though the byte sequences differ.

In practice, stable ordering is still useful:

- JSON is easier to read if important fields appear first.
- Git diffs are less noisy when only data changes.
- Snapshot tests fail less often due to unstable ordering.
- Logs and export files are easier to compare across runs.
- Some legacy systems may rely on ordering even though a JSON contract should not require it.
- Caches or byte-based checksum systems need a consistent serialization rule.

Before sorting, define the goal. If you only want readable output, DTO declaration order may suffice. If every Map needs deterministic key ordering, Map-specific configuration is needed. If a canonical byte sequence is needed for signatures, standard sorting features are not enough.

## 2. Distinguishing POJO Properties, Map Keys, and ObjectNode Properties

These three data sources can appear together in a single JSON object, yet Jackson handles them with different mechanisms.

| Java Source | Common Ordering Mechanism |
|---|---|
| Class or record | @JsonPropertyOrder or MapperFeature.SORT_PROPERTIES_ALPHABETICALLY |
| Map | SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS or an ordered Map implementation |
| ObjectNode | Insertion order of fields added; on supported versions, JsonNodeFeature.WRITE_PROPERTIES_SORTED can be used |
| Array/List | Collection element order; not object key order |

Example DTO containing both fixed properties and a dynamic Map:

~~~java
public record UserResponse(
    String id,
    String displayName,
    Map<String, Object> attributes
) {}
~~~

The order of id and displayName is the record's property order. The order of entries inside attributes is the Map's order. Sorting POJO properties does not automatically sort a nested Map, and vice versa.

Similarly, if attributes is stored as an ObjectNode, check tree model rules. Do not enable a Map feature and assume it also sorts every ObjectNode.

## 3. Specifying POJO Order with @JsonPropertyOrder

@JsonPropertyOrder lets you define property order on a specific class.

~~~java
import com.fasterxml.jackson.annotation.JsonPropertyOrder;

@JsonPropertyOrder({
    "id",
    "displayName",
    "createdAt",
    "active"
})
public record UserResponse(
    String id,
    String displayName,
    Instant createdAt,
    boolean active
) {}
~~~

When serialized, the listed properties appear in the specified order. The names in the annotation are the property names Jackson sees after introspection and applying the corresponding JSON names.

This annotation is suitable when:

- A response type has a well-defined presentation order.
- Identifying or key fields should appear first.
- You want a DTO's order to be independent of getter declaration order or property discovery rules.
- You want to avoid output order changes during internal class refactoring.

If the class has additional properties not listed, Jackson still has to decide their placement. You can combine the alphabetic attribute:

~~~java
@JsonPropertyOrder(
    value = {"id", "displayName"},
    alphabetic = true
)
public record UserResponse(
    String id,
    String displayName,
    Instant createdAt,
    boolean active
) {}
~~~

In this example, id and displayName are placed first in the specified order; remaining properties can be sorted alphabetically. To sort all properties alphabetically, you can use:

~~~java
@JsonPropertyOrder(alphabetic = true)
public record UserResponse(
    String id,
    String displayName,
    Instant createdAt,
    boolean active
) {}
~~~

@JsonPropertyOrder is a per-type configuration. It does not change the order of other DTOs and does not control the key order of a Map inside the DTO.

## 4. Sorting POJO Properties Across the Entire Mapper

If the application wants all bean properties sorted by name, enable MapperFeature.SORT_PROPERTIES_ALPHABETICALLY.

~~~java
import com.fasterxml.jackson.databind.MapperFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;

ObjectMapper mapper = JsonMapper.builder()
    .enable(MapperFeature.SORT_PROPERTIES_ALPHABETICALLY)
    .build();
~~~

This is a mapper-level configuration. It is useful when you want consistent ordering across many DTOs without repeating annotations on every class.

Keep in mind:

- This feature controls POJO/bean property order.
- It does not replace ORDER_MAP_ENTRIES_BY_KEYS for Maps.
- It does not sort arrays.
- A specific @JsonPropertyOrder can still specify custom order for a class.
- Property sorting does not change field names or serialized values.

Do not enable global sorting just to solve one response type if most APIs need custom presentation order. For a few public DTOs, @JsonPropertyOrder usually expresses intent more clearly. For an application-wide uniform policy, MapperFeature may be more suitable.

Mapper configuration should be completed before the mapper is used concurrently. Once the application starts serializing, do not toggle features arbitrarily per request.

## 5. Sorting Map Keys with ORDER_MAP_ENTRIES_BY_KEYS

Maps are often used for dynamic data:

~~~java
Map<String, Object> attributes = new HashMap<>();
attributes.put("timezone", "Asia/Ho_Chi_Minh");
attributes.put("language", "vi");
attributes.put("theme", "dark");
~~~

HashMap does not guarantee a stable iteration order. If serialized directly, key order should not be treated as a stable contract.

Jackson has SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS to sort Map entries by key during serialization:

~~~java
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;

ObjectMapper mapper = JsonMapper.builder()
    .enable(SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS)
    .build();

String json = mapper.writeValueAsString(attributes);
~~~

For a Map with String keys, entries are written in natural key order. For example, the result will have keys in alphabetical order:

~~~json
{
  "language": "vi",
  "theme": "dark",
  "timezone": "Asia/Ho_Chi_Minh"
}
~~~

If you only need to apply it for a single write, create a dedicated ObjectWriter:

~~~java
ObjectWriter sortedMapWriter = mapper.writer()
    .with(SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS);

String json = sortedMapWriter.writeValueAsString(attributes);
~~~

This writer carries its own serialization settings; the mapper and other writers are not modified.

The Map sorting feature applies to Maps serialized within the structure, including nested Maps. It does not mean every JSON object in the output is sorted by key.

## 6. What Role Do LinkedHashMap and TreeMap Play?

You can choose a Map implementation based on the desired ordering rule.

### LinkedHashMap: Preserves Insertion Order

~~~java
Map<String, Object> attributes = new LinkedHashMap<>();
attributes.put("timezone", "Asia/Ho_Chi_Minh");
attributes.put("language", "vi");
attributes.put("theme", "dark");
~~~

LinkedHashMap preserves insertion order. When serialized, entry order usually follows the sequence in which entries were added.

Use LinkedHashMap when the order is determined by data-building logic, such as a configuration file or report with an intended presentation order.

Note: LinkedHashMap is only stable if input insertion order is also stable. If data is loaded from another HashMap, converting to LinkedHashMap cannot recover a meaningful order that was never defined.

### TreeMap: Keeps Order by Comparator

~~~java
Map<String, Object> attributes = new TreeMap<>();
attributes.put("timezone", "Asia/Ho_Chi_Minh");
attributes.put("language", "vi");
attributes.put("theme", "dark");
~~~

TreeMap sorts keys by natural ordering or a provided Comparator. Thus, iteration order is determined by that rule.

You can use a custom comparator:

~~~java
Map<String, Object> attributes =
    new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
~~~

However, a case-insensitive comparator can treat two keys that differ under equals() as equivalent in order. TreeMap might not store both keys as separate entries. Only use such a comparator when business rules allow it.

### Choosing an Implementation or Enabling a Jackson Feature?

| Approach | Appropriate When |
|---|---|
| LinkedHashMap | Insertion order is the desired order. |
| TreeMap | You want the Map to always be stored and traversed by a comparator. |
| ORDER_MAP_ENTRIES_BY_KEYS | You want to keep the existing Map but ask Jackson to sort during serialization. |

If ordering is only needed when outputting JSON, ORDER_MAP_ENTRIES_BY_KEYS avoids changing internal Map structures. If application logic throughout needs to iterate the Map in key order, TreeMap may make more sense.

## 7. Map Cases Requiring Attention

JSON objects have string property names. In Java, a Map can use non-String keys, and Jackson may need a key serializer to convert them into JSON names.

Example:

~~~java
Map<Integer, String> codes = new HashMap<>();
codes.put(20, "twenty");
codes.put(3, "three");
~~~

When serialized, numeric keys are converted into string JSON field names. Map sorting order relies on Java keys and Jackson's comparison mechanism; do not assume that order always matches the lexicographical order of strings after key serializer conversion.

For Maps using custom keys:

- Clearly define how keys are serialized into JSON names.
- Determine whether the comparator can compare all keys.
- Check the possibility of two distinct Java keys becoming the same JSON name.
- Write tests against actual JSON, not just Map iteration order.

For stable JSON contracts, Map<String, T> is usually more predictable than a Map with object or custom keys.

## 8. Controlling ObjectNode Field Order

ObjectNode is an object in the tree model. When creating a node and adding fields in a specific sequence, typical usage preserves the order in which fields are added:

~~~java
ObjectNode user = mapper.createObjectNode();

user.put("id", "U-100");
user.put("displayName", "Linh");
user.put("active", true);
~~~

The output preserves field insertion order under default ObjectNode structure. If a specific presentation order is needed, add fields in that order when constructing the tree.

When copying or transforming an ObjectNode, note that operations may preserve existing order or append new fields at the end. If you need to build output with a different order, create a new ObjectNode and copy fields in the desired sequence:

~~~java
ObjectNode ordered = mapper.createObjectNode();

ordered.set("id", source.get("id"));
ordered.set("displayName", source.get("displayName"));
ordered.set("active", source.get("active"));
~~~

If a field might be missing, check before setting to avoid passing Java null into the node API:

~~~java
ObjectNode ordered = mapper.createObjectNode();

for (String name : List.of("id", "displayName", "active")) {
    JsonNode value = source.get(name);

    if (value != null) {
        ordered.set(name, value.deepCopy());
    }
}
~~~

In Jackson Databind versions supporting JsonNodeFeature.WRITE_PROPERTIES_SORTED, you can enable this feature to write ObjectNodes sorted by property name:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(JsonNodeFeature.WRITE_PROPERTIES_SORTED)
    .build();
~~~

This feature belongs to tree node configuration and exists in newer Jackson versions; check the API of your exact project version before using it. It is for ObjectNode, and does not replace sorting configurations for POJO properties or Map keys.

If your project version does not yet have this feature, build the ObjectNode in the required output order or convert the subtree into an ordered Map before serializing.

## 9. Sorting POJOs and Maps in the Same Mapper

An API can contain both DTOs and Maps. Both features can be enabled:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(MapperFeature.SORT_PROPERTIES_ALPHABETICALLY)
    .enable(SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS)
    .build();
~~~

Example:

~~~java
public record AuditResponse(
    String requestId,
    String event,
    Map<String, Object> metadata
) {}

Map<String, Object> metadata = new HashMap<>();
metadata.put("source", "api");
metadata.put("attempt", 2);
metadata.put("region", "ap-southeast-1");

AuditResponse response =
    new AuditResponse("REQ-100", "created", metadata);

String json = mapper.writeValueAsString(response);
~~~

The mapper sorts properties of AuditResponse by name and sorts entries of metadata by key. The two policies operate independently but can be applied together in one serialization pass.

If a DTO needs custom order, use @JsonPropertyOrder on that DTO. If a Map needs to preserve insertion order instead of alphabetical sorting, consider not enabling ORDER_MAP_ENTRIES_BY_KEYS globally or using a separate writer for the path that needs sorting.

## 10. Array Order Is a Different Matter

Do not confuse object key order with array element order.

A JSON array is an ordered sequence. The following two arrays are not equivalent:

~~~json
["created", "updated", "deleted"]
~~~

~~~json
["deleted", "updated", "created"]
~~~

If an array represents event history, chronological order carries meaning. If an array represents a set of labels where order does not matter, the application may choose to sort before serializing, but that is a business rule of the data.

Jackson does not automatically sort Lists or ArrayNodes just because ORDER_MAP_ENTRIES_BY_KEYS or SORT_PROPERTIES_ALPHABETICALLY is enabled.

For example, to sort a list of codes before writing:

~~~java
List<String> sortedTags = tags.stream()
    .sorted()
    .toList();
~~~

Only do this if the contract allows changing order. For lists with positional meaning, preserve the source order.

## 11. Stable Ordering Does Not Mean Canonical JSON

This is especially important when output is used for digital signatures, hashes, checksums, or content identifiers.

Enabling these features:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(MapperFeature.SORT_PROPERTIES_ALPHABETICALLY)
    .enable(SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS)
    .build();
~~~

can make parts of the output more stable. However, that does not automatically produce canonical JSON according to a standardized specification.

Output bytes can still differ due to:

- Number representation, especially BigDecimal, exponents, and trailing zeros.
- Character escaping rules in strings.
- Encoding and Unicode rules.
- Null inclusion and property filters.
- Date/time formatting, timezone, and locale.
- Custom serializers or key serializers.
- Pretty printing and whitespace.
- Array element order.
- ObjectNodes built from sources with different insertion orders.
- Jackson version or configuration changes.

If JSON is used as input for a digital signature or hash, both systems must produce the exact same byte sequence. Key sorting alone is not enough.

You can use a canonicalization standard such as JSON Canonicalization Scheme (JCS, RFC 8785). This standard specifies how to normalize property names, number serialization, and other representation details so that parties generate the same canonical bytes from the same compliant JSON data.

Jackson is a JSON parsing and serialization library; standard sorting features do not mean Jackson implements full RFC 8785 automatically. If signatures or hashes depend on canonical JSON, use a canonicalization library compliant with the chosen standard and verify against that standard's test vectors.

Do not write your own key-sorting function and call the output canonical. Differences in numbers, escaping, Unicode, and invalid data can cause signatures between systems to mismatch.

## 12. Pretty Printing Does Not Determine Property Order

Pretty printing only adds whitespace and newlines to make JSON readable:

~~~java
ObjectWriter prettyWriter = mapper.writerWithDefaultPrettyPrinter();
String json = prettyWriter.writeValueAsString(response);
~~~

It does not sort fields automatically. If you need both sorting and pretty printing, configure ordering on the mapper or writer first, then apply the pretty printer:

~~~java
ObjectWriter readableWriter = mapper.writer()
    .with(SerializationFeature.INDENT_OUTPUT)
    .with(SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS);
~~~

For POJOs, global alphabetical order or @JsonPropertyOrder still needs separate configuration. For ObjectNode, use insertion order or the JsonNode feature if supported by the version.

Pretty output and compact output usually represent the same JSON structure but have different byte sequences. Therefore, do not sign or hash pretty output if the other system canonicalizes under a different rule.

## 13. Verifying Stable Output with Tests

A test should verify the actual order in the JSON string, not only check that two JSON trees contain the same data. When comparing trees, object field order is usually not the focus; when testing an output policy, check the string or field positions.

Example testing POJOs and Maps:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.databind.MapperFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import org.junit.jupiter.api.Test;

class JsonPropertyOrderingTest {

    record UserResponse(
        String id,
        String displayName,
        Map<String, Object> attributes
    ) {}

    private final ObjectMapper mapper = JsonMapper.builder()
        .enable(MapperFeature.SORT_PROPERTIES_ALPHABETICALLY)
        .enable(SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS)
        .build();

    @Test
    void sortsBeanPropertiesAndMapKeys() throws Exception {
        Map<String, Object> attributes = new HashMap<>();
        attributes.put("timezone", "UTC");
        attributes.put("language", "vi");

        UserResponse response =
            new UserResponse("U-100", "Linh", attributes);

        String json = mapper.writeValueAsString(response);

        assertTrue(json.indexOf("\"attributes\"") < json.indexOf("\"displayName\""));
        assertTrue(json.indexOf("\"displayName\"") < json.indexOf("\"id\""));
        assertTrue(json.indexOf("\"language\"") < json.indexOf("\"timezone\""));
    }
}
~~~

The example above assumes Map and HashMap imports are added. It verifies bean property order and key order inside the Map separately.

If using @JsonPropertyOrder, write a test for that specific class to prevent refactoring from changing output order. If using ObjectNode, test field order in the JSON string or the corresponding tree-node feature.

Do not use snapshot tests overly sensitive to whitespace if the only goal is key ordering. You can parse the output and check field order via a parser or compare string positions, while keeping a separate test for data structure.

## 14. Common Configuration Mistakes

| Misconception | Consequence | Correct Understanding |
|---|---|---|
| Enabling SORT_PROPERTIES_ALPHABETICALLY and expecting Maps to sort too | Maps still follow Map/serializer order. | Enable ORDER_MAP_ENTRIES_BY_KEYS or use an ordered Map. |
| Enabling ORDER_MAP_ENTRIES_BY_KEYS and expecting POJOs to reorder | Bean properties are not controlled by the Map feature. | Use @JsonPropertyOrder or MapperFeature. |
| Assuming HashMap has a stable order | Output can change depending on construction and runtime. | Use LinkedHashMap, TreeMap, or sort on serialization. |
| Assuming ObjectNode sorts alphabetically automatically | Order may follow field insertion order. | Build nodes in a deterministic order or use JsonNodeFeature if available. |
| Sorting every List for prettier output | May alter business ordering semantics. | Only sort arrays when the contract treats them as unordered sets. |
| Using key sorting to sign JSON | Byte output can still differ due to numbers, escaping, Unicode, or whitespace. | Use a canonicalization standard like JCS. |
| Mutating the mapper after the application is running | Requests may observe inconsistent configurations. | Configure before use and create separate writers for local needs. |

## 15. Process for Choosing an Ordering Policy

When designing a response or export file, determine:

1. Which POJO fields require a fixed presentation order?
2. Do Maps need key sorting or insertion order preserved?
3. Do ObjectNodes built from dynamic data need a fixed order?
4. Do arrays carry positional ordering meaning?
5. Does the output only need readability/clean diffs, or must it produce canonical byte sequences?
6. Does the policy apply application-wide or only to a single DTO/endpoint?
7. Are there tests proving the actual output order?

A practical set of choices:

- Use @JsonPropertyOrder when a public DTO has a specific field order.
- Use MapperFeature.SORT_PROPERTIES_ALPHABETICALLY when you want an alphabetical POJO policy on the mapper.
- Use SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS when Maps need sorting by key on serialization.
- Use LinkedHashMap when insertion order is already determined and must be preserved.
- Use TreeMap when all logic needs the Map ordered by a comparator.
- Build ObjectNode in the desired order or use JsonNodeFeature appropriate for your version.
- Use standard canonicalization when the byte sequence is part of a signature or hash.

## Conclusion

Jackson has multiple mechanisms to control output order, each applying to a specific data category. @JsonPropertyOrder and MapperFeature.SORT_PROPERTIES_ALPHABETICALLY control POJO properties; SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS controls Map keys; ObjectNode typically follows field insertion order or the corresponding tree-node feature if supported by the version.

Choose policies based on the goal: readable ordering, stable output for diffs/tests, or canonical bytes for signatures/hashes. Sorting fields and keys reduces unnecessary differences, but does not replace canonical JSON standards. Test POJOs, Maps, ObjectNodes, and arrays separately to ensure each data type preserves the exact order required by the contract.
