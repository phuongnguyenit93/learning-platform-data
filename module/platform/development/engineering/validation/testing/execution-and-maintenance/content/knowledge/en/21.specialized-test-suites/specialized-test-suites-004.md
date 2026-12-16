# Organizing Version Matrices in Compatibility and Contract Testing

A service may work properly with its own current version yet still break integrations when connecting to clients, consumers, SDKs, or schemas on different versions. Failures often appear during skewed upgrades: the provider deployed a new version while some consumers have not upgraded; an event schema added a field that old consumers cannot handle; or an API kept an endpoint while changing response semantics.

Compatibility testing and contract testing catch these issues before release. A version matrix defines **which version pairs or combinations need testing**, while a contract defines **the behaviors and structures both sides have committed to**. A good matrix must reflect actual support policies, including compatibility directions, deployment configurations, schemas, runtimes, and versions still in use.

This article presents how to define version scope, build a provider/consumer matrix, test backward and forward compatibility, organize consumer-driven contracts and provider verification, select combinations systematically to avoid test explosion, integrate into CI/CD, and store evidence per version pair.

## 1. Distinguishing compatibility testing and contract testing

These two test types are closely related but answer different questions.

| Test type | Primary question | Scope |
|---|---|---|
| Compatibility testing | Can two versions or configurations work together per the support policy? | Version pairs, runtimes, protocols, databases, clients, and environments. |
| Contract testing | Does one side conform to the interface and behavior the other side depends on? | Requests, responses, events, schemas, statuses, headers, and semantics. |
| Integration testing | Do real components coordinate properly in a flow? | Multiple services/dependencies and side effects. |
| End-to-end testing | Can a user or integrated system complete the workflow? | Entire journey across layers. |

Contract tests run faster and more isolated than integration tests. They check the boundary between two components according to declared interactions. Compatibility tests use contract results alongside real versioned environments to confirm combinations covered by the support policy.

### 1.1. Example of the difference

A consumer calls endpoint GET /orders and uses only the fields id and status. The provider adds a createdBy field. A contract test can confirm the new response still satisfies the old consumer.

However, if the provider changes pagination behavior, alters the meaning of status, or requires a new header, the schema may still validate while the consumer breaks. Compatibility tests must verify both the structure and semantics the consumer relies on.

### 1.2. Not every version pair needs support

Product policy may only support the current consumer and a few prior versions. The matrix must reflect this commitment. Do not expand test scope to every version that ever existed if they are end-of-life, unless special migration or backward-compatibility requirements apply.

## 2. Defining supported version policy

A matrix is only meaningful when you know which versions must stay compatible and for how long.

### 2.1. Defining the support window

A support policy typically needs to state:

- Current provider version.
- Minimum consumer/client version still supported.
- Oldest version still receiving security or compatibility fixes.
- LTS versions or long-term supported releases.
- Versions nearing end-of-support and sunset dates.
- Protocol/API versions maintained independently from application releases.
- Support rules for SDKs, browsers, runtimes, or databases.

Illustrative example: an API provider supports the current client and two prior minor releases; LTS SDKs are maintained longer; old major APIs stop accepting requests after an announced sunset date. This is a product policy, not a rule automatically inferred from version numbers.

### 2.2. SemVer is a signal, not proof of compatibility

Semantic Versioning uses major, minor, and patch conventions to communicate change magnitude. Yet a system can still accidentally introduce breaking changes in a minor release, or maintain compatibility across a major release via an adapter.

The matrix should rely on published contracts and support policies, not merely whether major/minor numbers changed.

### 2.3. Separating application version and contract version

An application may release many times while keeping the same API version. Conversely, one application release may support multiple API versions.

Track separately:

- Application/build version.
- API version or protocol version.
- Schema/event version.
- Consumer/client version.
- SDK version.
- Database schema version.

Do not merge these versions into a single label because they have different lifecycles and compatibility rules.

### 2.4. Defining support statuses

You can use these statuses:

| Status | Meaning | Testing expectation |
|---|---|---|
| Supported | Within official support scope. | Mandatory tests and release gate. |
| Maintenance | Receives only bug or security fixes per policy. | Maintain minimal compatibility suite. |
| Deprecated | Still functional but end-of-support announced. | Check warnings, migration paths, and sunset behavior. |
| End-of-life | No longer committed for support. | Not mandatory in routine gates; may keep separate migration tests. |
| Experimental | Subject to change, stability not committed. | Tested separately, not mixed with official support matrix. |

Statuses need owners and effective dates so different teams do not interpret them differently.

## 3. Defining dimensions of the matrix

A version matrix can have multiple axes. Choose axes along boundaries likely to cause compatibility failures.

### 3.1. Common axes

- Provider/service version.
- Consumer/application version.
- API or protocol version.
- Event/message schema version.
- SDK/client library version.
- Database engine and schema version.
- Runtimes such as JDK or .NET.
- Browsers and operating systems.
- Feature profiles or configuration profiles.
- Authentication modes or tenant policies if they affect contracts.

Do not add every environment variable to the matrix just because it exists. Each dimension needs a technical or product reason to be tested.

### 3.2. Producer and consumer are two roles

In an integration, the producer emits data or provides an API; the consumer receives and interprets that data. A service can be a consumer of one API and simultaneously a producer of downstream events.

The matrix must specify roles for each pair. A label like "version 2 compatible with version 3" is insufficient without knowing which version is the provider, which is the consumer, and which deployment direction is being tested.

### 3.3. Provider/consumer matrix example

Suppose a provider has versions P3 and P4, and consumers are C2, C3, and C4. The matrix must show which pairs belong to the support policy:

| Provider | Consumer C2 | Consumer C3 | Consumer C4 |
|---|---:|---:|---:|
| P3 | Supported | Supported | Unsupported |
| P4 | Supported | Supported | Supported |

Supported cells must have test evidence. Unsupported cells need explicit reasons and must not be mistaken for passing tests. Statuses like Not applicable or Out of support with a reason code can be used.

### 3.4. Configuration combinations are also execution targets

If a provider/consumer pair must run across multiple runtimes or databases, each combination must be represented clearly. For example, P4/C3 on JDK 17/PostgreSQL 15 is a different target from P4/C3 on JDK 21/PostgreSQL 16.

Multiply only dimensions that are actually required. If a runtime is only supported with certain database versions, record that constraint instead of generating all invalid Cartesian combinations.

## 4. Backward compatibility and forward compatibility

The terms backward and forward can be used from different perspectives. Always define explicitly which side is upgraded and which side must continue working.

### 4.1. Compatibility when provider is new, consumer is old

This is the case where the provider is upgraded first while old consumers keep running. The new provider must continue serving requests and responses that old consumers understand.

Example: provider P4 is deployed while consumer C2 has not upgraded. Pair P4/C2 needs testing if the support policy allows it.

### 4.2. Compatibility when consumer is new, provider is old

This is the case where the consumer is upgraded first or must support old providers during rollout. The new consumer must handle responses/events from the old provider per contract.

Example: consumer C4 is deployed before all provider instances switch from P3 to P4. Pair P3/C4 needs testing if the rollout strategy requires it.

### 4.3. Two-directional matrix

| Direction | Upgraded component | Old component | Primary risk |
|---|---|---|---|
| Provider-first | Provider | Consumer | New provider breaks old requests/responses. |
| Consumer-first | Consumer | Provider | New consumer requires fields or behaviors absent in old provider. |
| Mixed rollout | Subset of instances of both | Skewed-version instances | Requests/events hit multiple versions concurrently. |

Do not infer one compatibility direction from the other. If the product allows rollouts in both directions, test both.

### 4.4. Schema compatibility has distinct semantics

For schema serialization, backward compatibility usually describes a new reader reading data written by an old writer; forward compatibility describes an old reader reading data created by a new writer. Full compatibility usually requires both directions.

For APIs, terminology may be based on provider/consumer rollouts. In docs and reports, state definitions explicitly instead of writing just "backward pass."

## 5. Building the matrix by pairs rather than isolated versions

A list of supported versions does not prove pairs work together. Compatibility is a property of the relationship between components.

### 5.1. Provider-consumer pair model

Each row of an execution matrix can contain:

- Provider artifact/version.
- Consumer artifact/version.
- Contract artifact/version.
- Protocol/API version.
- Schema version.
- Environment/runtime.
- Direction of compatibility.
- Support status.
- Test suite/profile.
- Expected result.

A pair needs a stable identity so reports and reruns can reconcile results.

### 5.2. Adding contract artifact to identity

If consumer C3 publishes two different contracts across two commits, provider verification results must tie to the exact contract revision, not just the consumer version name.

Contract artifacts should be stored immutably, have checksums or versions, and reference the source commit that generated them.

### 5.3. Separating contract results and integration results

A provider can pass contract verification while integration tests still fail due to authentication, network, routing, database, or configuration issues. Reports should separate these layers to show whether the compatibility contract was violated or the integration environment is broken.

## 6. Consumer-driven contract testing

Consumer-driven contract testing (CDCT) captures interactions that consumers actually depend on, then requires the provider to verify it still meets those expectations.

### 6.1. Consumers generate contracts from needed behavior

Consumer tests run against a mock provider or mock server. Tests describe requests and the portions of responses the consumer uses:

- HTTP method and path.
- Relevant headers or authentication context.
- Request body or query parameters.
- Response status.
- Important response headers.
- Fields and semantics read by the consumer.
- Provider state required prior to the interaction.

Contracts should reflect real consumer dependencies. If a consumer does not use a field, avoid creating unnecessary expectations that lock the provider into implementation details.

### 6.2. Contracts are versioned and published

Once consumer tests pass, the contract artifact is published with metadata:

- Consumer name and version.
- Provider name.
- Contract revision/checksum.
- Source commit.
- Build ID.
- Creation timestamp.
- Target environment or profile if the contract depends on configuration.

Never overwrite old contract artifacts. The provider must know precisely which contract is being verified.

### 6.3. Provider verification

Provider verification downloads published contracts, sets up required provider states, and sends real requests to the provider build under test. Provider responses are compared against expectations in the contract.

For example, provider state can create a confirmed order, prepare an account with balance, or configure access permissions. State setup must be deterministic and independent of data from other tests.

### 6.4. Contract tests do not replace all integration tests

Contract tests verify described interactions. They do not prove all workflows, load handling, security, persistence, or failure modes are correct. Those behaviors need corresponding component/integration/resilience tests.

### 6.5. Do not create contracts merely to mirror mocks

If mocks are written solely around consumer implementation without originating from real needed behavior, contracts can lock the provider into unnecessary details. Every expectation should have a clear business or technical justification.

## 7. Provider verification and provider state management

Provider verification must check contracts against a specific provider artifact and controlled state data.

### 7.1. Provider states must be independent

Each interaction should declare state before sending requests. Examples:

- A specific Order ID exists in CONFIRMED state.
- User has the READ_REPORT role.
- Product has zero inventory.
- Token is valid with required scopes.

State setup needs isolated namespaces, resets, or suitable transaction strategies. Never let interactions depend on execution order.

### 7.2. Verifying response semantics

Beyond status codes, verify:

- Content type.
- Required and optional fields.
- Nullability.
- Enum values.
- Error format.
- Pagination/cursor behavior.
- Idempotency behavior.
- Headers like ETag, Location, or Retry-After when required by the contract.

A response that parses as valid JSON is not necessarily compatible.

### 7.3. Provider states must not weaken assertions

Avoid creating overly broad fixtures where every request always returns the expected response. State must simulate conditions the consumer actually encounters, including not-found, unauthorized, or conflict states if the consumer depends on them.

### 7.4. Verifying multiple consumer contracts

A provider usually has multiple consumers. Provider verification must run across all active contracts within the support policy. When a contract fails, the report must indicate which consumer/version/interaction is no longer satisfied.

## 8. Schema and API evolution testing

Schema evolution is a common source of breaking changes. Adding a field is often safe in some contracts, but not always.

### 8.1. JSON and REST APIs

When adding a response field, old consumers can usually ignore it if parsers allow unknown fields. However, some clients using strict deserialization will reject unfamiliar fields.

When adding a required request field, old consumers that omit the field may fail. It is usually safer to add an optional field first, deploy a provider accepting both old and new forms, and only then upgrade consumers.

Check:

- Required/optional fields.
- Nullability and defaults.
- Types and ranges.
- Enum expansion.
- Unknown field handling.
- Error response structure.
- Content negotiation and media types.
- Path/query/header compatibility.

### 8.2. Protobuf

In Protocol Buffers, field numbers are a critical part of the wire format. Never reuse removed field numbers; reserve numbers and names when needed. Changing types or semantics can break compatibility even when code still compiles.

Schema tests should serialize messages with old versions and parse them with new versions, while also testing the reverse direction if required by the support policy.

### 8.3. Avro

Avro schema resolution depends on writer schema, reader schema, and default values. When adding a field, the reader schema needs an appropriate default to read old data per policy. Check the registry's compatibility mode and run read/write tests across specific schema versions.

### 8.4. JSON Schema

JSON Schema can constrain required, type, enum, pattern, additionalProperties, and nested objects. Changing a constraint can turn previously valid payloads invalid.

Do not validate only new samples. Use a payload corpus from supported versions to verify the new schema still accepts old valid data per contract.

### 8.5. Enums and unknown values

Consumers may encounter new enum values when the provider upgrades first. If a consumer uses exhaustive switches or strict parsers, responses may fail. Tests must verify the policy for unknown enums: fallback, preserve raw value, log warning, or reject explicitly.

Do not silently map unknown values into another business state if doing so risks corrupting data.

## 9. Event and message contract testing

In event-driven systems, producers and consumers can deploy out of sync. Event schemas must remain compatible for as long as old messages sit in queues, replay logs, or data lakes.

### 9.1. Components of an event contract

An event contract should specify:

- Event name/type.
- Schema version.
- Event ID and aggregate/resource ID.
- Occurred-at timestamp and semantics.
- Required/optional fields.
- Key/partitioning rules.
- Ordering scope.
- Delivery and duplicate expectations.
- Error/retry/dead-letter behavior.
- Versioning and deprecation policy.

### 9.2. New producer, old consumer

Test the new producer emitting events with added fields or new enum values; old consumers must handle them per support policy. If consumers cannot ignore new fields, rollout requires deploying consumers first or using versioned events.

### 9.3. New consumer, old event

Test the new consumer reading payloads generated by old producers, including absent fields, defaults, and old schema versions. If consumers must migrate data or replay event history, old stored payloads must be tested too.

### 9.4. Duplicates and ordering

Contracts may specify at-least-once delivery and consumer idempotency. Tests must send the same event ID multiple times and verify side effects occur only per invariant. If ordering is guaranteed within a partition or aggregate key, tests must check that exact scope without assuming global ordering.

### 9.5. Replay compatibility

New consumers may have to read events stored months earlier. Maintain representative fixtures for schema versions still within the retention window and replay them through new consumer builds.

## 10. Database schema and migration compatibility

Database deployments often involve an overlap period where old and new application versions run concurrently. Migrations must support that phase.

### 10.1. Expand-and-contract

A common pattern:

1. Expand: add new columns/tables/indexes without breaking old applications.
2. Deploy code capable of reading/writing compatibly with both old and new schemas.
3. Backfill data.
4. Shift traffic to new code.
5. Verify no consumers still depend on the old schema.
6. Contract: remove old columns or constraints in a later release.

Never drop or rename columns immediately when the new application deploys if old instances are still running.

### 10.2. Application/schema matrix

| Application | Old schema | Expanded schema | Post-contract schema |
|---|---:|---:|---:|
| Old app | Supported | Needs verification | Usually unsupported |
| Bridge app | Needs verification | Supported | Needs verification |
| New app | May be supported during transition | Supported | Supported |

Cells depend on the actual migration strategy. Do not treat a migration passing on an empty database as sufficient proof of compatibility with legacy production data.

### 10.3. Testing old data and rollback

Use snapshots or fixtures from prior schema versions. Verify migrations preserve data, indexes, constraints, and semantics. If rollback is supported, verify old applications can run again after rollback; if destructive migrations cannot be rolled back, establish a clear forward-fix procedure.

## 11. Reducing combinatorial explosion in the matrix

With many version axes, a Cartesian product can generate hundreds or thousands of combinations. Not all combinations have equal testing value.

### 11.1. Full matrix

Run all valid combinations when:

- Version count is small.
- Risk is high.
- Dimensions interact strongly.
- Foundational protocols/schemas are changing.
- Support must be proven for every published pair.

Do not generate tests for combinations excluded by policy or impossible in real deployments.

### 11.2. Pairwise testing

Pairwise selects a subset of combinations so every pair of values across dimensions appears at least once. It reduces test counts compared to a Cartesian product but does not guarantee catching bugs that appear only when three or more dimensions interact.

Use pairwise for relatively independent configuration axes after retaining mandatory provider/consumer pairs. Never let pairwise eliminate an important compatibility direction.

### 11.3. Risk-based selection

Prioritize high-risk combinations:

- New provider with the oldest supported consumer.
- New consumer with old provider in the rollout window.
- LTS versions.
- Schema versions with breaking-sensitive changes.
- Newly upgraded runtime/database versions.
- High-traffic or high-criticality consumers.
- Pairs with prior production defects.
- Combinations used by large tenants or major integrations.

### 11.4. Boundary versions

Versions at the boundaries of the support window are usually more important than a version in the middle. Test the minimum supported version, current version, LTS versions, and versions right before/after major changes.

### 11.5. Do not use pairwise to replace contract verification

Every active consumer contract must be verified against the corresponding provider. Pairwise is suitable for reducing auxiliary environment axes; it should not drop a mandatory consumer contract.

## 12. Building reproducible version matrices

Matrices should be generated from versioned metadata and stored alongside the build.

### 12.1. Declaring policy as data

Illustrative manifest example:

~~~yaml
provider: orders-api
providerVersion: 4.2.0
consumers:
  - name: checkout
    version: 3.8.0
    contract: checkout-orders-3.8.0.json
    support: supported
    directions:
      - provider-first
  - name: mobile
    version: 2.6.0
    contract: mobile-orders-2.6.0.json
    support: supported
    directions:
      - provider-first
      - consumer-first
environment:
  runtime: jdk21
  database: postgres16
matrixRevision: 7
~~~

Real manifests should include contract artifact checksums, source commits, schema versions, and environment constraints.

### 12.2. Pin artifacts, never use latest

Never use the `latest` tag or unlocked version ranges in compatibility testing. If an artifact changes between manifest generation and worker execution, results are no longer reproducible.

Store artifact digests or immutable build identifiers to confirm the exact binary tested.

### 12.3. Snapshot the support policy

Save the support policy version used to generate the matrix. When the policy changes, create a new matrix revision. Past runs must be interpretable under the policy active when they were planned.

### 12.4. Validate the matrix before dispatching

Check:

- Each provider/consumer pair has an explicit support status.
- All Supported pairs are selected or have an approved exemption.
- Contract artifacts exist and checksums match.
- Compatibility directions are declared.
- No ambiguous version ranges exist.
- Environment combinations are valid.
- Execution counts match the manifest.

If a contract or policy is missing, flag a planning error instead of skipping that pair.

## 13. Organizing test tiers in specialized suites

An effective compatibility/contract suite typically has multiple layers, from cheap checks to realistic integration tests.

| Tier | Content | Appropriate timing |
|---|---|---|
| Static contract/schema validation | Lint OpenAPI, JSON Schema, Protobuf/Avro, and compatibility rules. | Every pull request. |
| Consumer contract test | Consumers generate expectations and contract artifacts. | When a consumer changes. |
| Provider verification | Provider build verifies supported consumer contracts. | When the provider changes. |
| Pairwise compatibility test | Representative version and configuration pairs. | Critical PRs, nightly, or release. |
| Full support matrix | All mandatory pairs in the support policy. | Nightly, pre-release, or release gate. |
| Integration/E2E | Workflows across multiple real components. | Releases, staging, and high-risk changes. |

### 13.1. Fast execution on pull requests

PRs can run schema lints, consumer contract tests, and provider verification for affected contracts. For foundational protocol or schema changes, expand to relevant version pairs.

### 13.2. Nightly and release matrices

Nightly runs can execute pairwise or risk-based tests across supported runtimes/databases. Before release, run the full matrix of Supported pairs or a set approved by release policy.

### 13.3. Do not reuse old results for new artifacts

Provider verification passing on an old build does not prove a new build remains compatible. Cache results only when the cache key includes provider digest, consumer contract digest, environment, and test suite revision.

## 14. Rollout and deprecation rules

The matrix is not only for pre-release; it also supports version transitions.

### 14.1. Deploying in compatibility order

For a change requiring a new consumer, typically deploy a provider supporting both old and new contracts first; upgrade consumers next; and finally remove old behavior when the support window ends.

If rollout requires consumer-first, old providers must support new requests or have an appropriate adapter. The matrix must test that exact sequence.

### 14.2. Time-bound deprecation

When deprecating an API or event field, record:

- Deprecation starting version.
- Notice or warning mechanism.
- Planned sunset version/date.
- Consumers still using it.
- Owner responsible for migration.
- Conditions allowing removal of old behavior.

Tests can verify warning headers, usage metrics, or deprecation logs, but warnings should not be treated as proof that consumers have migrated.

### 14.3. Remove old contracts only when support policy permits

Before dropping a contract, verify no supported consumers still depend on it. Use contract registries, usage telemetry, and registered consumer lists. A consumer inactive for a short window may not have ceased existing.

### 14.4. Sunset testing

When a version reaches end-of-support, verify behavior per policy: clear notices, appropriate response statuses, or migration guidance. Do not let old versions silently return corrupted data or continue counting as Supported targets.

## 15. Managing data and provider state for large matrices

A matrix can generate many test executions running concurrently. Fixtures need to be consistent yet isolated per pair and attempt.

### 15.1. Fixtures by contract revision

Each contract interaction should have independent state setup. Store fixture version or data revision so provider verification across different builds uses identical conditions.

### 15.2. Namespacing by pair

Create namespaces containing run ID, provider version, consumer version, and interaction ID. Never share the same order ID or account ID across multiple pairs running in parallel.

### 15.3. Representative data for old versions

Keep sample payloads from still-supported old schema versions. Include missing fields, defaults, old enums, nullability, and boundary data. Do not generate payloads solely from the latest schema.

### 15.4. Cleanup and retention

Clean up data after tests by namespace. Retain contract artifacts, redacted failing payloads, provider responses, and metadata sufficient for investigation. Never retain tokens, personal info, or sensitive payloads beyond retention policy.

## 16. Reporting results per version pair

A report saying only "compatibility suite Pass" is insufficient. You must identify which pairs ran and which were not tested.

### 16.1. Required fields

- Run ID and commit/build ID.
- Provider name, version, and artifact digest.
- Consumer name, version, and artifact digest.
- Contract/schema version and checksum.
- Compatibility direction.
- Environment/runtime/database.
- Test suite revision.
- Start/end times.
- Outcome and failure category.
- Exemption or reason if not run.
- Trace/log/artifact references.

### 16.2. Result statuses

You can use:

| Status | Meaning |
|---|---|
| PASS | Version pair ran and met contract/compatibility assertions. |
| FAIL | Ran and detected a violation. |
| NOT_RUN | Pair is in scope but was not executed. |
| EXEMPTED | Not run under an approved exemption with justification. |
| UNSUPPORTED | Pair is outside the support policy. |
| BLOCKED | Cannot be tested due to missing setup or artifacts. |
| FLAKY | Unstable attempts; keep history of each attempt. |

Do not roll NOT_RUN, EXEMPTED, and UNSUPPORTED into Pass. They carry different meanings when evaluating coverage.

### 16.3. Reconciliation

Reconcile the set of Supported pairs in the policy against PASS, FAIL, NOT_RUN, and BLOCKED pairs. A release gate passes only when all mandatory pairs have acceptable outcomes or valid exemptions.

If a contract artifact is missing, never count provider verification as Pass just because the test runner found zero interactions.

## 17. Example matrix organization for an API provider and multiple consumers

Suppose Orders API provider has P3 and P4. Three consumers are Checkout C2, Mobile C3, and Reporting C1. Support policy requires P4 to continue serving all three consumers; rollout also allows new consumers to run with P3 during transition.

The pair matrix can look like:

| Provider | Consumer | Direction | Support | Required suite |
|---|---|---|---|---|
| P3 | C2 | Old consumer with old provider | Supported during migration window | Contract + integration smoke |
| P4 | C2 | Provider-first | Supported | Provider verification |
| P3 | C3 | Consumer-first | Supported during migration window | Compatibility + contract |
| P4 | C3 | Current pair | Supported | Contract + integration |
| P4 | C1 | Provider-first | Supported | Provider verification |
| P3 | C1 | Out of support | Unsupported | Not in release gate |

Workflow:

1. Consumer teams publish contract artifacts tied to version and commit.
2. The planner reads the support policy and generates the list of Supported pairs.
3. Contract verification runs on provider build P4 against all supported consumer contracts.
4. Compatibility suite runs P3/C3 if rollout policy requires it.
5. Schema tests read old and new payloads per schema version.
6. Integration smoke verifies critical flows on high-risk pairs.
7. Reports record PASS/FAIL/NOT_RUN per pair.
8. Release gate checks that no mandatory pairs remain in NOT_RUN or BLOCKED.

If C3's contract passes with P4 while integration smoke fails due to authentication config, the report must keep those two results separate. This helps the team see that the contract remains intact while integration config needs fixing.

## 18. Operational checklist

### Before building the matrix

- [ ] Support windows and sunset dates are defined.
- [ ] Provider, consumer, API, and schema versions are separated.
- [ ] Supported compatibility directions are explicitly recorded.
- [ ] Each pair has a support status and owner.
- [ ] Runtime/database/configuration dimensions have justification for matrix inclusion.
- [ ] Contract artifacts have versions, commits, and checksums.
- [ ] Version ranges and environment constraints are unambiguous.

### Before running the suite

- [ ] Consumer contracts are published.
- [ ] Provider state setup is deterministic and independent.
- [ ] Correct schema compatibility rules are selected.
- [ ] Old and new payloads have representative fixtures.
- [ ] Matrix snapshot and expected pair count are validated.
- [ ] Pairwise/risk selection does not exclude mandatory pairs.
- [ ] Artifact versions/digests are pinned.
- [ ] Namespaces and cleanup are isolated per pair/attempt.

### After running

- [ ] Report contains outcomes per provider/consumer pair.
- [ ] Contract verification and integration results are kept separate.
- [ ] NOT_RUN, BLOCKED, and EXEMPTED have reasons.
- [ ] Failures include contract revision, interaction, and provider state.
- [ ] Compatibility direction is recorded in the report.
- [ ] Release gate reconciles against the support policy snapshot.
- [ ] Deprecation and sunset have consumer migration evidence.
- [ ] Contract artifacts and test evidence are retained per retention policy.

## Conclusion

A version matrix is valuable when it accurately describes the provider/consumer pairs and compatibility directions a product commits to supporting. Separate application releases, API/protocol versions, and schema versions; define support windows; store immutable contract artifacts; and test provider-first, consumer-first, and skewed rollout phases distinctly.

Consumer-driven contracts, provider verification, schema evolution tests, and integration tests complement one another. Full matrices suit small or high-risk scopes; pairwise and risk-based selection keep scale manageable without dropping mandatory Supported pairs. When every result binds to the exact provider digest, consumer version, contract revision, direction, and environment, teams can detect breaking changes before rollout and prove clearly which versions were verified in CI/CD.
