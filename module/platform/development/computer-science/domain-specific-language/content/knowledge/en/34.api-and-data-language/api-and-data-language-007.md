# Contract Compatibility

## 1. What is Contract Compatibility?

In a DSL platform, components routinely exchange data and invoke one another through APIs, services, plugins, compiler interfaces, or messages. A **contract** describes what one side provides and what the other side is allowed to expect: data structures, types, processing rules, results, errors, access permissions, and semantics.

**Contract compatibility** is the ability of one version of a component to continue communicating and operating correctly with other components when an API or schema changes.

For example, a DSL compiler provides an API:

~~~java
CompilationResult compile(SourceDocument source);
~~~

A generator plugin uses `CompilationResult` to generate code. If the compiler renames a field, changes a data type, or alters the meaning of diagnostics, the plugin may no longer work even though the compiler still builds successfully.

A contract is not just a method signature. It also encompasses:

- Structure and types of requests/responses.
- Meaning of each field and units of measurement.
- Required, optional, `null`, and default fields.
- Validation and normalization rules.
- Data state, ordering, and consistency.
- Error codes and error-handling behavior.
- Authentication, authorization, and usage limits.
- Idempotency, retries, timeouts, and cancellation.
- Versions and support windows.

A compatible change must be evaluated from the perspective of both producer and consumer. Adding a field may be safe for a consumer that ignores unknown fields, yet cause errors for a consumer using a strict parser. Therefore, there is no simple rule that every additive change is compatible.

## 2. Contracts in API and Data DSLs

A DSL system has many types of contracts.

| Contract type | Content | Example |
|---|---|---|
| Public API contract | Interfaces, methods, types, and behavior | Compiler API |
| Data contract | Schemas, fields, types, and semantics | AST/IR or JSON model |
| Wire contract | Exchange format and protocol | JSON-RPC, HTTP, messages |
| Plugin contract | Capabilities, lifecycle, and extension API | Generator provider |
| Event contract | Event names, payloads, and ordering | DocumentChanged |
| Configuration contract | Keys, types, defaults, and precedence | Project configuration |
| Error contract | Error codes, categories, and recovery | CompilationError |
| Persistence contract | Long-lived stored data structures | Process instance record |

A change in an internal model may have no impact on the contract if hidden behind a stable API. Conversely, changing a single published JSON field can impact many consumers even if only one line of code was modified.

### 2.1 Producers and consumers

- **Producer/provider:** the party producing data or providing the API.
- **Consumer/client:** the party calling the API or reading the data.

~~~text
DSL compiler (provider)
       |
       v
CompilationResult
       |
       v
Code generator plugin (consumer)
~~~

The provider is responsible for maintaining the published contract. The consumer is responsible for using the API according to the contract, without relying on unguaranteed details.

### 2.2 Contract boundaries

A contract boundary can be an in-process method call, a REST/RPC endpoint, JSON-RPC between an editor and a Language Server, messages on a broker, schema files exchanged between a compiler and a build tool, or a plugin API between a framework and extensions. Each boundary has its own versioning and deployment model.

## 3. Contracts Include Both Structure and Semantics

A schema can describe fields, but cannot express every business rule on its own.

~~~json
{
  "orderId": "ORD-100",
  "total": 250000,
  "currency": "VND"
}
~~~

The schema can confirm `orderId` is a string, `total` is a number, and `currency` is a string. Yet the contract must also state whether `total` is pre-tax or post-tax, whether the unit is whole currency units or minor units, whether it can be negative, whether `currency` can change, and which rounding rules apply.

If the producer changes `total` from pre-tax amount to post-tax amount without changing its type, that change can still break the contract.

### 3.1 Structural compatibility

Structural compatibility concerns the shape of data: field names, types, cardinality, required/optional, nullability, enum values, nested objects, and wire encoding.

### 3.2 Semantic compatibility

Semantic compatibility concerns meaning: units and timezones, rounding rules, result ordering, status meanings, error conditions, side effects, and consistency guarantees.

### 3.3 Behavioral compatibility

Behavioral compatibility examines how the API behaves: processing order, latency, retries, concurrency, and whether a request can create duplicate side effects.

An API can preserve its schema intact while changing behavior enough to break consumers.

## 4. Backward, Forward, and Full Compatibility

Three terms are commonly used to describe compatibility when schemas change.

### 4.1 Backward compatibility

A newer version of a consumer can read data produced by an older version of a producer.

~~~text
Old data (v1) ---> New reader (v2)
       compatible
~~~

For example, consumer v2 can still read events emitted by producer v1.

### 4.2 Forward compatibility

An older consumer can read data produced by a newer producer, typically by ignoring unknown fields or values according to defined rules.

~~~text
New data (v2) ---> Old reader (v1)
       compatible
~~~

### 4.3 Full compatibility

Full compatibility requires both directions: newer readers can read older data and older readers can still read newer data.

### 4.4 Compatibility depends on format

The ability to ignore unknown fields depends on the format and parser:

- A JSON consumer can ignore unrecognized properties if written permissively.
- Protobuf has mechanisms to preserve unknown fields in many runtimes, though handling still depends on APIs and versions.
- A YAML parser may accept unknown keys or reject them per schema.
- A strict enum parser may fail upon encountering a new value.

Verify the consumer's actual behavior rather than inferring it solely from the format name.

## 5. Schema Change Matrix

The impact of a change depends on read/write direction and consumer policy.

| Change | New reader reading old data | Old reader reading new data | Notes |
|---|---|---|---|
| Add optional field with default | Usually yes | Usually yes if unknown fields are ignored | Check parser |
| Add required field | Possibly no | Usually no if field is missing | Easily breaks older readers |
| Remove field | New reader may not need field | Possibly no if old reader requires it | Breaking for consumers depending on the field |
| Rename field | No without alias/migration | No if new writer only writes new name | Usually breaking |
| Change field type | Usually no | Usually no | Requires migration or a new field |
| Add enum value | New reader usually reads old values | Old reader may reject new value | Potentially breaking |
| Change semantics | May parse | May parse | Still potentially breaking |
| Relax validation | Usually safe for old inputs | Depends on consumer | May expand data domain |
| Tighten validation | Old data may be rejected | Consumers may produce invalid inputs | High risk |

This table is a general guide. Any concrete system must examine parsers, defaults, validation, and individual consumer behavior.

## 6. Adding Fields to a Data Contract

Adding a field is a common change.

Old version:

~~~json
{
  "id": "ORD-100",
  "status": "PENDING"
}
~~~

New version:

~~~json
{
  "id": "ORD-100",
  "status": "PENDING",
  "source": "mobile"
}
~~~

If older consumers ignore unknown fields, they can continue operating. However, if a consumer uses strict schema validation or deserializes into a model forbidding unknown properties, the request may be rejected.

### 6.1 Optional fields

New fields should be optional initially if older consumers do not yet send them.

~~~json
{
  "type": "object",
  "properties": {
    "source": {
      "type": "string"
    }
  }
}
~~~

### 6.2 Defaults

When a field is missing, consumers can use a default:

~~~java
String source = request.source() == null
    ? "unknown"
    : request.source();
~~~

Defaults need clear semantics. `"unknown"` is not necessarily equivalent to `"web"` or `"legacy"`.

### 6.3 Nullable fields

Optional and nullable are not synonymous:

- Optional: the field may not appear.
- Nullable: the field may appear with value `null`.

A contract may permit one, both, or neither. This must be stated clearly in the schema.

### 6.4 Upgrade phases

A safe rollout sequence:

1. Deploy newer consumers that accept the field as optional.
2. Provider begins sending the field.
3. Consumers update logic to use the field.
4. Only after confirming all necessary consumers have upgraded, consider making the field required.

## 7. Removing or Renaming Fields

Removing a field can prevent consumers from reading data. Renaming is typically equivalent to removing the old name and adding a new name.

Old version:

~~~json
{
  "customerName": "Lan"
}
~~~

New version wants to use:

~~~json
{
  "displayName": "Lan"
}
~~~

### 7.1 Expand-and-contract

The expand-and-contract strategy breaks the change into stages:

~~~text
1. Expand:
   Provider writes both old name and new name.
   Consumer reads new name, falling back to old name.

2. Migrate:
   Consumers switch to the new name.
   Old data is backfilled if needed.

3. Observe:
   Monitor usage of the old name.

4. Contract:
   Stop writing and then remove the old name.
~~~

### 7.2 Dual read

Consumers temporarily read both fields:

~~~java
String name = request.displayName() != null
    ? request.displayName()
    : request.customerName();
~~~

If both exist with differing values, the contract must specify which field wins or treat it as an error.

### 7.3 Dual write

Providers can write both fields during the transition period. Avoid divergence between the two values; ideally derive both from the same data source.

### 7.4 Deprecation

Mark the old field deprecated, announce a removal date, and provide migration guidance. Do not remove a field merely because provider code no longer uses it; external consumers may still depend on it.

## 8. Changing Data Types

Changing a field's type is typically a high-risk change.

~~~json
{
  "amount": "125.50"
}
~~~

changed to:

~~~json
{
  "amount": 125.50
}
~~~

A consumer expecting a string may fail upon receiving a number. A consumer using floating-point may also suffer precision errors if `amount` represents currency.

### 8.1 Creating a new field

A new field such as `amountDecimal` or `amountMinorUnits` can be added while maintaining the old field during the transition period.

### 8.2 Conversion rules

Conversion rules, precision, overflow, and rounding must be defined. Do not coerce types if data loss can occur.

### 8.3 Numeric widening

Changing a 32-bit integer to a 64-bit integer may be safe for some consumers, though not every serializer or database column supports it. Consider wire types and runtimes.

### 8.4 Dates and times

Changing a string date into a timestamp can alter timezone semantics. Explicitly define UTC, offset, local date, and precision.

### 8.5 Units

Changing milliseconds to seconds while keeping the same field name may not trigger parse errors, yet causes business logic errors. Field names or metadata should indicate units.

## 9. Enums and Expanding Value Sets

An enum can be declared:

~~~text
enum OrderStatus {
  PENDING
  PAID
  CANCELLED
}
~~~

The new version adds:

~~~text
enum OrderStatus {
  PENDING
  PAID
  CANCELLED
  REFUNDED
}
~~~

Older consumers might encounter `REFUNDED` without knowing how to handle it.

### 9.1 Unknown enum values

Consumers can keep the raw string or numeric value, map it to `UNKNOWN`, reject the payload, or use a fallback per policy. For business states, fallbacks must never silently map an unknown state into a state that authorizes sensitive actions.

### 9.2 Open enums

Open enums let consumers accept unknown values and retain the original value. This supports forward compatibility, though it requires consumers to have safe default handling.

### 9.3 Closed enums

Closed enums only accept a known set of values. This gives tight validation, but adding an enum value typically requires upgrading consumers first.

### 9.4 Numeric enums

If the wire format uses numbers, never reuse a removed numeric value for a different meaning. Old values may still exist in stored data or replayed messages.

## 10. Schema Evolution in JSON, Protobuf, and Avro

Each format has its own rules.

### 10.1 JSON

JSON is flexible because objects can carry new fields. However, compatibility depends on the parser:

- Consumers ignoring unknown fields are generally easier to keep compatible.
- Consumers with strict validation may reject new fields.
- Optional fields and defaults must be handled at the application/schema layer.
- Changing JSON value types can break consumers.

JSON Schema can describe `required`, `properties`, `enum`, numeric constraints, and `additionalProperties`. The `additionalProperties` setting controls how the schema handles undeclared fields.

### 10.2 Protocol Buffers

Protobuf uses field numbers and wire types. When modifying a schema:

- Do not change field numbers already in use.
- Do not reuse deleted field numbers.
- Use `reserved` for removed field numbers or names.
- Adding new fields is generally safe if given new field numbers.
- Exercise caution when changing wire types or semantics.
- Do not change a field's meaning simply because wire encoding still parses.

~~~proto
message Order {
  string id = 1;
  string status = 2;
  reserved 3;
  string source = 4;
}
~~~

### 10.3 Avro

Avro schema resolution can use writer and reader schemas. Defaults in the reader schema play a critical role when reading data written with an older schema.

When removing a field, readers can skip unneeded fields; when adding a field to a reader, defaults help read older data. Verify the actual resolution rules of the schema and version in use.

### 10.4 Do not transfer rules across formats

A change that is safe in Protobuf is not necessarily safe in JSON Schema or Avro. Use a compatibility checker matching the exact serialization format and system policy.

## 11. Compatibility of API Methods

An API contract consists of both signatures and behavior.

~~~java
CompilationResult compile(SourceDocument source);
~~~

A new API wants to add options:

~~~java
CompilationResult compile(
    SourceDocument source,
    CompilationOptions options
);
~~~

If the old method is removed immediately, already-compiled consumers may fail to run.

### 11.1 Overloads

A new overload can be added while keeping the old method:

~~~java
CompilationResult compile(SourceDocument source) {
    return compile(source, CompilationOptions.defaults());
}
~~~

### 11.2 Default methods

In Java interfaces, default methods can add behavior without forcing every existing implementation to implement them immediately. However, method conflicts and semantics must be considered.

### 11.3 Constructor compatibility

Adding a new constructor usually has less impact than removing an old one. For public classes, constructor signatures are part of the API.

### 11.4 Return types

Changing a return type can break source or binary compatibility. A migration option is adding a new method with a different name and deprecating the old method.

### 11.5 Checked exceptions

Adding a checked exception to a method can force consumers to modify code. Changing exception types or error codes can also break recovery logic.

### 11.6 Behavioral contracts

If `compile` previously returned diagnostics in source order and a new version returns them by severity, consumers relying on the old ordering can break even though the signature did not change.

## 12. Wire Protocols and API Compatibility

When DSL tools communicate over HTTP, JSON-RPC, or message brokers, contracts must cover protocol details.

### 12.1 Requests and responses

Describe methods, fields, types, required/optional, responses, and errors.

### 12.2 HTTP status and error bodies

Consumers may branch on HTTP status codes or error codes. Changing `404` to `200` with an error object can break clients.

### 12.3 JSON-RPC methods

Renaming methods, request parameters, or notification semantics can make an editor and Language Server incompatible.

### 12.4 Headers and metadata

Headers such as version, content type, correlation ID, and idempotency key can be part of the contract.

### 12.5 Pagination

Switching from offset pagination to cursor pagination can affect clients. Define stable ordering, cursor expiration, and behavior when data changes.

### 12.6 Ordering

If the contract does not guarantee ordering, consumers should not rely on the current order. If ordering matters, specify sort keys and tie-breakers.

### 12.7 Rate limits

Changing rate limits or quotas can be a behavioral compatibility issue. APIs should return limit information and `retry-after` per contract.

## 13. Error Contracts

Consumers need to know which errors can occur and how to react.

~~~json
{
  "code": "SCHEMA_VALIDATION_FAILED",
  "message": "Field orderId is required",
  "details": [
    {
      "path": "orderId",
      "reason": "missing"
    }
  ]
}
~~~

### 13.1 Stable error codes

Consumers should rely on stable error codes rather than parsing human-readable message text.

### 13.2 Error categories

Errors can be categorized into validation errors, authentication/authorization errors, not found, conflict, rate limited, timeout, transient service error, and internal error.

### 13.3 Adding error codes

Adding a new code can break older consumers if they use exhaustive switches or reject unrecognized codes. Provide an `UNKNOWN`/default branch or a versioning policy.

### 13.4 Changing error semantics

If the same code is used but its trigger conditions change, consumers may retry improperly or ignore an error that needs handling. Keep code meanings stable.

### 13.5 Do not expose internals

Error contracts should not expose stack traces, secrets, internal queries, or sensitive information.

## 14. API Compatibility in DSL Compilers and Language Servers

DSL tooling APIs have specific consumers:

| Provider | Consumer | Key contract |
|---|---|---|
| Lexer | Parser | Token kind, text, source range |
| Parser | Semantic analyzer | AST nodes, parent/child, diagnostics |
| Semantic model | Generator | Types, symbols, source mappings |
| Compiler API | Build tool | Options, results, exit status |
| Language Server | Editor client | LSP methods, capabilities, errors |
| Plugin host | Extension | Interfaces, lifecycle, capabilities |
| Runtime | Workflow task | Input/output, state, retries |

### 14.1 AST compatibility

If the AST is public, changing node classes, fields, or visitor methods can break plugins. A facade or stable model API can hide internal structures.

### 14.2 Source ranges

Changing offset units from UTF-16 code units to Unicode code points can break editor highlighting even though field types remain integers. Units and encodings are part of contract semantics.

### 14.3 Diagnostics

Consumers may depend on severity, codes, ranges, and related information. Changing codes or severity meanings can break integrations.

### 14.4 LSP capabilities

Servers should only use capabilities advertised by the client. Adding a new method does not mean every client supports that method.

### 14.5 Plugin APIs

Plugins need to know the API version, lifecycle, and thread-safety contract. Changing internal class loaders or context scopes can affect extensions even when public interfaces stay unchanged.

## 15. Semantic Versioning and API Versioning

Semantic Versioning (SemVer) is a common convention:

~~~text
MAJOR.MINOR.PATCH
  2  .  4  .  1
~~~

- **MAJOR:** incompatible changes.
- **MINOR:** backward-compatible feature additions.
- **PATCH:** backward-compatible bug fixes within the existing contract.

SemVer is only useful if the project clearly defines its public API and enforces the rules accurately.

### 15.1 Public API surface

Not every class in an artifact is necessarily a public contract. Mark which packages, modules, or interfaces are officially supported.

### 15.2 API version vs. product version

A product version may change due to UI, performance, or tooling. An API version changes only according to the contract's compatibility policy. These two numbers do not have to match.

### 15.3 Version in URL

REST APIs can use:

~~~text
/api/v1/orders
/api/v2/orders
~~~

### 15.4 Version in header or media type

Some APIs select versions via headers or media types. Define fallback behavior if a client does not send a version.

### 15.5 Schema version

Payloads or persisted data can carry a dedicated `schemaVersion` so readers select the right migration or deserializer.

### 15.6 Capability-based versioning

Capability negotiation lets consumers discover which features a provider supports rather than comparing version numbers alone.

## 16. Deprecation and Removal Policies

When an API needs replacement, do not delete it immediately.

A typical lifecycle includes:

1. Introduce the new API.
2. Keep the old API working.
3. Mark the old API deprecated.
4. Provide a migration guide.
5. Monitor usage of the old API.
6. Announce the target removal version or date.
7. Remove in a major release or at the announced time.

### 16.1 Deprecation metadata

~~~java
@Deprecated(since = "3.2", forRemoval = true)
public Result compileLegacy(Source source) {
    return compile(source, Options.defaults());
}
~~~

Annotations help compilers emit warnings, but do not replace migration documentation.

### 16.2 Sunset policy

For API services, a sunset date, traffic cutoff date, and endpoint migration instructions can be published.

### 16.3 Usage telemetry

Track which consumers call deprecated APIs, while respecting privacy and avoiding unnecessary data collection.

### 16.4 Consumers unable to upgrade

Some external consumers have long deployment cycles. Consider adapters, compatibility endpoints, or appropriate support windows.

## 17. Data and API Migration

When a contract changes, existing data may need conversion.

### 17.1 Read-time migration

Readers transform old data when reading it. Advantage: no need to rewrite everything immediately; disadvantage: compatibility logic persists long-term in the runtime.

### 17.2 Write-time migration

Writers write in the new schema, optionally dual-writing during transition. Ensure both data forms remain consistent.

### 17.3 Offline migration

Run a job to convert all data before deploying new consumers. Requires backups, checkpoints, validation, and resumability.

### 17.4 Expand-contract

Expand the schema first, migrate producers/consumers, observe, and only then remove old fields.

### 17.5 Migrations must be versioned

Migrations should specify source version, target version, transformation logic, invalid-data handling, and idempotency on re-runs.

### 17.6 Do not lose unknown data

If an older reader reads and re-writes a payload containing new fields, it may drop fields it does not understand. In read-modify-write pipelines, preserve unknown fields or avoid overwriting the whole object.

## 18. Contract Testing

Contract tests verify that providers and consumers agree on the contract.

### 18.1 Provider contract tests

Verify that the provider accepts valid requests, rejects invalid requests per the error contract, returns the right fields and types, preserves semantics/status codes, and enforces authentication/authorization.

### 18.2 Consumer contract tests

The consumer specifies the behaviors it actually needs from the provider. Tests can use a mock server or contract artifacts to verify assumptions.

### 18.3 Consumer-driven contract testing

Consumers publish expectations. Providers run those expectations in their pipeline to confirm changes do not break registered consumers.

### 18.4 Schema compatibility checks

Compare a new schema against an old schema using the format's or registry's compatibility checker. Choose the appropriate backward, forward, or full policy.

### 18.5 Golden fixtures

Store representative requests/responses or serialized payloads to verify newer readers still parse previously released data.

### 18.6 Integration tests

Run real providers and consumers at supported versions instead of testing only in isolation.

### 18.7 Test semantics

Schema checkers do not catch all semantic changes. Test units, rounding, ordering, state transitions, error handling, and side effects.

## 19. Compatibility Matrices and Version Management

A product may have multiple provider and consumer versions coexisting.

| Provider | Consumer | Result |
|---|---|---|
| API v1 | Client v1 | Supported |
| API v2 | Client v1 | Supported via compatibility layer |
| API v2 | Client v2 | Native |
| API v3 | Client v1 | Unsupported |
| API v3 | Client v2 | Requires policy check |

### 19.1 Published matrix

State clearly which versions are supported and for how long. Do not force consumers into trial-and-error.

### 19.2 N-1 or N-2 support

Some systems support the current version plus one or two prior versions. Policies should reflect operational capacity and consumer lifecycles.

### 19.3 Compatibility layers

Adapters can translate old requests to new APIs or translate new responses back to old formats.

### 19.4 Maintenance cost

Every compatibility path increases code, testing, and support burden. Set retirement deadlines and track metrics to know when it can end.

## 20. Safe Rollout of Contract Changes

API changes should be rolled out in an order that minimizes risk.

~~~text
Prepare:
  Deploy consumer that accepts old + new contract

Expand:
  Deploy provider that supports both forms

Migrate:
  Move traffic and stored data to new form

Observe:
  Check errors and legacy usage

Contract:
  Remove old form after support window
~~~

### 20.1 Consumer-first rollout

When a provider begins sending a new field, consumers must be able to handle or safely ignore it. Hence, deploy compatible consumers first.

### 20.2 Provider dual support

Providers can temporarily accept both old and new requests. If responses also change, negotiate version or content type.

### 20.3 Canary

Roll out to a small group of consumers, monitoring parse errors, validation errors, and behavior before expanding.

### 20.4 Rollback

Rolling back an application does not automatically roll back migrated schemas or data. Ensure the previous version can still read current data state during the rollback window.

### 20.5 Feature flags

Feature flags can toggle new behavior per consumer or tenant. Record flag states because they affect semantics.

## 21. Contracts in Plugin and Extension APIs

A plugin API is a contract between a framework host and extensions.

The contract should specify public interfaces and types, plugin ID/API version, provided/required capabilities, initialize/activate/dispose lifecycles, thread safety, cancellation and timeouts, error isolation, configuration schemas, and access permissions.

### 21.1 Binary compatibility

In Java, changing method signatures, constructors, visibility, or superclasses can prevent already-compiled plugins from running.

### 21.2 Class loading

Plugins may use different dependency versions. Class-loading strategies and package ownership must be published.

### 21.3 Capability negotiation

The host can advertise capabilities such as `semantic-model-v2` or `cancellation-support`. Plugins check capabilities before using features.

### 21.4 Lifecycle compatibility

If the host changes when `dispose` is called or begins running callbacks in parallel, plugins can fail even when method signatures remain unchanged. Lifecycle is part of the behavioral contract.

## 22. Contracts in Events and Messages

Events are data emitted for consumers to process independently.

~~~json
{
  "eventId": "evt-123",
  "eventType": "OrderSubmitted",
  "schemaVersion": 2,
  "occurredAt": "2026-11-15T03:00:00Z",
  "aggregateId": "ORD-100",
  "aggregateVersion": 7,
  "payload": {
    "orderId": "ORD-100"
  }
}
~~~

### 22.1 Event names

Event names should describe an event that has occurred, not a command requesting an action.

### 22.2 Immutable events

Published events are generally treated as historical data. Do not alter the meaning of old payloads after consumers have processed them.

### 22.3 Schema evolution

Consumers must handle new fields and new event versions per policy. For major semantic changes, a new event type can be emitted.

### 22.4 Ordering and delivery

Contracts must state guarantees regarding ordering, at-least-once or at-most-once delivery, deduplication, and replay.

### 22.5 Event replay

Consumers may re-receive old events when rebuilding projections. Handlers must know whether replay is allowed to produce side effects.

## 23. Contracts for Configuration and Persisted Data

Configuration and stored data live longer than a single request.

### 23.1 Configuration schemas

Adding a required key can prevent old project configs from loading. Provide defaults, migrations, or an optional transition phase.

### 23.2 Persisted process state

Process instances may exist for days or months. When the engine upgrades, old state must be readable or migrated.

### 23.3 Database schemas

Changing columns, constraints, or indexes must coordinate with running application versions. Expand-contract is also useful for database migrations.

### 23.4 Serialized AST or IR

If AST/IR is cached or saved to files, its schema needs a version. Do not assume caches written by an earlier compiler version are always readable.

### 23.5 Cache compatibility

Cache keys must include compiler, schema, plugin, and configuration versions that affect results. Otherwise, stale data may be served under new semantics.

## 24. Compatibility and Security

Preserving compatibility does not mean preserving dangerous behavior.

### 24.1 Security fixes

A security fix may reject inputs previously accepted. This is a behavioral change, yet may be necessary.

### 24.2 Strict validation

Tightening validation can invalidate old data. Assess risk and provide diagnostics/migrations.

### 24.3 Authentication changes

Changing token formats or requiring new scopes affects consumers. Support a transition period and notify before revoking old mechanisms.

### 24.4 Authorization

Permission changes can cause previously succeeding requests to be rejected. Distinguish intentional breaking changes from regressions.

### 24.5 Do not keep backdoors for compatibility

Do not maintain weak authentication mechanisms solely to support unmanaged legacy clients. Use sunset plans and secure migrations.

## 25. Common Mistakes

### Checking only method signatures

APIs still compile, yet semantics, ordering, or error behavior have changed.

**How to fix:** treat contracts as covering structure, behavior, and semantics.

### Removing a field as soon as the provider stops using it

External consumers may still depend on the field.

**How to fix:** deprecate, dual-read/dual-write, monitor, and remove after a deadline.

### Adding an enum value without preparing consumers

Consumers using exhaustive switches may fail.

**How to fix:** handle unknown values or upgrade consumers first.

### Changing units while keeping the field name

Payloads parse, yet calculations are wrong.

**How to fix:** introduce a new field, unit metadata, and a migration.

### Assuming JSON is always forward-compatible

Strict schemas or deserializers may reject unknown fields.

**How to fix:** test each consumer's parser and unknown-field policy.

### Not versioning persisted data

Newer engines may misread old process state or caches.

**How to fix:** schema versions, reader compatibility, and migrations.

### Not checking real consumers

The provider team does not know which consumers use older APIs.

**How to fix:** consumer inventories, contract tests, and usage telemetry.

### Rolling back the application while forgetting data

Older versions cannot read migrated schemas.

**How to fix:** design rollouts so older readers remain able to read during the rollback window.

### Maintaining compatibility indefinitely

Adapters and legacy branches increase maintenance costs and bug surface area.

**How to fix:** publish support windows, monitor usage, and remove on schedule.

## 26. Workflow for Changing a Contract

When a DSL API or data schema must change:

1. **Identify the contract:** API, schema, event, plugin, configuration, or persisted state.
2. **Inventory consumers:** services, plugins, editors, build tools, and versions in use.
3. **Describe the change:** fields, types, semantics, behavior, or errors.
4. **Analyze compatibility direction:** backward, forward, or full.
5. **Check impact:** parsers, generated code, databases, caches, and event replay.
6. **Select strategy:** optional fields, aliases, overloads, adapters, versioned endpoints, or migrations.
7. **Update consumers:** accept old and new forms before the provider switches.
8. **Update provider:** dual support or publish the new contract.
9. **Test:** schema checkers, provider/consumer contracts, golden fixtures, and integration.
10. **Canary rollout:** monitor error rates and legacy usage.
11. **Migrate data:** backfill or read-time migration as needed.
12. **Deprecate:** announce and monitor remaining consumers using the legacy form.
13. **Contract:** remove the legacy form after the support window.
14. **Document versions:** update documentation, compatibility matrix, and migration guides.

## 27. Comprehensive Example: Changing CompilationResult

Suppose compiler v1 returns:

~~~json
{
  "success": true,
  "errors": [],
  "generatedFiles": [
    "build/Policy.java"
  ]
}
~~~

Consumers include an IDE plugin, a CLI, and a build service.

### 27.1 Change requirement

The compiler wants to add warnings, diagnostics with source ranges, and artifact metadata:

~~~json
{
  "success": true,
  "errors": [],
  "warnings": [],
  "diagnostics": [],
  "artifacts": [
    {
      "path": "build/Policy.java",
      "kind": "JAVA_SOURCE"
    }
  ]
}
~~~

### 27.2 Expand

The provider adds `warnings`, `diagnostics`, and `artifacts` as optional fields. During transition, it continues returning `generatedFiles` so older consumers keep working.

Newer consumers are deployed to read `artifacts` and fall back to `generatedFiles` if needed.

### 27.3 Migrate

The IDE plugin, CLI, and build service switch to `artifacts` one by one. Contract tests run against both old and new payloads.

### 27.4 Observe

The provider monitors consumer versions and traffic hitting the legacy compatibility path. As long as consumers still use `generatedFiles`, the field is not removed.

### 27.5 Contract

After the published support window, the provider can remove `generatedFiles` in a new major API version. Older consumers must upgrade or use a compatibility adapter.

### 27.6 Semantic compatibility

During the change, ensure `success` retains the same meaning, `errors` are not lost, diagnostic ordering is deterministic, and artifact paths follow clear relative/absolute rules. Simply adding fields is insufficient to prove compatibility.

## 28. Self-Review Questions

1. What do API and data contracts include beyond method signatures?
2. Distinguish producer/provider and consumer/client.
3. How do structural, semantic, and behavioral compatibility differ?
4. Which directions do backward, forward, and full compatibility describe?
5. Why can adding a field still break a consumer?
6. How do optional, nullable, and default differ?
7. How does expand-and-contract assist with renaming fields?
8. Why does changing a data type usually require a new field or migration?
9. How should consumers handle unknown enum values?
10. How do schema evolution rules differ among JSON, Protobuf, and Avro?
11. How can overloads and default methods help maintain Java APIs?
12. Why are stable error codes more important than human-readable message text?
13. How do SemVer, API versions, and schema versions differ?
14. What information does a deprecation window require?
15. What do consumer-driven contract tests verify?
16. Why do schema checkers fail to catch every semantic change?
17. How do consumer-first rollouts and provider dual support reduce risk?
18. Why must persisted process state and caches be versioned?
19. How can a security fix introduce breaking behavior?
20. What steps must be completed before removing a deprecated field?

Contract compatibility allows DSL components to evolve independently while continuing to communicate accurately. When contracts describe both structure and semantics, changes are classified by compatibility direction, consumers are upgraded methodically, and data is versioned, systems can evolve without disrupting active integrations.
