# Testing Re-importing Data with Properties Unknown to the Current Version

## 1. Compatibility Challenges as JSON Structures Evolve

Systems often run multiple versions concurrently. A newer service may add properties to a JSON response while an older consumer still uses a Java class that does not declare those properties. When the older consumer reads the newer data, Jackson must decide how to handle unknown properties.

For example, the initial version of an application has the model:

    public class Customer {
        private String id;
        private String name;
        // getters/setters
    }

A later version's payload adds the loyaltyLevel property:

    {
      "id": "C-100",
      "name": "Lan",
      "loyaltyLevel": "GOLD"
    }

The older Customer class lacks a loyaltyLevel property. This situation is commonly referred to as an **unknown property** or a property not yet known to the current version.

This is a forward compatibility problem: can an older consumer continue reading payloads produced by a newer producer? Beyond reading successfully, you must also determine whether new data is lost when the application reads JSON and writes it back out.

There are three common policies:

1. **Reject unknown properties:** detect that the payload does not match the current model and raise an error.
2. **Ignore unknown properties:** read the known data portion and discard the new part.
3. **Retain unknown properties:** read known fields into the Java model and store the remaining fields so they can be written back later.

Which policy to choose depends on the data contract, compatibility goals, and information preservation requirements.

## 2. Default Jackson Behavior

Jackson Databind provides the DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES feature. In a default ObjectMapper configuration, this feature is enabled. Therefore, if JSON contains a property that cannot be mapped to the target type and there is no mechanism to handle that property, Jackson typically throws UnrecognizedPropertyException.

Example:

    import com.fasterxml.jackson.databind.ObjectMapper;

    public class StrictReadExample {
        public static class Customer {
            public String id;
            public String name;
        }

        public static void main(String[] args) throws Exception {
            ObjectMapper mapper = new ObjectMapper();
            String json = """
                    {
                      "id": "C-100",
                      "name": "Lan",
                      "loyaltyLevel": "GOLD"
                    }
                    """;

            Customer customer = mapper.readValue(json, Customer.class);
        }
    }

With standard default configuration, this read fails because Customer has no loyaltyLevel property. Jackson does not automatically guess that new properties should be ignored.

Strict behavior is helpful in systems where schemas must match exactly. It helps catch typos in field names, mismatched payload versions, or producers sending out-of-contract data. However, it also makes older consumers fragile when a producer merely adds an optional field.

## 3. Inspecting and Classifying Unknown Properties

When encountering an error, distinguish an unknown property from a recognized property that is configured to be ignored:

| Case | Meaning | Related Mechanism |
|---|---|---|
| Unknown property | Target Java type does not declare or recognize the JSON field name | FAIL_ON_UNKNOWN_PROPERTIES |
| Ignored property | Jackson recognizes the property, yet an annotation or config instructs ignoring it | FAIL_ON_IGNORED_PROPERTIES and ignore rules |
| Known property with wrong type | Field name is valid, but JSON value cannot map to the Java type | Corresponding deserialization/coercion error |
| Missing property | JSON omits a field declared by the model | Creator/validation/default value policy |

FAIL_ON_UNKNOWN_PROPERTIES and FAIL_ON_IGNORED_PROPERTIES do not address the same situation. Disabling the first feature does not mean all mapping errors are ignored; wrong data types or creator rule violations can still cause reading to fail.

## 4. Ignoring New Properties via Mapper Configuration

If the application accepts payloads with additional fields and does not need to retain those fields, you can disable FAIL_ON_UNKNOWN_PROPERTIES:

    ObjectMapper tolerantMapper = new ObjectMapper()
            .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

Then:

    Customer customer = tolerantMapper.readValue(json, Customer.class);

Jackson maps id and name; loyaltyLevel is ignored. This approach suits consumers that only need the known data portion and have no requirement to re-emit the full payload.

Advantages:

- Minimal changes, quick to apply to a mapper.
- Older consumers continue reading payloads with added properties.
- No need to modify every DTO class when the schema adds optional fields.

Limitations:

- New fields are lost from the Java object.
- If Customer is serialized afterward, loyaltyLevel will not appear in the JSON.
- Field name typos in payloads can also be ignored, leaving data unmapped without warning.
- If a shared mapper is used for multiple data types, a relaxed policy can affect payloads that ought to be strictly checked.

Therefore, disable this feature globally only when the entire application genuinely intends to apply a tolerant policy to all relevant reads.

## 5. Ignoring Unknown Properties at the Class Level

If only one DTO needs to accept new properties, you can use an annotation:

    import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

    @JsonIgnoreProperties(ignoreUnknown = true)
    public class Customer {
        private String id;
        private String name;

        public Customer() {
        }

        public String getId() {
            return id;
        }

        public void setId(String id) {
            this.id = id;
        }

        public String getName() {
            return name;
        }

        public void setName(String name) {
            this.name = name;
        }
    }

When reading JSON containing loyaltyLevel, Jackson maps known properties and ignores remaining ones. The policy is placed directly on the Customer type, making it easy to spot when inspecting the DTO.

Comparing the two approaches:

| Configuration Method | Scope of Impact | When Appropriate |
|---|---|---|
| Disable FAIL_ON_UNKNOWN_PROPERTIES on ObjectMapper | All types read using that mapper, unless overridden by a dedicated mechanism | Application has a uniform tolerant policy |
| @JsonIgnoreProperties(ignoreUnknown = true) | Annotated type | Only specific DTOs are permitted to receive new fields |

The ignoreUnknown annotation does not preserve ignored fields. If you need to re-import and then re-emit a payload while retaining new fields, a different storage mechanism is needed.

## 6. Retaining Unknown Properties with @JsonAnySetter

If an older consumer needs to read a new payload, edit known data, and write it back without losing new fields, you can collect unrecognized properties into a Map.

Jackson provides @JsonAnySetter to receive remaining properties. You can pair it with @JsonAnyGetter to emit those properties back to JSON during serialization.

    import com.fasterxml.jackson.annotation.JsonAnyGetter;
    import com.fasterxml.jackson.annotation.JsonAnySetter;
    import com.fasterxml.jackson.annotation.JsonProperty;
    import com.fasterxml.jackson.databind.JsonNode;

    import java.util.LinkedHashMap;
    import java.util.Map;

    public class ExtensibleCustomer {
        private String id;
        private String name;

        private final Map<String, JsonNode> additionalProperties =
                new LinkedHashMap<>();

        public String getId() {
            return id;
        }

        public void setId(String id) {
            this.id = id;
        }

        public String getName() {
            return name;
        }

        public void setName(String name) {
            this.name = name;
        }

        @JsonAnySetter
        public void captureUnknown(String propertyName, JsonNode value) {
            additionalProperties.put(propertyName, value);
        }

        @JsonAnyGetter
        public Map<String, JsonNode> additionalProperties() {
            return additionalProperties;
        }
    }

In the example, known fields id and name are mapped to regular properties. Unknown fields such as loyaltyLevel, marketing, or preferences are retained as JsonNode in additionalProperties.

When writing back:

    ObjectMapper mapper = new ObjectMapper();
    ExtensibleCustomer customer =
            mapper.readValue(json, ExtensibleCustomer.class);

    customer.setName("Lan Nguyen");

    String rewritten = mapper.writeValueAsString(customer);

The output JSON contains the updated name along with the unknown fields retained in the Map. This is an appropriate choice when the application acts as an intermediary: understanding part of the schema while needing to forward the rest.

### Why Use JsonNode for Extension Values?

If using Map<String, Object>, Jackson typically maps JSON values to generic Java types such as String, Integer/Long/Double, Boolean, List, or Map. This is convenient, though it can lose some type details or make numeric handling configuration-dependent.

Map<String, JsonNode> keeps the JSON structure explicit:

- Nested objects remain ObjectNode.
- Arrays remain ArrayNode.
- Strings, numbers, booleans, and null retain their respective node types.
- An extension field can be traversed or edited using the Tree Model API.

JsonNode preserves JSON structural meaning and values, but it does not preserve exact input bytes, whitespace, original text ordering in every case, or original escaping. If exact document text must be preserved, store the raw payload separately.

## 7. Working with Extension Fields After Import

The additional map can be accessed to read or modify a field that the current version has not yet modeled as a Java property:

    JsonNode loyaltyLevel = customer.additionalProperties()
            .get("loyaltyLevel");

    if (loyaltyLevel != null && loyaltyLevel.isTextual()) {
        System.out.println(loyaltyLevel.asText());
    }

You can replace the value:

    customer.additionalProperties().put(
            "loyaltyLevel",
            mapper.getNodeFactory().textNode("PLATINUM")
    );

Or remove the field:

    customer.additionalProperties().remove("marketing");

If an extension field is an object or array, check the node type before using ObjectNode/ArrayNode to edit it. Never cast before verifying isObject() or isArray().

### Avoiding Property Name Collisions

Do not store a name in additionalProperties that matches a known property such as id or name. Jackson handles declared properties through standard mechanisms; the any-setter is for remaining names. However, when code programmatically adds data to the Map, control names so you do not produce JSON with duplicate fields or confuse consumers.

You can check the name before adding:

    if ("id".equals(propertyName) || "name".equals(propertyName)) {
        throw new IllegalArgumentException(
                "Known property cannot be stored as an extension"
        );
    }

For large open schemas, define a namespace or prefix convention for extension fields to reduce collision risk when future versions add new properties.

## 8. Retaining Open Data with the Tree Model

If mapping into a POJO is unnecessary, you can read the entire payload into a JsonNode:

    JsonNode root = mapper.readTree(json);

The Tree Model naturally fits data with changing structures. A consumer can read the fields it understands, update them via ObjectNode, and write the tree back:

    ObjectNode customer = (ObjectNode) root;

    String id = customer.path("id").asText();
    customer.put("name", "Lan Nguyen");

    String rewritten = mapper.writeValueAsString(customer);

Other properties such as loyaltyLevel remain in the tree because the application does not map the document into a class containing only a fixed set of fields. This is a simple way to retain parts of JSON that the current version does not yet need to interpret.

Before casting root to ObjectNode, verify root is non-null and isObject(). A JSON root can also be an array, string, number, boolean, or null. If the contract requires an object, reject an unsuitable root instead of blindly casting.

The Tree Model holds the JSON structure in memory. For large payloads, weigh the cost of building the full tree; you can use the Streaming API to process elements selectively and retain only necessary branches.

## 9. Testing Reading New Payloads with Old Models

A good test clearly describes producer and consumer versions:

- Producer v1 generates JSON with only id and name.
- Producer v2 adds loyaltyLevel and preferences.
- Consumer v1 knows only id and name.
- Consumer v2 also knows the new properties.

Payload from producer v2:

    {
      "id": "C-100",
      "name": "Lan",
      "loyaltyLevel": "GOLD",
      "preferences": {
        "language": "vi",
        "notifications": true
      }
    }

Test cases can be organized as:

| Case | Read Approach | Expected Result |
|---|---|---|
| T01 | Consumer v1, default strict mapper | Throws unknown property error |
| T02 | Consumer v1, FAIL_ON_UNKNOWN_PROPERTIES disabled | Reads successfully; new fields discarded |
| T03 | Consumer v1 with ignoreUnknown = true | Reads successfully; new fields discarded |
| T04 | Extensible consumer with @JsonAnySetter | Reads successfully; new fields stored in Map |
| T05 | Extensible model read then write back | Both known fields and extension fields present in JSON |
| T06 | Tree Model read then write back | Fields in tree remain structurally present |
| T07 | Payload has known field with wrong type | Still must handle type error per policy; unknown-property tolerance does not fix this |

### JUnit Test Example

    import com.fasterxml.jackson.databind.ObjectMapper;
    import com.fasterxml.jackson.databind.exc.UnrecognizedPropertyException;
    import org.junit.jupiter.api.Test;

    import static org.junit.jupiter.api.Assertions.*;

    class UnknownPropertyTest {
        private final ObjectMapper strictMapper = new ObjectMapper();

        private final ObjectMapper tolerantMapper = new ObjectMapper()
                .disable(
                        DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
                );

        private static final String NEW_PAYLOAD = """
                {
                  "id": "C-100",
                  "name": "Lan",
                  "loyaltyLevel": "GOLD"
                }
                """;

        @Test
        void strictMapperRejectsUnknownProperty() {
            assertThrows(
                    UnrecognizedPropertyException.class,
                    () -> strictMapper.readValue(
                            NEW_PAYLOAD,
                            Customer.class
                    )
            );
        }

        @Test
        void tolerantMapperReadsKnownProperties() throws Exception {
            Customer customer = tolerantMapper.readValue(
                    NEW_PAYLOAD,
                    Customer.class
            );

            assertEquals("C-100", customer.getId());
            assertEquals("Lan", customer.getName());
        }

        @Test
        void extensibleModelPreservesUnknownProperty() throws Exception {
            ExtensibleCustomer customer = strictMapper.readValue(
                    NEW_PAYLOAD,
                    ExtensibleCustomer.class
            );

            assertEquals(
                    "GOLD",
                    customer.additionalProperties()
                            .get("loyaltyLevel")
                            .asText()
            );

            String output = strictMapper.writeValueAsString(customer);
            JsonNode result = strictMapper.readTree(output);

            assertEquals("GOLD", result.path("loyaltyLevel").asText());
        }
    }

This test snippet is an illustrative skeleton; the Customer, ExtensibleCustomer classes, and Jackson/JUnit imports belong in your test project. The last test case is important because it verifies not only that the new payload can be read, but also that the field is retained when serialized back.

## 10. Reading Successfully Does Not Mean Data Is Preserved

A common design mistake is checking only that readValue does not throw an exception and concluding the consumer is compatible.

Consider this cycle:

    JSON v2
       |
       v
    Consumer v1 DTO (knows only id, name)
       |
       v
    Edit name
       |
       v
    Serialize DTO v1
       |
       v
    New JSON (loyaltyLevel is gone)

If using ignoreUnknown or disabling FAIL_ON_UNKNOWN_PROPERTIES, reading succeeds, yet the new field has already been stripped from the object. When written back, that field cannot reappear on its own.

If the application only reads data for display and never writes the payload back, discarding new fields may be completely fine. However, if the application is a gateway, proxy, data synchronizer, editor tool, or forwarding service, dropping fields can corrupt newer-version data.

Distinguish among:

- **Tolerant read:** the consumer accepts payloads with additional fields.
- **Structural lossless round-trip:** the consumer reads, modifies the part it knows, and writes back while retaining unknown fields.
- **Byte-for-byte preservation:** preserving the exact original text, including whitespace, key order, escaping, and numeric formatting.

Ignore unknown only solves tolerant reads. An any-setter or Tree Model can support preserving JSON structure during round-trips. To achieve byte-for-byte preservation, store the raw payload or use an appropriate text-level mechanism; JsonNode is not a verbatim copy.

## 11. Choosing Strict vs. Tolerant Policies

Do not enable tolerant mode for every scenario without consideration:

| Context | Commonly Appropriate Policy | Reason |
|---|---|---|
| Internal command with strict schema | Strict | Misspelled field could lose data or execute the wrong command |
| Event consumer needing additive compatibility | Controlled tolerant | Producers may add optional fields |
| Gateway forwarding payloads | Preserve unknown | Do not lose data the gateway does not understand |
| General JSON editor tool | Tree Model or preserve extensions | Must keep branches outside the edited scope |
| Security-sensitive request | Strict or explicit allowlist | Do not silently accept unpermitted fields |
| Analytics reading only specific fields | Tolerant with logging/metrics | May drop new fields while still tracking schema drift |

Strictness catches mismatches early. Tolerance enables phased deployments without requiring every consumer to upgrade simultaneously. Preserving unknown fields fits when data passes through components that do not understand the full schema.

## 12. Monitoring Schema Drift When Ignoring Unknown Fields

If new fields are ignored, the application may lose visibility into producer schema changes. You can use logging, metrics, or DeserializationProblemHandler to record unknown properties while continuing processing.

DeserializationProblemHandler lets the application customize handling of certain deserialization situations, including unknown properties. A handler can record metrics on field names, payload types, or producer versions, then decide whether the situation is handled or let Jackson proceed with default behavior.

Do not automatically log the full values of unknown fields. New fields may contain personal data, tokens, or sensitive information. Usually recording only the field name, message type, producer source, and occurrence count suffices.

Useful metrics might include:

- unknown property count by event type;
- new field encounter count by producer version;
- count of payloads rejected by strict mappers;
- count of retained extension fields;
- average and maximum extension Map sizes.

These metrics help detect when a producer has added fields while consumers have not yet been updated or made a compatibility decision.

## 13. Risks to Control When Retaining Unknown Properties

Retaining every unfamiliar field prevents data loss, yet it also expands the data surface that the application stores and re-emits.

- **Payload size:** payloads may contain large nested objects or arrays; limit JSON size and depth.
- **Sensitive data:** new fields may contain information that should not be stored or re-emitted. Enforce name/path filtering or data classification policies.
- **Schema conflicts:** a field currently unknown today could become an official field in a later version. Prevent extension maps from claiming or overwriting standard property names.
- **Unexpected data types:** do not cast unknown values to arbitrary Java types; JsonNode preserves structure for later handling.
- **Integrity:** if the application modifies extension fields, validate corresponding permissions and business rules.
- **Compatibility:** a retained field might no longer be valid for the current producer version; preserving does not mean validating that the field is valid.

With untrusted data, configure appropriate parser limits and avoid passing unvalidated extension maps directly to downstream systems.

## 14. Designing Payloads for Forward Compatibility

So producer/consumer versions can deploy asynchronously, apply several principles:

1. Prefer adding optional fields instead of changing the meaning or type of existing fields.
2. Do not rename fields without a compatibility period; temporarily accept both old and new names via aliases when appropriate.
3. Never reuse an old field name for a completely different meaning.
4. Clearly specify whether unknown fields are rejected, ignored, or retained at each service boundary.
5. Test old consumers against new producer payloads before releasing.
6. If payloads pass through gateways or are read and re-emitted, test preservation of unknown fields.
7. Monitor schema drift to see when new fields appear in production.

Adding fields is usually easier to keep compatible than removing fields or changing types. However, that holds true only when older consumers have an appropriate unknown-field handling policy and producers do not alter the semantics of existing fields.

## 15. Conclusion

When a Jackson version reads JSON containing properties unknown to the current Java model, ObjectMapper's default behavior is to fail via FAIL_ON_UNKNOWN_PROPERTIES. New fields can be ignored by disabling the feature or using @JsonIgnoreProperties(ignoreUnknown = true), but those fields are lost when re-serializing the DTO. If they must be retained, use @JsonAnySetter paired with @JsonAnyGetter to store extension fields, or use JsonNode to keep the entire tree structure. Testing must cover both reading and re-serialization, because reading successfully alone does not prove data is preserved. Strict, tolerant, or preserve policies should be chosen based on the consumer's role, data preservation requirements, and payload risks.
