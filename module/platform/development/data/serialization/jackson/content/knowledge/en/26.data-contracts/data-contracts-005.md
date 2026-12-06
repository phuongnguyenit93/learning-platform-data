# Adding Fields While Preserving Compatibility with Older Readers

A JSON contract is often used by multiple application versions at the same time. When a producer releases a new version, older consumers may still be running for a while: an un-updated mobile app, a downstream service deploying on its own schedule, a legacy job still reading import files, or a queued message processed by an un-upgraded consumer.

A seemingly minor change—adding a field to a JSON object—can break older consumers if they reject unknown properties. Conversely, if consumers are designed to ignore unfamiliar fields, adding an optional field is usually a compatible change. The crucial condition is that the new field must not alter the meaning of existing fields, change existing structures, or become required data for older readers.

In Jackson, you should examine the FAIL_ON_UNKNOWN_PROPERTIES policy, how missing fields and null-valued fields are handled, and nested data types. This lesson focuses on extending JSON objects with new fields while keeping older readers working.

## 1. Understanding Compatibility Directions

Suppose the first version of an API returns:

~~~json
{
  "id": 42,
  "name": "Mai"
}
~~~

The new producer version adds email:

~~~json
{
  "id": 42,
  "name": "Mai",
  "email": "mai@example.com"
}
~~~

An older reader only knows id and name. It can process the new JSON if it ignores the email field. This is the **new producer → old reader** direction, commonly called forward compatibility on the reader side: the older component continues reading data produced by the newer version.

The reverse direction is also important. A new reader may receive old JSON without email. It must handle the missing field via a default value, a null value, or an appropriate business rule. This is the **new reader → old data** direction, commonly called backward compatibility on the reader side.

The two directions have different requirements:

| Check Direction | Change | Required Condition |
|---|---|---|
| New producer → old reader | JSON has an added field | Old reader ignores or preserves unknown fields |
| New reader → old producer | JSON lacks the new field | New reader accepts the missing field and has a sensible default |

A change is compatible only when actual consumers satisfy the corresponding conditions. Do not conclude that "adding a field is always safe" without knowing the reader's policy.

## 2. When Is Adding a Field a Compatible Change?

Adding a field to a JSON object is typically an additive change. It is likely compatible if these conditions hold:

- The new field is optional for older readers.
- Older readers ignore unrecognized properties or have a mechanism to preserve extension fields.
- Newer readers accept old payloads lacking the new field.
- The new field does not change the type, name, or meaning of existing fields.
- The parent object structure and nested objects remain unchanged.
- No validator, JSON Schema, or gateway rejects additional properties.
- Consumers do not depend on an exact list of fields or a signature over the full JSON.

For example, adding nickname to a User object is usually safer than renaming name to displayName, because older consumers can still read name.

~~~json
{
  "id": 42,
  "name": "Mai",
  "nickname": "M"
}
~~~

Conversely, the following changes are no longer simple field additions:

- Changing id from number to string.
- Changing name into an object with first and last.
- Changing the unit or meaning of amount.
- Removing an old field while consumers still rely on it.
- Changing a subtype discriminator.
- Turning an object into an array or changing element order.

A new field is safe only when it genuinely adds information and does not break how older data is interpreted.

## 3. Older Readers Must Handle Unrecognized Properties

Jackson Databind has the DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES feature. When enabled, if JSON contains a property that the Java type does not recognize and that property is not handled by any suitable mechanism, Jackson may throw UnrecognizedPropertyException.

Example old reader:

~~~java
public class OldUser {
    private long id;
    private String name;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
~~~

Reader receives new JSON:

~~~json
{
  "id": 42,
  "name": "Mai",
  "email": "mai@example.com"
}
~~~

If the mapper enables FAIL_ON_UNKNOWN_PROPERTIES, Jackson may fail upon encountering email. If the mapper disables the feature, Jackson ignores fields not recognized by the model and still constructs OldUser.

This shows that compatibility depends on the reader's configuration, not just the JSON structure.

## 4. Configuring a Mapper to Ignore Unknown Fields

You can disable the feature on a mapper:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();
~~~

Or on a mapper already created before it is put into use:

~~~java
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
~~~

Once disabled, the reader can read JSON containing extra properties not declared on the Java class.

~~~java
OldUser user = mapper.readValue(json, OldUser.class);
~~~

The email field is not stored on OldUser, while known fields like id and name are still populated.

In Spring Boot applications, ObjectMapper is typically auto-configured and certain features may already be enabled or disabled by framework configuration. Always inspect the actual mapper used by message converters or services. Do not infer behavior from a plain new ObjectMapper() in a unit test and assume production behaves identically.

## 5. Ignoring Unknown Fields at the Class Level

If only a specific DTO should accept unrecognized properties, use JsonIgnoreProperties(ignoreUnknown = true):

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public class OldUser {
    private long id;
    private String name;

    // Getters and setters
}
~~~

This annotation indicates that unrecognized properties on that type can be ignored during deserialization.

Its advantage is that scope is expressed directly on the DTO. A mapper can remain strict for other types, while this specific DTO integrating with an open-schema source is allowed to accept new fields.

You can use a mix-in if the class cannot be modified:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public abstract class OldUserMixin {
}
~~~

~~~java
ObjectMapper partnerReader = baseMapper.copy();
partnerReader.addMixIn(OldUser.class, OldUserMixin.class);
~~~

When using a mix-in, the scope of the change is tied to the mapper where the mix-in is registered. If only one integration flow needs tolerant parsing, use a dedicated mapper rather than altering the application-wide mapper.

## 6. Global Ignore vs. Per-DTO Ignore

The two approaches have different scopes:

| Approach | Scope | When Appropriate |
|---|---|---|
| Disable FAIL_ON_UNKNOWN_PROPERTIES on mapper | Every type read by the mapper, unless overridden | Global contract favors tolerance for additive fields |
| JsonIgnoreProperties(ignoreUnknown = true) | Annotated type | Only certain DTOs accept extensible fields |
| Mix-in with ignoreUnknown = true | Target type on a dedicated mapper | Class cannot be edited or per-mapper scope is needed |
| JsonAnySetter | Unknown fields routed to a handler/Map | Extension data should be retained rather than discarded |

No single choice fits every system. For internal APIs needing early schema-error detection, strict mode can be helpful. For consumers that must survive across multiple producer versions, tolerant mode is usually better.

If you disable the feature globally, a typo like emial can also be silently ignored instead of raising an error. Weigh extensibility against invalid-payload detection.

## 7. Preserving Unknown Fields Instead of Dropping Them with JsonAnySetter

Sometimes an old reader wants to read known fields while also keeping new properties for forwarding, controlled logging, or later processing. JsonAnySetter lets you receive properties not declared as individual fields:

~~~java
public class ExtensibleUser {
    private long id;
    private String name;
    private final Map<String, JsonNode> extra =
        new LinkedHashMap<>();

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    @JsonAnySetter
    public void putExtra(String name, JsonNode value) {
        extra.put(name, value);
    }

    @JsonAnyGetter
    public Map<String, JsonNode> getExtra() {
        return extra;
    }
}
~~~

When reading:

~~~json
{
  "id": 42,
  "name": "Mai",
  "email": "mai@example.com",
  "preferences": {
    "theme": "dark"
  }
}
~~~

Known fields are assigned to their corresponding properties. email and preferences are placed in the extra map as JsonNode values.

JsonAnySetter does not merely ignore unknown fields; it delegates handling of those fields to the annotated method. JsonAnyGetter can emit entries in the map back into JSON during serialization. When using both, avoid key collisions between fixed properties and keys in the map.

## 8. When Should JsonAnySetter Be Used?

JsonAnySetter fits structures where extensions are expected by the contract:

- Optional metadata added by multiple producers.
- Plugin-specific configuration attributes.
- Extension fields of an event envelope.
- Data that must be read and forwarded without losing unknown fields.

Do not use it to mask schema errors. If a DTO expects a specific set of fields, ignoring typos can make producer bugs hard to notice.

A balanced policy is:

- Core fields are explicitly declared and validated.
- Extension fields are collected into a dedicated extension area.
- Invalid field names or collisions with core fields are handled intentionally.
- Extension size/count is bounded to prevent oversized payloads.

## 9. New Readers Must Handle Old JSON Missing the New Field

When an old producer does not yet send email, a new reader still must construct the object. Behavior depends on property types and how the object is created.

With a JavaBean having a no-arg constructor and field initializers:

~~~java
public class User {
    private long id;
    private String name;
    private String locale = "vi-VN";

    // Getters and setters
}
~~~

If old JSON omits locale, Jackson does not call the setter for that property; the field's initial value can be preserved.

For uninitialized reference fields, the value is usually null. For primitives like int or boolean, Java defaults are 0 or false.

Do not rely on primitive defaults if 0/false carries a business meaning distinct from "not provided". When you need to distinguish them, use wrappers (Integer, Boolean) or an explicit state-representing type.

## 10. Default Values for New Fields

Suppose a new reader adds marketingEnabled:

~~~java
public class User {
    private long id;
    private String name;
    private boolean marketingEnabled = false;

    // Getters and setters
}
~~~

Old payload:

~~~json
{
  "id": 42,
  "name": "Mai"
}
~~~

When reading this payload, marketingEnabled is not assigned and the initializer value false remains. This can be a sensible default if legacy behavior corresponded to marketing being disabled.

Another example:

~~~java
public class ReportSettings {
    private String timezone = "UTC";
}
~~~

If old payloads omit timezone, the new reader uses UTC. Choose defaults only when they have a clear meaning compatible with historical data.

Default values should not be picked merely to avoid exceptions. They must preserve the interpretation of legacy data.

## 11. Distinguishing Absent Fields from Null-Valued Fields

The following two payloads do not necessarily carry the same meaning:

~~~json
{
  "name": "Mai"
}
~~~

~~~json
{
  "name": "Mai",
  "locale": null
}
~~~

The first payload does not send locale. The second payload explicitly sends locale with the value null.

With a JavaBean, if a property is missing, the setter is typically not called and the field initializer is retained. If the property is present with null, Jackson may invoke the setter with null or apply the property's null policy.

Example:

~~~java
public class User {
    private String locale = "vi-VN";

    public String getLocale() {
        return locale;
    }

    public void setLocale(String locale) {
        this.locale = locale;
    }
}
~~~

When the field is absent, locale stays vi-VN. When JSON has locale null, the setter may assign null. Therefore, define separate policies for missing and explicit null.

## 12. Using JsonSetter(nulls = Nulls.SKIP) When Keeping Defaults on Null

If both missing fields and explicit null should keep the initialized value, use Nulls.SKIP:

~~~java
public class User {
    private String locale = "vi-VN";

    public String getLocale() {
        return locale;
    }

    @JsonSetter(nulls = Nulls.SKIP)
    public void setLocale(String locale) {
        this.locale = locale;
    }
}
~~~

When JSON contains locale null, Jackson skips calling the setter for null under this policy; the initialized value is preserved.

If explicit null should be rejected, consider Nulls.FAIL:

~~~java
@JsonSetter(nulls = Nulls.FAIL)
public void setLocale(String locale) {
    this.locale = locale;
}
~~~

Choose SKIP, FAIL, or SET according to the contract's meaning. Do not automatically treat null as equivalent to missing if clients need the ability to clear a value by sending null.

## 13. JsonProperty(defaultValue) Is Not an Automatic Default-Assignment Mechanism

JsonProperty has a defaultValue attribute, but in Jackson Databind 2.x this value is primarily metadata describing defaults for tools/schemas or introspection. Do not assume Jackson automatically assigns that value to a property when JSON omits the field.

Example:

~~~java
@JsonProperty(defaultValue = "vi-VN")
private String locale;
~~~

This declaration does not replace an initializer, setter, or creator logic for ensuring locale receives vi-VN.

If you need an actual runtime default, implement it explicitly:

~~~java
private String locale = "vi-VN";
~~~

or:

~~~java
public void setLocale(String locale) {
    this.locale = locale == null ? "vi-VN" : locale;
}
~~~

or handle it in the constructor/factory. The choice depends on whether the default should apply when the field is absent, when it is null, or in both cases.

## 14. Constructor-Based Deserialization Requires Explicit Defaults

For immutable classes using JsonCreator, fields are not assigned via setters. Default values must be decided inside the constructor or factory:

~~~java
public final class User {
    private final long id;
    private final String name;
    private final String locale;

    @JsonCreator
    public User(
            @JsonProperty("id") long id,
            @JsonProperty("name") String name,
            @JsonProperty("locale") String locale) {
        this.id = id;
        this.name = name;
        this.locale = locale == null ? "vi-VN" : locale;
    }

    public long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getLocale() {
        return locale;
    }
}
~~~

This example applies the default both when locale is missing and when its value is null. If you need to distinguish the two cases, use a creator that can observe presence state or design a dedicated input type.

Do not mark a new field as required in a creator if old payloads without that field still need to be read. required = true on a creator property can prevent legacy data from being deserialized. On regular properties, required is not a general validation mechanism; verify the creator context and add post-bind validation when needed.

## 15. Do Not Change Old Field Types When Adding New Fields

An additive change should keep all existing properties intact:

~~~json
{
  "id": 42,
  "name": "Mai",
  "email": "mai@example.com"
}
~~~

Do not simultaneously change id from number to string:

~~~json
{
  "id": "42",
  "name": "Mai",
  "email": "mai@example.com"
}
~~~

Jackson may coerce certain scalars depending on configuration, but other consumers may not accept it. Furthermore, data types are part of the contract; relying on implicit coercion causes inconsistent results across languages or versions.

If a type change is needed, introduce a new field:

~~~json
{
  "id": 42,
  "idText": "42",
  "name": "Mai"
}
~~~

Keep the old field during the transition period, document the new field, and remove the old field only after consumers have upgraded.

## 16. Do Not Change the Meaning of Existing Fields

A change can keep the same name and type yet still break compatibility if its semantics change.

For example, previously:

~~~json
{
  "amount": 1250
}
~~~

Consumers interpret amount as money in VND. A new producer starts sending amount in thousands of VND while keeping the same name and number type. JSON parses and maps cleanly, yet business results are wrong.

If the unit must change, add a clearly named field:

~~~json
{
  "amount": 1250,
  "amountInThousandVnd": 1.25
}
~~~

Or version the schema to distinguish semantics. Compatibility is not just whether Jackson can deserialize; consumers must continue interpreting data accurately.

## 17. Adding Fields to Nested Objects

An often-overlooked change is adding a field inside a nested object:

Old version:

~~~json
{
  "id": 42,
  "address": {
    "city": "Ha Noi"
  }
}
~~~

New version:

~~~json
{
  "id": 42,
  "address": {
    "city": "Ha Noi",
    "postalCode": "100000"
  }
}
~~~

Although the root object added no new property, the address object added postalCode. If the old reader uses a strict Address DTO, it can still throw UnrecognizedPropertyException.

~~~java
public class Address {
    private String city;
}

public class User {
    private long id;
    private Address address;
}
~~~

The tolerant policy must apply to the nested type itself:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public class Address {
    private String city;
}
~~~

Or configure the mapper to ignore unknown properties across all read types. Check every nesting level, because making the root DTO ignore unknown fields does not automatically grant the same annotation behavior to nested DTOs when the mapper is in strict mode.

## 18. Adding Fields Inside Collection Elements

JSON arrays can contain objects:

~~~json
{
  "users": [
    {
      "id": 1,
      "name": "Mai",
      "email": "mai@example.com"
    },
    {
      "id": 2,
      "name": "An",
      "email": "an@example.com"
    }
  ]
}
~~~

Old readers must handle the new field inside each User element. The unknown-field policy on the User type or mapper determines the outcome.

An array can hold thousands of objects; even a single element containing an unrecognized field can cause the entire deserialization to fail if the reader is strict.

Test:

- The new field appearing on the first element.
- The new field appearing only on a later element.
- Some elements having the new field while others omit it.
- Nested objects inside elements also having new fields.

## 19. Do Not Arbitrarily Append Elements to Positional JSON Arrays

Adding a field to an object is usually more compatible than adding an element to an array.

Example tuple-style array:

~~~json
[
  42,
  "Mai"
]
~~~

Consumers may interpret the first element as id and the second as name. If the producer appends email:

~~~json
[
  42,
  "Mai",
  "mai@example.com"
]
~~~

Older consumers may reject it because the element count differs from expected, or misinterpret values if positions shift.

When schemas need extensibility, prefer objects with named fields:

~~~json
{
  "id": 42,
  "name": "Mai",
  "email": "mai@example.com"
}
~~~

If a protocol must use arrays, specify clearly whether trailing extension elements may be ignored, whether version/length markers exist, and how older readers handle extra elements.

## 20. Enums Are a Special Case

Adding a new field can be safe, whereas adding an enum value to an existing field can break older readers.

Suppose the old reader has:

~~~java
public enum Status {
    NEW,
    PAID,
    CANCELLED
}
~~~

The new producer adds REFUNDED:

~~~json
{
  "status": "REFUNDED"
}
~~~

The old reader does not know the new enum value. Jackson may throw InvalidFormatException or a corresponding mapping error.

Available policies include:

- Ensure readers are upgraded before producers emit new enum values.
- Use READ_UNKNOWN_ENUM_VALUES_AS_NULL if null has a suitable meaning.
- Use READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE with an enum constant annotated with JsonEnumDefaultValue.
- Replace the enum with an open string/value object type if the value domain must evolve independently.

Example fallback:

~~~java
public enum Status {
    NEW,
    PAID,
    CANCELLED,
    @JsonEnumDefaultValue
    UNKNOWN
}
~~~

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE)
    .build();
~~~

A fallback is safe only if consumers can handle UNKNOWN without distorting business logic. Do not turn an important status like REFUNDED into UNKNOWN and continue settling or reconciling as if there were no difference.

## 21. Adding a New Subtype Is Also Not Like Adding a Field

With polymorphic JSON, adding a new subtype can break older readers even if the object still carries familiar fields.

Example new producer payload:

~~~json
{
  "kind": "bank-transfer",
  "amount": 500000,
  "bankCode": "ABC"
}
~~~

The old reader only registers card and cash. Upon encountering bank-transfer, Jackson does not know which subtype to instantiate and may throw InvalidTypeIdException.

To preserve compatibility:

- Upgrade consumers to know the new subtype before producers emit it.
- Or design a meaningful fallback subtype and handle it safely.
- Or use an envelope/JsonNode at the boundary to retain unknown payloads.
- Never allow arbitrary type IDs from input to resolve into Java class names loaded dynamically.

Adding a field to a known subtype and adding a new subtype are distinct schema changes. Test them separately.

## 22. JsonIgnoreProperties and Data That Must Be Preserved

JsonIgnoreProperties(ignoreUnknown = true) skips unrecognized properties during deserialization. It does not preserve that data for re-serialization.

For example, an old reader reads:

~~~json
{
  "id": 42,
  "name": "Mai",
  "email": "mai@example.com"
}
~~~

After binding into OldUser (which only has id and name) and re-serializing:

~~~json
{
  "id": 42,
  "name": "Mai"
}
~~~

The email field is lost. If the old consumer acts as a proxy and must forward all unknown fields, ignoring unknowns is insufficient. Use JsonAnySetter to preserve extension data, or forward the payload using JsonNode/streaming as needed.

This is the difference between a **tolerant reader** and a **lossless forwarder**:

- A tolerant reader processes known fields and ignores unrecognized ones.
- A lossless forwarder preserves unknown data when re-emitting or forwarding.

## 23. JSON Schema Can Change Compatibility Outcomes

Even when a Jackson reader ignores unknown fields, another component may still reject the JSON:

- A JSON Schema setting additionalProperties: false.
- An API gateway validating against an old schema.
- An OpenAPI client generator producing strict validators.
- Contract tests comparing exact objects.
- A message broker schema registry enforcing compatibility policies.
- A consumer using a non-Jackson parser.

Example strict schema:

~~~json
{
  "type": "object",
  "properties": {
    "id": { "type": "integer" },
    "name": { "type": "string" }
  },
  "required": ["id", "name"],
  "additionalProperties": false
}
~~~

This schema rejects email even if Jackson could ignore that field. To permit additional fields, the schema can remove additionalProperties: false or define an appropriate extension policy.

Do not test only with ObjectMapper if the production flow also includes gateways, validators, or schema registries.

## 24. Should a New Field Appear When Null?

A new producer may always emit the field:

~~~json
{
  "id": 42,
  "email": null
}
~~~

Or emit it only when non-null:

~~~json
{
  "id": 42
}
~~~

Jackson can control inclusion:

~~~java
@JsonInclude(JsonInclude.Include.NON_NULL)
private String email;
~~~

Or configure it at the class level:

~~~java
@JsonInclude(JsonInclude.Include.NON_NULL)
public class UserResponse {
    private String email;
}
~~~

For older readers, both shapes are usually compatible if unknown fields are ignored. For newer readers, however, null and missing can carry different meanings. Clearly define:

- Missing: the producer did not supply the information.
- Null: the producer actively indicated there is no value or cleared the value.
- Empty string: a value exists and is empty.

Do not use these three states interchangeably without explicit rules.

## 25. Should a New Field Be Required?

When a new producer starts emitting a new field, you should not immediately require every older reader to understand it.

For a new reader, if the new field is necessary for logic:

- Ensure all producers are already emitting the field before deploying readers that depend on it.
- Or provide a meaningful default when reading legacy data.
- Or version the schema/endpoint to distinguish payloads.

Do not arbitrarily put JsonProperty(required = true) on a new field and expect legacy data to remain readable. In Jackson, required mainly applies to creator properties; it is not a general-purpose validation system for all fields. Even so, if a creator requires the new field, old payloads can fail.

Business validation should run after binding and produce clear messages for missing data.

## 26. Adding a Field Without Altering Older Consumers' Output

An older reader might deserialize new JSON and then re-serialize using its old model. The new field is ignored and does not appear in subsequent output.

Example:

~~~java
OldUser oldUser = oldMapper.readValue(newJson, OldUser.class);
String forwarded = oldMapper.writeValueAsString(oldUser);
~~~

The result will omit email. If the older consumer merely displays data or computes from known fields, that is fine. If it acts as a proxy, cache, event bridge, or read-modify-write service, losing the field can corrupt data.

Before enabling ignoreUnknown, determine whether the reader must round-trip data. If unknown fields must be preserved, use an extension map or retain the JsonNode/raw payload.

## 27. Using JsonNode for Proxies or Extensible Payloads

If a consumer needs to read part of a JSON payload while preserving all other fields, it can keep the payload as a tree:

~~~java
JsonNode root = mapper.readTree(json);
String name = root.path("name").asText();
~~~

When modifying one field while keeping the rest:

~~~java
ObjectNode object = (ObjectNode) root;
object.put("processed", true);

String forwarded = mapper.writeValueAsString(object);
~~~

This preserves unknown properties at the JSON structure level. Verify that root is actually an object before casting, and define policies for duplicate fields or sensitive data.

The tree model keeps the entire payload in memory. For very large messages or streams, a streaming parser/generator can be more memory-efficient.

## 28. Adding Fields to Asynchronous Events and Messages

In event-driven systems, producers and consumers are typically deployed independently. A producer may emit new events while older consumers are still draining a backlog.

Example old event:

~~~json
{
  "eventId": "evt-42",
  "eventType": "user-created",
  "data": {
    "id": 42,
    "name": "Mai"
  }
}
~~~

New event adding source:

~~~json
{
  "eventId": "evt-42",
  "eventType": "user-created",
  "source": "mobile",
  "data": {
    "id": 42,
    "name": "Mai"
  }
}
~~~

Old consumers must tolerate source on the envelope. If a field is added inside data, the consumer's nested DTO must also be tolerant. Check both levels.

For events, maintain these principles:

- Do not alter the meaning of a published eventType.
- New fields should be optional or have defaults for new readers.
- Old consumers must ignore extension fields or preserve them when forwarding.
- Do not emit new enum/subtype values before the corresponding consumers are ready.
- Account for old messages sitting in backlogs when deploying a new schema.

## 29. Adding Fields to API Responses

In REST APIs, additive response fields are usually considered non-breaking if clients follow the rule of reading only the fields they need and ignoring unrecognized ones.

However, some clients do not follow this rule:

- Clients generated from strict schemas.
- Clients comparing responses against exact snapshots.
- Clients using records/constructors requiring an exact field count.
- Clients validating additionalProperties: false.
- Clients parsing JSON into closed types that disallow unknown fields.

Therefore, the API contract should explicitly state that consumers must ignore unrecognized response properties if additive evolution is to be supported.

Example documentation:

~~~text
Clients must ignore response properties they do not recognize.
New optional response properties may be added without changing
the API version.
~~~

If clients cannot adhere to this rule, version the API or provide a separate endpoint contract.

## 30. Adding Fields to Request Bodies Carries Different Risks Than Responses

For responses, the server is usually the producer and the client is the reader. For requests, the client is the producer and the server is the reader.

When a new client adds a field to a request sent to an older server, the older server must either ignore or understand the new field. If the server is strict, the request can be rejected.

Example new client payload:

~~~json
{
  "name": "Mai",
  "preferredLanguage": "vi"
}
~~~

An older server only knows name. If FAIL_ON_UNKNOWN_PROPERTIES is enabled, the server may return 400.

Do not assume a tolerant policy for responses automatically applies to requests. Decide separately:

- Will the server accept new request fields from newer clients?
- Does the field affect business behavior, or is it optional metadata?
- Can older servers ignore it and still process the request correctly?
- If the field is unrecognized, should an error be returned instead of silently ignoring it?

In command APIs, unknown fields should sometimes be rejected because a client might believe the server performed an action that it actually ignored. Base this decision on request semantics.

## 31. Distinguishing Additive Responses from Additive Commands

A new field in a response usually adds informational data that clients can adopt once they understand it. A new field in a command/request can alter the action the client is requesting.

Example response:

~~~json
{
  "id": 42,
  "name": "Mai",
  "avatarUrl": "https://example.test/avatar.png"
}
~~~

Old clients can safely ignore avatarUrl.

Example request:

~~~json
{
  "transferAmount": 100000,
  "executeImmediately": true
}
~~~

If an older server ignores executeImmediately, behavior may differ from what the new client expects. For commands, unknown fields should not always be ignored.

Define policies for requests and responses separately. Responses can be tolerant while requests are strict, or vice versa depending on the protocol.

## 32. Safe Rollout When Producers and Consumers Deploy Independently

If a new field is used by a new reader, deployment order affects compatibility.

A two-phase rollout is usually safe:

1. Deploy the new reader first so it accepts old payloads and can read the new field.
2. Verify that all consumers needing the field are upgraded.
3. Deploy the new producer to start emitting the field.
4. Monitor deserialization errors and business behavior.
5. Only after all necessary consumers understand the field should it become mandatory in business logic.

If the field is merely optional metadata and older consumers safely ignore it, the producer can emit it earlier—while still checking gateways, schema registries, and strict consumers.

~~~text
Phase 1: New reader accepts both old JSON and new JSON
              |
              v
Phase 2: Upgrade consumers that need the new field
              |
              v
Phase 3: Producer starts emitting the new field
              |
              v
Phase 4: Monitor errors and runtime behavior
              |
              v
Phase 5: Make the field a business requirement
         (only when all consumers are ready)
~~~

Do not deploy the producer first and immediately make older consumers depend on the new field.

## 33. Maintaining Both Fields During a Rename Transition

If you want to rename name to displayName, you can keep both during a transition window:

~~~json
{
  "name": "Mai",
  "displayName": "Mai"
}
~~~

Old consumers continue reading name; new consumers can prefer displayName and fall back to name.

New reader:

~~~java
public class User {
    private String name;
    private String displayName;

    public String effectiveDisplayName() {
        return displayName != null ? displayName : name;
    }
}
~~~

When producers emit both, ensure their values match. If they differ, establish a precedence rule and log/validate to catch discrepancies.

Do not maintain two synonymous fields indefinitely. Document the deprecation window and when the old field will stop being emitted.

## 34. Using JsonAlias so New Readers Accept Legacy Names

JsonAlias lets new readers accept multiple input names for the same property:

~~~java
public class User {
    @JsonProperty("displayName")
    @JsonAlias("name")
    private String displayName;
}
~~~

The new reader can read both:

~~~json
{
  "name": "Mai"
}
~~~

and:

~~~json
{
  "displayName": "Mai"
}
~~~

JsonAlias mainly affects deserialization; during serialization, the canonical property name defined by JsonProperty/property metadata is used. Thus, it helps during the phase when readers accept both old and new schemas.

If both names appear in the same JSON object, define behavior explicitly rather than relying on token order and runtime configuration, or reject conflicting payloads via validation. Never let two fields represent one value without a rule.

## 35. Setting Default Policies According to Business Meaning

Defaults for new fields must be chosen carefully:

| New Field | Candidate Default | Questions to Answer |
|---|---|---|
| locale | vi-VN or system locale | Can it be inferred from the user or tenant? |
| enabled | false | Does omission truly mean disabled? |
| tags | Empty list | Is empty different from unknown? |
| createdAt | Do not synthesize current time | Is there a reliable source of truth? |
| status | UNKNOWN enum or default status | Can consumers handle unknown safely? |
| currency | Do not guess arbitrarily | Can it be inferred from the account or order? |

In particular, never assign Instant.now() to a missing createdAt field when the actual creation time of legacy data is unknown. Fabricated defaults can corrupt reports or audits.

Defaults are part of schema evolution. Document and test them as data rules.

## 36. Testing New Producers Against Old Readers

A compatibility test should use a DTO representing the old reader version and read JSON generated by the new producer:

~~~java
class OldUser {
    private long id;
    private String name;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}

class NewUser {
    private long id;
    private String name;
    private String email;

    // Getters and setters
}
~~~

New producer serializes NewUser:

~~~java
String json = newMapper.writeValueAsString(newUser);
~~~

Old reader deserializes:

~~~java
OldUser restored = oldMapper.readValue(json, OldUser.class);

assertEquals(newUser.getId(), restored.getId());
assertEquals(newUser.getName(), restored.getName());
~~~

The test must use the mapper configuration matching the old reader. If the old reader is strict, the test should fail to demonstrate that adding the field breaks the contract. If the contract requires tolerance, configure the old reader per policy and assert known fields are preserved.

## 37. Testing with Strict and Tolerant Mappers

You can explicitly illustrate the difference:

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();

ObjectMapper tolerantMapper = JsonMapper.builder()
    .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();
~~~

With new JSON:

~~~java
assertThrows(
    UnrecognizedPropertyException.class,
    () -> strictMapper.readValue(json, OldUser.class)
);

OldUser user = tolerantMapper.readValue(json, OldUser.class);
assertEquals("Mai", user.getName());
~~~

This test proves that compatibility depends on the reader. Do not only test that the new producer can serialize JSON; test whether older consumers can read it.

## 38. Testing New Readers Against Old Payloads

New readers must be tested with old JSON fixtures lacking the new field:

~~~java
String oldJson = """
    {
      "id": 42,
      "name": "Mai"
    }
    """;

User restored = newMapper.readValue(oldJson, User.class);

assertEquals("vi-VN", restored.getLocale());
~~~

Tests should assert the actual default value, not just that deserialization threw no exception. If the new field uses an initializer, constructor logic, or a Nulls policy, include tests for:

- Field omitted.
- Field with value null.
- Field with a valid value.
- Field with an invalid type.
- Field with an empty value if distinct from null.

## 39. Testing Nested Objects and Collections

Example new fixture:

~~~json
{
  "users": [
    {
      "id": 1,
      "name": "Mai",
      "email": "mai@example.com"
    },
    {
      "id": 2,
      "name": "An",
      "email": "an@example.com"
    }
  ]
}
~~~

An old reader must read the entire collection if the policy is to ignore new fields:

~~~java
OldUserBatch batch =
    oldMapper.readValue(json, OldUserBatch.class);

assertEquals(2, batch.getUsers().size());
assertEquals("Mai", batch.getUsers().get(0).getName());
~~~

Have separate fixtures for new fields in nested objects, not just root objects. A strict mapper can succeed at the root yet fail on a nested DTO if only the root carries ignoreUnknown = true.

## 40. Testing New Enums and Subtypes Separately

Adding a new field does not prove enums and polymorphic hierarchies remain compatible.

Enum test:

~~~java
String json = """
    {"status":"REFUNDED"}
    """;

// Verify whether the old reader falls back or errors according to policy.
~~~

Subtype test:

~~~java
String json = """
    {
      "kind": "bank-transfer",
      "amount": 500000
    }
    """;

// Verify how the old reader handles the new type id according to policy.
~~~

If an older consumer does not support a new subtype, do not treat that as an "unknown field" error. Type IDs govern class instantiation and require their own policy.

## 41. What Should Contract Tests Verify?

A contract test suite for adding fields should verify:

1. New producers still emit old fields with exact names and types.
2. New producers can emit additive fields.
3. Old readers accept additive fields per policy.
4. New readers read old payloads lacking the new field.
5. Missing and null fields behave properly.
6. Nested objects and collections are also compatible.
7. Enums and type discriminators are not altered unexpectedly.
8. JSON Schema/gateways/schema registries allow additive fields if applicable.
9. Proxies/forwarders do not drop unknown fields when round-tripping is required.
10. Strict consumers still detect errors when strictness is required.

Tests should use versioned fixtures stored in the repository to protect previously released payloads.

## 42. Snapshot Tests Should Not Require Exact JSON When Schemas Are Extensible

If tests compare the entire JSON string verbatim, adding a field can fail the test even when the change is compatible:

~~~java
assertEquals(
    "{\"id\":42,\"name\":\"Mai\"}",
    mapper.writeValueAsString(user)
);
~~~

When the contract permits additional fields, verify core fields:

~~~java
JsonNode node = mapper.readTree(
    mapper.writeValueAsString(user)
);

assertEquals(42, node.get("id").asLong());
assertEquals("Mai", node.get("name").asText());
assertTrue(node.has("email"));
~~~

Snapshots remain helpful for spotting unintended changes, but must be updated deliberately when schemas expand. Do not use snapshots as a rule forbidding all new fields if the system claims to support additive evolution.

## 43. Verifying the Actual Jackson Configuration

A test might instantiate a fresh ObjectMapper while production uses a Spring-configured mapper with different modules, mix-ins, naming strategies, and features.

To keep tests close to production:

- Use the same factory/configuration that constructs the mapper.
- Inspect FAIL_ON_UNKNOWN_PROPERTIES on the injected mapper.
- Check mix-ins or annotations affecting target types.
- Check whether custom deserializers handle unknown properties.
- Check JsonAnySetter and JsonIgnoreProperties on nested DTOs.

Do not mutate the production mapper at runtime to test policies. Create a dedicated test mapper or use matching test configuration.

## 44. Ensuring New Fields Do Not Break JSON Schema and OpenAPI

If an OpenAPI schema is declared:

~~~yaml
User:
  type: object
  properties:
    id:
      type: integer
    name:
      type: string
~~~

Adding email to the schema informs new clients about the field. However, check whether the schema closes the object, whether generators produce strict models, and whether gateways validate against the old schema.

If JSON Schema sets additionalProperties: false, new fields will be rejected until the schema validator is updated. If the schema allows additionalProperties, readers can tolerate unknown fields depending on tooling.

OpenAPI describes the contract; it does not automatically ensure every client generator ignores unknown fields. Inspect generated code and runtime parsers of key clients.

## 45. Versioning When Additive Changes Are Not Enough

If a change cannot preserve compatibility, versioning may be required:

- URL versioning such as /v1/users and /v2/users.
- Header or media type versioning.
- Event type/schema versioning.
- A version field in an envelope.

Example envelope:

~~~json
{
  "schemaVersion": 2,
  "eventType": "user-created",
  "data": {
    "id": 42,
    "displayName": "Mai"
  }
}
~~~

A version tells consumers which schema is being sent. However, adding schemaVersion alone does not solve an older reader not recognizing a field; the older reader still needs to ignore new fields or receive a separate endpoint/topic.

Versioning fits changes to structure, data types, semantics, or requiredness that cannot be rolled out as safe additive changes.

## 46. Rules for Deprecating and Removing Old Fields

Adding a new field can be the first step in renaming or restructuring. Follow a clear roadmap:

1. Add the new field while continuing to emit the old field.
2. Update readers to read the new field and fall back to the old field.
3. Monitor the share of consumers migrated to the new field.
4. Mark the old field deprecated in documentation.
5. Stop emitting the old field in an announced release.
6. Remove the old field only after consumers no longer depend on it.

Do not remove an old field just because the primary consumer upgraded. Low-visibility consumers such as batch jobs, dashboards, scripts, or partner integrations may still exist.

## 47. Unsafe Field-Addition Scenarios

| Scenario | Why It Can Break Compatibility | Mitigation |
|---|---|---|
| Old reader enables FAIL_ON_UNKNOWN_PROPERTIES | New field throws UnrecognizedPropertyException | Update reader or apply tolerant policy |
| JSON Schema closed with additionalProperties false | Validator rejects new field | Update schema/gateway first |
| New field inside a strict nested DTO | Root reader can still fail on the child object | Inspect and configure nested types |
| New field is a required creator property | Old payload lacks the field and cannot construct object | Provide default in creator or roll out reader first |
| New field has explicit null while setter rejects it | Payload with null field errors or loses default | Define explicit null policy |
| Adding an enum value | Old reader does not recognize new value | Roll out consumers or use safe fallback |
| Adding a subtype/type ID | Old reader cannot resolve subtype | Synchronize subtype registry/version |
| Old reader acts as a proxy | Unknown fields dropped and lost on re-emit | Preserve extension data or JsonNode |
| Strict client request | Old server rejects field sent by new client | Separate request and response policies |
| New field changes semantics | JSON parses, but business outcome is wrong | New field/schema version, document semantics |

## 48. Checklist for Rolling Out a New Field

Before the producer begins emitting the field:

- Decide whether the new field is optional or required.
- Decide the default when the field is absent.
- Decide behavior when the field is null.
- Verify older readers ignore unknown properties.
- Check nested DTOs, collections, and Maps.
- Check enums/subtypes if the new field involves polymorphism.
- Check JSON Schema, OpenAPI, gateways, and schema registries.
- Determine whether consumers round-trip or forward payloads.
- Update documentation and contract tests.
- Plan producer/consumer rollout order.
- Monitor deserialization errors after release.

After release:

- Monitor UnrecognizedPropertyException in strict consumers.
- Monitor mapping errors in new readers receiving old payloads.
- Check the rate of missing or null values for the new field.
- Confirm consumers relying on the new field actually receive the data.
- Do not remove old fields before completing the deprecation window.

## 49. End-to-End Example: Compatibly Adding email to User

Initial version:

~~~java
public class UserV1 {
    private long id;
    private String name;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
~~~

New version:

~~~java
public class UserV2 {
    private long id;
    private String name;
    private String email;
    private String locale = "vi-VN";

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getLocale() {
        return locale;
    }

    public void setLocale(String locale) {
        this.locale = locale;
    }
}
~~~

Tolerant old reader:

~~~java
ObjectMapper oldReader = JsonMapper.builder()
    .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();
~~~

New reader:

~~~java
ObjectMapper newReader = new ObjectMapper();
~~~

New payload:

~~~json
{
  "id": 42,
  "name": "Mai",
  "email": "mai@example.com",
  "locale": "vi-VN"
}
~~~

The old reader reads id and name, ignoring email and locale. The new reader reads the old payload:

~~~json
{
  "id": 42,
  "name": "Mai"
}
~~~

and keeps the default locale vi-VN. Both compatibility directions are tested separately:

- The old reader accepts the new fields.
- The new reader accepts old payloads lacking the new fields.

If the old reader must forward the entire payload, add a mechanism to preserve unknown properties rather than ignoring them.

## 50. Practical Principles

- Treat adding a field to an object as a conditional additive change, not automatically safe.
- Distinguish new producer → old reader from new reader → old payload.
- Check FAIL_ON_UNKNOWN_PROPERTIES on the actual mapper.
- Use JsonIgnoreProperties(ignoreUnknown = true) for DTOs needing tolerant parsing.
- Use JsonAnySetter if extension fields must be kept instead of discarded.
- Set explicit defaults for new fields when reading old payloads.
- Distinguish missing, null, and empty.
- Use JsonSetter(nulls = Nulls.SKIP) or Nulls.FAIL when semantics require it.
- Do not treat JsonProperty(defaultValue = ...) as automatic default assignment.
- For creator-based DTOs, handle new fields in constructors/factories and avoid required when legacy data must still be read.
- Preserve names, types, and semantics of existing fields.
- Check new fields in nested objects and collections.
- Treat new enums and new subtypes as separate contract changes.
- Check JSON Schema, OpenAPI, gateways, and non-Jackson parsers.
- Distinguish tolerant responses from strict requests when appropriate.
- Preserve unknown fields if a consumer acts as a proxy or forwarder.
- Roll out readers before producers when new readers depend on the new field.
- Maintain old fields during the deprecation window.
- Write contract tests for both directions and legacy payload versions.

Adding a field to a JSON object can remain compatible with older readers when the field is genuinely optional and older readers accept unrecognized properties. New readers must also handle old payloads missing the field, including explicit defaults and null policies. By checking nested objects, enums, subtypes, schema validators, and forwarding requirements, contract expansion rests on solid safety guarantees rather than simply seeing Jackson read one isolated example.
