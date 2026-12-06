# Backward and Forward Compatibility in Communication

In a running system, components are rarely updated at the same time. An API server may already be on a new version while a user's mobile app still runs an old version; a producer may emit new events while a consumer is still processing an old backlog; a service may be rolled out in batches of replicas, causing two versions to coexist for minutes or hours. If protocol changes lack compatibility, incremental deployment can cause requests to fail, messages to become unreadable, or data to be misinterpreted.

**Backward compatibility** and **forward compatibility** describe the ability of different versions to continue communicating when an API, message, or schema contract changes. It is important to state clearly whether this is evaluated from the perspective of the client, server, producer, or consumer, because the same change can be compatible in one direction while incompatible in the other.

## 1. Distinguishing the Two Compatibility Directions

In inter-component communication, the following interpretations can be used:

- **Backward compatibility:** the new version of a provider still supports old clients or consumers. For example, a new API server still accepts requests matching the contract sent by an older mobile app.
- **Forward compatibility:** an old consumer can still process data or responses created by a newer version. For example, an old consumer ignores a new field in an event that the producer recently added.

With schema serialization, terminology is often framed around data reading capability: a new schema being able to read data written under an old schema is backward compatibility; an old schema being able to read data written under a new schema is forward compatibility. A system supporting both directions is commonly called full compatibility within the rules of the format or registry in use.

| Perspective | Question | Example |
|---|---|---|
| Backward compatibility | Does the new provider continue serving old callers? | The new server still supports old endpoints and request fields |
| Forward compatibility | Can the old consumer process new data? | The old consumer ignores an unfamiliar new event field |
| Full compatibility | Can both versions read each other's data according to defined rules? | Both old and new schemas can read data from the other side |

Terminology may vary across API design, schema registries, and platform documentation. When writing a compatibility policy, state the read/write or client/server direction explicitly rather than simply writing the word `compatible`.

## 2. Why Is Compatibility Needed During Deployment?

A distributed system frequently has multiple versions coexisting because:

- Rolling updates replace replicas in batches; requests may land on either old or new servers.
- Mobile apps, desktop apps, and partner integrations are not updated simultaneously with the backend.
- Producers and consumers are deployed by different pipelines or teams.
- Queues can hold messages created days earlier.
- Periodic jobs or low-activity consumers may only run after a new version has been released.
- Clients, proxies, or CDNs may cache old schemas, metadata, and configurations.

If a new server suddenly requires a field that old clients do not send, old requests may be rejected. If a new producer emits an enum value that an old consumer does not understand, the consumer may crash or send the message to a dead-letter queue. If a new server changes the meaning of a field while keeping the same name and type, communication remains syntactically valid, but business results may be wrong.

Compatibility enables components to upgrade independently in a controlled order. It also creates a transition window for testing, observing, and rolling back without forcing the entire system to stop at once.

## 3. Compatibility Across Multiple Layers of a Communication Contract

A contract is more than an endpoint name or JSON structure. At least the following layers must be considered:

1. **Transport:** Are HTTP, gRPC, TCP, TLS, WebSocket, or message protocols still compatible?
2. **Endpoints and routing:** Are hostnames, paths, ports, methods, service names, and routes kept stable?
3. **Data structure:** Have fields, data types, cardinality, encoding, or schema versions changed?
4. **Semantics:** Do values still share the same meaning, units of measurement, time zones, states, and business rules?
5. **Behavior:** Have status codes, retry behavior, ordering, idempotency, timeouts, or side effects changed?
6. **Security:** Are authentication, authorization, token claims, certificates, and TLS requirements still suitable for old clients?
7. **Operations:** Have rate limits, pagination, quotas, payload sizes, or message retention times changed?

A change can preserve the exact JSON schema and still break consumers if it changes the meaning of `amount` from VND to cents (or minor units). Similarly, adding a field looks minor yet can break generated clients if the client treats any unknown field as an error.

## 4. Generally Compatible and Incompatible Changes in REST/JSON APIs

For JSON APIs, additive changes are usually easier to keep compatible than deletions or semantic changes. However, compatibility still depends on how clients parse responses and how the server validates requests.

| Change | Common level of compatibility | Conditions and notes |
|---|---|---|
| Adding an optional response field | Usually forward compatible | Old clients must ignore unknown fields |
| Adding a new endpoint | Usually backward compatible | Without altering existing endpoint behavior or shared routes |
| Adding an optional query parameter | Usually backward compatible | Old/new servers must have clear default rules |
| Adding an enum value | Potentially breaking | Code-generated clients may reject unknown enums or lack a default branch |
| Adding a required request field | Usually not backward compatible | Old clients omitting the new field will be rejected |
| Removing or renaming a field | Incompatible if consumers still use it | Requires a deprecation and transition period |
| Changing a data type | Usually incompatible | For example, string to number or integer to object |
| Changing a field's meaning | Semantically breaking | Syntax may stay valid while data is misinterpreted |
| Changing status codes or error format | Potentially breaking | Clients may rely on old error codes and structures |
| Tightening validation or length limits | Potentially breaking | Previously valid old requests may be rejected |

For example, adding an optional `deliveryNote` to a response is usually safe if old clients ignore unfamiliar fields. However, adding a required `deliveryNote` to an order creation request will break un-updated clients. A change considered additive in the schema is not necessarily safe if consumer code fails to follow the principle of ignoring unknown fields.

## 5. Designing Fields to Support Change

When designing a JSON schema or API contract, prepare for future expansion:

- Add new fields as optional before requiring consumers to send values.
- Set clear, meaningful defaults for consumers when a field is absent.
- Distinguish between a missing field, `null`, an empty string, and a default value if business logic treats them differently.
- Do not change the type or unit of an existing field in place.
- Do not reuse an old field name for a new meaning.
- Consumers should ignore unknown fields when the contract permits.
- For enums, include a handler branch for unknown values or an appropriate `UNKNOWN` state.
- Preserve pagination, sorting, filtering, and error response rules unless there is a versioning plan.

Example old response:

```json
{
  "orderId": "ORD-1042",
  "status": "CONFIRMED",
  "total": 250000
}
```

New response adding a field:

```json
{
  "orderId": "ORD-1042",
  "status": "CONFIRMED",
  "total": 250000,
  "currency": "VND"
}
```

Old clients can keep working if they ignore `currency` and already understand the unit of `total` per the old contract. If `total` previously had no clear unit, merely adding `currency` may not be enough to guarantee semantic compatibility; defaults and how legacy data is interpreted must be specified.

## 6. Enums, Unknown Values, and Future States

Enums are often treated as fixed value sets, yet in distributed systems, a producer may emit a new value before all consumers are updated.

For example, `OrderStatus` currently has `PENDING`, `CONFIRMED`, and `CANCELLED`. The new version adds `ON_HOLD`. An old consumer might:

- Reject parsing and cause the message to fail.
- Map the unfamiliar value to `null`, causing a failure in a later step.
- Fall into a `default` branch and mishandle it as `CANCELLED`.
- Retain the unknown value and skip state-dependent actions if designed to support it.

Consumers should have an explicit strategy for unknown values. Do not map any unfamiliar value into another meaningful business state, as doing so can corrupt data. If a consumer cannot process it safely, record a controlled error, quarantine the message, and alert rather than crashing the entire worker.

For APIs, documentation should note that clients may encounter new enum values. For Protobuf, enums should have an appropriate zero/`UNSPECIFIED` value, and consumers must handle unknown numeric values according to their language/runtime. For auto-generated code, verify how the library represents unknown values.

## 7. Compatibility in Protobuf and gRPC

Protocol Buffers uses field numbers to encode data. When modifying a message schema, field numbers are part of the wire-format contract and must be managed carefully.

Key principles:

- You can add new fields with previously unused field numbers; old code typically ignores new fields if the runtime handles unknown fields in the standard way.
- Do not change the field number of an already-released field.
- Do not reuse deleted field numbers or names; use `reserved` to prevent accidental reuse.
- Avoid wire-incompatible type changes; some types share a wire type yet still alter semantics or parsing.
- When deleting a field, mark the used number and name as `reserved` in the schema.
- Adding enum values requires checking old consumers and how the runtime handles unknown values.
- Changing RPC methods, packages, or service names must be evaluated as a separate contract change.

Protobuf example:

```protobuf
message Order {
  string order_id = 1;
  string status = 2;
  int64 total_minor = 3;
  string currency = 4;

  reserved 5;
  reserved "legacy_note";
}
```

The `currency` field is added with number 4. If field 5 is later removed, the schema should keep number 5 in `reserved` instead of reusing it for a different field. Reserving field numbers prevents serialized data from being misinterpreted when different schema versions coexist.

gRPC also carries contracts for services/methods, deadlines, metadata, status codes, and streaming. Adding an RPC method generally has little impact on old clients if the new server still serves the old method. Deleting a method or modifying a message incompatibly can cause old clients to fail when calling the new server.

## 8. Schema Compatibility in Event and Message Systems

In an event-driven architecture, producers and consumers have independent lifecycles. Messages can remain in a queue longer than the duration of a rollout, so new consumers must understand old messages and new producers must account for old consumers.

Several principles:

- Add optional fields rather than immediately adding required fields.
- Keep the meaning and type of already-released fields unchanged.
- Do not remove or rename fields while consumers still use them.
- Include schema version or event type version in metadata when format differentiation is needed.
- Consumers must tolerate unknown fields if the format allows.
- Producers should not emit new enum values before consumers support them or have a fallback mechanism.
- Inspect old backlogs, dead-letter queues, and replay capabilities before concluding the transition.
- Use idempotency and deduplication when consumers have side effects.

Example old event:

```json
{
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "orderId": "ORD-1042",
  "customerId": "CUS-88"
}
```

The new event can add an optional `sourceChannel` field:

```json
{
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "orderId": "ORD-1042",
  "customerId": "CUS-88",
  "sourceChannel": "MOBILE"
}
```

If an old consumer ignores unknown fields, it can still process the new event. However, if `sourceChannel` changes fee calculations or authorization rules, the old consumer may execute the wrong business logic despite parsing successfully. Syntactic compatibility must go hand in hand with semantic compatibility.

## 9. Schema Registry Compatibility Modes

A schema registry can check a new schema before a producer uses it. Some registries support modes such as `BACKWARD`, `FORWARD`, and `FULL`:

| Mode | Typically verified capability | Deployment implication |
|---|---|---|
| BACKWARD | New consumer/schema can read data written with the previous schema | Consumers can be upgraded before producers while old data remains |
| FORWARD | Old consumer/schema can read data written with the new schema | New producers can emit data that old consumers still read |
| FULL | Both backward and forward directions | Useful when multiple producer/consumer versions coexist |
| NONE | No automatic compatibility checks applied | Higher risk; requires separate review and testing processes |

Naming and verification details can differ by registry, serializer, and transitive modes. Some modes compare the new schema against only the latest version; transitive modes check against multiple prior versions. Read the exact rules of the registry in use, especially when queues can store data from multiple older versions.

A registry only enforces the schema rules it understands. It cannot automatically detect every semantic change, such as `amount` changing units or `status=ON_HOLD` being treated by a consumer as cancelled. Contract tests and business-logic tests remain necessary.

## 10. Deployment Order of Producers and Consumers

When modifying a schema, the deployment order must ensure every active component understands the data another component may emit.

A common workflow when adding an optional field:

1. Update consumers to understand the new field while still processing old messages.
2. Deploy the new consumers and confirm the old backlog is still processed.
3. Update producers to emit the new field.
4. Monitor the rate of new messages, parse errors, dead-letter queues, and business outcomes.
5. Stop supporting old data only after all producers/consumers have migrated and the old backlog has drained or can be handled separately.

For API requests, you can deploy a new server supporting both old and new fields before updating clients to send the new field. Once clients have migrated, the new server can mark the old field deprecated and remove it in a later release per versioning policy.

Not every change follows the consumer-before-producer order. If a change can only be read by new consumers and old producers do not emit it, you may need to deploy producers first or use an adapter step. Determine the specific compatibility direction and build a matrix of versions that can coexist.

## 11. Deprecation and Retiring Old Contracts

Deprecation is the period announcing that an endpoint, field, or message format will no longer be supported in the future. Deprecation is not the same as removal; it gives consumers time to migrate.

A good deprecation process should:

- Identify the exact endpoint, field, enum value, or schema version being retired.
- Publish the replacement version and migration guide.
- Announce the planned end-of-support date and any extension policy.
- Collect telemetry to know which consumers still use the old contract.
- Provide tests or a staging environment for consumers.
- Stop emitting old data first, then remove read support if the communication model requires it.
- Keep logs and documentation of the end-of-support date.

For public APIs, servers can use headers or documentation to communicate deprecation/sunset according to published policy. For internal messages, you can use a schema registry, consumer inventory, and metrics broken down by schema version. Do not remove a field solely because the core development team has migrated; infrequent batch jobs, reports, or partner integrations may still depend on it.

## 12. API and Schema Versioning

Versioning expresses incompatible changes, though it does not replace designing compatible changes when possible.

Common approaches:

- **URI versioning:** `/v1/orders`, `/v2/orders`. Easy to observe and route, though it can create multiple routes to maintain.
- **Header/media type versioning:** the client specifies the version via headers or content negotiation. URLs remain more stable, though tooling and logs must clearly surface the version.
- **Schema/event version:** message metadata contains `eventVersion` or subject/schema version. Useful when producers and consumers release independently.
- **Package/protocol version:** the version of an SDK, Protobuf package, or contract artifact managed alongside the pipeline.

Create a new major version when a change cannot preserve compatibility within the published contract. Safe additive changes can usually stay within the same major version. Define a clear versioning policy so clients know the support duration, upgrade path, and how servers handle multiple concurrent versions.

Do not bump the version for every minor change if the contract remains compatible, as doing so increases maintenance overhead. Conversely, do not hide a breaking change under the same version just because the endpoint or message name has not changed.

## 13. Contract Testing and Automated Compatibility Checks

Contract tests verify that a provider and a consumer share the same understanding of a specific contract. They help catch breaking changes before deployment.

Useful types of checks:

- **Provider contract test:** confirms a new server still satisfies the requests and responses clients depend on.
- **Consumer-driven contract test:** the consumer describes the portion of the contract it needs; the provider runs tests to ensure it still meets those expectations.
- **Schema compatibility check:** the registry or CI checks the new schema against backward/forward/full policies.
- **Serialization round-trip:** tests serialization/deserialization across different library or schema versions.
- **Golden payload test:** stores representative payloads from previous versions and verifies the new consumer still handles them properly.
- **Compatibility matrix test:** runs old/new producer-consumer combinations that can coexist during rollout.
- **Semantic test:** verifies that units, states, defaults, ordering, and business outcomes have not changed unintentionally.

Contract tests do not need to test the entire system on every build. Focus on critical contracts, consumers with independent lifecycles, and potentially breaking changes. Test outputs should pinpoint which consumers are affected and which fields or behaviors are no longer compatible.

## 14. Example: Adding a New Status to an API and Event

Suppose an ordering system currently has the statuses `PENDING`, `CONFIRMED`, and `CANCELLED`. The new version needs to add `ON_HOLD` when an order is awaiting verification.

If the producer starts emitting `ON_HOLD` before old consumers are updated, old consumers may mishandle or reject the message. A safe plan includes:

1. Inventory all consumers: API clients, workers, reporting, notification services, and partner integrations.
2. Update consumers to handle unknown values safely; if business processing is not possible, record a pending/unknown status rather than inferring `CANCELLED`.
3. Deploy the new consumers and verify against old payloads.
4. Update the API server/producer to be capable of emitting `ON_HOLD`, without enabling the flow that generates this status yet.
5. Run contract tests and test with payloads containing the new value.
6. Enable the feature for a small cohort while monitoring parse errors, dead-letter queues, and business outcomes.
7. Update remaining clients and API documentation.
8. Remove the old fallback only after confirming all consumers support it and backlogs have been processed.

If an old consumer cannot be made compatible, a new event version or separate route/topic may be needed. In that case, define which consumers receive which version and how backlogs transition, avoiding emitting both forms simultaneously without deduplication.

## 15. Checklist for Reviewing a Communication Change

Before releasing an API, schema, or message change, confirm:

- [ ] Identified the producer, consumer, client, server, and owner of each contract.
- [ ] Explicitly stated whether backward compatibility, forward compatibility, or both are required.
- [ ] Checked added/removed/renamed fields, data types, nullability, defaults, and enums.
- [ ] Evaluated changes to semantics, units of measurement, status codes, error formats, and retry behavior.
- [ ] Can old consumers read the new data properly?
- [ ] Can new consumers read old data and old backlogs?
- [ ] Determined producer/consumer deployment order and coexisting version combinations.
- [ ] Ran appropriate schema compatibility checks, contract tests, and payload regression tests.
- [ ] Defined the deprecation period and how to measure consumers still using the old contract.
- [ ] Put a versioning plan in place if the change cannot remain compatible.
- [ ] Monitored parse errors, unknown enums, dead-letter queues, latency, and business outcomes after rollout.
- [ ] Defined safe criteria for retiring support for the old contract.

## 16. Common Mistakes

- **Assuming adding a field is always safe:** code-generated clients or strict-parser consumers may reject unknown fields.
- **Adding a required request field immediately:** old clients not sending the field will fail.
- **Adding an enum value without checking consumers:** default branches may crash or misinterpret the state.
- **Changing meaning while keeping the field name:** data is syntactically valid but semantically wrong.
- **Deploying producers before consumers:** new messages arrive at old consumers and are rejected or mishandled.
- **Testing the new schema only with new data:** overlooking backlogs and payloads created by old versions.
- **Removing fields after the primary client migrates:** low-activity consumers or partners may still depend on them.
- **Reusing Protobuf field numbers:** old wire data may be decoded into a different field.
- **Treating a schema registry as sufficient:** registries do not catch every semantic or runtime behavioral change.
- **Creating a new version without a support policy:** clients do not know when or how to migrate.

Backward and forward compatibility enable components to communicate while multiple versions coexist. Define compatibility direction by read/write roles, preserve old contracts during the transition period, test both old and new payloads, and only retire contracts once remaining consumers are known. When a change cannot remain compatible, clear versioning, migration, and rollout ordering prevent independent upgrades from turning into cascading outages.
