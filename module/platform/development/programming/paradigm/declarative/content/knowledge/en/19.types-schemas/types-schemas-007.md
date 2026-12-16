# Closed Schemas, Open Schemas, and Handling Unknown Properties

A schema describes the structure and validity rules of data. However, when a JSON object contains a property undeclared in the current schema version, the system needs an explicit policy: reject the data, accept and preserve the property, ignore it, or collect it into a controlled extension area.

This is the distinction between a **closed schema** and an **open schema**. A closed schema accepts only the known set of properties specified in the contract. An open schema allows an object to contain extra properties beyond those declared. Neither choice is universally right for every system: command APIs may need strict validation to catch typos; event consumers may need to tolerate new fields added by producers; internal configs usually must reject unknown keys to avoid typos silently altering behavior.

An important point: **validation and data processing are two separate steps**. JSON Schema can conclude a property is disallowed, yet JSON Schema itself does not delete properties from an object. Whether a parser keeps, drops, or transforms data depends on the library and application policy.

## 1. What is an unknown property?

Suppose an API accepts a user object under this contract:

~~~json
{
  "id": "U-42",
  "name": "An",
  "email": "an@example.test"
}
~~~

The current schema version knows three properties: `id`, `name`, and `email`. A client additionally sends:

~~~json
{
  "id": "U-42",
  "name": "An",
  "email": "an@example.test",
  "preferredLanguage": "vi"
}
~~~

Because the schema has not defined `preferredLanguage`, it is an **unknown property relative to that schema version**. It is not necessarily invalid data across the whole system. Perhaps the producer upgraded before the consumer; a client sent a custom extension; or the sender misspelled a field name.

A property may be unknown because:

- The schema and producer are on different versions.
- The client sent an extension the server does not yet support.
- Data arrived from an external source with a broader structure.
- A property name was misspelled, e.g., `emali` instead of `email`.
- The system is rolling out incrementally and services do not upgrade simultaneously.

Therefore, deciding how to handle unknown properties depends on data kind, communication boundaries, compatibility policy, and risk level.

## 2. Closed schemas and open schemas

### Closed schema

A closed schema defines the exact set of accepted properties. Any property outside that set makes the instance invalid.

JSON Schema example:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "id": { "type": "string" },
    "name": { "type": "string" },
    "email": { "type": "string", "format": "email" }
  },
  "required": ["id", "name"],
  "additionalProperties": false
}
~~~

An object with `id` and `name` is valid. An object with an extra `preferredLanguage` is rejected because the schema does not declare it. `additionalProperties: false` only closes the set of allowed properties; it does not make `id` or `name` required—requiredness is still governed by `required`.

In this example, `format: email` describes email formatting. Under JSON Schema 2020-12, `format` defaults to an annotation; to make validators reject malformed values, enable format assertion or configure the validator accordingly.

Closed schemas fit when:

- Input is a command or request with business side effects.
- A misspelled field could cause the system to ignore user intent.
- Configuration needs to catch mistyped keys.
- The contract requires an explicit allow-list of properties.
- Data carries risks of mass assignment or unauthorized writes.

### Open schema

An open schema permits unlisted properties. In JSON Schema, omitting `additionalProperties` allows properties not matched by `properties` or `patternProperties` by default.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "id": { "type": "string" },
    "name": { "type": "string" }
  },
  "required": ["id", "name"],
  "additionalProperties": true
}
~~~

With this schema, an object with `id`, `name`, and `preferredLanguage` remains valid. `additionalProperties: true` allows extra properties with any value in the JSON data model.

Open schemas fit when:

- Consumers must accept new fields added by producers.
- Objects contain metadata or extension regions.
- Intermediaries forward data without understanding every field.
- Data structure varies by plugin or tenant.

An open schema does not mean every piece of data is safe or meaningful. Applications must still decide whether to store, display, forward, or ignore those properties.

## 3. Closed-world vs. open-world assumption

These two approaches reflect two different assumptions:

| Assumption | Interpretation | Behavior on unknown properties |
|---|---|---|
| Closed-world | The contract exhaustively lists what is allowed. | Reject or require a schema upgrade. |
| Open-world | The contract describes what is currently known; data may contain more. | Accept according to extension policy. |

Closed-world catches mistakes early and keeps data predictable. Open-world lets components evolve independently and reduces lockstep upgrade dependencies across consumers.

Do not apply a single assumption across every layer. A public API may permit extensions in a dedicated namespace while closing fields governing permissions or payments. An event consumer may ignore unknown fields while strictly checking fields controlling monetary amounts or transaction state.

## 4. JSON Schema: additionalProperties

`additionalProperties` specifies how to handle properties not matched by `properties` or `patternProperties` within the same schema object.

Three common uses:

| Declaration | Meaning |
|---|---|
| Omit `additionalProperties` | Additional properties are allowed by default. |
| `additionalProperties: true` | Allows additional properties with no extra value schema. |
| `additionalProperties: false` | Forbids additional properties. |
| `additionalProperties: { ...schema... }` | Allows additional properties whose values satisfy the specified schema. |

Example allowing extra properties while requiring all values to be strings:

~~~json
{
  "type": "object",
  "properties": {
    "id": { "type": "string" }
  },
  "required": ["id"],
  "additionalProperties": {
    "type": "string",
    "maxLength": 100
  }
}
~~~

The following object is valid:

~~~json
{
  "id": "U-42",
  "nickname": "An",
  "region": "south"
}
~~~

An object with an extra property holding a number or object is invalid:

~~~json
{
  "id": "U-42",
  "retryCount": 3
}
~~~

`additionalProperties` is not just an on/off flag. It can define a type contract for the open portion of an object.

## 5. Important limitation of additionalProperties with composition

`additionalProperties` inspects only properties recognized by `properties` and `patternProperties` in **the same schema object**. It does not automatically aggregate property lists declared in sibling subschemas via `allOf`.

A common surprise:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "allOf": [
    {
      "type": "object",
      "properties": {
        "id": { "type": "string" }
      },
      "required": ["id"],
      "additionalProperties": false
    },
    {
      "type": "object",
      "properties": {
        "priority": { "type": "integer" }
      }
    }
  ]
}
~~~

Many expect this schema to accept both `id` and `priority`. Yet the first subschema does not know `priority` was declared in the second; it treats `priority` as an additional property and rejects it.

In JSON Schema 2019-09 and 2020-12, `unevaluatedProperties` can close an object after component schemas have evaluated properties:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "allOf": [
    {
      "$ref": "#/$defs/base"
    },
    {
      "type": "object",
      "properties": {
        "priority": { "type": "integer" }
      }
    }
  ],
  "unevaluatedProperties": false,
  "$defs": {
    "base": {
      "type": "object",
      "properties": {
        "id": { "type": "string" }
      },
      "required": ["id"]
    }
  }
}
~~~

Here, `id` is evaluated by `base` and `priority` by the second subschema. `unevaluatedProperties: false` rejects any properties left unevaluated after applying the relevant subschemas.

Select the right JSON Schema dialect via `$schema` and ensure your validator supports it. `unevaluatedProperties` does not exist in older drafts like `draft-07`.

## 6. patternProperties: opening by naming rule

Sometimes an object should allow extra properties only within a specific namespace. `patternProperties` maps regular expressions to value schemas.

For example, allow properties starting with `x-` and require string values:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "id": { "type": "string" }
  },
  "patternProperties": {
    "^x-": {
      "type": "string",
      "maxLength": 200
    }
  },
  "additionalProperties": false
}
~~~

The following object is valid:

~~~json
{
  "id": "U-42",
  "x-source": "mobile",
  "x-campaign": "spring"
}
~~~

A property named `debugMode` matches neither `properties` nor `patternProperties` and is rejected.

Note that regexes in `patternProperties` are not automatically anchored at start and end. To match an `x-` prefix, use `^x-`. To match an entire key pattern, use both `^` and `$`.

A property can match multiple `patternProperties`; in that case, all matching schemas apply. Design patterns to avoid unintended overlaps or test overlapping cases explicitly.

## 7. propertyNames checks property keys

`patternProperties` validates both property names via regex and property values via the attached schema. `propertyNames` validates only the property names themselves.

For example, every extra property name must start with `ext-`:

~~~json
{
  "type": "object",
  "propertyNames": {
    "pattern": "^(id|name|ext-[a-z0-9-]+)$"
  },
  "properties": {
    "id": { "type": "string" },
    "name": { "type": "string" }
  },
  "additionalProperties": {
    "type": "string"
  }
}
~~~

Here:

- `propertyNames` validates key names.
- `properties` describes the types of `id` and `name`.
- `additionalProperties` describes the value type of other properties.

`ext-source` is accepted if its value is a string. `debug` or `ext-` is rejected by the name pattern. Checking names and checking values are two distinct rule layers.

## 8. Designing a controlled extension region

A balanced approach closes the main structure while opening a dedicated extension field:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "id": { "type": "string" },
    "name": { "type": "string" },
    "extensions": {
      "type": "object",
      "additionalProperties": {
        "type": "string",
        "maxLength": 200
      }
    }
  },
  "required": ["id", "name"],
  "additionalProperties": false
}
~~~

The main object forbids arbitrary top-level fields. Yet `extensions` is an open map where every value must be a bounded-length string.

For example:

~~~json
{
  "id": "U-42",
  "name": "An",
  "extensions": {
    "crm.segment": "gold",
    "mobile.source": "android"
  }
}
~~~

This avoids turning the entire object into an arbitrary property bag. Applications can enforce namespaces, cap extension counts, control write permissions, and choose separate storage for this region.

If extensions vary by kind, use nested objects per namespace or per-extension-type schemas. Avoid allowing arbitrary JSON values unless truly needed.

Closed/open rules apply per object schema. Closing a parent object does not automatically close nested objects; if a nested object also needs strict validation, its schema must declare `additionalProperties: false` or an equivalent policy.

## 9. Validation does not automatically strip unknown properties

JSON Schema is a language for describing and validating instances. A standard validator returns valid/invalid or an error list; it is not responsible for mutating input objects.

For instance, a schema with `additionalProperties: false` reports an instance containing `debugMode` as invalid. It does not strip `debugMode` and return a sanitized object.

Distinguish:

| Stage | Responsibility |
|---|---|
| Parsing | Convert JSON text into a data structure. |
| Validation | Check whether structure satisfies the schema. |
| Binding/deserialization | Convert data structure into typed objects. |
| Normalization | Standardize values, names, or representations per rules. |
| Projection/filtering | Select fields to retain or drop other fields. |
| Persistence | Save accepted data according to the storage model. |

To drop unknown properties, the application must filter explicitly or use parser/binder features. Never assume adding `additionalProperties: false` automatically sanitizes objects.

## 10. Four common policies for unknown properties

### Reject

The validator reports an error and the request is not processed.

Suited for:

- Command APIs.
- Operational configurations.
- Payloads affecting permissions, money, or state.
- Contracts needing early typo detection.

Pros: errors surface clearly at the boundary. Cons: older consumers can break when producers add new fields.

### Accept and preserve

The parser or model stores unknown properties in a map or JSON tree so they can be forwarded or persisted.

Suited for:

- Intermediary gateways.
- Event envelopes.
- Metadata extensions.
- Plugin systems.
- Services storing and forwarding payloads.

Pros: no unrecognized data is lost. Cons: unknown data can penetrate deep into the system unless namespace, size, type, and permissions are bounded.

### Accept and ignore/drop

The parser accepts the payload without populating unknown properties into business objects.

Suited for:

- Consumers needing only a subset of an event.
- Clients compatible with new fields without using them.
- Systems reading broad data while projecting into a small internal model.

Pros: reduces coupling to producers. Cons: information is lost if re-serialized or forwarded.

### Collect in an extension area

The application gathers unknown or custom fields into a dedicated area such as `extensions` or `metadata`. This sits between rejecting everything and leaving the entire object open.

Suited when extensibility is needed while restricting where custom fields live. Dedicated schemas can govern extension names, value types, counts, and sizes.

## 11. Jackson: reject, ignore, or collect in Java

JSON Schema determines whether an instance satisfies the schema. When binding JSON into Java objects, Jackson applies its own policy for properties without matching fields/setters.

### Ignore unknown properties

Can be configured on a class:

~~~java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public class UserRequest {
    public String id;
    public String name;
}
~~~

Or configured on `ObjectMapper` via `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES = false`. Global settings affect many types, so weigh scope and trust boundaries carefully.

### Keep unknown properties in a map

~~~java
import com.fasterxml.jackson.annotation.JsonAnyGetter;
import com.fasterxml.jackson.annotation.JsonAnySetter;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.LinkedHashMap;
import java.util.Map;

public class ExtensibleUser {
    @JsonProperty
    private String id;

    @JsonProperty
    private String name;

    private final Map<String, Object> extensions =
        new LinkedHashMap<>();

    @JsonAnySetter
    public void addExtension(String key, Object value) {
        extensions.put(key, value);
    }

    @JsonAnyGetter
    public Map<String, Object> extensions() {
        return extensions;
    }
}
~~~

`@JsonAnySetter` captures properties unmapped to explicit fields. `@JsonAnyGetter` emits that map back when serializing. This example uses `Object` for illustration; to preserve exact JSON structures, use `JsonNode` and bound types/depth/size per contract.

### Reject unknown properties

Keep `FAIL_ON_UNKNOWN_PROPERTIES` enabled without an any-setter. When the binder encounters an unmapped property, it fails per Jackson configuration.

Do not confuse Jackson's `ignoreUnknown` with JSON Schema's `additionalProperties: true`. One is a library binding policy; the other is a schema validation rule. Applications can validate with JSON Schema before binding with Jackson, and both policies must align.

## 12. Allow-lists and mass assignment

A key risk when accepting unknown fields is **mass assignment**: binding an external payload directly onto a domain entity or object holding sensitive attributes.

For example, a client is only allowed to edit `displayName`:

~~~json
{
  "displayName": "An"
}
~~~

If the endpoint binds the payload directly to a `User` entity that also has `role`, `accountStatus`, or `isAdmin`, a client could try sending those fields:

~~~json
{
  "displayName": "An",
  "isAdmin": true,
  "accountStatus": "ACTIVE"
}
~~~

If the binder allows setting sensitive fields, the sender can modify data beyond their granted permissions.

Mitigations:

- Use separate request DTOs with an allow-list of updatable fields.
- Never bind requests directly onto domain entities.
- Validate both field names and values at boundaries.
- Enforce per-operation authorization rather than relying on payload field presence.
- Use closed schemas for commands with sensitive effects.
- If extensions are needed, isolate them in a dedicated namespace and never map them onto control fields.

An open schema does not by itself create a vulnerability, yet accepting and mapping unknown properties without an explicit policy can.

## 13. Compatibility when producers add fields

Suppose a producer releases a new version adding an optional property:

~~~json
{
  "eventId": "E-100",
  "orderId": "O-100",
  "priority": "HIGH"
}
~~~

An old consumer with a closed schema will reject the new event. An old consumer with an open schema can accept the event and ignore `priority`. A consumer with an extension region can preserve `priority` for forwarding.

This is why event schemas often need a different compatibility policy than command schemas:

- Commands usually express specific intent and should catch invalid fields.
- Events represent past facts; consumers may care about only a subset and must tolerate new fields.
- Configurations often need strict mode so typos are never silently ignored.
- Gateways or event relays may need preserve mode to avoid dropping producer data.

### Adding optional fields

Adding an optional field is usually low-risk for permissive consumers. Yet for closed consumers, it can break validation. Thus, additive changes are only truly compatible if consumers' unknown-field policy permits them.

### Adding required fields

Producers starting to require a new field can break old consumers that do not send it. This usually breaks backward compatibility. Plan sensible defaults, new versions, or phased rollouts.

### Removing or renaming fields

Old consumers may still depend on old fields. Changes should go through deprecation: add the new field, emit both in parallel when needed, upgrade consumers, measure usage of the old field, and only then remove it.

## 14. Schema evolution via expand and contract

A safe rollout process typically follows these steps:

1. **Expand:** add the new field in a way old consumers tolerate, typically optional or with a default.
2. **Deploy consumers:** update consumers to understand the new field while still reading old data.
3. **Deploy producers:** begin emitting the new field once consumers are ready.
4. **Migrate:** backfill legacy data or update producers so the new field is always present if needed.
5. **Observe:** monitor validation errors, old/new field ratios, and un-upgraded consumers.
6. **Contract:** remove the old field only after no consumers depend on it.

Do not turn on strict closed schemas on all consumers before establishing a rollout strategy for new fields. Conversely, do not leave every field unboundedly open merely to avoid deployment failures; that hides producer bugs and weakens contracts.

## 15. Unknown fields across other schema formats

JSON Schema is not the only format with unknown-field policies. Other ecosystems take different approaches:

| Ecosystem | Common handling | Notes |
|---|---|---|
| JSON Schema | `additionalProperties`, `patternProperties`, `unevaluatedProperties` | Governs validation; does not mutate instances. |
| Jackson | reject, ignore, or any-setter | Deserialization/serialization policy. |
| Protocol Buffers | Unknown fields can be retained as unknown fields when parsing binary messages | Translating through JSON or intermediate objects can drop them; verify actual paths. |
| Avro | Reader schemas can ignore writer fields they do not declare; new reader fields need defaults if missing in old writers | Schema resolution depends on writer and reader schemas. |

The common thread is that schema evolution requires a producer-consumer contract, while specific semantics differ. Do not assume JSON Schema behavior applies to Avro, Protobuf, or Jackson.

### Protocol Buffers

Protobuf uses field numbers in its wire format. Older parsers encountering unknown field numbers can retain them as unknown fields on binary messages, enabling round-tripping across certain parse/serialize paths without losing new fields. However, converting messages through JSON, DTOs, or mappings aware only of known fields can drop unknown data. Test your actual serialization pipeline.

### Avro

Avro resolves schema evolution via writer schemas and reader schemas. Fields present in the writer schema but absent from the reader schema are typically ignored by the reader. Fields present in the reader schema but absent from the writer schema require defaults on the reader schema to resolve. Thus, compatibility depends on read direction and default rules—not just open vs. closed schema settings.

## 16. Unknown fields in operational configuration

Configuration typically requires a different policy than events. For example:

~~~yaml
server:
  port: 8080
  shutdown: graceful
~~~

If an operator makes a typo:

~~~yaml
server:
  porrt: 8080
~~~

A permissive binder may ignore `porrt`, leaving the application running with a default value without alerting the operator. For config affecting security, timeouts, rate limits, or routing, this is a dangerous failure mode.

Recommendations:

- Enable unknown-key checks on critical configuration where frameworks support it.
- Emit warnings or errors pointing to the exact location.
- Use dedicated extension namespaces for plugins or vendors.
- Validate configuration in CI before deployment.
- Never print secrets or full sensitive values in error reports.

Some systems must allow plugin extensions. You can close the core configuration while opening a `pluginOptions` map where each plugin brings its own schema.

## 17. Resource limits when permitting open objects

Accepting unknown fields does not mean accepting unbounded payloads. An open object can contain:

- Massive numbers of properties.
- Extremely long property names.
- Huge strings or numbers.
- Deeply nested objects.
- Arrays with vast element counts.
- Nested structures causing high CPU and memory usage during parse or validation.

Open schemas must be paired with limits at parsers, gateways, and applications:

- Limit total request body size.
- Limit property counts per object.
- Limit nesting depth.
- Limit key and value lengths.
- Limit array element counts.
- Limit total parsing and validation time.
- Limit the number of stored extensions.

Standard JSON Schema includes keywords like `maxProperties`, `maxLength`, and `maxItems`. There is no universal standard keyword named `maxDepth` for nesting depth; depth limits usually need to be enforced at the parser or ingestion layer.

Never accept arbitrary objects and persist them verbatim into a database without quotas or retention policies.

## 18. Designing errors for unknown properties

When rejecting unknown fields, errors should help the sender fix the mistake:

~~~json
{
  "code": "UNKNOWN_PROPERTY",
  "path": "/porrt",
  "message": "Property 'porrt' is not supported. Did you mean 'port'?"
}
~~~

Good errors should include:

- A stable error code for client handling.
- JSON Pointer or path to the property.
- The offending property name.
- Schema/version information if needed.
- A close-match suggestion if safely determinable.

Do not echo the entire payload in error responses or logs. Property names may be user-controlled and could contain sensitive content or log-injection characters. Escape and bound lengths when displaying them.

If the policy is ignore or preserve, the system can still emit metrics on unknown properties to track version skew. Avoid logging raw unknown values verbatim if payloads may contain sensitive data.

## 19. Testing open and closed schemas

Testing should not cover only a single valid instance. Check boundaries and evolution scenarios.

| Case | Closed schema | Open schema | Schema with extension region |
|---|---|---|---|
| Declared field, valid type | Accept | Accept | Accept |
| Declared field, wrong type | Reject | Reject | Reject |
| Unknown top-level field | Reject | Accept per policy | Reject |
| Valid extension in dedicated area | Depends on schema | Accept if open | Accept |
| Wrongly typed extension | Reject if schema exists | Constrained only if extra schema specifies | Reject |
| Misspelled field name | Reject | May be accepted | Rejected at top level |

Test groups to include:

- Unknown fields at top level.
- Unknown fields in nested objects.
- Fields matching and failing `patternProperties`.
- A property matching multiple `patternProperties`.
- Schemas combining `allOf`, `anyOf`, `oneOf`, and `unevaluatedProperties`.
- New fields added by producers before consumers upgrade.
- Parsers ignoring, preserving, or rejecting per configuration.
- Re-serializing data containing unknown fields to check for data loss.
- Oversized, overly deep, or extension-heavy payloads.
- Misspelled configuration keys producing accurate diagnostics.

### Producer-consumer contract tests

Save representative payloads for each producer version and validate them against the schemas/consumers of all supported versions. These tests catch compatibility-breaking changes before deployment.

For events, verify old consumers read new events with added fields. For commands, verify out-of-contract fields are rejected. For gateways, verify unknown fields are forwarded intact when required.

## 20. Choosing a policy by data kind

| Data kind | Typically appropriate policy | Rationale |
|---|---|---|
| State-mutating command API | Closed schema | Catch typos and disallowed fields. |
| Event consumer | Controlled open or ignore unknown fields | Let producers evolve independently. |
| Payload-forwarding gateway | Preserve | Avoid losing information the gateway does not understand. |
| Operational configuration | Closed or strict warning/error | Catch mistyped keys. |
| Plugin metadata | Schema-constrained extension region | Enable extensibility while bounding namespaces. |
| Analytics/telemetry data | Bounded open | Schemas evolve, yet quotas and data controls are needed. |
| Payment/authorization commands | Closed with allow-list | Reduce mass assignment risk. |

These are baseline guidelines, not absolute rules. Final decisions depend on compatibility needs, data ownership, sensitivity, and expected behavior on unknown fields.

## 21. Process for designing schemas with unknown properties

1. **Identify the data boundary:** is this a command, event, config, metadata, or intermediate payload?
2. **Identify consumers:** who validates, deserializes, stores, and forwards it?
3. **Choose the assumption:** closed-world, open-world, or single open namespace?
4. **Declare known fields:** types, requiredness, defaults, and constraints.
5. **Define the unknown policy:** reject, preserve, ignore, or collect.
6. **If open, bound the open part:** `additionalProperties` schema, `patternProperties`, `propertyNames`, or an extension object.
7. **If using composition:** understand `additionalProperties` scoping and consider `unevaluatedProperties` in appropriate dialects.
8. **Separate validation from transformation:** decide where parsers/binders filter or keep data.
9. **Evaluate security:** mass assignment, authorization, sensitive data, size, and nesting depth.
10. **Plan schema evolution:** add, deprecate, migrate, and remove fields via rollout phases.
11. **Test producer-consumer pairs:** old/new payloads, unknown fields, serialization round trips, and error cases.
12. **Observe:** monitor unknown fields, schema errors, and consumer version skew without exposing sensitive payloads.

## Key takeaways

Closed schemas reject out-of-contract properties; open schemas allow unknown properties under a chosen policy. In JSON Schema, `additionalProperties` applies within the scope of the current schema object, `patternProperties` opens by naming rules, `propertyNames` validates key names, and `unevaluatedProperties` closes objects after component schemas evaluate properties. Validation does not strip data on its own: reject, preserve, ignore, and collect are distinct parser or application processing policies. Choose policies by data kind, protect commands and configs with allow-lists where needed, extend events in a controlled way, and test compatibility across producer and consumer versions.
