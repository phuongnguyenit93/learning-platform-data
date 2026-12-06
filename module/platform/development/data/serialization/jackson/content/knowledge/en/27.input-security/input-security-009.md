# Designing a Policy for Handling Duplicate Property Names

## 1. What Are Duplicate Property Names in JSON?

A JSON object is a collection of name-value pairs. Example:

~~~json
{
  "id": "U-10",
  "name": "Lan"
}
~~~

Property names (member names) should be unique within the same object. RFC 8259 recommends that names within an object be unique; if an object contains the same name multiple times, different parsers can behave inconsistently. Some parsers keep the first value, some keep the last value, some throw an error, or handle it in a custom way.

Example:

~~~json
{
  "role": "reader",
  "role": "administrator"
}
~~~

This payload supplies two values for the same name role. If a Java class has only one role property, the application cannot represent both values simultaneously under standard binding. The outcome can depend on the parser and processing order.

This is not just a formatting issue. If one defense layer inspects the first value while the backend uses the last value, two components can interpret the same request differently. For fields controlling permissions, prices, statuses, or signatures, this discrepancy can become a security vulnerability.

**The safe policy is usually to reject objects with duplicate property names right at the data-ingestion boundary.**

## 2. Does Jackson Enable Duplicate Name Detection by Default?

Jackson Core provides parser-level duplicate field name detection:

~~~java
StreamReadFeature.STRICT_DUPLICATE_DETECTION
~~~

This feature is disabled by default in standard configurations because it needs to record previously seen names inside each object for comparison. When enabled, the parser throws an error as soon as it encounters a second name matching one already seen in the same object.

It can be enabled when constructing a JsonFactory:

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory factory = JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .build();

ObjectMapper mapper = new ObjectMapper(factory);
~~~

ObjectMapper uses this factory for JSON reading operations. Because detection occurs at the parser layer, the policy applies before data is mapped into POJOs, Maps, or JsonNodes.

Example:

~~~java
String json = """
        {
          "role": "reader",
          "role": "administrator"
        }
        """;

JsonNode result = mapper.readTree(json);
~~~

The read fails when the parser encounters the second occurrence of role. Jackson does not proceed and let one value silently overwrite the other.

## 3. Enable Strict Duplicate Detection Across the Mapper

If the application uses multiple target types, configure JsonFactory before building a shared ObjectMapper:

~~~java
public final class JsonConfiguration {
    private JsonConfiguration() {
    }

    public static ObjectMapper createStrictMapper() {
        JsonFactory factory = JsonFactory.builder()
                .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
                .build();

        return new ObjectMapper(factory);
    }
}
~~~

This mapper enforces duplicate detection for:

- Reading directly into POJOs via readValue().
- Reading into a JSON tree via readTree().
- Reading into Maps or collections.
- Reading nested objects.
- Reading data through JsonParser instances created from the same JsonFactory.

Because the feature lives in the parser, it does not depend on whether the property is declared in the Java class. A repeated name is still caught even if it is an unknown property.

Configure the factory before the mapper is used and share the finished mapper. Do not toggle parser features arbitrarily while handling concurrent requests.

## 4. Distinguish Parser-Level Detection from Tree-Only Detection

Jackson Databind also has the feature:

~~~java
DeserializationFeature.FAIL_ON_READING_DUP_TREE_KEY
~~~

This feature instructs the JsonNode deserializer to fail when reading duplicate keys into the Tree Model. Example:

~~~java
ObjectMapper treeStrictMapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_READING_DUP_TREE_KEY)
        .build();
~~~

The two mechanisms differ in scope:

| Mechanism | Scope |
|---|---|
| StreamReadFeature.STRICT_DUPLICATE_DETECTION | Detects at the parser layer; applies to all data types read via that parser |
| FAIL_ON_READING_DUP_TREE_KEY | Checks for duplicate keys when Jackson constructs JsonNode |

If an application reads JSON solely into JsonNode, the tree-specific feature can be helpful. If the same input can be read into POJOs, Maps, or the Tree Model across different places, parser-level strict detection yields a more consistent policy.

Both can be enabled for explicit defense across both parser and Tree Model, though there is no need to enable the tree-only feature as a substitute for parser-level detection on a mapper already using a strict parser.

## 5. Duplicate Detection Applies Within Each Object

Identical names across two separate objects are not duplicates:

~~~json
{
  "primary": {
    "id": 1,
    "name": "Lan"
  },
  "secondary": {
    "id": 2,
    "name": "Minh"
  }
}
~~~

The primary and secondary objects both contain id and name fields. This structure is valid because names only need to be unique within each object.

Likewise, array elements may share the same field names:

~~~json
[
  {"id": 1, "name": "Lan"},
  {"id": 2, "name": "Minh"}
]
~~~

The parser maintains separate duplicate-detection state for each open object. When an object closes, that object's name scope ends. Therefore, strict mode does not forbid DTOs in the same list from sharing property names.

## 6. Nested Objects Must Also Be Checked

Duplicates can reside deep inside the structure:

~~~json
{
  "user": {
    "id": "U-10",
    "permissions": {
      "read": true,
      "read": false
    }
  }
}
~~~

The name read repeats inside the permissions object. If application code only inspects top-level fields, errors in child objects can slip past. Parser-level strict duplicate detection tracks every object in the stream, catching duplicates at any nesting depth.

Test both root-level duplicates and duplicates inside nested objects. A security policy should apply uniformly across the whole document.

## 7. Escaped Names in JSON

JSON allows representing characters in property names via Unicode escape sequences. Two distinct textual spellings can produce the same name after the parser decodes them:

~~~json
{
  "role": "reader",
  "ro\u006ce": "administrator"
}
~~~

In the JSON above, the escape sequence \u006c represents the letter l. After decoding, both names resolve to role.

The Jackson parser decodes escapes in field names before property binding. Strict duplicate detection recognizes the two decoded names as identical. Add a test on your exact Jackson version to lock this behavior into your security contract.

Do not scan raw text for duplicate name strings using regex. Escaping, whitespace, string literals, and nesting make raw text matching insufficient to understand JSON structure.

## 8. The Tree Model Can Hide Duplicates If Not Checked Earlier

When duplicate detection is off, the Tree Model stores objects in a key-value map. One key cannot hold two separate values in a standard ObjectNode. When parsing JSON with duplicate keys, the later value can overwrite the earlier value in the tree.

Example:

~~~java
ObjectMapper mapper = new ObjectMapper();

JsonNode root = mapper.readTree("""
        {
          "role": "reader",
          "role": "administrator"
        }
        """);

System.out.println(root.path("role").asText());
~~~

Once the tree is built, the application may see only a single role value. The fact that the name appeared twice is no longer represented in a standard JsonNode.

Therefore, do not parse with a permissive mapper first and search for duplicates inside JsonNode afterward. By then, the evidence to detect may already be lost. Enable strict detection on the parser before creating the tree or binding POJOs.

## 9. POJOs and Maps Are Also Not the Place to Resolve Duplicates

When duplicate detection is disabled, Jackson can assign the same property multiple times in token order. On mutable beans, setters can run multiple times; on Maps, a key can be overwritten. The outcome typically follows "last value wins" semantics, yet this must not be relied upon as a safe contract.

Example:

~~~json
{
  "limit": 10,
  "limit": 1000000
}
~~~

A Java class with a limit field may end up holding 1000000 if the later assignment overwrites the earlier one. A gateway, validator, or another library might pick the first value. If layers disagree, a request can pass checks in one layer yet execute with a different value downstream.

The duplicate policy must be enforced before data reaches objects with side effects or authorization logic.

## 10. Strict Parser Detection Does Not Catch Every Property Collision

There is a subtle case: two distinct JSON names can map to the same Java property.

Example:

~~~java
public class AccessRequest {
    @JsonProperty("accessRole")
    @JsonAlias("role")
    private String accessRole;

    public String getAccessRole() {
        return accessRole;
    }

    public void setAccessRole(String accessRole) {
        this.accessRole = accessRole;
    }
}
~~~

Payload:

~~~json
{
  "accessRole": "reader",
  "role": "administrator"
}
~~~

The names accessRole and role differ at the JSON syntax level. Therefore, parser-level duplicate detection does not treat them as duplicate keys. Yet both map to the same Java property.

This is a **post-normalization property collision (semantic property collision)**. It can arise from:

- @JsonAlias.
- MapperFeature.ACCEPT_CASE_INSENSITIVE_PROPERTIES.
- PropertyNamingStrategy or PropertyNamingStrategies.
- Custom deserializers that normalize names on their own.
- Unicode transformation or field-renaming rules in an intermediary layer.

If two names can map to the same sensitive business value, detect collisions at the binding/schema layer rather than relying solely on strict duplicate detection.

## 11. Detecting Collisions Between Canonical Names and Aliases

For known DTOs, you can check for both keys prior to binding:

~~~java
JsonNode root = mapper.readTree(json);

if (root.has("accessRole") && root.has("role")) {
    throw new IllegalArgumentException(
            "Send either accessRole or role, not both"
    );
}

AccessRequest request =
        mapper.treeToValue(root, AccessRequest.class);
~~~

This approach is straightforward when there are few aliases and a clear schema. If payloads have many aliases or nested objects, build a schema validation step mapping each JSON name to its canonical property name and detecting multiple sources targeting the same property.

A good rule:

- Accept either the canonical name or one alias per logical property.
- Reject if multiple names appear together in the same object.
- If payloads containing both names must be supported, require their values to match and verify that before binding.

Never let field order dictate which alias wins. Also never silently pick the canonical name without error if the alias carries a conflicting value.

## 12. Case-Insensitive Matching Creates Additional Collisions

Jackson can enable case-insensitive property name matching:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .enable(MapperFeature.ACCEPT_CASE_INSENSITIVE_PROPERTIES)
        .build();
~~~

In that mode, JSON names such as role, Role, and ROLE can all map to the bean's role property.

Parser-level strict duplicate detection compares field names in an object using decoded JSON names; it does not apply Databind's full case-insensitive rules. Thus, role and ROLE may not trigger parser duplicates yet still represent two inputs targeting the same Java property.

If case-insensitive matching is enabled:

- Evaluate whether the contract genuinely requires it.
- Check for names differing only in letter case.
- Do not enable it as an unplanned workaround for clients sending inconsistent casing.
- Add semantic collision detection for sensitive properties.

## 13. Choosing a Policy: Reject, First-Wins, or Last-Wins?

Three handling policies are common:

| Policy | Behavior | Assessment |
|---|---|---|
| Reject | Reject the object when duplicate names are detected | Recommended for APIs and untrusted data |
| First-wins | Keep the first value encountered | May diverge from other parsers |
| Last-wins | Keep the last value encountered | Prone to unintended overwrites and parser differentials |

### Reject

Rejecting makes the contract explicit: a property may appear at most once in the same object. Clients sending ambiguous payloads fail immediately at the input boundary.

This is usually the right choice for:

- Authorization or identity fields.
- Monetary values, quantities, and transaction states.
- Signed requests or requests validated across multiple layers.
- Messages passing through different gateways, proxies, and backends.
- Stored data requiring deterministic replay.

### First-Wins and Last-Wins

These two policies should only be used when a legacy protocol explicitly defines them and every participating component implements the exact same rule. Jackson's strict duplicate detection does not provide a first-wins or last-wins mode; it is a rejection mechanism.

If legacy semantics must be preserved, implement a dedicated parser/adapter deliberately, document its behavior with tests, and never leave other components to pick their own interpretation. Do not rely on the default Tree Model and assume it forms a portable contract.

## 14. Why Are Duplicate Names a Security Issue?

Duplicate property names can produce divergent interpretations across layers:

~~~text
Client sends JSON with two role fields
             |
             v
Gateway / WAF reads per rule A
             |
             v
Backend Jackson reads per rule B
             |
             v
Authorization logic uses a different value
~~~

Situations to watch closely:

- **Authorization:** one layer sees role = reader, another sees role = administrator.
- **Limit values:** a validator checks the small limit while the service enforces the large limit.
- **Routing:** a proxy picks tenant or endpoint from one field while the backend uses the other.
- **Digital signatures:** canonicalization and business processing can interpret the payload differently if duplicates are unspecified.
- **Audit:** logs record one value while execution logic uses another.

This falls under parser differential or request interpretation mismatch risks. No single parser needs a bug; it suffices for valid components to follow differing duplicate rules.

For signed requests, signature verification and execution must follow identical canonicalization rules. The simplest and safest policy is rejecting duplicates before passing payloads to downstream interpreters, while also defining signature verification order clearly per the protocol.

## 15. Policy for Untrusted Input Data

A strict input policy typically includes:

1. Limit body size and JSON depth.
2. Enable strict duplicate detection on JsonFactory.
3. Validate schema, data types, and required properties.
4. Detect semantic collisions from aliases, case-insensitive matching, or naming strategies.
5. Only afterward construct domain objects and execute side effects.
6. Log errors using error codes and locations without logging raw sensitive payloads.

Do not allow duplicate-name payloads deep into the system before checking at the business layer. By then, multiple components may already have read and acted on differing values.

## 16. Cost of Strict Duplicate Detection

Strict duplicate detection must track field names seen in each open object. This adds memory and CPU overhead compared to a parser that skips duplicate checks.

Cost depends on:

- Number of fields per object.
- Nesting depth.
- Number of parsed objects.
- Length and distinct count of property names.
- Document size and throughput.

For massive objects with tens of thousands of fields, the set of seen names can occupy substantial memory. For normal JSON requests, however, the cost is typically a worthwhile trade-off for unambiguous semantics.

Do not disable strict detection system-wide just because a microbenchmark shows overhead. Benchmark realistic payloads, enforce size/depth bounds, and allow permissive policies only at boundaries with explicit legacy contracts.

## 17. Testing Duplicate Detection

A test suite should cover duplicates at multiple levels, escaped names, and valid cases sharing names across distinct objects.

JUnit example:

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonMapper;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class DuplicatePropertyTest {
    private final ObjectMapper strictMapper = new ObjectMapper(
            JsonFactory.builder()
                    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
                    .build()
    );

    @Test
    void rejectsDuplicateTopLevelName() {
        String json = """
                {
                  "role": "reader",
                  "role": "administrator"
                }
                """;

        assertThrows(
                JsonProcessingException.class,
                () -> strictMapper.readTree(json)
        );
    }

    @Test
    void rejectsDuplicateNameInsideNestedObject() {
        String json = """
                {
                  "user": {
                    "id": 1,
                    "id": 2
                  }
                }
                """;

        assertThrows(
                JsonProcessingException.class,
                () -> strictMapper.readTree(json)
        );
    }

    @Test
    void allowsSameNameInDifferentObjects() throws Exception {
        String json = """
                [
                  {"id": 1},
                  {"id": 2}
                ]
                """;

        assertEquals(2, strictMapper.readTree(json).size());
    }

    @Test
    void rejectsDuplicateAfterJsonEscapeIsDecoded() {
        String json = """
                {
                  "role": "reader",
                  "ro\\u006ce": "administrator"
                }
                """;

        assertThrows(
                JsonProcessingException.class,
                () -> strictMapper.readTree(json)
        );
    }
}
~~~

The final test uses an escape inside a JSON text block. Once the parser decodes field names, both names evaluate to the same string. Run tests against your application's exact Jackson version to lock parser configuration and behavior under test.

### Testing Semantic Collisions from Aliases

The strict parser does not detect two distinct names mapping to one property:

~~~java
String json = """
        {
          "accessRole": "reader",
          "role": "administrator"
        }
        """;

JsonNode root = strictMapper.readTree(json);

assertTrue(root.has("accessRole"));
assertTrue(root.has("role"));

if (root.has("accessRole") && root.has("role")) {
    throw new IllegalArgumentException(
            "Conflicting names for accessRole"
    );
}
~~~

This tests the supplementary schema validation step. It illustrates that parser-level duplicate detection and logical-property collision detection solve two distinct layers of issues.

## 18. Handling Errors and Returning Client Responses

Duplicate properties are input syntax/contract errors. APIs should return an appropriate 4xx error, typically 400 Bad Request, instead of proceeding with an arbitrary value.

Error details can include:

- A stable error code, such as DUPLICATE_JSON_PROPERTY.
- The property name if safe to display.
- Line/column position or byte offset if provided by the parser.
- A correlation ID for log lookup.

Never echo the entire payload in error messages. Requests can hold passwords, tokens, personal data, or secrets. Logs should also avoid storing raw payloads without protective policies.

At the application layer, catch JsonProcessingException or JsonParseException at the boundary and translate it into an invalid-request error. Never catch and swallow duplicate errors to proceed calling the service.

## 19. Policy When Legacy Systems Must Be Supported

If a legacy producer genuinely emits duplicate properties and cannot be upgraded immediately, treat it as a time-bounded migration:

1. Identify which producer emits duplicates and which fields repeat.
2. Check whether the two values are always identical or can conflict.
3. Choose a temporary rule matching the legacy contract and isolate it inside a dedicated adapter.
4. Emit metrics counting duplicate payloads without logging sensitive values.
5. Request that the producer fix its payload.
6. After the transition deadline, enable strict rejection on the main boundary.
7. Remove the permissive adapter once legacy senders are retired.

If first-wins or last-wins is forced temporarily, every intermediary, validator, signature verifier, and backend must obey the exact same rule. Treat this as a risky temporary workaround; never adopt it as a standard for new APIs.

## 20. Policy Design Checklist

Before shipping an endpoint or consumer to production, confirm:

- [ ] JsonFactory enables STRICT_DUPLICATE_DETECTION at the ingestion boundary.
- [ ] Tests verify duplicates at root and inside nested objects are rejected.
- [ ] Escaped field names are tested.
- [ ] Same names across distinct objects remain accepted.
- [ ] Aliases and canonical names cannot target the same logical property undetected.
- [ ] Case-insensitive matching and naming strategies have been evaluated.
- [ ] Parsers, gateways, signature verifiers, and backends apply compatible semantics.
- [ ] Duplicates produce a clear request error with no side effects.
- [ ] Logs do not expose sensitive raw payloads.
- [ ] Body size and JSON depth are bounded.
- [ ] Any legacy exception has an owner and a sunset date.

## 21. Conclusion

Duplicate property names give a single JSON object multiple interpretations and can create discrepancies between gateways, validators, signature verifiers, and backends. Jackson provides StreamReadFeature.STRICT_DUPLICATE_DETECTION to reject repeated names at the parser layer; this is the right default policy for most untrusted input. FAIL_ON_READING_DUP_TREE_KEY only adds checks for the Tree Model. Keep in mind that parser-level detection does not catch two distinct names mapping to the same property via @JsonAlias, case-insensitive matching, or naming strategies; those collisions require schema-level validation. Never rely on implicit first-wins or last-wins behavior. Reject ambiguous payloads, test escaped and nested cases, bound resources, and enforce one consistent rule across every data-processing layer.
