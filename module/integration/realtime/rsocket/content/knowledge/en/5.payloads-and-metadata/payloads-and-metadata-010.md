# Schema Compatibility, Optional Fields, and Data Contract Versioning

## Context: Payloads Must Outlive a Single Deployment

In an RSocket system, clients and servers exchange payloads over TCP or WebSocket. A payload can contain business data such as device status, control commands, telemetry events, or processing results. Both sides must understand the same data structure to decode and process accurately.

In real-world environments, clients and servers are rarely upgraded at the exact same moment. Some devices may run older firmware for months; a service may roll out instance by instance; mobile apps may still run previously released versions. Consequently, data contracts must tolerate producers and consumers running different schema versions.

**Schema evolution** is the process of changing data structures over time while preserving communication across supported versions. Adding a new field may be simple, whereas renaming, changing types, changing semantics, or turning an optional field into a required one can break communication.

RSocket defines how payloads are framed and transmitted, interaction models, metadata, and flow control. The protocol does not dictate JSON or Protobuf schemas or compatibility rules for business DTOs. The application must design data contracts, serialization formats, and appropriate versioning policies.

## 1. Distinguishing RSocket Protocol, Serialization, and Schema

Three layers must be distinguished:

| Layer | Question Answered | Examples |
|---|---|---|
| RSocket protocol | Which stream and interaction model carry the payload? | request-response, request-stream, request-channel |
| Serialization / media type | Which format encodes the payload bytes? | JSON, Protobuf, CBOR |
| Schema / data contract | Which fields exist, what are their types, and what do they mean? | sensorId, temperatureC, batteryPercent |

Two applications can both use RSocket and JSON and still be incompatible if one sends temperatureC while the other expects temperatureF. Conversely, two applications can share the same schema yet fail to communicate if serialization or MIME types mismatch.

In RSocket SETUP, the two peers declare the data MIME type and metadata MIME type used on the connection. These MIME types indicate how to interpret data and metadata sections. They do not verify that the two sides' business schemas are compatible, nor do they perform DTO migration automatically.

For example:

- application/json indicates the data section is JSON-encoded.
- application/x-protobuf can be used for Protobuf payloads depending on application configuration.
- Composite metadata can hold entries such as routing, authentication, or application-defined metadata.

If contract versions need to be identified, explicitly define how schema version is carried in an envelope or application metadata. Never treat both sides declaring application/json as proof that they use the same schema.

## 2. Three Compatibility Levels When Evolving Schemas

When evaluating a change, determine which side gets upgraded first.

- **Backward compatibility:** a new consumer can read data produced by an old producer.
- **Forward compatibility:** an old consumer can still read data produced by a new producer.
- **Full compatibility:** both directions are compatible within the supported version range.

Suppose version 1 has payload:

~~~json
{
  "sensorId": "sensor-01",
  "temperatureC": 28.4
}
~~~

Version 2 adds batteryPercent:

~~~json
{
  "sensorId": "sensor-01",
  "temperatureC": 28.4,
  "batteryPercent": 87
}
~~~

If a version 2 consumer accepts the old payload and treats batteryPercent as absent, the change is backward-compatible. If a version 1 consumer ignores unknown fields, it can still read the new payload and the change is forward-compatible.

| Producer | Consumer | Condition for Safe Exchange |
|---|---|---|
| Old | New | New consumer accepts missing fields and applies sensible defaults |
| New | Old | Old consumer ignores new fields or handles unrecognized fields |
| Old | Old | Both sides use the known contract |
| New | New | Both sides understand the same version and semantics |

Compatibility does not depend only on a schema on paper. It also depends on serializer configuration, validation, business logic, and the actual deployment of each client.

### Which Changes Commonly Break Compatibility?

| Change | Risk | Approach |
|---|---|---|
| Adding an optional field | Low if old readers ignore unknown fields and new readers handle missing fields | Prefer additive changes |
| Adding a required field | High for old producers not sending that field | Provide a default or roll out in phases |
| Removing a field in use | Old consumers may fail to read | Deprecate usage first, then remove |
| Renaming a field | Old readers and new producers no longer match names | Support the old name during transition |
| Changing field data type | May cause decode errors or altered interpretation | Add a new field and migrate gradually |
| Changing unit or meaning | May decode successfully yet yield wrong results | Define a new contract or new field |
| Modifying an enum | Old consumers may encounter unknown values | Handle unknown values explicitly |
| Changing nested structure | May prevent old readers from locating data | Make additive changes and version-test |

A change can be syntactically compatible yet semantically incompatible. For instance, keeping the field temperature while switching units from Celsius to Fahrenheit will cause consumers to compute wrong values even though the JSON still parses cleanly.

## 3. Designing Optional Fields and Default Values

Optional fields let old producers omit new data while new consumers can still process payloads. When adding a field, answer three questions:

1. If the field is absent, what does that mean?
2. If the field appears with value null, what does that mean?
3. If the field takes a default value, can the consumer safely continue business logic?

Do not assume an absent field and null always mean the same thing. In some contracts, an absent field means the client does not know the information; null means it is known to have no value. If business logic must distinguish these two cases, a simple DTO may not suffice and a model representing field presence is needed.

### JSON Example

Suppose a sensor reading payload initially has only sensorId and temperatureC. A new version adds batteryPercent and firmwareVersion:

~~~json
{
  "sensorId": "sensor-01",
  "temperatureC": 28.4,
  "batteryPercent": 87,
  "firmwareVersion": "3.2.1"
}
~~~

A new consumer must read old payloads lacking those two new fields:

~~~json
{
  "sensorId": "sensor-01",
  "temperatureC": 28.4
}
~~~

A Java DTO can represent the new fields using nullable types:

~~~java
public record SensorReading(
    String sensorId,
    Double temperatureC,
    Integer batteryPercent,
    String firmwareVersion
) {}
~~~

With proper Jackson configuration, fields missing from JSON can map to null for reference components. Verify the actual behavior of the codec and ObjectMapper used by your RSocket application; validation or custom constructors can alter handling.

In the business layer, convert optional data into an explicit state:

~~~java
public DeviceSnapshot toSnapshot(SensorReading reading) {
    Integer battery = reading.batteryPercent();

    BatteryState batteryState = battery == null
        ? BatteryState.UNKNOWN
        : BatteryState.fromPercent(battery);

    return new DeviceSnapshot(
        reading.sensorId(),
        reading.temperatureC(),
        batteryState,
        reading.firmwareVersion()
    );
}
~~~

This example treats a missing field as UNKNOWN. Do not assign 0% battery if 0 means the device battery is depleted; a wrong default value can trigger false alerts or incorrect control actions.

### Do Not Coerce Every Optional Field into a Sentinel Value

Values like 0, empty string, false, or a 1970 date can be valid data. Using them to stand in for "no data" prevents the consumer from distinguishing real values from defaults.

Use null, wrapper types, state enums, or a structure with explicit presence depending on the serialization format and business semantics.

If you need to distinguish absent from explicit null in JSON, inspect JSON tokens or use a wrapper type that models presence state. Only use Optional in DTOs once the corresponding codec and Jackson modules are configured and tested; Optional does not automatically solve every difference between absent, null, and value.

### Handling Unknown Fields

A consumer may receive a new field sent by a producer deployed earlier. With JSON, the application must explicitly define whether the serializer ignores unknown properties or rejects the payload.

This can be configured on the DTO:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public record SensorReading(
    String sensorId,
    Double temperatureC
) {}
~~~

Or configured on a shared ObjectMapper/codec. Test the actual configuration in Spring RSocket; never assume every ObjectMapper in every application behaves identically.

Ignoring unknown fields aids forward compatibility, but do not ignore all errors. Required fields, wrong data types, out-of-range values, or malformed payloads must still be validated and rejected appropriately.

## 4. JSON Schema Evolution Rules

JSON is flexible and easy to inspect, yet compatibility rules must be agreed upon between producer and consumer.

### Prefer Adding Optional Fields

This is usually the lowest-risk extension:

~~~json
{
  "sensorId": "sensor-01",
  "temperatureC": 28.4,
  "batteryPercent": 87
}
~~~

New readers must handle old payloads lacking batteryPercent. Old readers must ignore batteryPercent if they do not yet recognize it.

### Do Not Rename Fields Directly

Suppose the old field is temperature and you want to rename it to temperatureC. If the producer switches immediately to the new name, old consumers may fail to find temperature.

A safer path:

1. New consumers accept both temperature and temperatureC.
2. Producer begins sending temperatureC; during transition it may continue sending the old field.
3. Monitor how many clients still rely on the old field.
4. Only stop sending temperature once all supported consumers have migrated.

Jackson can use @JsonAlias to accept old names during reads:

~~~java
public record SensorReading(
    String sensorId,
    @JsonAlias("temperature")
    Double temperatureC
) {}
~~~

@JsonAlias supports alternative names during deserialization; during serialization, the primary property name is still used. If both names must be emitted simultaneously during a transition window, build a deliberate compatibility DTO or mapper and test the output payload.

### Do Not Change Data Types In-Place

For example, changing batteryPercent from integer to string:

~~~json
{
  "batteryPercent": "87%"
}
~~~

Old consumers may be performing numeric comparisons or storing into an integer column. Create a new field such as batteryLevelText, migrate gradually, and keep the old field during the compatibility period.

Similarly, avoid changing:

- Integers to floating-point numbers if consumers rely on precision or parsing type.
- A single value to an array if old readers only handle scalars.
- Timezone-less time strings to timestamps with a different convention.
- Celsius to Fahrenheit without renaming the field or versioning the contract.

### Enums Need an Unknown-Value Branch

An old consumer may receive a new enum value sent by a new producer. For instance, firmwareState adds CALIBRATING. If consumer code assumes only ONLINE and OFFLINE exist, it may fail or branch incorrectly.

Include an UNKNOWN/UNRECOGNIZED state at the application layer and specify how unknown enum values are handled. Never default an unknown state to OFFLINE or another safe state unless business logic explicitly specifies it.

## 5. Protobuf Schema Evolution

Protobuf is well-suited when compact, efficient payloads and explicitly defined schemas are needed. However, compatibility depends on field numbers, wire types, presence, and schema evolution rules.

Initial schema example:

~~~protobuf
syntax = "proto3";

message SensorReading {
  string sensor_id = 1;
  double temperature_c = 2;
}
~~~

New version adding battery and firmware info:

~~~protobuf
syntax = "proto3";

message SensorReading {
  string sensor_id = 1;
  double temperature_c = 2;
  optional int32 battery_percent = 3;
  string firmware_version = 4;
}
~~~

Field numbers 1 and 2 remain unchanged. New fields use previously unused field numbers. Old consumers ignore unknown fields per Protobuf mechanics; new consumers read old payloads and receive default values or absent states depending on field type.

### Rules to Follow

- Never change published field numbers.
- Never reuse field numbers of removed fields.
- Use reserved to mark field numbers and names that must not be reused.
- Avoid type changes that alter wire types or change data semantics.
- Add new fields with new field numbers and design presence/defaults explicitly.
- Verify how consumers handle unknown enum values.
- Never change the meaning or unit of an existing field even if the Protobuf type remains the same.

When deleting a field, keep its number and name in reserved:

~~~protobuf
message SensorReading {
  reserved 3;
  reserved "legacy_voltage";

  string sensor_id = 1;
  double temperature_c = 2;
  optional int32 battery_percent = 4;
}
~~~

Number 3 and name legacy_voltage will not accidentally be reassigned to a new field. Keeping them reserved prevents old data from being misdecoded with a different meaning.

### Presence in proto3

With regular scalars in proto3, default values such as 0, false, or empty string cannot be distinguished from an omitted field. If business logic needs to know whether a field was sent, use optional scalars or a structure with proper presence semantics.

For instance, battery_percent may not yet be supported by a device. With optional int32, generated code can provide presence-check APIs such as hasBatteryPercent() depending on language and generator. The consumer can distinguish an omitted field from the value 0.

For message fields, Protobuf tracks presence by message semantics. For oneof, evaluate the impact of adding or modifying branches since old consumers may not recognize new branches.

### Enums in Protobuf

When adding an enum value, old consumers may receive an enum number not defined in their schema version. Java code generated from Protobuf typically provides an UNRECOGNIZED state for this case. Handle that state explicitly, record telemetry, and pick an appropriate business behavior.

Never change published enum numbers and never reuse deleted numbers. You can use reserved to protect old numbers and names.

## 6. Carrying Contract Versions in RSocket

RSocket has metadata and MIME types to describe how payloads are interpreted. Applications can use them to identify contracts, while distinguishing serialization format from schema version.

Common approaches:

| Approach | Example | Suitable When |
|---|---|---|
| Schema version in envelope | schemaVersion: 2 | Per-payload version control is needed |
| Version in MIME type | application/vnd.example.sensor-reading.v2+json | Payload type and contract should be identified via content type |
| Application metadata | contract-version = 2 | Version info should live in interaction metadata |
| Versioned route | sensor.readings.v2 | Breaking changes require parallel endpoints |

### Envelope Containing schemaVersion

Example JSON payload:

~~~json
{
  "schemaVersion": 2,
  "eventId": "evt-1042",
  "occurredAt": "2026-11-22T10:15:30Z",
  "data": {
    "sensorId": "sensor-01",
    "temperatureC": 28.4,
    "batteryPercent": 87
  }
}
~~~

An envelope tells the consumer the version of the data structure before processing. However, schemaVersion only works when consumers check it and define behavior for each version. Putting this field into JSON without a compatibility policy does not automatically make payloads safer.

If merely adding a compatible optional field, bumping the major version on every payload is not necessarily required. Versions should reflect meaningful contract changes, not application build numbers.

### Using Application Metadata

RSocket payloads can carry dedicated metadata. With composite metadata, applications can define an entry containing contract version, correlation ID, or routing-support information per system conventions.

Specify:

- MIME type of the metadata entry.
- Structure and size limits.
- Supported versions and behavior when metadata is absent.
- Handling for unknown versions.
- Validation rules if metadata affects routing, tenant, or access rights.

Do not put large business data into metadata simply because metadata exists. Data should hold the business payload; metadata should hold small, well-structured control or contextual information.

### When Are Versioned Routes or MIME Types Needed?

If a change prevents old consumers from understanding new data, provide a new contract in parallel:

- sensor.readings.v1 continues serving old clients.
- sensor.readings.v2 serves upgraded clients.

A versioned MIME type can also identify a schema. Whether choosing versioned routes or MIME types, establish support-window policies and retirement dates for old versions. Never let multiple versions linger indefinitely without knowing which clients still use them.

## 7. Safe Rollout Process for Schema Changes

Because producers and consumers can be deployed independently, upgrades should follow expand first, migrate second, contract last.

Suppose we need to add batteryPercent to the sensor.readings stream.

~~~mermaid
flowchart TD
    A["1. Expand consumer: accept old and new payloads"] --> B["2. Deploy new consumer"]
    B --> C["3. Producer starts sending new field"]
    C --> D["4. Monitor clients, parse errors, and missing data"]
    D --> E["5. Stop old field when no consumers need it"]
    E --> F["6. Remove legacy support in an appropriate contract release"]
~~~

### Step 1: Expand the Consumer First

New consumers must handle both old payloads lacking batteryPercent and new payloads containing it. Set explicit business defaults, check validation, and add metrics to track whether the field appears.

### Step 2: Deploy the New Consumer

Deploy consumers capable of reading both data shapes. If the system has multiple instances, ensure all instances serving the stream are compatible before the producer begins sending the new field.

### Step 3: Expand the Producer

The producer starts sending batteryPercent. During the transition window, the producer may keep sending old fields to support un-upgraded consumers. If data originates from legacy devices, a gateway may need to map old payloads to the new contract.

### Step 4: Observe in Production

Monitor:

- Number of clients or client versions still using the old contract.
- Rate of payloads missing the new field.
- Deserialization, validation, and business processing errors.
- Active requests/streams per version.
- Reconnect rates and client errors after upgrade.

Never rely on a single successful deployment to conclude all consumers have migrated.

### Step 5: Deprecate Legacy Support Under Control

Stop sending or reading old fields only after confirming no consumers within the support window need them. For long-lived streams, account for sessions opened prior to deployment. You can wait for old streams to finish, set a maximum session lifetime, or maintain the old contract for an announced grace period.

### Step 6: Remove Legacy Compatibility Code

Once the transition period ends, remove aliases, mappers, or old routes in an explicitly versioned change. Update schema registries or contract documentation if the system uses them.

## 8. Spring RSocket Example with Compatible DTOs

Spring RSocket can receive and return DTOs via methods mapped with @MessageMapping. Codecs and serialization settings decide how payload bytes become Java objects.

Example server receiving SensorReading:

~~~java
@Controller
class SensorController {

    private final SensorService sensorService;

    SensorController(SensorService sensorService) {
        this.sensorService = sensorService;
    }

    @MessageMapping("sensor.reading")
    Mono<ReadingAccepted> accept(SensorReading reading) {
        if (reading.sensorId() == null || reading.sensorId().isBlank()) {
            return Mono.error(new InvalidReadingException("sensorId is required"));
        }

        return sensorService.accept(reading)
            .map(result -> new ReadingAccepted(
                result.eventId(),
                reading.batteryPercent() == null
                    ? "UNKNOWN"
                    : "AVAILABLE"
            ));
    }
}
~~~

The DTO can evolve by adding optional fields:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public record SensorReading(
    String sensorId,
    Double temperatureC,
    Integer batteryPercent,
    String firmwareVersion
) {}
~~~

Old client sends:

~~~json
{
  "sensorId": "sensor-01",
  "temperatureC": 28.4
}
~~~

New client sends:

~~~json
{
  "sensorId": "sensor-01",
  "temperatureC": 28.4,
  "batteryPercent": 87,
  "firmwareVersion": "3.2.1"
}
~~~

The new consumer handles both payloads. An old consumer handles the new payload only if its codec is configured to ignore unknown properties and its business logic does not depend on the new fields.

When using Protobuf, Spring requires the matching codec and both sides must agree on message types/schemas. Changing a Java DTO does not automatically update Protobuf schemas or guarantee field-number compatibility.

## 9. Testing Data Contract Compatibility

Unit tests for the new DTO alone are not enough. You must test producer/consumer combinations that can occur during rollout.

A useful test matrix:

| Input Payload | Old Consumer | New Consumer |
|---|---|---|
| Old-version payload | Must read | Must read and apply defaults |
| Payload with added optional field | Ignore unknown field or handle per config | Read and process new field |
| Payload missing required field | Reject with clear error | Reject with clear error |
| Unknown enum value | Defined fallback behavior | Defined fallback behavior |
| Wrong data type | Reject or translate error cleanly | Reject or translate error cleanly |

### Testing with JSON Fixtures

Save sample payloads of released versions as fixtures. Whenever changing DTOs or codecs, rerun all fixtures to confirm the current consumer can still read old data.

~~~java
@Test
void readsLegacyPayloadWithoutOptionalFields() throws Exception {
    String json = """
        {
          "sensorId": "sensor-01",
          "temperatureC": 28.4
        }
        """;

    SensorReading reading =
        objectMapper.readValue(json, SensorReading.class);

    assertEquals("sensor-01", reading.sensorId());
    assertNull(reading.batteryPercent());
}
~~~

Include the reverse test if the system requires old consumers to read new payloads. Use an ObjectMapper or codec configured identically to the live application to verify unknown-field handling.

### Producer-Consumer Contract Tests

Contract tests verify that producers emit payloads consumers can read and that consumers do not assume optional fields are always present. With multiple independent clients, store contract fixtures and run them in both producer and consumer CI pipelines.

With RSocket, integration tests should cover:

- Connecting with the exact data MIME type and metadata MIME type.
- Calling actual routes with old and new payloads.
- Checking optional fields when absent, null, and populated.
- Checking errors on invalid schemas.
- Checking long-lived streams when producer/consumer run different versions.
- Checking version metadata and behavior when a version is unsupported.

### Protobuf Testing

For Protobuf, check schema diffs before release. Confirm field numbers are not reused, wire types do not change outside allowed compatibility rules, old enum values are preserved, and reserved entries are updated when removing fields. Keep binary fixtures generated from old schemas to test new readers.

## 10. Principles to Align Within the Team

- Prefer additive changes: add optional fields before removing or modifying old ones.
- Define absent, null, and default clearly; never leave each service to interpret them differently.
- Do not change units, timezones, or business meaning in-place.
- Specify how unknown fields and unknown enum values are handled.
- With Protobuf, never reuse published field numbers or enum numbers.
- Use versioned routes or separate contracts for breaking changes.
- Retain payload fixtures for all released versions.
- Monitor clients and streams still using old contracts before retiring support.
- Never use schema version as a substitute for authentication, authorization, or input validation.

A solid data contract must be managed like a public API: with an owner, change rules, version support windows, and compatibility tests. This is especially critical in RSocket because streams can be long-lived and clients may reconnect across many application versions.

## Conclusion

Schema compatibility lets producers and consumers exchange payloads safely while both sides upgrade at different times. Prefer adding optional fields, define the meaning of missing or null fields, allow unknown fields to be handled safely, and avoid changing types or meanings of published fields.

RSocket provides transport, streams, payloads, and metadata; applications are responsible for managing serialization and schema versions. With JSON, establish rules for unknown fields, defaults, and field-renaming transitions. With Protobuf, preserve field numbers, use reserved, and manage presence. When breaking changes occur, deploy new contracts in parallel, test payloads from older versions, and retire legacy support only after confirming all required consumers have migrated.
