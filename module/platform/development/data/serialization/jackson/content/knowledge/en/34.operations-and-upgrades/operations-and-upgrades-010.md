# Verifying Output Format and Consumer Readability After Upgrades

Upgrading Jackson can alter how an application writes data to wire formats, how it reads historical data, and how Spring configures message converters. A producer may serialize without error while consumers fail to read the new output. Conversely, a new consumer may read old fixtures while a new producer emits fields, data types, or structures that currently deployed consumers do not support yet.

Therefore, post-upgrade verification must test both directions of the contract:

- Does the format actually emitted by the application match the published contract?
- Can currently deployed consumers read the new format?
- Can upgraded consumers continue reading data emitted by older producers?
- Do differences in configuration, modules, default values, or versions alter data meaning?

A round-trip test using a single `ObjectMapper` is insufficient. Producer and consumer logic in that test may shift in tandem so they still understand each other while external systems break. Use representative fixtures, real consumer readers, contract tests, and version matrices before releasing.

## 1. Distinguishing Serialization Success from Compatibility

Successful serialization proves only that Jackson can write an object to a string or stream. It does not prove the output matches the contract consumers expect.

For example, a new producer writes:

~~~json
{
  "orderId": "ORD-100",
  "createdAt": "2026-11-12T10:30:00Z",
  "total": 1250.50,
  "status": "PAID"
}
~~~

An older consumer may expect:

~~~json
{
  "order_id": "ORD-100",
  "created_at": 1794489000,
  "total": "1250.50",
  "status": "paid"
}
~~~

Both documents are valid JSON, yet they differ in property names, timestamp types, numeric types, and enum wire values. Generic JSON parsers can read both; consumer DTOs and business logic may not.

Distinguish three layers:

| Layer | Verification Question |
|---|---|
| Syntax | Is output valid JSON/XML/YAML/CSV per format rules? |
| Structural contract | Do field names, types, nesting, required/optional flags, and collections match the schema? |
| Semantic compatibility | Does the consumer interpret values accurately and execute the right business logic? |

A file can pass syntax checks yet fail binding. It can also bind to a DTO with altered semantics—such as shifted timezones or enums representing different states.

## 2. Identifying Producers and Consumers for Each Flow

Before running tests, list every system sending and receiving data:

- REST API clients and servers.
- Services publishing messages to Kafka, RabbitMQ, or other queues.
- Batch jobs exporting files to partner systems.
- Webhook producers and webhook receivers.
- Caches or object storage persisting JSON to be read days later.
- Mobile apps or desktop clients with independent release cycles.
- Legacy systems upgrading on separate schedules.

Even an internal endpoint can have independent consumers. Mobile apps, partner integrations, or legacy jobs are often not deployed alongside the backend.

Document the contract per flow:

| Attribute | Example Record |
|---|---|
| Producer | `Order service v4` |
| Consumer | `Billing adapter v2` |
| Format | `JSON UTF-8` |
| Schema/version | `order-event v3` |
| Jackson version | Version packaged in each application |
| Required fields | `orderId`, `status`, `total` |
| Optional fields | `note`, `discount` |
| Unknown fields | Ignore or reject |
| Date/time | `ISO-8601 UTC` |
| Enum | Lowercase wire code |
| Compatibility window | Old consumers supported until a specified date |

Do not assume two services run the same Jackson version just because they belong to the same organization. Each application may have its own dependency tree, Spring Boot BOM, and release cadence.

## 3. Building a Cross-Version Read/Write Matrix

A useful verification matrix checks old/new writers against old/new readers:

| Writer | Reader | Question |
|---|---|---|
| Old | Old | Does the current baseline work? |
| New | Old | Is new output compatible with currently running consumers? |
| Old | New | Can the upgraded consumer read persisted or in-flight data? |
| New | New | Do both upgraded sides work according to the target contract? |

This matrix is especially important during rolling deployments, where old and new instances temporarily coexist.

Testing only new writer with new reader misses failures experienced by old consumers. Testing only new reader with new fixtures misses legacy payloads sitting in queues, databases, or object storage.

Define compatibility directions per flow:
- Backward compatibility: new consumers read data written by old producers.
- Forward compatibility: old consumers read data written by new producers.
- Rolling compatibility: both directions succeed during concurrent deployment.

Not every system requires full bidirectional compatibility. However, the decision must be explicit before changing formats.

## 4. Saving Pre-Upgrade Fixtures as a Baseline

Before changing dependencies or mapper configurations, capture a fixture set generated by the current production version.

Fixtures should include:
- Simple objects and nested objects.
- `null`, missing, and empty properties.
- Strings with Unicode, quotes, backslashes, and newlines.
- Boundary integers and `BigDecimal`s with varying scales.
- Dates/times, offsets, and timezones.
- Enums across every active state.
- Empty, single-element, and multi-element collections.
- Polymorphic subtypes if used.
- Maps with special keys.
- Large payloads still valid under the contract.
- Old messages sitting in queues or archive files.

Organize fixtures by flow and contract version, for example:

~~~text
src/test/resources/contracts/order-event/
  v2/
    minimal.json
    full.json
    null-and-empty.json
    legacy-status.json
  v3/
    minimal.json
    full.json
    timezone-edge.json
~~~

Do not use production data containing personal information or secrets as fixtures. Construct synthetic data matching the same structure and edge cases.

Annotate each fixture with its origin, contract version, writer version, and meaning of important values. Without knowing which mapper generated a fixture, it is hard to know which producer it represents.

## 5. Comparing Output by JSON Semantics When Exact Bytes Are Not Contractual

JSON objects do not require meaningful property ordering. The two outputs below are normally structurally equivalent:

~~~json
{"id":"A-1","status":"NEW"}
~~~

~~~json
{"status":"NEW","id":"A-1"}
~~~

When consumers parse standard JSON, tests should compare trees or deserialized objects rather than raw strings:

~~~java
JsonNode expected = mapper.readTree(expectedJson);
JsonNode actual = mapper.readTree(actualJson);

assertEquals(expected, actual);
~~~

This ignores whitespace and object field order while verifying node types and values. Array order remains significant and is preserved in tree comparison.

Do not use semantic comparison if byte output itself is contractual, such as:
- Payloads signed over raw bytes.
- Hashes computed over exact JSON strings.
- Consumers requiring canonical JSON under an agreed standard.
- Snapshot files or downstream tools sensitive to exact formatting.
- CSV/XML outputs subject to specific byte or line-ending conventions.

In those cases, define explicit canonicalization or byte-level tests. Never enforce property ordering just to make snapshots pass if ordering is not a wire-contract requirement.

## 6. Golden-File Tests with `ObjectMapper`

Golden-file tests compare new output against an approved fixture. They help catch unintended serialization changes.

Example:

~~~java
class OrderSerializationContractTest {

    private final ObjectMapper mapper = productionObjectMapper();

    @Test
    void writesTheExpectedOrderContract() throws Exception {
        OrderResponse response = sampleOrder();

        String actualJson = mapper.writeValueAsString(response);

        JsonNode expected = mapper.readTree(
            resource("contracts/order-event/v3/full.json")
        );
        JsonNode actual = mapper.readTree(actualJson);

        assertEquals(expected, actual);
    }
}
~~~

Fixtures must be reviewed when intentional changes occur. Never automatically overwrite expected files whenever tests fail, as that turns tests into rubber stamps for any change.

When a diff appears, classify it:
- Whitespace or property-order differences only.
- Field name changes.
- JSON node type changes.
- Null inclusion changes.
- Date/time format changes.
- Enum or polymorphic metadata changes.
- Default value or custom serializer changes.

Golden tests detect differences; contract owners decide whether a difference is permissible.

## 7. Testing with the Consumer's Real Reader

Producer tests cannot replace consumer tests. Feed new output from the producer into the consumer's deserializer and DTOs.

If the consumer is a separate Java application:
1. Use the consumer's real dependencies and configuration.
2. Load the new output fixture.
3. Deserialize into the consumer DTO.
4. Run validation and subsequent conversion steps.
5. Assert critical business values.

Example:

~~~java
String producerJson = producerMapper.writeValueAsString(event);

ConsumerOrderEvent received =
    consumerMapper.readValue(producerJson, ConsumerOrderEvent.class);

assertEquals(event.orderId(), received.orderId());
assertEquals(event.total(), received.total());
assertEquals(ConsumerStatus.PAID, received.status());
~~~

In real integration tests, `producerMapper` and `consumerMapper` must come from each application's independent configuration. Do not share one `ObjectMapper` or DTO for test convenience when production uses two separate codebases.

If the consumer is non-Java, run contract tests through the consumer's own parser/schema or test harness. Another `ObjectMapper` successfully reading JSON does not prove Go, Python, JavaScript, or partner systems can read the same contract.

## 8. Checking Schemas and Required/Optional Fields

JSON Schema or OpenAPI can describe:
- Property names.
- Data types.
- Required fields.
- Nullable fields.
- Enum values.
- Date/time formats.
- Min/max, pattern, and collection constraints.
- Additional-property policies.

Condensed schema example:

~~~json
{
  "type": "object",
  "required": ["orderId", "status", "total"],
  "properties": {
    "orderId": {"type": "string"},
    "status": {
      "type": "string",
      "enum": ["NEW", "PAID", "CANCELLED"]
    },
    "total": {"type": "number"},
    "createdAt": {
      "type": "string",
      "format": "date-time"
    }
  },
  "additionalProperties": false
}
~~~

A schema is part of a contract, not a guarantee of full semantics. For instance, a schema may accept a `date-time` string without verifying business-required timezone rules.

Specify `additionalProperties`:
- `false`: consumer rejects new fields.
- `true` or omitted: consumer may accept unfamiliar fields depending on parser settings.
- Open schemas let producers add fields that older consumers do not need to understand.

Do not enable strict unknown-property rejection casually when producers and consumers deploy independently. Conversely, if misspelled fields must be rejected, strictness may be a critical contract rule.

## 9. Checking Property Renames and Naming Strategies

Upgrades or config changes can alter wire names:
- `orderId` becoming `order_id`.
- `createdAt` becoming `created_at`.
- Fields renamed inside DTOs.
- Changed `@JsonProperty` or mix-ins.
- Differently applied property naming strategies.
- Aliases supporting reads while writers emit new canonical names.

Test actual JSON field names, not just Java fields:

~~~java
JsonNode tree = mapper.readTree(mapper.writeValueAsString(response));

assertTrue(tree.has("order_id"));
assertFalse(tree.has("orderId"));
~~~

For planned renames, consumers may need to read both old and new names temporarily:

~~~java
public record OrderRequest(
    @JsonProperty("order_id")
    @JsonAlias("orderId")
    String orderId
) {}
~~~

`@JsonAlias` supports alternative input names; it does not make the serializer emit both names simultaneously. If the new writer emits only the new name, old consumers must still be upgraded first or the producer must retain the legacy wire format until the compatibility window closes.

Never treat an unchanged Java field name as proof that the wire name stayed the same.

## 10. Checking Null, Missing, and Inclusion Policies

Settings such as `@JsonInclude` or global inclusion policies can alter output:

~~~java
@JsonInclude(JsonInclude.Include.NON_NULL)
public record CustomerResponse(
    String id,
    String nickname,
    List<String> tags
) {}
~~~

If `nickname` is `null`, the writer may omit the property. Older consumers may distinguish:
- Property absent.
- Property present with `null`.
- Property present with an empty string.

Some consumers use missing fields to preserve existing values during PATCHes and explicit `null` to clear values. If a writer switches from explicit `null` to omission, business meaning changes even though both JSON payloads are valid.

Create fixtures for every state and run them through the real reader. Do not test only objects where every field is non-null.

For primitives like `int` or `boolean`, missing/`null` can yield default values or errors depending on constructors and features. When distinguishing missing from zero/`false` matters, use wrappers, tri-state models, or dedicated PATCH DTOs.

## 11. Checking Dates/Times and Timezones

Date/time is a frequent source of incompatibility because the same instant can take many forms.

For example:

~~~json
{"createdAt":"2026-11-12T10:30:00Z"}
~~~

versus:

~~~json
{"createdAt":1794489000}
~~~

One is an ISO-8601 string; the other is a numeric timestamp. If a consumer expects a string and the producer switches to a timestamp, binding may fail or misinterpret units.

With Java Time, check:
- Whether `JavaTimeModule` is registered in the actual mapper.
- Whether `WRITE_DATES_AS_TIMESTAMPS` is enabled.
- Whether precision is rounded to milliseconds.
- Whether offsets are preserved or normalized to UTC.
- Whether `LocalDateTime` is misinterpreted as an instant.
- Whether `ZonedDateTime` preserves `ZoneId` if required by contract.
- Whether consumers support that exact format and precision.

Test boundary dates, leap days, non-UTC offsets, and fractional seconds. If business logic cares only about the instant, compare instants. If the zone name is business data, assert `ZoneId` separately.

Do not use current time in fixtures because outputs change across runs. Use fixed timestamps and explicit timezones.

## 12. Checking Numbers, `BigDecimal`, and Precision

Producers may write numbers as JSON numbers or strings. The two types are not interchangeable for all consumers:

~~~json
{"total":1250.50}
~~~

~~~json
{"total":"1250.50"}
~~~

Some JavaScript consumers use IEEE-754 numbers and lose precision on large 64-bit integers or sensitive decimals. Java consumers may use `BigDecimal`. When money requires exactness, the contract must specify representation and consumer parsing rules.

Verify:
- JSON node type remains number or string per contract.
- Integers exceeding consumer safe limits.
- `BigDecimal` precision and scale.
- Whether scientific notation is accepted.
- Zero and negative zero if relevant.
- Values near min/max bounds.
- Whether rounding occurs in serializers/deserializers.

Do not compare using `double` alone. For money and exact numbers, use `BigDecimal` and assert agreed invariants. If output is signed or compared byte-for-byte, define number formatting and canonicalization separately.

## 13. Checking Enums and Status Values

Enums can be written as:
- Constant names, e.g., `PAID`.
- Dedicated wire values, e.g., `paid`.
- Ordinal numbers, if misconfigured.
- `@JsonValue` or custom serializers.

Ordinals are dangerous for durable contracts: adding or reordering enum constants changes what state a number represents. For long-lived integrations, use stable wire strings.

Example:

~~~java
public enum OrderStatus {
    NEW("new"),
    PAID("paid"),
    CANCELLED("cancelled");

    private final String wireValue;

    OrderStatus(String wireValue) {
        this.wireValue = wireValue;
    }

    @JsonValue
    public String wireValue() {
        return wireValue;
    }
}
~~~

Old consumers may reject a new enum value. Before adding a status, confirm every consumer can:
- Accept the new value.
- Store or forward the value without dropping it.
- Fall back safely when it has no special logic for it.
- Avoid mapping unknown values into an incorrect business status.

If forward compatibility is required, consider models retaining raw strings or an explicit `UNKNOWN` state with clear semantics. Never map arbitrary unknown values silently into a valid status like `NEW`.

## 14. Checking Polymorphic Type Metadata

For objects with multiple subtypes, Jackson can emit a type discriminator:

~~~json
{
  "type": "card",
  "lastFour": "4242"
}
~~~

Changing `@JsonTypeInfo`, `@JsonSubTypes`, discriminator property names, or `Id` strategies can keep consumers from instantiating the right subtype.

Test:
- Every subtype emits the expected discriminator.
- Old consumers accept supported subtypes.
- New consumers read legacy discriminators.
- Unknown subtypes follow explicit policy.
- Metadata is not renamed or relocated in ways consumers cannot parse.

Never enable unrestricted default typing to solve compatibility issues. Use subtype allowlists and stable type IDs independent of Java class or package names.

If a producer introduces a new subtype unknown to older consumers, that is typically a breaking change when consumers deserialize into sealed hierarchies. You may need versioned events, fallback models, or consumer-first deployment.

## 15. Checking Unknown Fields and Trailing Content on Consumers

Consumer readability also depends on deserialization features.

Checkpoints:
- Does the consumer enable or disable `FAIL_ON_UNKNOWN_PROPERTIES`?
- Are unknown fields ignored or captured in an extension map?
- Are duplicate JSON keys rejected, or does the last key overwrite earlier ones?
- Is scalar coercion such as `"42"` to integer permitted?
- Is `null` accepted for primitives?
- Is a specific root token shape required?
- Are trailing tokens after a JSON value rejected?
- Are custom nesting, string, and number limits applied?

A producer may emit valid JSON that the consumer rejects due to strict unknown-property handling, or the consumer may read it while coercion alters types.

Do not rely on Jackson defaults. Explicitly declare reader configuration and verify it with tests. Defaults can shift across Spring Boot/Jackson versions or application customizers.

## 16. Checking the Actual Mapper Used by Spring

A test creating `new ObjectMapper()` can differ from the mapper Spring MVC uses in production. Spring Boot may register modules, naming strategies, customizers, mix-ins, inclusion policies, and message converters via auto-configuration.

Therefore, obtain the mapper from the application context or a shared builder configuration in tests:

~~~java
@SpringBootTest
class OrderJsonContractTest {

    @Autowired
    ObjectMapper objectMapper;

    @Test
    void writesTheConfiguredWireFormat() throws Exception {
        String json = objectMapper.writeValueAsString(sampleOrder());

        JsonNode tree = objectMapper.readTree(json);
        assertEquals("ORD-100", tree.path("orderId").asText());
    }
}
~~~

If the application has multiple mappers or media-type converters, test every relevant mapper. An XML endpoint may use `XmlMapper`, while JSON endpoints use `ObjectMapper`.

Never build a separate test mapper and conclude production output is compatible. Verify the exact bean, converter, and configuration path serving real requests/messages.

## 17. Consumer-Driven Contract Testing

Consumer-driven contract testing starts from the receiver's actual needs. Consumers specify required request/response or event shapes; producers run verification proving their output meets those expectations.

A contract should state:
- Required properties and types.
- Optional properties.
- Accepted enum values.
- Date/time formats and timezone semantics.
- Null/missing rules.
- Unknown property behavior.
- Polymorphic subtypes.
- Success and error payload examples.
- Contract version and compatibility window.

Contract tests catch accidental field renames or type shifts before deployment. However, they cover only interactions declared by consumers. Maintain fixtures and business tests for semantics schemas cannot express.

If using contract tools such as Pact or OpenAPI-based validation, place contract artifacts in CI pipelines and version them. Never treat a passing build as proof of contract compliance if verification steps were skipped.

## 18. Verifying Readability Across Multiple Languages

When consumers are not written in Java, testing with a second `ObjectMapper` is insufficient.

Common cross-language differences:
- JavaScript numbers cannot accurately represent all 64-bit integers.
- Python may distinguish `int`/`float` differently.
- Go relies on struct tags and handles unknown fields per decoder settings.
- Parsers differ in handling `null`, missing fields, and zero values.
- Date/time libraries may require strict RFC 3339 or explicit timezones.
- Enum parsers may be case-sensitive.
- Unicode normalization may differ at the application layer.

Use the consumer's real parser or DTOs in contract tests. When consumer code cannot run inside the producer's CI, use an equivalent test harness or schema validator and keep consumer integration suites running in their own pipeline.

Do not verify only that JSON parses into a generic map. Generic parsers do not validate field types, required semantics, or consumer domain conversions.

## 19. Upgrading Jackson and Spring Boot with Aligned Dependencies

Spring Boot manages many dependencies via its BOM. Upgrading Jackson independently can produce an inconsistent artifact set if some modules remain on different versions.

Before releasing:
- Inspect the actual dependency tree.
- Confirm `jackson-core`, `jackson-annotations`, `jackson-databind`, and dataformat modules are mutually compatible.
- Check Java Time, parameter-names, Kotlin, or custom modules.
- Confirm Spring Boot and Spring Framework versions support the configuration in use.
- Confirm test runtime and packaged runtime contain the same dependency set.
- Read release notes for behavioral changes and API deprecations.

When the Spring Boot BOM manages Jackson, prefer upgrading Boot along a supported path or applying deliberate overrides per compatibility guidance. Avoid pinning a single artifact so the dependency graph mixes versions.

A passing dependency resolution does not guarantee unchanged wire output. Dependency alignment is the baseline; contract tests verify behavior.

## 20. Checking Dataformat Modules Beyond JSON

If the application uses XML, YAML, or CSV, each module carries its own contract.

| Format | Changes to Verify |
|---|---|
| JSON | Property names, nulls, dates, numbers, enums, type metadata |
| XML | Root, element/attribute, namespace URI, wrappers, text, nil |
| YAML | Scalar typing, quote/block style, nulls, document markers |
| CSV | Delimiters, quoting/escaping, headers, column order, line endings, null markers |

For XML, do not compare namespace prefixes as if they are always significant. Check namespace URIs and local names. For CSV, use a real CSV parser to verify column counts and field values, including quoted multilines. For YAML, verify semantic values after parsing rather than assuming the writer preserves quote styles.

If outputs feed tools sensitive to formatting, line endings, or prefixes, document those as explicit requirements and add corresponding byte/text-level tests.

## 21. Checking Long-Lived Persisted Data

Compatibility applies not only to new requests. Data written by older versions may still be read months or years later:
- JSON stored in database columns.
- Events sitting in queues or dead-letter queues.
- Export files in object storage.
- Cache snapshots.
- Audit logs or archives.
- Retry jobs re-reading old payloads.

Upgraded readers must be tested against fixtures representing every supported schema version. If new consumers read only new shapes, retry or replay jobs will fail.

You can include a `schemaVersion` or `eventVersion` field inside the payload/envelope:

~~~json
{
  "eventType": "OrderPaid",
  "schemaVersion": 3,
  "payload": {
    "orderId": "ORD-100",
    "status": "paid"
  }
}
~~~

Versions guide deserializer or migration-path selection. Avoid adding version fields ad hoc if the current contract lacks compatibility support; prepare a strategy for unversioned historical data.

## 22. Using Migration Adapters When Wire Formats Intentionally Change

When old and new structures differ, an adapter isolates legacy wire DTOs from domain models:

~~~java
record LegacyOrderPayload(
    String order_id,
    String state,
    BigDecimal total
) {}

record CurrentOrderPayload(
    String orderId,
    OrderStatus status,
    BigDecimal total
) {}

Order toDomain(LegacyOrderPayload legacy) {
    return new Order(
        legacy.order_id(),
        OrderStatus.fromLegacy(legacy.state()),
        legacy.total()
    );
}
~~~

Adapters clarify conversions and let you maintain temporary support for legacy payloads. Avoid cramming multiple legacy branches into one DTO if that muddies null/default semantics.

Select adapters based on schema version or endpoint version. In message queues, versions can sit in envelopes. In APIs, versions can sit in URLs, headers, or content types per contract.

Never guess versions based on which fields appear if two schemas overlap or introduce ambiguity.

## 23. Rolling Deployments and Upgrade Order

When producers and consumers deploy independently, release order determines compatibility.

Common strategy when adding fields:
1. Upgrade consumers to accept the new field or ignore unknown fields.
2. Confirm all consumer instances are updated.
3. Upgrade producers to emit the new field.
4. Monitor deserialization errors and business metrics.
5. Remove legacy fields only when no consumers need them.

For renaming fields:
1. New consumers read both old and new names.
2. Deploy new consumers first.
3. Producers switch to the new name or emit both during transition if the contract permits.
4. Monitor reader usage.
5. Remove old aliases in a subsequent release after the compatibility window expires.

For breaking changes, consider versioned endpoints/topics/schemas rather than changing an active channel carrying old consumers abruptly.

## 24. Observing Errors After Release

Contract tests reduce risk, yet do not replace production monitoring.

Track:
- Deserialization failure rates by consumer and schema version.
- HTTP `4xx` counts from invalid requests.
- Message retries, dead-letter queues, and poison messages.
- Error rates by Jackson exception category.
- Unknown enum/type discriminator rates.
- Parse times and allocation/GC if payload shapes shift significantly.
- Consumer lag and retry counts.
- Count of payloads handled by legacy adapters.

Never log raw payloads or rejected values just to debug. Attach normalized request/message IDs, producer versions, schema versions, and error codes. Keep IDs out of high-cardinality metric labels; store them in logs/traces.

Set alert thresholds for post-deploy regressions such as sharp spikes in mapping failures or dead-letter counts. When errors appear only on one consumer version, that signal pinpoints which compatibility direction broke.

## 25. Rollback Procedures Must Be Verified

Rolling back a binary does not restore compatibility if the new producer already wrote new-schema payloads into queues or databases. Old consumers may keep encountering new payloads after rollback.

Before releasing, ask:
- Does the new producer emit fields/enums/types old consumers cannot parse?
- Are new payloads persisted long-term?
- Can old consumers read new queue messages after rollback?
- Can producers be paused or routed back to the old schema?
- Are dual-schema reader adapters available?
- Must queues be drained prior to rollback?

If the change is strictly internal mapper performance with unchanged wire contracts, rollback is straightforward. If wire formats changed, prepare matching data and consumer plans.

Never deploy a compatibility-breaking change assuming a simple service rollback suffices without checking already-emitted data.

## 26. Pre-Upgrade Verification Checklist

**Baseline**
- [ ] Capture fixtures produced by the current production version.
- [ ] Record writer/reader versions and contract versions.
- [ ] List all active consumers.
- [ ] Identify how long legacy data may still be replayed.

**Output**
- [ ] Serialize using the real `ObjectMapper` and converters.
- [ ] Compare outputs by semantic JSON when exact bytes are not contractual.
- [ ] Verify property names, types, nulls, and collections.
- [ ] Verify dates/times, numeric precision, and enum wire values.
- [ ] Verify polymorphic discriminators.
- [ ] Verify XML/YAML/CSV if used.

**Consumer**
- [ ] Read new output with the consumer's real reader.
- [ ] Read legacy fixtures with the new reader.
- [ ] Run the old/new writer against old/new reader matrix.
- [ ] Verify unknown-field, coercion, and strictness policies.
- [ ] Verify domain conversion, not just parse success.

**Release**
- [ ] Contract tests run in CI.
- [ ] Dependency versions are aligned.
- [ ] Rolling deployment order is explicit.
- [ ] Monitoring and alerts are prepared.
- [ ] Rollback plan accounts for already-emitted and persisted payloads.

## 27. Example Contract Test Pipeline

A verification pipeline can be organized as follows:

~~~text
Fixture corpus
     |
     v
New producer mapper
     |
     v
Output format / schema validation
     |
     +----------------------+
     |                      |
     v                      v
Old consumer reader    New consumer reader
     |                      |
     v                      v
Domain assertions      Domain assertions
     |                      |
     +----------+-----------+
                |
                v
Compatibility report
                |
                v
Release gate
~~~

Test code can group fixtures and readers by version:

~~~java
@ParameterizedTest
@MethodSource("contractFixtures")
void newReaderAcceptsSupportedLegacyPayload(
        String fixtureName,
        String json) throws Exception {

    OrderEvent event =
        newReader.readValue(json, OrderEvent.class);

    assertNotNull(event.orderId());
    assertNotNull(event.status());
}
~~~

Another test pairs new producer output with the old reader:

~~~java
@Test
void newProducerRemainsReadableByOldConsumer() throws Exception {
    String json = newProducer.writeValueAsString(sampleEvent());

    LegacyOrderEvent received =
        oldConsumer.readValue(json, LegacyOrderEvent.class);

    assertEquals("ORD-100", received.orderId());
}
~~~

This illustrates structure only. In real projects, the old reader should be packaged from the matching artifact/version or executed inside a separate consumer test harness. Do not copy old DTOs into a test module and call that a real consumer if DTOs or configuration can diverge from production binaries.

## 28. When Should a Contract Be Versioned?

Not every output change warrants incrementing a schema version. Changes with no semantic contract impact—such as whitespace—usually do not. Consider versioning when:
- Renaming fields when old consumers lack aliases.
- Changing node types, e.g., number to string.
- Changing date formats or timezone semantics.
- Changing enum wire values or adding subtypes old readers reject.
- Changing nesting or collection representation.
- Altering null/missing semantics.
- Removing required fields.
- Changing how an existing value is interpreted.

Adding only optional fields when all consumers ignore unknown properties may not require a new version. Still, verify this with real readers rather than assuming.

Schema versions should represent the payload contract, not the Jackson library version. Upgrading Jackson from one patch to another without altering wire contracts does not automatically require bumping schema versions.

## Conclusion

Post-upgrade verification must prove that output formats still adhere to contracts and that consumers can genuinely read them. Round-tripping with a single `ObjectMapper` checks only symmetry of one mapper; it does not represent independent consumers or existing persisted data. Save baseline fixtures, compare outputs under appropriate semantics, run real consumer readers, and evaluate the old/new writer against old/new reader matrix.

Pay close attention to property names, null/missing handling, dates/times, numeric precision, enums, polymorphic metadata, unknown fields, and Spring Boot-provided mapper settings. For rolling deployments, upgrade consumers before producers emit new formats; watch deserialization failures and prepare rollbacks accounting for already-written payloads. When these checks become release gates, Jackson upgrades rest on concrete compatibility evidence rather than assuming everything works just because the app starts and serializes without exceptions.
