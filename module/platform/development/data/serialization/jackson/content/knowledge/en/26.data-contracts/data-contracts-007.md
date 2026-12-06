# Managing Field Removal and Data Type Changes

## 1. Why Do JSON Schema Changes Require Planning?

JSON is commonly exchanged across components with independent release lifecycles: mobile apps, backends, workers, integration services, stored files, and message brokers. When a producer version changes a field name, removes a field, or alters a data type, older consumers may no longer be able to read the payload.

Jackson maps JSON into Java based on property names, Java types, annotations, and ObjectMapper configuration. Consequently, a small JSON change can affect:

- Deserialization in consumers running older versions.
- Serialization in newer producers.
- JSON data stored months or years earlier.
- Gateways that read and re-write payloads.
- Jobs replaying messages or restoring data from backups.
- Clients unable to upgrade simultaneously with the server.

Managing schema evolution is the process of changing a contract step by step so producers and consumers can continue communicating during the transition. Both directions must be considered:

- **Reading:** Can the current application version read JSON created by an earlier or later version?
- **Writing:** Is JSON produced by the current version still accepted by older consumers?

Do not treat renaming a field in a Java class as an internal refactor if that field name appears in JSON. When a JSON name or type changes, it is a data contract change.

## 2. Distinguishing Additive Changes from Breaking Changes

Some changes carry lower risk if consumers are designed to accept them:

- Adding an optional field.
- Adding a default value for a new field when it is absent.
- Adding aliases to read both old and new names.
- Stopping emission of a field after consumers have stopped depending on it.

The following changes commonly risk breaking compatibility:

- Removing a field required by older consumers.
- Renaming a field while no longer accepting the old name.
- Changing the JSON type—for example, number to object or string to array.
- Changing units or business meaning while keeping the same name and type.
- Making an optional field required without a transition period.
- Changing structure from an object to an array or vice versa.

A change can be compatible with new consumers yet incompatible with older consumers. Therefore, evaluate producers and consumers separately rather than testing only one direction.

## 3. Compatibility Matrix Between Reader and Writer

Suppose there are two contract versions: V1 and V2. The writer creates JSON; the reader consumes JSON.

| Writer | Reader | Question to Verify |
|---|---|---|
| V1 | V1 | Does existing behavior still work? |
| V1 | V2 | Can the new reader read old data and apply an appropriate default? |
| V2 | V1 | Can the old reader accept new fields, new names, or new types? |
| V2 | V2 | Does the new behavior satisfy the contract? |

Useful terminology:

- **Backward compatibility:** a newer reader can read data created by an older writer.
- **Forward compatibility:** an older reader can read data created by a newer writer, usually requiring it to ignore or preserve unrecognized information.
- **Full compatibility:** both directions are supported within the scope of the defined changes.

For example, adding an optional field may be backward-compatible if the new reader handles its absence. However, if the old reader enables strict unknown-property handling, a new writer emitting that field can break the old reader. In that case, the change is not yet forward-compatible.

## 4. Adding a New Field Safely

Suppose V1 has:

~~~json
{
  "id": "P-100",
  "name": "Keyboard"
}
~~~

V2 adds category:

~~~json
{
  "id": "P-100",
  "name": "Keyboard",
  "category": "ACCESSORY"
}
~~~

New Java DTO:

~~~java
public class Product {
    private String id;
    private String name;
    private String category = "GENERAL";

    // getters/setters
}
~~~

With a mutable bean and an omitted property, Jackson typically does not invoke the setter for that property; the category initializer can be retained. Thus, a V2 reader can read a V1 payload and get category GENERAL.

However, when using constructors or records, consider how Jackson instantiates the object when parameters are missing. Features like FAIL_ON_MISSING_CREATOR_PROPERTIES and creator rules can make old payloads unreadable if the new field is treated as required.

A new field should be designed as optional during the transition period:

- Choose a default with clear business meaning.
- Do not use null in place of a default if null carries a different meaning.
- Ensure old consumers handle unknown fields per policy.
- Make the field required only after necessary producers and consumers have upgraded.

Do not add a required field and assume all legacy data will automatically have a value.

## 5. Renaming Fields Using @JsonAlias

Jackson provides the @JsonAlias annotation to accept one or more alternative names during deserialization:

~~~java
import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;

public class Customer {
    @JsonProperty("displayName")
    @JsonAlias({"name", "full_name"})
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
~~~

Jackson can read all three names:

~~~json
{"displayName": "Lan"}
~~~

~~~json
{"name": "Lan"}
~~~

~~~json
{"full_name": "Lan"}
~~~

During serialization, the primary property name selected by @JsonProperty is displayName. Aliases apply only to reading; they do not cause Jackson to emit all legacy names.

This implements **dual-read, single-write**:

- Readers accept both old and new names.
- Writers emit only one canonical new name.

This lets old data continue to be read while producers gradually transition to the new name.

### Do not confuse @JsonAlias with renaming a Java property

Renaming a Java field from name to displayName does not automatically ensure old JSON remains readable. If the previous contract used name, an alias or equivalent migration mechanism is required.

If you only use:

~~~java
@JsonProperty("displayName")
private String displayName;
~~~

then name does not automatically become an alias. Old payloads may be treated as containing an unknown property when strict mode is enabled, or silently skipped when the mapper is configured to be tolerant.

## 6. Handling Payloads That Send Both Old and New Names Simultaneously

During migration, payloads may contain both names:

~~~json
{
  "name": "Lan",
  "displayName": "Lan Nguyen"
}
~~~

Do not rely on JSON property ordering to decide which value wins. If both names map to the same property, the outcome can depend on order of appearance and the specific binding path.

The contract should explicitly specify one of these options:

- Producers must send only one of the two names.
- If both are sent, their values must match.
- If both are sent with different values, reject the payload.

To reject duplicate names, inspect via JsonNode before binding or implement a custom deserializer/DTO validation that checks presence of both keys.

Example pre-check:

~~~java
JsonNode root = mapper.readTree(json);

if (root.has("name") && root.has("displayName")) {
    throw new IllegalArgumentException(
            "Send either name or displayName, not both"
    );
}

Customer customer = mapper.treeToValue(root, Customer.class);
~~~

This is straightforward when name conflicts carry business significance. For large payloads or streaming, you can perform the check while scanning tokens instead of building a full tree.

## 7. Omitting a Field from JSON Output While Still Reading Legacy Data

Sometimes an application wants to stop emitting a field while still reading it from legacy data. You can use JsonProperty.Access or JsonIgnoreProperties depending on your goal.

### WRITE_ONLY and READ_ONLY

JsonProperty.Access controls access direction:

| Access | Serialization | Deserialization |
|---|---|---|
| AUTO | Per normal visibility and configuration | Per normal visibility and configuration |
| READ_ONLY | Can serialize property | Does not use input to write property |
| WRITE_ONLY | Does not serialize property | Allows reading from JSON into property |
| READ_WRITE | Allowed in both directions | Allowed in both directions |

Example legacy field that is only read:

~~~java
public class Customer {
    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    private String legacyCode;

    // getter/setter
}
~~~

The name WRITE_ONLY is from the Java property perspective: the property can be written onto the object during deserialization, yet is not written out during serialization. This suits a legacy field that must be accepted during migration without continuing to emit it.

Conversely, READ_ONLY fits server-generated values sent only to clients, such as computed statuses or server-generated identifiers.

### JsonIgnoreProperties with allowGetters/allowSetters

Fields can be ignored by name:

~~~java
@JsonIgnoreProperties(
        value = {"legacyCode"},
        allowSetters = true
)
public class Customer {
    private String legacyCode;
}
~~~

allowSetters = true allows the setter/deserialization direction for the listed property while continuing to ignore it during serialization. This is another way to preserve readability while stopping emission.

allowGetters = true has the opposite effect: allowing getter/serialization of the listed property while ignoring the setter/deserialization direction.

Choose one consistent mechanism per DTO. Avoid layering @JsonIgnore, @JsonProperty(access=...), and @JsonIgnoreProperties on the same property without testing precedence and effective metadata.

## 8. Removing a Field Completely with @JsonIgnore

If a property no longer belongs to the contract in either direction, use @JsonIgnore:

~~~java
public class Customer {
    private String id;

    @JsonIgnore
    private String internalMemo;
}
~~~

The internalMemo property is neither serialized nor deserialized under normal configuration.

However, @JsonIgnore is not a migration tool if legacy data still needs to be read. When an old field must be accepted without being emitted, use WRITE_ONLY or directional ignoring as appropriate.

Additionally, if legacy data contains a field marked @JsonIgnore, strict unknown-property handling and ignore metadata can affect how Jackson treats that field. Test with actual legacy payloads and your real mapper configuration.

## 9. Phased Field Removal

A field should not be removed abruptly when multiple producers/consumers or long-lived stored data exist. A safe process can include:

~~~text
Phase 1: Publish the new field
      |
      v
Phase 2: Readers accept both old and new names/fields
      |
      v
Phase 3: Writers switch to emitting only the new field
      |
      v
Phase 4: Monitor consumers and data still using the old field
      |
      v
Phase 5: Stop reading the old field after the support window
      |
      v
Phase 6: Remove legacy mapping and clean up migrated data
~~~

Example renaming name to displayName:

1. Add displayName to the new contract.
2. New consumers use @JsonAlias("name") to read both.
3. Producers begin emitting displayName.
4. Monitor logs/metrics to check whether name payloads still appear.
5. Once all data sources have transitioned, remove the name alias in a subsequent contract release.

While older producers remain active, newer consumers should keep reading the old name. Do not remove aliases just because a single service upgraded.

## 10. Data Type Changes: Evaluate JSON Tokens, Not Just Java Types

Data type changes can happen at two levels:

1. JSON types: string, number, boolean, object, array, or null.
2. Java types: String, Integer, Long, BigDecimal, enum, LocalDate, or a POJO.

Jackson may coerce between JSON and Java types depending on configuration, logical types, and version. Do not rely on implicit coercion as a compatibility guarantee.

Examples:

| Old Type | New Type | Risk |
|---|---|---|
| int | long | Can read old numbers, but check value ranges and writers/readers |
| Integer | String | Old JSON numbers may no longer be accepted under strict policies |
| String | Integer | Old strings may contain non-numeric characters or varying formats |
| String | enum | Old values may fall outside the new enum set |
| Date-time string | Date-time object | JSON structure changes completely |
| object | array | Old consumers usually cannot map it |
| array | object | Old consumers usually cannot map it |
| number | object with amount/currency | Structural and semantic change requiring explicit migration |

Test boundary cases: null, missing, negative numbers, very large numbers, decimals, empty strings, unknown enums, and timezones.

## 11. Example: Changing int to long

V1:

~~~java
public class InvoiceV1 {
    private int quantity;
    // getter/setter
}
~~~

V2:

~~~java
public class InvoiceV2 {
    private long quantity;
    // getter/setter
}
~~~

JSON integer numbers within int range can be read into long without loss. However, check:

- Older consumers still using int may overflow if a new writer emits numbers above Integer.MAX_VALUE.
- Database columns, validation, and downstream calculations may still enforce int bounds.
- Other systems may use different number formats or schemas.
- Extremely large JSON integers may exceed long range.

A safe rollout path:

1. Upgrade consumers and storage to accept long first.
2. Ensure all calculations, validation, and serialization support the new range.
3. Only then allow producers to emit values exceeding int bounds.
4. Monitor overflow errors and test boundary values.

If older readers must remain supported, new writers must keep values within int range until older readers are retired.

## 12. Example: Changing Number to String or String to Number

Suppose V1 emits:

~~~json
{"accountNumber": 123456}
~~~

V2 wants account numbers as strings to preserve leading zeros:

~~~json
{"accountNumber": "00123456"}
~~~

This is not merely a Java type change. The old numeric value already lost its leading zeros, so the original string cannot be reconstructed accurately from all V1 data.

One strategy is to introduce a new field:

~~~json
{
  "accountNumber": 123456,
  "accountNumberText": "00123456"
}
~~~

During the transition period:

- New readers read the new field if present, otherwise converting from the old field per published rules.
- Writers emit both fields as long as older consumers require the numeric field.
- After older consumers upgrade, writers stop emitting the numeric accountNumber.
- Readers continue accepting the old field while replaying legacy data.

If keeping the same field name while transitioning from number to string, a custom deserializer can accept both token types during the transition:

~~~java
public class AccountNumberDeserializer
        extends StdDeserializer<String> {

    public AccountNumberDeserializer() {
        super(String.class);
    }

    @Override
    public String deserialize(
            JsonParser parser,
            DeserializationContext context
    ) throws IOException {
        JsonToken token = parser.currentToken();

        if (token == JsonToken.VALUE_STRING) {
            return parser.getText();
        }

        if (token == JsonToken.VALUE_NUMBER_INT) {
            return parser.getBigIntegerValue().toString();
        }

        throw JsonMappingException.from(
                parser,
                "Expected an account number string or integer"
        );
    }
}
~~~

This lets readers accept both JSON types, though it cannot recover leading zeros already lost in old data. Conversion must follow explicit business rules.

## 13. Enum Changes and New Values

Enums are usually serialized as string names:

~~~java
public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
~~~

JSON:

~~~json
{"status": "PAID"}
~~~

If a new producer adds SHIPPED, older consumers may throw InvalidFormatException if they do not recognize that enum value. Adding an enum constant is a change that can break forward compatibility.

Options include:

- Keep strictness and reject unknown enums when statuses control critical logic.
- Use @JsonEnumDefaultValue paired with READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE to map unrecognized values to a fallback constant.
- Use READ_UNKNOWN_ENUM_VALUES_AS_NULL if null is a suitable fallback.
- Use a wrapper/domain type that preserves raw strings for unknown values.

Example:

~~~java
public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED,

    @JsonEnumDefaultValue
    UNKNOWN
}
~~~

Configuration:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .enable(
                DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE
        )
        .build();
~~~

An UNKNOWN fallback is appropriate only when business logic can safely process an unknown status. Never map an unfamiliar payment status to PAID or CANCELLED, as that alters business outcomes.

If you need to preserve the exact unknown value for gateway forwarding, store the raw string or JsonNode rather than collapsing it to UNKNOWN.

## 14. Changing Object Structure: Using Intermediate DTOs

Suppose V1 is:

~~~json
{
  "amount": 120000,
  "currency": "VND"
}
~~~

V2 groups the data into:

~~~json
{
  "money": {
    "value": 120000,
    "currencyCode": "VND"
  }
}
~~~

This is a structural change. @JsonAlias cannot turn flat amount/currency fields into a nested money object. You need an intermediate DTO or custom deserializer that reads both shapes.

Example transitional DTO:

~~~java
public class PaymentPayload {
    private BigDecimal amount;
    private String currency;
    private Money money;

    public Money toDomain() {
        if (money != null) {
            return money;
        }
        if (amount != null && currency != null) {
            return new Money(amount, currency);
        }
        throw new IllegalArgumentException(
                "Payment amount and currency are required"
        );
    }

    // getters/setters
}
~~~

This model reads both shapes and normalizes to the Money domain model. During transition, writers can emit the new shape or both shapes depending on consumer capabilities. Avoid maintaining two conflicting value sources without a precedence rule.

## 15. Using schemaVersion to Select the Conversion Path

For major changes, an explicit version field tells readers which contract a payload follows:

~~~json
{
  "schemaVersion": 2,
  "id": "P-100",
  "money": {
    "value": 120000,
    "currencyCode": "VND"
  }
}
~~~

You can read the root into JsonNode and dispatch by version:

~~~java
JsonNode root = mapper.readTree(json);

int version = root.path("schemaVersion").asInt(1);

Payment payment = switch (version) {
    case 1 -> mapper.treeToValue(root, PaymentV1.class).toDomain();
    case 2 -> mapper.treeToValue(root, PaymentV2.class).toDomain();
    default -> throw new IllegalArgumentException(
            "Unsupported schemaVersion: " + version
    );
};
~~~

The example assumes version 1 is the default for historical data without schemaVersion. Use that default only if the system truly knows every unversioned payload conforms to V1. Do not guess versions from JSON shape if versions overlap or are ambiguous.

Advantages of versioned DTOs:

- Each version has explicit mapping rules.
- Separate test fixtures can be written per version.
- Conversion logic is centralized in adapters.
- The domain model does not need to carry legacy fields.

Trade-offs:

- DTOs and adapters must be maintained for all supported versions.
- A policy is needed for unknown versions.
- You must decide when old adapters can be retired.

## 16. Decoupling Transport DTOs from the Domain Model

Do not let the domain model carry JSON compatibility details over the long term. A common design is:

~~~text
JSON V1 ----> DTO V1 ----\
                          \
JSON V2 ----> DTO V2 ------> Adapter / Upcaster ---> Domain model
                          /
JSON V3 ----> DTO V3 ----/
~~~

DTOs describe the contract for each version. Adapters convert them into a single current domain model. When serializing, the domain model can be mapped into whichever DTO version the writer needs to emit.

Example:

~~~java
public record CustomerV1(
        String id,
        String name
) {
}

public record CustomerV2(
        String id,
        String displayName,
        String preferredLanguage
) {
}

public record Customer(
        String id,
        String displayName,
        String preferredLanguage
) {
}
~~~

Adapter:

~~~java
Customer toDomain(CustomerV1 source) {
    return new Customer(
            source.id(),
            source.name(),
            "vi"
    );
}

Customer toDomain(CustomerV2 source) {
    return new Customer(
            source.id(),
            source.displayName(),
            source.preferredLanguage()
    );
}
~~~

Using default vi makes sense only if business rules specify that default language. Adapters are where migration rules belong, not a place to invent arbitrary values.

## 17. Migrating Stored JSON Data

Changing DTOs does not automatically convert JSON documents stored in databases, object storage, or message archives. Historical data retains its old schema until migrated or read through an adapter.

A data migration process can include:

1. Inventory existing record counts and schema versions.
2. Build a reader capable of reading the old schema.
3. Transform data to the new structure using a tested adapter.
4. Write into a new area or column instead of overwriting original data immediately.
5. Verify counts, identifier keys, checksums, or business invariants.
6. Switch readers to the new data.
7. Keep rollback capability for a defined window.
8. Delete old data only after verifying the migration and backups.

### Idempotent re-runnable migrations

A migration job may be re-run after a timeout or failure. Design it to be idempotent:

- Write keyed by a stable identifier.
- Record the target schema version.
- Do not re-transform records already at the target version.
- Use transactions or staging tables when possible.
- Record failures separately so failed records can be retried.

Example version update:

~~~json
{
  "schemaVersion": 2,
  "id": "P-100",
  "money": {
    "value": 120000,
    "currencyCode": "VND"
  }
}
~~~

If the job reads schemaVersion = 2, it should not re-apply the V1-to-V2 transformation. For unversioned data, assign a default version only after verifying historical conventions.

## 18. Preserving Unknown Fields in Gateways or Proxies

A gateway may need to read a few fields for routing while forwarding fields unknown to the current version. Deserializing into a narrow DTO and re-serializing can lose unknown fields.

Two options:

- Read the payload into JsonNode, edit only the required fields, and write it back.
- Use @JsonAnySetter and @JsonAnyGetter to store extension properties on the DTO.

Tree Model example:

~~~java
ObjectNode root = (ObjectNode) mapper.readTree(json);

String id = root.path("id").asText();
root.put("traceId", "T-123");

String forwarded = mapper.writeValueAsString(root);
~~~

Unknown fields remain in the JSON tree. This preserves JSON structure and values, though it does not preserve exact original bytes, whitespace, or escaping.

If a gateway must preserve the payload verbatim, keep the raw payload separately and parse only a copy for routing. Do not assume a JsonNode round-trip preserves payloads byte-for-byte.

## 19. Unknown Properties and Compatibility Strategies

Jackson typically enables FAIL_ON_UNKNOWN_PROPERTIES in default ObjectMapper configurations. When an old reader encounters a new field without handling for it, it can throw UnrecognizedPropertyException.

Unrecognized fields can be accepted via:

~~~java
ObjectMapper tolerantMapper = new ObjectMapper()
        .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
~~~

Or at the DTO level:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public class LegacyConsumerRequest {
    private String id;
    private String name;
}
~~~

This increases forward tolerance while discarding unknown fields. If the application must read and re-emit payloads without losing those fields, use JsonNode or an any-setter map.

Do not disable unknown-property failures across all mappers without consideration. Strict mode catches spelling mistakes, out-of-contract fields, and producers emitting wrong schemas. You can use a tolerant mapper for a specific integration boundary and a strict mapper for internal requests needing tight validation.

## 20. Stopping Emission of an Old Field While Keeping Read Support

A common strategy is dual-read, single-write:

~~~java
public class Product {
    @JsonProperty("displayName")
    @JsonAlias("name")
    private String displayName;
}
~~~

Serialization emits only displayName. Deserialization accepts displayName or name.

If a legacy field must be read yet never emitted back out, you can use:

~~~java
public class Product {
    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    private String legacyName;
}
~~~

Here WRITE_ONLY allows binding the value into the object during deserialization while omitting it during serialization. Design DTO models so legacy fields are not accidentally written back out from domain models.

If the legacy field holds sensitive data, also consider logging, debugging, and retaining the field in memory after deserialization. WRITE_ONLY only controls serialization; it does not scrub the value from memory or block getter access in application code.

## 21. Cross-Version Contract Testing

A test that only serializes and deserializes with the same version is insufficient to catch schema evolution bugs. Store fixtures representing each writer version and run them through the current reader.

Example test matrix:

| Test | Payload | Expected Reader Behavior |
|---|---|---|
| T01 | V1 missing new field | V2 reader applies correct default |
| T02 | V2 with new field | V1 reader strict/tolerant per contract |
| T03 | Field using old name | New reader accepts via @JsonAlias |
| T04 | Field using new name | New reader accepts canonical name |
| T05 | Payload containing both aliases | Conflict policy enforced |
| T06 | Old field no longer emitted | Serializer does not emit legacy name |
| T07 | Read-only-legacy field | Deserializer reads, serializer omits |
| T08 | Number within old range | New reader converts without data loss |
| T09 | Number exceeding old type range | Old reader blocked or value bounded per policy |
| T10 | New enum value | Strict/fallback policy behaves as designed |
| T11 | Unsupported version | Explicitly rejected |
| T12 | Historical JSON without schemaVersion | Handled per published legacy rules |

Example alias test:

~~~java
class CustomerContractTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void readsLegacyNameAndWritesCanonicalName() throws Exception {
        Customer customer = mapper.readValue(
                "{\"name\":\"Lan\"}",
                Customer.class
        );

        assertEquals("Lan", customer.getDisplayName());

        JsonNode output = mapper.readTree(
                mapper.writeValueAsString(customer)
        );

        assertEquals("Lan", output.path("displayName").asText());
        assertFalse(output.has("name"));
    }
}
~~~

This test confirms that aliases apply only on read and that the writer uses the canonical name.

### Fixtures should live alongside source code

You can organize them as:

~~~text
src/test/resources/contracts/
    customer-v1.json
    customer-v2.json
    payment-v1.json
    payment-v2.json
~~~

Each fixture should have tests confirming the current reader accepts or rejects it according to policy. When modifying DTOs or ObjectMapper configuration, contract tests catch regressions before release.

## 22. Monitoring Field Deprecation

Never remove aliases or legacy code solely on the assumption that all producers have upgraded. Monitor:

- Count of payloads still using old field names.
- Count of payloads carrying old schemaVersion values.
- Count of times readers fell back to defaults due to missing fields.
- Count of unknown properties encountered.
- Count of records rejected due to type mismatch.
- Count of messages converted by legacy adapters.

Metrics should avoid logging sensitive raw values. Usually field name, schema version, producer identifier, and occurrence counts are sufficient.

Once no legacy payloads appear over the agreed support window, the team can remove legacy aliases and adapters in a controlled schema change.

## 23. Common Schema Evolution Mistakes

### Renaming only the Java field

A new Java name does not automatically accept the old JSON name. Use @JsonAlias or DTO adapters to support legacy payloads.

### Using @JsonIgnore when old data still needs to be read

@JsonIgnore typically excludes the property in both directions. If you need to read without writing, use WRITE_ONLY or allowSetters as appropriate.

### Disabling FAIL_ON_UNKNOWN_PROPERTIES globally

This can hide spelling mistakes or producers emitting bad fields. Choose an appropriate tolerance scope and monitor unknown fields.

### Changing int to long while forgetting older consumers

Old readers can overflow once new writers emit values above int range. Only emit large values after required consumers have upgraded.

### Changing number to string while forgetting lost data

Converting number to string cannot recover leading zeros already lost in legacy data. You need an authoritative data source or a verified conversion rule.

### Adding enum constants without a fallback

Older consumers may reject new enum values. Choose strict rejection or an explicit fallback; never map arbitrarily onto a different business status.

### Testing only the new version against itself

This misses bugs when a new reader receives old data or an old reader receives new data. Use multi-version fixtures.

### In-place data migration without rollback

A job failing midway can leave data in a mixed state. Use staging, versioning, checkpoints, and idempotency.

## 24. Workflow for Executing a Schema Change

Before modifying DTOs or mappers, follow this sequence:

1. Identify which fields are added, renamed, removed, or changed in type.
2. Document old JSON and new JSON with concrete examples.
3. List involved producers, consumers, storage, and replay jobs.
4. Determine backward/forward compatibility requirements during rollout.
5. Choose the transitional reading strategy: @JsonAlias, tolerant unknown fields, custom deserializer, or versioned DTOs.
6. Choose the canonical name and type the new writer will emit.
7. Define defaults for missing data and specify null semantics clearly.
8. For type changes, verify value ranges, coercion, and data loss risks.
9. For field removal, stop emitting first, monitor, and only then stop reading.
10. If stored data must be converted, design a migration with checkpoints and rollback.
11. Add contract tests for every supported version.
12. Monitor post-release metrics and clean up legacy code only after the compatibility window expires.

## 25. Conclusion

Managing field removal and data type changes means managing JSON contracts across multiple versions. Adding optional fields is usually easier to keep compatible than removing fields or changing types, yet still requires older readers to tolerate unknown properties and newer readers to handle missing data. @JsonAlias supports dual-read, single-write during renames; @JsonProperty.Access and JsonIgnoreProperties control read/write directions for legacy fields. Type changes require evaluating JSON tokens, value ranges, coercion, and data loss risks; major structural changes benefit from versioned DTOs and adapters. For long-lived stored data, maintain schemaVersion or clear legacy rules along with idempotent, rollback-capable migrations. Test readers and writers cross-version using realistic fixtures, monitor legacy field usage, and remove compatibility paths only after producers, consumers, and historical data are ready.
