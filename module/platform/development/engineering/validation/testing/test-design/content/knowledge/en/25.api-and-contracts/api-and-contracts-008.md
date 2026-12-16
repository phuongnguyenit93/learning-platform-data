# Compatibility When Producers and Consumers Run Different Versions

In a distributed system, producers and consumers are typically released independently. A producer might be an API server, an event-emitting service, or a data-writing component; a consumer might be a web app, mobile app, event-consuming service, or background job. When both sides are not upgraded simultaneously, they exchange data while running different versions.

This is routine in real deployments: servers update before clients, older mobile apps remain on user devices, queues hold events emitted by previous versions, or multiple services roll out in waves. A change valid in a new version can still break an older consumer if schemas, data types, field meanings, or protocol behavior change incompatibly.

**Version compatibility** is the ability of different producer and consumer versions to continue exchanging and processing data per committed contracts. Testing must identify which version combinations must work, what data is exchanged, how new or missing fields are handled, and which rollout sequences are safe.

This lesson focuses on designing tests when producers and consumers run different versions. The emphasis is on building compatibility matrices, identifying breaking vs. compatible contract changes, verifying schemas and semantics, controlling phased rollouts, and confirming supported versions continue communicating accurately during transitions.

## Learning Objectives

After this lesson, learners will be able to:

- Explain why producers and consumers can run different versions.
- Clearly distinguish backward compatibility and forward compatibility by direction.
- Build test matrices between producer and consumer versions.
- Identify compatible changes versus contract-breaking changes.
- Verify schemas, optional fields, default values, enums, and data types.
- Design contract tests across multiple supported versions.
- Test old data read by new consumers and new data processed by old consumers.
- Plan expand-contract phased rollouts.
- Test APIs, events, messages, and persisted data across versions.
- Manage deprecation, support windows, and compatibility evidence.

## 1. How Can Producers and Consumers Run Different Versions?

Producers create or supply data. Consumers receive, read, or use that data. A contract may be an HTTP API, message/event schema, interchange file, database table, or internal protocol.

Examples:

- API server version 3 serving mobile app version 1.
- Order service emitting `OrderCreated` version 2 while Reporting service still handles payload version 1.
- New worker reading legacy messages still sitting in a queue.
- New consumer deployed ahead of the new producer.
- A third-party client updating more slowly than the API provider.

### 1.1. Why Can't Both Sides Upgrade Together?

Common reasons include:

- Rolling deployments update instances sequentially rather than all at once.
- Canary or blue-green deployments run multiple versions simultaneously.
- Mobile apps cannot force every user to upgrade immediately.
- External services are managed by other teams or organizations.
- Queues, logs, or event stores retain data longer than a single release cycle.
- Scheduled batch jobs may not have restarted yet.
- Rollbacks can revert a producer or consumer to a prior version.

Therefore, any release can encounter mixed version combinations concurrently. Tests running only new producer with new consumer miss version-skew risks.

### 1.2. The Contract Is the Compatibility Boundary

The contract defines what the producer provides and what the consumer may rely on:

- Field names, types, formats, and meanings.
- Required, optional, nullable fields, and default values.
- Supported enum values or status codes.
- Validation rules, limits, and units.
- Representations for datetimes, money, and identifiers.
- Error structures and error codes.
- Ordering, repeatability, idempotency, and side effects.
- Pagination, filtering, sorting, and schema versioning rules.

Two versions can both use valid JSON and still be incompatible if a field's meaning or consumer-relied assumption changes.

## 2. Backward Compatibility and Forward Compatibility

The terms backward compatibility and forward compatibility are sometimes used from the perspective of the producer, consumer, or protocol. To avoid confusion, always state which version produces the data and which version reads it.

This lesson uses the following convention:

- **New producer -> old consumer:** the new producer still emits data that old consumers can process. This is typically the producer's backward compatibility requirement.
- **Old producer -> new consumer:** the new consumer still handles data produced by old producers. This is typically the consumer's forward compatibility requirement (or backward-reading compatibility).

### 2.1. Basic Version Matrix

Suppose producer has P1 and P2; consumer has C1 and C2:

| Producer | Consumer | Scenario | Question to verify |
|---|---|---|---|
| P1 | C1 | Old generation pair | Is baseline behavior correct? |
| P2 | C1 | New producer, old consumer | Can C1 read data produced by P2? |
| P1 | C2 | Old producer, new consumer | Can C2 handle data missing new fields? |
| P2 | C2 | New generation pair | Does the new contract work properly? |

The two cross combinations P2-C1 and P1-C2 are where version-skew defects typically surface. Never test only P1-C1 and P2-C2.

### 2.2. Compatibility Is More Than Successful Parsing

A consumer can parse a payload cleanly and still process business logic wrongly. Examples:

- `amount` remains a number yet changes units from VND to thousands of VND.
- `status` remains a string yet `CANCELLED` gets interpreted as `COMPLETED`.
- `createdAt` remains a string yet shifts from UTC to local time without an offset.
- New producer sends an enum value that the old consumer maps by default to a success state.

Therefore, verify syntax, schema, and business semantics alike.

### 2.3. Source, Binary, and Data Compatibility

In certain ecosystems, additional concepts apply:

- **Source compatibility:** consumer code compiles against a new library version.
- **Binary compatibility:** compiled programs still link and run with the new library on supported platforms.
- **Wire/data compatibility:** data on the wire or in messages can still be decoded and understood by the other version.
- **Behavioral compatibility:** outcomes and side effects continue honoring the behaviors consumers depend on.

A change can be schema-compatible yet behaviorally breaking. For example, an API still returns HTTP 200 and matching JSON types while altering result sort order or pagination rules.

## 3. Identifying Compatible Changes vs. Breaking Changes

There is no rule saying "adding a field is always safe" or "renaming a field is just a refactor." Impact depends on schemas, parsers, unknown-field policies, and how consumers use the data.

### 3.1. Typically Compatible Changes

The following changes are often compatible when contracts and implementations meet proper conditions:

- Adding an optional field to a response or event while old consumers ignore unknown fields.
- Adding a new endpoint without altering old endpoints.
- Adding optional metadata values.
- Adding capabilities old consumers do not need to use.
- Relaxing limits in ways that do not alter committed behavior.

However, strict parsers may reject new fields; schemas may forbid additional properties; or consumers may use exhaustive switches on enums. Verify actual behavior.

### 3.2. Typically Contract-Breaking Changes

| Change | Risk to consumer |
|---|---|
| Removing a field in use | Consumer cannot find required data |
| Renaming a field | Parser or binding fails to map it |
| Changing data type | Deserialization fails or coerces wrongly |
| Turning optional field into required | Old producer does not send the new field |
| Changing field unit or meaning | Consumer computes wrong values even if parsing succeeds |
| Removing an enum value | Legacy handling branches may break |
| Adding enum without consumer unknown handling | Consumer crashes or hits dangerous fallback |
| Changing nested structure | Old data paths no longer exist |
| Changing datetime format | Wrong instants, timezones, or precision |
| Changing error codes or retry semantics | Consumer handles failures wrongly or duplicates side effects |
| Changing ordering or pagination semantics | Consumer misses or duplicates data |

### 3.3. Optional Fields and Default Values

When adding a new field, determine:

- Do old consumers ignore unknown fields?
- Do new consumers handle old payloads lacking the field?
- If absent, what is the default value?
- Does `null` differ from omitting the field?
- Can producers send the field empty?
- Does the schema allow unknown fields?

Do not pick defaults intuitively. For example, omitting `isPaid` does not necessarily mean `false`; it may signify undetermined data.

### 3.4. New Enums and States

Adding an enum value might not break JSON parsing, yet can break old consumers lacking a default branch. Worse, an old consumer might map unknown values to a high-privilege or completed state.

Compatible design should specify:

- How old consumers handle unknown values.
- Whether raw values are preserved for logging or forwarding.
- Whether fallbacks are safe and create no side effects.
- Whether new values require a versioned endpoint or distinct event type.

Only behavior specified in the contract counts as correct.

## 4. Schema Example: `OrderCreated` Event

Suppose a producer emits JSON events to Inventory and Reporting services.

### 4.1. Version 1 Payload

~~~json
{
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "orderId": "ORD-1001",
  "amount": 250000,
  "currency": "VND"
}
~~~

Consumer C1 understands `eventType`, `eventVersion`, `orderId`, `amount`, and `currency`.

### 4.2. Version 2 Payload with Additional Fields

~~~json
{
  "eventType": "OrderCreated",
  "eventVersion": 2,
  "orderId": "ORD-1001",
  "amount": 250000,
  "currency": "VND",
  "customerReference": "CUS-42",
  "promoCode": "WELCOME"
}
~~~

Adding `customerReference` and `promoCode` can remain compatible with C1 if:

- Both new fields are optional for legacy consumers.
- C1 ignores unknown fields.
- C1's schema does not reject additional properties.
- Legacy fields retain identical types and meanings.

Consumer C2 must also read version 1 payloads. If C2 mandates `customerReference` always be present, P1-C2 fails.

### 4.3. Test Matrix for Two Versions

| Test | Producer | Consumer | Data | Expectation |
|---|---|---|---|---|
| API-COMP-01 | P1 | C1 | v1 payload | Baseline behavior accurate |
| API-COMP-02 | P2 | C1 | v2 payload with new fields | C1 ignores new fields and processes old fields accurately |
| API-COMP-03 | P1 | C2 | v1 payload missing new fields | C2 applies defined missing-field rules |
| API-COMP-04 | P2 | C2 | v2 payload | C2 handles both old and new fields |
| API-COMP-05 | P2 | C1 | v2 payload with new enum | C1 handles unknown enum safely per contract |
| API-COMP-06 | P1 | C2 | v1 payload missing metadata | Do not assume metadata always exists |

### 4.4. Semantic Verification

Do not only parse JSON. Verify:

- `amount` still represents the same currency unit.
- `currency` still uses specified codes.
- `orderId` remains unique and retains original semantics.
- Events process once per idempotency mechanism.
- New fields do not alter order totals or state outside the contract.

## 5. Testing APIs When Server and Client Run Different Versions

In HTTP APIs, the producer is usually the server and the consumer is the client. A newer server often needs to serve multiple older clients simultaneously.

### 5.1. Request Compatibility

Test old clients sending requests to the new server:

- Legacy fields are still accepted.
- New optional fields do not unintentionally become required.
- Request defaults do not change off-contract.
- Auth headers and content negotiation continue working.
- Error codes and structures remain understandable by clients.

Test new clients sending requests to the old server if rollout requires supporting it:

- Can new clients send new fields that the old server ignores?
- Does the old server reject unknown fields?
- Does the client have fallback mechanisms or capability negotiation?
- Does the client call endpoints that do not yet exist on the old server?

Not every system must support new clients against old servers. Define scope in rollout and version-support policies.

### 5.2. Response Compatibility

Test new server returning responses to old clients:

- Legacy fields retain stable types and meanings.
- New fields do not break strict parsers.
- New enums are handled safely.
- Ordering, pagination, and filters maintain contract.
- HTTP status codes and error payloads do not change unexpectedly.

Test old server returning responses to new clients:

- New clients handle missing fields.
- Appropriate defaults or "unknown" states exist.
- Success is not inferred from missing data.
- New fields are not accessed without existence checks.

### 5.3. Response Change Example

P1:

~~~json
{
  "id": "course-10",
  "title": "Testing Basics",
  "registrationOpen": true
}
~~~

P2:

~~~json
{
  "id": "course-10",
  "title": "Testing Basics",
  "registrationOpen": true,
  "remainingSeats": 12
}
~~~

If C1 ignores unknown fields, P2-C1 can be compatible. C2 must handle P1 payloads lacking `remainingSeats`; if that field governs enrollment eligibility, the consumer cannot arbitrarily assume `0` or a large number. The contract must define fallbacks, supplemental queries, or dropping support for older servers.

## 6. Testing Schema and Serialization Changes

Schema evolution is the process of changing data structures over time while preserving compatibility commitments.

### 6.1. Cases to Check

- Added, removed, or renamed fields.
- Changed field types or precision.
- Fields changing from required to optional or vice versa.
- Null, empty, and omitted fields.
- Unknown fields.
- Unknown enum values.
- Nested structures or empty arrays.
- Large integers, decimals, and overflow.
- Datetimes, timezones, and timestamp formats.
- Version markers or schema IDs.

### 6.2. JSON

In JSON, behavior depends on parsers and schema validators:

- Some consumers ignore unknown fields.
- Some consumers enforce strict schemas rejecting extra properties.
- Missing fields may become `undefined`, `null`, or defaults depending on language.
- Numeric types may lose precision when mapped to bounded floating-point types.

Tests must use the exact parser and validator used by the real application. Parsing JSON in a different library is insufficient to prove real consumer compatibility.

### 6.3. Protocol Buffers

With Protocol Buffers, manage field numbers and schema compatibility rules:

- Never reuse deleted field numbers.
- Mark removed field numbers or names as `reserved` per applicable rules.
- Add new fields in ways compatible with old readers.
- Review new enums and how old consumers handle unknown values.
- Do not arbitrarily change field types even when wire types look encoding-compatible.

Wire compatibility does not guarantee semantic compatibility. Changing the meaning of an existing field number still corrupts data interpretation.

### 6.4. Avro and Schema Registries

With Avro or schema registries, verify the configured compatibility policy:

- BACKWARD: new reader schema can read data written by old schema per registry definitions.
- FORWARD: old reader can read data written by new schema.
- FULL: supports both directions.
- TRANSITIVE: checks compatibility across multiple prior versions per config.

Policy names and verification details depend on the platform. Do not rely solely on schema registry registration checks; run tests with real serialized data and real consumers or matching adapters.

## 7. Changing Enums, States, and Semantics

Adding a field might not fail parsing, yet adding an enum value can leave old consumers unsure what to do.

Example order statuses:

~~~text
PENDING
PAID
SHIPPED
DELIVERED
~~~

New version adds:

~~~text
REFUNDED
~~~

Old consumer might:

- Throw an exception on an unhandled switch branch.
- Drop the message.
- Assign an unsafe default value.
- Treat the unknown state as `DELIVERED`.
- Preserve the raw value and route to manual review.

Only the contract-specified option is valid.

### 7.1. Testing Unknown Enums

Construct a payload containing an enum value unfamiliar to the current consumer:

- Check whether parsing fails.
- If parsing succeeds, test the fallback branch.
- Verify no wrong side effects occur.
- Verify logs or metrics record the unfamiliar value if required.
- Verify whether the message retries, routes to a dead-letter queue, or flags manual review per policy.

### 7.2. Changing Meaning Without Changing Field Name

This is a dangerous change because schema diffs will not catch it.

Examples:

- `amount` changes from VND to thousands of VND.
- `createdAt` changes from order-creation time to system-ingestion time.
- `isActive` changes from "account allowed to log in" to "account not deleted."
- `status=COMPLETED` shifts meaning from "processed" to "payment confirmed."

Contract tests must verify values and semantics using canonical examples, invariants, or confirmed data. Comparing JSON types alone cannot catch semantic breaks.

## 8. Expand-Contract Rollout Strategy

When producers and consumers cannot upgrade together, schema changes often need multi-step rollouts. The **expand-contract** pattern maintains compatibility during transitions.

### 8.1. Expand Phase

Expand the system to support both old and new contracts:

1. Update consumers to accept both old and new data.
2. Consumers handle new fields with safe fallback rules when absent.
3. Producers still emit old-contract data or add only optional fields.
4. Tests verify new consumers read legacy payloads.

### 8.2. Migrate Phase

Gradually shift producers and consumers:

1. Deploy new consumers first if they can read old data.
2. Confirm new consumer instances are healthy.
3. Roll out new producers via canary or rolling deployment.
4. Monitor parse errors, unknown fields, retries, DLQs, and per-version metrics.
5. Verify new data is processed properly.

Deployment order may vary by compatibility direction. If old consumers cannot read new producers, upgrade consumers first or use versioned endpoints/topics.

### 8.3. Contract Phase

Remove the legacy contract only after:

- No supported consumer depends on old fields or endpoints.
- Queue and event retention no longer contain old unread data, or consumers still retain fallback handling.
- Batch jobs, mobile clients, and third-party integrations are accounted for.
- Metrics confirm old versions have zero usage within the mandated window.
- Rollback and recovery plans exist.

Only then remove old fields, retire endpoints, or strip compatibility adapters.

### 8.4. Rollout Diagram

~~~mermaid
flowchart TD
    A[Legacy contract P1/C1] --> B[Expand: consumer accepts old and new data]
    B --> C[Test C2 with P1 payloads]
    C --> D[Migrate: roll out producer P2 incrementally]
    D --> E[Test P2 with old and new consumers]
    E --> F[Monitor metrics and consumers still on legacy version]
    F --> G{All legacy dependencies gone?}
    G -- No --> F
    G -- Yes --> H[Contract: remove legacy fields or endpoints]
~~~

Do not shorten the contract phase simply because producer rollout finished. Old consumers may still exist outside managed server instances.

## 9. Testing Rolling Deployments and Mixed Versions

During rolling deployments, multiple versions run concurrently. Tests should simulate mixed states rather than testing only pre- and post-deployment.

### 9.1. Combinations to Consider

- Producers P1 and P2 both publishing to the same topic.
- Consumers C1 and C2 both reading from the same queue.
- New consumers reading leftover old messages.
- Old consumers reading new messages mid-transition.
- Retries routing messages back to a different consumer version.
- Rolling back a producer after new data was already emitted.
- New workers continuing jobs created by old workers.

### 9.2. Testing Rollbacks

Rollback is not merely reverting binaries. Data or events emitted by the newer version may persist.

Tests must verify:

- Does the old producer keep working against data written by the new producer?
- Can old consumers read new messages remaining in queues?
- If not, can messages be held, transformed, or routed to compatible consumers?
- Is the database schema still compatible with the old binary?
- Does rollback lose data or duplicate side effects?

If safe rollback is impossible after emitting a new schema, document the point of no return and deployment approval criteria.

### 9.3. Testing Historical Data

New consumers often must read data written many versions ago. Use representative fixtures:

- Payloads from the current version.
- Payloads from the most recent supported version.
- Oldest payload still within retention.
- Payloads with missing fields or legacy defaults.
- Payloads emitted prior to a migration.

Do not generate "legacy" payloads using the current serializer. Save legacy fixtures independently so they do not drift alongside implementation changes.

## 10. Version Compatibility Test Matrix

Matrices specify which combinations require mandatory support. Not every historical combination must run; scope must align with support policies and data lifetimes.

### 10.1. Producer-Consumer Matrix

| Producer | Consumer | Required support? | Objective |
|---|---|---|---|
| P1 | C1 | Yes | Baseline |
| P2 | C1 | Yes during rollout if old clients remain supported | New producer does not break old consumer |
| P1 | C2 | Yes if new consumers must read historical data | New consumer handles legacy data |
| P2 | C2 | Yes | New generation pair |
| P0 | C2 | Per retention and policy | Oldest still-supported data |
| P2 | C0 | Only if committed to support | Older consumers or external clients |

Record start and end dates for supporting each pair. If P2-C1 is supported only during rollout, tests and release plans must reflect that exact window.

### 10.2. Data Dimension Matrix

| Dimension | Case | Expectation |
|---|---|---|
| Old field | Present with right type | Read accurately |
| New field | Present in new payload | Old consumer ignores or handles per contract |
| New field | Absent in old payload | New consumer uses defined fallback |
| Nullable field | Explicit `null` | Distinct from missing field if defined by contract |
| Enum | Old value | Processed properly |
| Enum | New or unknown value | Safe fallback or reject per contract |
| Data type | Large numbers, decimals, empty strings | No precision loss or misinterpretation |
| Datetime | UTC, offset, DST, missing offset | Handled per time rules |
| Errors | Old and new error codes | Consumer handles accurately |
| Side effects | Retry or repeat processing | No off-policy duplicate side effects |

### 10.3. Risk-Based Matrix Selection

With many producer and consumer versions, combinations multiply quickly. Prioritize:

- Current version and oldest supported version.
- Latest version paired with every active consumer.
- Cross combinations active during rollouts.
- Versions introducing schema or semantic changes.
- High-traffic consumers or high-severity failure impacts.
- Historical data lingering in queues or storage.

Never skip a combination merely for low traffic if it could cause data loss, misbilling, or unauthorized access.

## 11. Contract Testing Between Producer and Consumer

Contract testing verifies both sides honor a shared agreement. Across multiple versions, maintain versioned contracts rather than keeping only the latest schema file.

### 11.1. Consumer-Driven Contracts

The consumer states the interactions it relies on:

- Input requests or messages.
- Required and optional fields.
- Responses or events consumed.
- Error codes or states handled.

The provider verifies its implementation satisfies all supported contracts.

Benefits:

- Catches consumer-breaking changes prior to deployment.
- Documents actual consumer needs.
- Tests multiple consumers independently.

Limitations:

- Contracts cover only declared interactions.
- Consumers can misunderstand semantics and record wrong expectations.
- Requires managing contracts by version and support lifetime.

### 11.2. Provider-Driven Schemas

The producer may publish schemas or OpenAPI specifications as the contract. Tools diff old and new schemas to warn on:

- Removed or renamed fields.
- Type changes.
- Added required fields.
- Enum modifications.
- Response or error code changes.

Schema diffs are helpful yet insufficient to catch semantic changes. For instance, `amount` stays an integer yet changes units. Supplement with business tests and canonical examples.

### 11.3. Testing Real Consumers Against Legacy Fixtures

Contract tests should run new consumers against stored payloads from older producer versions. This catches unintended parser or mapping regressions.

Simultaneously run new producers and verify emitted payloads still fulfill contracts of still-supported legacy consumers. When multiple consumers exist, retain individual contracts and verification records.

## 12. Testing Databases and Data Across Versions

Producers and consumers may communicate via a shared database or storage schema instead of an API. In that setup, database changes are contract changes too.

### 12.1. Expand-Contract for Database Schemas

A safe migration often splits into:

1. Add new columns or structures so the old binary keeps working.
2. Deploy new code capable of reading both old and new structures.
3. Begin writing new data; dual-write during transition if needed.
4. Backfill legacy data and verify results.
5. Switch consumers to read the new structure.
6. Stop writing or reading legacy fields after verification.
7. Drop legacy structures in a separate release.

### 12.2. Migration Tests

- Old binary runs after the expand step.
- New binary reads old rows lacking the new column.
- Default values do not distort data meaning.
- Backfill neither misses nor duplicates records.
- Dual-write introduces no drift between columns.
- Rollback executes per policy.
- Old consumers do not misread new values.

For large datasets, test performance, table locks, migration duration, and resumability if migration is interrupted.

## 13. Versioning and Deprecation

Versioning publishes and manages distinct contracts. Approaches include:

- Version in URL, e.g., `/api/v1` and `/api/v2`.
- Headers or media types.
- Version inside event envelopes.
- Schema IDs or subject versions in a registry.
- Capability negotiation or feature flags.

No single approach fits all systems. Clarify whether versioning applies per endpoint, message, resource, or entire API.

### 13.1. When Is a New Version Needed?

A new version may be needed when changes cannot maintain compatibility with supported consumers, such as:

- Removing or renaming a field in use.
- Changing data types or meanings.
- Changing operation semantics.
- Changing authentication or authorization in client-breaking ways.
- Changing error or pagination rules clients rely on.

When changes can be made compatibly, consider extending the contract rather than proliferating unnecessary versions. Ground decisions in actual clients and support policies.

### 13.2. Deprecation Process

A deprecated field or endpoint should have:

- Clear deprecation notice.
- Date deprecation begins.
- Support window and sunset date.
- Telemetry identifying remaining consumers.
- Migration guide to the new contract.
- Exception path for consumers unable to upgrade on schedule.

### 13.3. Testing Deprecation

- Old consumers continue functioning throughout the committed support window.
- New consumers adopt new fields or endpoints.
- Metrics track requests or messages by version.
- Alerts trigger when legacy consumers still call near sunset.
- Post-removal, error responses provide guidance and stable codes per policy.

Never delete a field simply because a deprecation notice was sent. Gather evidence that supported consumers migrated or hold formal risk sign-off.

## 14. Designing Version Compatibility Test Cases

A version compatibility test case should record:

| Field | Content |
|---|---|
| Test ID | Identifier |
| Producer version | Data-producing version |
| Consumer version | Data-reading version |
| Contract/schema | Contract version |
| Fixture | Input payload or dataset |
| Preconditions | State, config, and feature flags |
| Action | Send request, emit event, or read data |
| Expected outcome | Parsing, mapping, and business behavior |
| Side effects | Persisted data, emitted events, retries, or access control |
| Evidence | Logs, responses, schema validation, and final state |

### 14.1. P2-C1 Test Case Example

**Objective:** verify new producer P2 does not break old consumer C1.

**Preconditions**

- C1 is a still-supported version.
- P2 emits v2 payload with added optional fields.
- C1 ignores unknown fields per contract.

**Execution**

1. Generate v2 payload using P2's serializer.
2. Send payload to consumer C1.
3. Observe parse and processing outcomes.
4. Check business state and side effects.

**Expected result**

- C1 does not fail merely due to new fields.
- Legacy fields map accurately.
- Business behavior remains unchanged.
- No duplicate records or off-contract side effects created.

### 14.2. P1-C2 Test Case Example

**Objective:** verify new consumer C2 handles old producer P1 data.

**Preconditions**

- P1 does not emit `customerReference`.
- C2 supports legacy payloads.
- Contract specifies how missing fields are represented.

**Execution**

1. Take v1 fixture captured from version P1.
2. Feed fixture into C2.
3. Check mapping, processing, and final state.

**Expected result**

- C2 does not crash when the new field is absent.
- Applies exact contract-defined default or undetermined state.
- Does not infer missing data into a wrong business value.

## 15. Compatibility Testing in CI/CD

Pipelines can integrate compatibility checks:

1. Fetch current schemas/contracts alongside released versions.
2. Run schema diffs and classify changes.
3. Run consumer contract tests.
4. Run provider verification across supported contracts.
5. Test new consumers against legacy producer fixtures.
6. Test new producers against supported old consumers.
7. Run integration tests on high-risk boundaries.
8. Verify migrations and rollbacks when data changes occur.
9. Archive results by version and commit.

### 15.1. Quality Gates

A pipeline can block release when:

- Contract-breaking change lacks a new version or transition plan.
- Supported consumers fail to read new payloads.
- New consumers fail to read required historical data.
- Schemas are invalid or provider verification fails.
- Migrations are incompatible with running binaries.
- Side-effect or idempotency tests fail.

Do not rely on schema diffs alone to auto-approve changes. Some changes require evaluating semantics and business policies.

### 15.2. Using Versioned Fixtures

Fixtures should include:

- Producer version name.
- Schema or event version.
- Source and capture timestamp.
- Data meaning.
- Verified consumer versions.
- Integrity hash or check if needed.

Never auto-overwrite old fixtures using the latest serializer. Regenerating old fixtures from current code strips tests of their ability to catch historical compatibility breaks.

## 16. Special Risks to Test

### 16.1. Legacy Mobile Clients

Mobile apps can linger on user devices for a long time. Determine:

- Minimum supported app versions.
- How long the server maintains legacy APIs.
- Whether feature negotiation or forced upgrades exist.
- How old apps handle new fields and enums.
- How remaining legacy client usage is measured.

### 16.2. Queues and Event Replay

Messages can remain in queues or event stores after producers upgrade. New consumers must handle historical payloads; old consumers may still receive new events mid-rollout.

Tests should cover:

- Retention period.
- Replaying from old offsets.
- Dead-letter queues.
- Retries and event ordering.
- Schema version in envelopes.
- Consumer groups running mixed versions.

### 16.3. Caches and Serialized Data

Caches may retain objects or payloads written by older versions. During upgrades:

- Can new consumers read old cache entries?
- Can old consumers read new cache entries?
- Did cache keys change?
- Do TTLs and invalidation produce mixed states?
- Are version prefixes needed in keys or formats?

### 16.4. Security and Authorization

Schema changes can impact permissions:

- New role fields or new permission enums.
- Default permissions when a field is absent.
- Token claims changing names or types.
- New scopes unfamiliar to old clients.

Tests must guarantee unknown values or missing fields never accidentally grant access. Safe fallbacks are denying or undetermined states per policy, never auto-elevating privileges.

## 17. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Testing only new producer with new consumer | Misses version skew | Run P2-C1 and P1-C2 matrices as needed |
| Assuming adding fields is always compatible | Strict consumers may reject | Check unknown fields and schemas |
| Assuming new consumers always read old data | New required fields can crash | Test legacy producer fixtures |
| Checking only successful parsing | Semantics may have changed | Verify units, states, and side effects |
| Changing field meaning without renaming | Consumers miscalculate while schema stays valid | Use contracts and business examples |
| Ignoring new enums | Old consumers crash or take risky fallback | Test unknown enums |
| Dropping fields immediately after new producer release | Breaks old consumers and historical data | Use expand-contract and monitor usage |
| Skipping rollback tests | Old binaries may fail on newly written data | Test rollback with newly generated data |
| Regenerating old fixtures with new serializer | Loses historical data evidence | Keep immutable versioned fixtures |
| Relying solely on semantic version labels | Version numbers do not prove contracts | Test schemas, semantics, and real consumers |
| Ignoring mobile and third-party consumers | Legacy clients persist outside rollout | Define support policies and track usage |

## 18. Version Compatibility Testing Checklist

- [ ] Producers, consumers, and exchange contracts are identified.
- [ ] Supported producer and consumer versions are listed.
- [ ] Required P-new/C-old and P-old/C-new combinations are defined.
- [ ] Parse, schema, and semantic compatibility are distinguished.
- [ ] New fields, missing fields, nulls, and defaults are tested.
- [ ] Unknown fields and unknown enums are tested.
- [ ] Data types, units, precision, and timestamps are tested.
- [ ] Error codes, retries, idempotency, and side effects are tested.
- [ ] New consumers read required historical fixtures.
- [ ] New producers continue serving old consumers throughout committed windows.
- [ ] Rolling deployments and mixed versions are tested.
- [ ] Rollbacks are tested against data created by the new version.
- [ ] Expand-contract database migrations are tested if applicable.
- [ ] Contract tests run across supported versions.
- [ ] Schema diffs are supplemented with semantic checks.
- [ ] Deprecations have timelines, metrics, and removal plans.
- [ ] Legacy fixtures are stored independently with version provenance.
- [ ] Remaining risks and unsupported combinations are documented.

## Conclusion

Producers and consumers running different versions are normal in distributed systems. Compatibility must be tested across version combinations and across both schemas and business semantics. Build P/C matrices, test new data against old consumers and old data against new consumers, and pay attention to missing fields, unknown fields, enums, types, units, and side effects. When rolling out breaking changes, use expand-contract, monitor active consumers, and retire legacy contracts only with evidence. Contract tests, versioned fixtures, integration tests, and rollback checks catch defects before version skew impacts users or corrupts data.
