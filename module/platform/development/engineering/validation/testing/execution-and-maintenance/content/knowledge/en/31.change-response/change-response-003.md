# Managing Tests When Changing API, Schema, or Event Contracts

An API, schema, or event contract change can break integration even when the modified service still builds successfully and all internal unit tests pass. A provider might change a response while old consumers are still running; a new schema might fail to read previously stored payloads; an event producer might emit an enum value unknown to consumers; or a rollout might proceed with version skew, causing both sides to be temporarily incompatible.

Therefore, when contracts between components change, the team must simultaneously manage **contract revisions, consumer inventory, compatibility direction, old/new test data, and rollout sequence**. Tests must verify both structure and semantics across the supported combinations of provider/consumer/schema. Do not conclude a change is safe merely because a schema validator accepts the new file or provider unit tests pass.

This article presents how to classify API/schema/event changes, identify affected consumers, update contracts and tests, verify backward/forward compatibility, handle event replay and historical data, build a version matrix, perform phased deployments, and integrate these checks into CI/CD.

## 1. The Role of API, Schema, and Event Contracts

A contract is a commitment at the boundary between components. It describes how one side sends or provides data and how the other side can interpret and process that data.

Three common types of contracts:

| Type | Producer/Provider | Consumer | Examples |
|---|---|---|---|
| API contract | API service | Web, mobile, service clients | HTTP method, path, request/response, status, headers. |
| Data schema | Writer/serializer | Reader/deserializer | JSON Schema, Protobuf, Avro, database records. |
| Event contract | Event producer | Queue/topic consumers | Event type, payload, key, ordering, delivery semantics. |

A single service can be both a consumer of an upstream API and a producer of a downstream event. Consequently, one change in a service can affect multiple contracts in different directions.

### 1.1. Contracts Encompass Structure and Semantics

Structure defines fields, types, required/optional status, enums, and formats. Semantics defines field meaning, state transitions, event emission timing, idempotency, ordering, and error behavior.

For example, keeping a status field as a string while changing its meaning from "request received" to "processing completed" is a semantic change. A schema validator cannot detect this change automatically because the type remains valid.

### 1.2. Contract Tests and Compatibility Tests

Contract tests verify that a provider or consumer conforms to committed interactions. Compatibility tests verify whether a pair of versions or schemas can work together under the support policy.

Integration tests complement these by verifying real components collaborating in a workflow. Do not drop integration tests just because contract tests pass.

### 1.3. Application Version Differs from Contract Version

An application can be released multiple times while keeping the same API version. A single release can also support multiple API/schema versions. Track application build, API version, schema version, event version, and SDK version separately so distinct lifecycles are not conflated.

## 2. Classifying Contract Changes

Before updating tests, determine whether the change affects structure, semantics, or both.

| Change Type | Example | Risks to Test |
|---|---|---|
| Additive | Adding an optional field to a response | Will strict consumer parsers reject unknown fields? |
| Requiredness | Changing an optional field to required | Do old clients send this field? |
| Type change | String to number | Are serializers/parsers and stored data compatible? |
| Rename/remove | Renaming or deleting a field | Do existing consumers still use the old field? |
| Enum expansion | Adding an enum value | How do old consumers handle unknown values? |
| Semantic change | Changing meaning of status or timestamp | Will consumers misinterpret it even if schema-valid? |
| Constraint change | Changing range, format, or pattern | Are old payloads still valid? |
| Error change | Changing status/error code | Are client retries and error handling affected? |
| Event behavior | Changing key, ordering, or publish timing | Do consumers depend on ordering/partitioning? |
| Serialization change | Changing defaults, encoding, or field numbers | Can old/new readers decode payloads? |

### 2.1. Additive Changes Are Not Always Non-Breaking

Adding a response field is usually compatible with consumers that ignore unknown fields. However, strict deserializers may reject it. Adding an enum value can break consumers using exhaustive switches. Therefore, do not label a change non-breaking solely because it "only adds a field."

### 2.2. Semantic Changes Can Be Breaking Without Changing the Schema

If an amount field previously represented gross amount and now represents net amount, the type and field name stay the same, yet consumers may miscalculate. Contracts must describe units, currency, rounding, inclusivity, and business meaning.

### 2.3. Changes in Consumer Expectations Carry Risk Too

A new consumer may begin requiring a field that an old provider does not return. Even if the provider has not changed, upgrading the consumer still requires testing compatibility against still-supported provider versions.

## 3. Building a Producer and Consumer Inventory

Compatibility cannot be verified without knowing who uses the contract.

### 3.1. Consumer Inventory

Each contract should have a consumer list containing:

- Consumer/service/client name.
- Owner or contact team.
- Application and SDK version.
- API/protocol/schema version.
- Environment or tenant using it.
- Contract artifact revision.
- Support/deprecation status.
- Criticality tier.
- Last observed usage if telemetry is available.

Do not rely on recent traffic as the only source. Infrequently active consumers or monthly batch jobs may still be supported.

### 3.2. Discovering Consumers Statically and Dynamically

Inventory sources can include source dependencies, API gateway logs, service registries, event subscriptions, schema registries, SDK usage, and deployment manifests. Combine multiple sources to detect undeclared consumers or old consumers still running.

### 3.3. Consumers with Unknown Owners

If consumers with unknown owners or versions are found, mark an inventory gap. For shared APIs/schemas, do not delete old fields or events until unidentified consumers have been assessed.

### 3.4. Producer-Consumer Graph

Model relationships of provider -> consumer, topic -> subscriber, and schema -> writer/reader. One event may have multiple consumers, each upgrading at a different pace.

### 3.5. Version Support Window

Identify the current version, older supported versions, LTS, deprecation dates, and sunset dates. The test matrix must reflect actual commitments, not every version ever released.

## 4. Defining Backward and Forward Compatibility

These terms easily cause confusion unless it is stated explicitly which side is upgraded.

### 4.1. New Provider with Old Consumer

In a provider-first rollout, the new provider must continue serving old consumers still within the support window. For instance, API P4 must work with an un-upgraded mobile client C2.

Verify legacy requests, response fields, enums, error behavior, and semantics that old consumers rely on.

### 4.2. New Consumer with Old Provider

In a consumer-first or mixed rollout, a new consumer may connect to an old provider. For example, service C4 must handle responses from provider P3 while some instances are not yet upgraded.

Verify missing fields, defaults, capability detection, and fallback behavior.

### 4.3. Schema Reader/Writer Compatibility

For serialization schemas, identify the writer schema and reader schema:

- Backward compatibility usually means a new reader can read data written by an old writer.
- Forward compatibility usually means an old reader can read data written by a new writer.
- Full compatibility requires both directions according to the format/registry rules.

Definitions may differ between API rollouts and schema registries. Reports must state the direction explicitly instead of merely reporting "backward pass."

### 4.4. Mixed-Version Deployments

During a rolling deployment, requests may hit provider instances of different versions; events may be emitted by a new producer and read by an old consumer. Test each required pair as well as the transition phase, not only the end state after all instances are upgraded.

## 5. Managing API Contracts and OpenAPI

API contracts must cover requests, responses, and semantics important to clients.

### 5.1. Request Contract

Verify:

- HTTP method and path.
- Path/query parameters.
- Required/optional headers.
- Authentication and authorization requirements.
- Request body fields, types, formats, and constraints.
- Defaults and nullability.
- Content types and version negotiation.

If adding a required request field, old clients may not send it. A strategy of defaults, staged rollout, or a new API version is needed.

### 5.2. Response Contract

Verify:

- Status codes.
- Required/optional fields.
- Types, nullability, and enums.
- Error response formats.
- Pagination/cursors.
- Headers such as ETag, Location, Retry-After.
- Ordering guarantees if applicable.
- Semantics of timestamps, amounts, statuses, and identifiers.

### 5.3. OpenAPI Diff and Linting

Use OpenAPI diff/linters to detect changes such as deleting paths, changing required fields, or changing types or response codes. Tools help catch structural changes, but cannot automatically identify all semantic breaking changes.

### 5.4. Consumer-Driven Contracts

Consumer tests describe the actual interactions consumers depend upon. Contract artifacts are published alongside the consumer version and source revision. Provider builds fetch those contracts and verify real requests/responses.

Contracts should reflect real dependencies and avoid locking providers into fields or implementation details that consumers do not use.

### 5.5. Provider Verification Does Not Replace Integration

Provider verification proves a provider satisfies a specific contract. Integration tests are still needed to check authentication, routing, databases, networking, and cross-service workflows.

## 6. Managing JSON and JSON Schema Evolution

JSON is flexible, but parsers and consumers can have different field-handling policies.

### 6.1. Adding Fields

When adding a response field, check whether old consumers ignore unknown fields or reject them. When adding a request field, consider optional/default values before requiring every client to send it.

### 6.2. Required, Optional, and Null

The three states—"field absent," "field is null," and "field has a default value"—can carry different meanings. Test each case separately if the contract distinguishes them.

### 6.3. Types and Formats

Changing an integer to a string, a timestamp to an epoch, or a decimal to a floating-point number can cause precision loss or parse errors. Check serializers, parsers, and client languages/runtimes.

### 6.4. Enum Expansion

Adding an enum value requires testing old consumers with unknown values. Consumers should have a clear policy: fallback, preserve raw value, log a warning, or reject under control. Do not silently map unknown values to an incorrect business state.

### 6.5. additionalProperties

If a schema forbids additional properties, adding a field can cause validation to fail. If allowed, consumers may still use strict parsers. Check both the schema and actual client behavior.

### 6.6. Schema Validation and Semantic Assertions

Schema validation checks structure. Business tests must check ranges, units, relationships, and state transitions. A payload valid under JSON Schema can still contain semantically invalid business data.

## 7. Managing Protobuf, Avro, and Schema Registries

Serialization formats have their own evolution rules. Do not apply JSON rules mechanically.

### 7.1. Protobuf

Field numbers are part of the wire format. When deleting a field, reserve its field number and name where appropriate; never reuse a field number for a different meaning. Type or semantic changes must be evaluated separately.

Tests should serialize payloads with the old schema and parse them with the new schema, and do the reverse if the support policy requires. Check unknown field behavior and generated client compatibility.

### 7.2. Avro

Avro resolution depends on writer schema, reader schema, and default values. Adding a field usually requires a default so new readers can read old data. Test specific writer/reader pairs and the registry's compatibility mode.

### 7.3. Schema Registry

A registry may enforce backward, forward, full, or transitive compatibility. Verify the policy applied to the subject/topic, version, and actual schema history. A schema passing against the immediately preceding version can still be incompatible with older versions if the policy is non-transitive.

### 7.4. Testing the Compatibility Matrix

For each schema revision, verify:

- Old writer -> new reader.
- New writer -> old reader.
- Old stored payload -> current application.
- Current producer -> all supported consumers.
- Replay payloads from the retention window.

Do not check only that the new schema validates itself.

## 8. Managing Event and Message Contracts

Event-driven systems have latency and data lifecycles different from request/response APIs. Consumers may process events days after the producer was upgraded.

### 8.1. Event Envelope

An event contract typically includes:

- Event ID.
- Event type/name.
- Schema version.
- Aggregate/resource ID.
- Occurred-at timestamp.
- Producer identity.
- Correlation/causation ID.
- Payload.
- Partition/routing key.
- Trace and delivery metadata if present.

Separate envelope metadata from the business payload so changes to one layer do not break the other.

### 8.2. Producer Contract

Producers must emit the correct event type, schema, required fields, keys, and semantics. Check when the event is emitted: before or after transaction commit, once or potentially duplicated, and conditions under which no event is emitted.

### 8.3. Consumer Contract

Consumers must handle valid events, unknown fields, unknown enums, duplicate deliveries, out-of-order events if possible, poison messages, and retry/dead-letter policies.

### 8.4. Ordering and Partitioning

If ordering is only guaranteed within a partition or aggregate key, tests must verify within that scope. Do not assume global ordering across partitions.

Changing a routing key can send events for the same aggregate to different partitions and alter ordering behavior.

### 8.5. At-Least-Once Delivery and Idempotency

If the broker can deliver duplicates, consumers must protect side effects with an event ID or idempotency key per contract. Test sending the same event multiple times and verify the invariant is applied exactly once.

### 8.6. Event Timing and Consistency Windows

If event publish/consume is asynchronous, tests should poll on conditions with an SLA-based deadline. Record publish, consume, acknowledge, and projection update timestamps to distinguish lost events from delayed events.

## 9. Event Replay and Historical Data

Event schema changes affect more than new events. Queues, logs, archives, or data lakes may still contain payloads under old schemas.

### 9.1. Determining the Retention Window

List schema versions that may still exist in broker retention, replay logs, backups, or data lakes. New consumers must be able to read every version within the committed replay scope.

### 9.2. Golden Payload Corpus

Maintain representative payloads for each supported schema version. The corpus should cover:

- Missing optional fields.
- Nulls and defaults.
- Old enums and unknown values.
- Boundary values.
- Nested payloads.
- Historical timestamps.
- Migrated payloads if applicable.

Tag each fixture with schema revision, source, and checksum.

### 9.3. Replay Tests

Run new consumer builds against historical payloads or isolated broker snapshots. Verify parsing, state transitions, side effects, and idempotency. Do not replay directly into production side effects in test environments.

### 9.4. Event Migration/Transformation

If old events must be transformed to a new schema, test mapping, data loss, defaults, and invalid record handling. Retain source payloads and transformed outputs for investigation.

### 9.5. Poison Messages

Old or invalid payloads can trap consumers in infinite retries. Test retry limits, dead-letter routing, alerts, and the ability to continue processing subsequent messages.

## 10. Versioning and Deprecation Strategies

Versioning distinguishes contracts with differing behaviors, but must remain consistent with the support policy.

### 10.1. When Is a New Version Needed?

Consider a new version when a change breaks the existing contract or when consumers must opt in to new semantics. Additive changes can keep the version if all consumers and schema policies prove compatibility.

### 10.2. Versioning via URL, Header, or Media Type

APIs can be versioned via path, header, or media type. The choice depends on architecture; what matters is that clients and providers identify the contract version unambiguously and observably in logs/metrics.

### 10.3. Deprecation Lifecycle

Every deprecation should record:

- The deprecated contract/version/field.
- Version where deprecation begins.
- Target sunset date.
- Remaining consumers using it.
- Migration guide.
- Owner and transition status.
- Conditions permitting removal.

### 10.4. Usage Telemetry

Track version headers, client identities, topic subscribers, and schema versions read. Telemetry helps identify consumers still using old contracts, but does not replace the support inventory and formal notices.

### 10.5. Sunset Behavior

After sunset, behavior must follow policy: clear responses, migration guidance, or controlled rejection. Do not let an old version silently return data with altered semantics.

## 11. Building a Version Matrix for Providers and Consumers

A single version list does not prove pairs can interoperate. Specify providers, consumers, schemas, and rollout directions.

### 11.1. Version Pair Matrix

For example, providers P3/P4 and consumers C2/C3/C4:

| Provider | C2 | C3 | C4 |
|---|---|---|---|
| P3 | Supported | Supported | Migration window |
| P4 | Supported | Supported | Supported |

Each cell needs a support status and test evidence. Unsupported cells must have a reason and must not be counted as Pass.

### 11.2. Adding Schema Versions to the Matrix

If event producer P4 emits schema S3 and consumer C2 only understands S1/S2, explicitly test the P4/S3/C2 combination. Do not test application versions alone.

### 11.3. Bidirectional Rollout Matrix

Test both provider-first and consumer-first if both orders are allowed. Mixed rollouts require testing old and new instances running concurrently.

### 11.4. Controlled Combination Reduction

Use the full matrix for mandatory pairs. Pairwise testing can reduce auxiliary runtime/database combinations, but must not drop provider/consumer pairs within the support policy or critical compatibility directions.

### 11.5. Immutable Manifests

Each run stores provider digest, consumer version, contract/schema checksum, direction, environment, test suite revision, and support policy revision. Do not use `latest` as an artifact identity.

## 12. Designing Contract Tests for Consumers and Providers

Contract tests must verify real dependencies and be repeatable.

### 12.1. Consumer-Driven Contracts

Consumer tests describe the requests and response fields/semantics the consumer uses. Contract artifacts are published with consumer version, source commit, and checksum.

### 12.2. Provider Verification

The provider fetches active contracts, prepares independent provider states, and verifies responses. Reports must pinpoint which consumer/version/interaction failed.

### 12.3. Provider State

State setup should be deterministic, isolated, and independent of interaction order. Examples include an account with a specific role, an order in CONFIRMED status, or a non-existent resource.

### 12.4. Contracts Based on Actual Behavior

Do not add expectations the consumer does not rely on just to lock down the implementation. Conversely, do not omit fields or error behaviors the consumer genuinely uses.

### 12.5. Combining Schema Validation

Run schema compatibility/linting alongside contract verification. Cases where schema passes but behavior fails must still be reported separately.

### 12.6. Contract Registry

Store contracts by immutable revision. When a new provider build verifies, use the exact contract revisions of supported consumers. Do not overwrite an old contract with a new file of the same name.

## 13. Updating the Test Suite When Contracts Change

Once a change is approved, determine which tests to update, add, keep, or retire.

### 13.1. Update

Update request/response fixtures, schema expectations, event payloads, provider states, and expected semantics per the new revision.

### 13.2. Add

Add tests for new fields, enum expansions, unknown values, old payloads, replay, duplicate delivery, and uncovered compatibility directions.

### 13.3. Keep

Keep tests for legacy behavior still under support. For instance, adding an optional field does not mean deleting tests where old clients omit that field.

### 13.4. Retire

Retire old contract tests only when the support window and sunset policy permit. Retain migration/replay tests if historical data still exists.

### 13.5. Updating Mocks and Fixtures

Locate mock servers, WireMock mappings, recorded interactions, generated clients, and JSON/Protobuf/Avro fixtures. Synchronize them with the contract revision and retain error-path tests.

### 13.6. Do Not Edit Expected Values to Legitimize the Provider

New expectations must originate from an approved contract. If the provider and contract disagree, file a defect or request a contract change decision; do not treat the implementation as the standard.

## 14. Testing Phased Rollouts and Migrations

Many systems cannot upgrade producers and consumers simultaneously. Tests must verify each transition stage.

### 14.1. Expand-and-Contract

A common strategy:

1. Expand the provider to accept both old and new formats.
2. Deploy consumers capable of reading both old and new payloads.
3. Switch producers to emit the new format.
4. Monitor consumers and replay backlogs.
5. Verify no consumers still depend on the old format.
6. Remove the old format after sunset and approval.

The exact order depends on compatibility direction. Do not apply the same sequence blindly to every API/event.

### 14.2. Dual-Read and Dual-Write

If two schemas must be supported, test reading both and verify consistency when writing. Dual-write can create divergence if one side fails; test reconciliation and rollback.

### 14.3. Feature Flags and Capability Negotiation

If a new version is gated by a flag, test flag off/on, rollout cohorts, and provider capabilities. Consumers should not assume a new capability exists merely because the application version is newer if config has not enabled it.

### 14.4. Rollback

Determine whether rollback is compatible with already-emitted schemas/events. If a new producer has written new payloads to a queue or database, old consumers may fail to read them after rollback. Test rollback or a suitable forward-fix plan.

### 14.5. Backfills and Historical Data

If migration requires backfilling, test batch size, idempotency, partial failures, checkpoints, and unconverted records. Test consumers reading both backfilled records and records still in the old schema during the migration window.

## 15. Testing Error Handling and Failure Semantics

Contracts define more than the happy path. Error changes can affect retries, circuit breakers, and user behavior.

### 15.1. HTTP Error Contracts

Verify status codes, error codes, body schemas, headers, and retryability. For example, a 409 conflict should not be handled by clients the same way as a 500 if semantics differ.

### 15.2. Retry Semantics

If a new error is marked retryable, test backoff, maximum attempts, idempotency, and duplicate side effects. Do not retry validation or authorization errors unless policy specifies otherwise.

### 15.3. Event Failures

Test nack/requeue, retry topics, dead-letter queues, poison messages, and alerts. Schema parser changes must not leave consumers stuck indefinitely on a single message.

### 15.4. Partial Failures

If a workflow updates a database and then publishes an event, test transaction/outbox semantics and recovery. The contract should clarify whether events may be re-emitted.

### 15.5. Observability

Log correlation IDs, schema versions, producer/consumer versions, and failure reasons. Do not log raw tokens or sensitive payloads.

## 16. Integrating Contract Checks into CI/CD

CI should check contract changes at multiple stages.

| Checkpoint | Checks |
|---|---|
| Pull request | Schema lint/diff, breaking-change detection, consumer contract tests. |
| Provider build | Verify all active consumer contracts. |
| Consumer build | Verify consumer against supported provider versions. |
| Nightly | Version matrix, old/new payload compatibility, replay corpus. |
| Pre-release | Full required compatibility matrix, migration, and integration. |
| Post-deploy | Smoke tests, telemetry, and version adoption. |

### 16.1. PR Contract Diff

Compare the new contract against the released baseline. Output must highlight breaking changes, affected consumers, and rationale. If breaking changes exist, require explicit versioning or approval.

### 16.2. Consumer Contract Publication

Consumer CI publishes immutable contract artifacts when tests pass. Artifacts must be tagged with commit, consumer version, and contract revision.

### 16.3. Provider Verification Gate

Provider builds must verify supported contracts. Contract failures must report the exact interaction and provider state for triage.

### 16.4. Compatibility Gate

Run required version pairs and schema directions. Do not substitute a single Pass of latest provider/latest consumer for the support matrix.

### 16.5. Release Reports

Reports must record contract/schema revisions, provider/consumer digests, direction, environment, results, and test evidence. `NOT_RUN` or `BLOCKED` must not be counted as Pass.

## 17. Reporting, Defects, and Evidence for Contract Changes

A compatibility result must identify the exact pair tested.

### 17.1. Metadata to Store

- Run ID, build, and commit.
- Provider/service version and digest.
- Consumer/client version and digest.
- API/schema/event contract revision.
- Compatibility direction.
- Runtime, database, and environment.
- Test suite revision.
- Test ID/interaction/event ID.
- Outcome and attempt history.
- Evidence URI/checksum.
- Support policy revision.

### 17.2. Failure Classification

Distinguish:

- Provider behavior violating contract.
- Consumer failing to handle valid payloads.
- Schema incompatibility.
- Event delivery/ordering/duplicate issue.
- Outdated test fixture or mock.
- Environment/registry/broker failure.
- Consumer inventory or policy gap.

### 17.3. Expected and Actual

For example: "Reader schema S4 must read payloads written by S2" is expected. "Parsing failed at field customerRef due to type mismatch" is actual. Do not merely record "schema test failed."

### 17.4. Controlled Payload Retention

Store redacted payloads, schema IDs, checksums, and source revisions. For event replay, log message ID/offset and before/after states. Do not place PII or credentials in public artifacts.

### 17.5. Reconciliation

Reconcile Supported pairs in policy against `PASS`, `FAIL`, `NOT_RUN`, and `BLOCKED`. A release gate passes only when all required pairs have acceptable outcomes or approved exemptions.

## 18. End-to-End Example: Adding a New Status to an Order Event

Suppose the Order producer emits events with a `status` field taking values `CREATED`, `CONFIRMED`, and `CANCELLED`. A new requirement adds `ON_HOLD`. Some legacy consumers use an exhaustive switch without a fallback branch.

### 18.1. Impact Analysis

- Producer must emit `ON_HOLD` when an order is held.
- Billing consumer must ignore or process the event under the new rule.
- Reporting consumer must display the new status.
- Notification consumer must not send an erroneous confirmation notice.
- Historical events still use old schema versions.
- Legacy consumers may still be running during the rollout window.

### 18.2. Updating Contracts and Tests

- Increment contract/schema revision per policy.
- Add `ON_HOLD` payloads to producer tests.
- Add consumer tests for unknown enum handling in legacy consumers.
- Update new consumers to handle `ON_HOLD` per business rules.
- Retain `CREATED`/`CONFIRMED`/`CANCELLED` fixtures.
- Add replay tests for historical events.
- Verify duplicate handling and ordering by aggregate key.

### 18.3. Rollout

New consumers capable of understanding `ON_HOLD` can be deployed first, followed by enabling the producer to emit the new value. If provider-first is mandatory, prove that legacy consumers safely handle unknown enums or use a versioned event/topic.

### 18.4. Release Evidence

Store producer digest, consumer versions, schema revision, compatibility direction, payload fixture IDs, replay results, and consumer lag. Do not conclude compatibility solely because the schema registry accepts the new revision.

## 19. Checklist for Managing Tests on Contract Changes

### 19.1. Before Changes

- [ ] Current contract/schema revision is identified.
- [ ] Change request and effective date are approved.
- [ ] Producer and consumer inventory is updated.
- [ ] Support window and sunset policy are defined.
- [ ] Breaking/non-breaking and semantic impacts are assessed.
- [ ] Provider-first, consumer-first, and mixed rollouts are considered.
- [ ] Historical payloads and replay window are identified.

### 19.2. While Updating Tests

- [ ] API request/response and error contracts are updated.
- [ ] Schema reader/writer compatibility is tested.
- [ ] Enums, nulls, defaults, required, and unknown fields are tested.
- [ ] Event ordering, duplicates, retries, and replay are addressed.
- [ ] Consumer contracts and provider verification are updated.
- [ ] Mocks, stubs, fixtures, and generated clients are synchronized.
- [ ] Test IDs, contract revisions, and source commits are linked.
- [ ] Still-supported legacy behavior retains regression coverage.

### 19.3. Before Release and After Deploy

- [ ] Version matrix includes all Supported pairs.
- [ ] Required compatibility directions pass.
- [ ] Migration/rollback is tested.
- [ ] Event backlogs and historical payloads can be read.
- [ ] `NOT_RUN`/`BLOCKED` are not counted as Pass.
- [ ] Release evidence includes provider/consumer/schema digests.
- [ ] Telemetry monitors consumer adoption and legacy versions.
- [ ] Deprecation/sunset occurs only after verifying consumer migration.

## Conclusion

When API, schema, or event contracts change, tests must protect producers, consumers, and version-skewed rollout phases. Teams must know which consumers remain supported, identify backward/forward compatibility directions, test both structure and semantics, and keep historical payloads to test new readers or replay.

Contract tests, schema compatibility tests, event replay, and integration tests complement one another. Version matrices must tie to support policies and artifact digests; CI must detect breaking changes, verify consumer contracts, and report per version pair. Only after every mandatory consumer is verified, migration/rollback has evidence, and legacy consumers have exited the support window per policy should the team retire old contracts.
