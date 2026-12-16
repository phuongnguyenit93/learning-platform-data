# Impact Analysis When Requirements, APIs, or Data Models Change

## Objectives

A small change in a requirement, API, or data model can affect far more components than expected. Changing a field from optional to required can impact legacy clients, un-updated mobile apps, batch jobs, historical data, message consumers, and test fixtures. Changing the meaning of a status can break reports, access permissions, payment workflows, and integrations that depend on that status.

Change impact analysis helps identify what could be affected before modifying code or selecting the test scope. The goal is to trace the change from its source to dependencies, contracts, data, behavior, and risks; then select the test cases that need to be run, updated, or added.

Within the scope of VALIDATION_TESTING_TEST_DESIGN, this lesson covers how to analyze requirement, API, and data model changes; build a dependency map; check backward and forward compatibility; assess impact on consumers, events, and databases; plan migrations; select risk-based regression scope; maintain traceability; and record evidence so reviewers understand why a test should be kept, updated, or added.

## 1. What Is Change Impact Analysis?

Change impact analysis is the activity of identifying components, behaviors, data, users, and tests that may be affected by a proposed or implemented change.

Impact analysis is not merely finding places with the same field name or endpoint. It requires understanding semantics: who produces the data, who reads it, who interprets it, which conditions depend on it, and which side effects are triggered.

### 1.1. Core Questions

- Did the change originate from a requirement, API, schema, event, or implementation?
- Which behaviors are added, removed, or modified?
- Which components create, read, store, transmit, or interpret the related data?
- Which contracts could be broken?
- Is legacy data still valid under the new rules?
- Can old and new consumers coexist during the deployment phase?
- Which existing tests become invalid, insufficient, or redundant?
- Which risks require deeper regression testing?

### 1.2. Scope of Impact

A change can affect:

- Requirements and acceptance criteria.
- Business rules and state transitions.
- API requests/responses, validation, and error contracts.
- Database schemas, indexes, constraints, and historical data.
- Event/message schemas and consumers.
- UI, mobile clients, SDKs, and partner integrations.
- Batch jobs, reports, analytics, and data warehouses.
- Authorization, audit, and observability.
- Test data, fixtures, mocks, contract tests, and regression suites.
- Deployment, rollback, and operations.

### 1.3. Distinguishing Direct Impact and Indirect Impact

**Direct impact** refers to components that change directly or directly call the changed contract. For example, an endpoint changing a field in its response impacts the client parsing that response.

**Indirect impact** arises through a dependency chain. For example, a status field is used in reports, authorization rules, and event routing; changing the meaning of the status can affect all three even though those components do not call the modified endpoint.

Reviews that only search for direct references often miss indirect impacts.

### 1.4. Before-and-After Analysis

Before the change, establish the baseline: current contracts, data, behaviors, and tests. After the change, compare each item to identify:

- Behaviors that remain unchanged.
- Behaviors that changed intentionally.
- Behaviors that were lost.
- New behaviors.
- Behaviors that are undefined because the requirement is still ambiguous.

Do not treat an old failing test as automatic proof that the implementation is wrong. Determine whether the test is protecting an old contract or detecting an unintended regression.

## 2. Defining the Change Precisely

Analysis will be incomplete or inaccurate if the change description is only a short phrase like "add a new status" or "update the API."

### 2.1. Writing a Change Statement

A good change statement specifies:

- The object being changed.
- The current state.
- The new state.
- The business rationale.
- The effective time.
- Related actors or consumers.
- Compatibility and migration conditions.
- Behaviors expected to remain unchanged.

Example:

~~~text
Current: Order has statuses Pending, Confirmed, Cancelled.
Change: add status PartiallyRefunded.
Reason: support partial refunds.
Effective: from API version v2.
Compatibility: v1 clients continue receiving the old status group according to defined mapping.
Unchanged: order view permissions and payment capture rules.
~~~

### 2.2. Classifying Change Types

| Type | Example | Impact Question |
|---|---|---|
| Additive | Add an optional field | Do old consumers ignore unknown fields? |
| Breaking | Remove a field or change its type | Which clients will fail to parse? |
| Semantic | Keep the name but change the meaning | Which consumers interpret it under the old meaning? |
| Constraint | Optional to required | How are legacy data and old callers handled? |
| State model | Add/remove a transition | Do workflows and reports understand the new state? |
| Persistence | Change schema or key | Which migrations, indexes, and queries are affected? |
| Performance | Add a join or validation | How do latency and capacity change? |
| Security | Change policy or scope | Which actors are permitted after the change? |
| Lifecycle | Change expiry or retention | What happens to jobs, cleanup, and historical data? |

A single change can belong to multiple categories simultaneously. For example, changing a status field to a new enum is both a semantic change and an API/data model change.

### 2.3. Breaking Changes Into Atomic Changes

If a ticket includes multiple independent changes, split them into atomic change items to trace impacts more easily. For example:

1. Add the `PartiallyRefunded` enum.
2. Add the partial refund endpoint.
3. Add the refund transaction table.
4. Update the order response.
5. Add the `RefundRecorded` event.

Then identify dependencies between items. Do not assume one change item affects only one file or one service.

### 2.4. Identifying What Must Not Change

Explicitly document contracts and invariants that must remain preserved. These form the basis for regression tests. For example, a refund change must not alter the total captured amount, order access permissions, or cancellation behavior.

## 3. Building a Dependency Map

A dependency map illustrates how data and behavior flow between components. It helps uncover both direct and indirect impacts.

### 3.1. Relationship Types

- **Calls:** a component calls an API or method of another component.
- **Reads:** a component reads a field or record.
- **Writes:** a component creates or updates data.
- **Publishes:** a component emits an event/message.
- **Consumes:** a component receives an event/message.
- **Derives:** a component computes values from source data.
- **Authorizes:** a component uses data to make permission decisions.
- **Displays:** a UI or report renders data.
- **Schedules:** a job or workflow triggered by state/time.

A dependency map that only lists call graphs is insufficient. A field can be used via SQL, mappings, events, queries, reports, or configurations without a direct function call.

### 3.2. Starting From the Changed Element

For each changed element, locate:

1. Where the contract or schema is declared.
2. Where values are created.
3. Where values are read or parsed.
4. Where values are transformed or mapped.
5. Where data is stored.
6. Where events are published or consumed.
7. Where data is displayed or aggregated.
8. Tests and fixtures that use the element.

### 3.3. Dependency Graph

Example of an order status change:

~~~text
Order API
   |
   v
Order Application Service
   |
   +----> Order Database
   |
   +----> OrderChanged Event
              |
              +----> Notification Consumer
              |
              +----> Analytics Consumer
              |
              +----> Search Indexer
   |
   +----> Order Read API
              |
              +----> Web UI
              +----> Mobile App
              +----> Partner Client
~~~

If a new status is added, every node may need evaluation. Not every node will require code changes, but excluding a node from scope requires a justified reason.

### 3.4. Recording Dependency Confidence

Distinguish between:

- **Confirmed:** backed by code, contract, or data flow evidence.
- **Likely:** signs of usage exist, not yet verified.
- **Unknown:** insufficient information gathered.
- **Not affected:** checked and excluded with a documented reason.

Do not mark an item as Not affected merely because no reference was found yet.

### 3.5. Distinguishing Compile-Time and Runtime Dependencies

Compile-time references can be found via IDE or code search. Runtime dependencies can be established through config, service discovery, message brokers, SQL views, plugins, or data pipelines. Analysis must consider both.

### 3.6. Confirming With Owners

For external consumers or partners outside your control, the dependency map should record the owner, version, contact channel, and confirmation status. Do not assume all consumers upgrade at the same time.

## 4. Impact Analysis When Requirements Change

A requirement change can alter expected behavior even when APIs and schemas remain unchanged.

### 4.1. Comparing Old and New Rules

Write old and new rules as explicit conditions. Identify:

- Newly added conditions.
- Removed conditions.
- Operators changing from greater-than to greater-than-or-equal.
- Priority order changes.
- Default behavior changes.
- New exceptions or overrides.
- Changes to permitted actors and states.

### 4.2. Scenario-Based Behavior Analysis

List existing scenarios and new scenarios. For each scenario, record the expected result before and after the change. This uncovers cases where behavior changes unexpectedly.

### 4.3. Reviewing Equivalence Partitions

A new requirement may require splitting or merging an old partition:

- An existing valid class splits into two classes with different policies.
- A new invalid class emerges.
- A special value becomes supported.
- An old default is removed.

Once partitions change, review representative test cases and boundaries.

### 4.4. Reviewing Decision Tables

Adding a new condition can multiply the number of rules. Update the decision table, remove impossible combinations with justification, and identify which rules are new or have changed expected actions.

### 4.5. Reviewing State Transitions

If the requirement changes an entity's lifecycle, verify:

- New states.
- New or forbidden transitions.
- Actors permitted to perform transitions.
- Pre- and post-conditions of transitions.
- Side effects and events.
- Idempotency, retries, and concurrent commands.
- How legacy states are interpreted.

### 4.6. Checking Old Acceptance Criteria

Do not discard old acceptance criteria just because a new story replaces part of them. Determine which criteria remain valid, which are superseded, and which require updates.

## 5. Impact Analysis When APIs Change

An API is a contract between provider and consumer. Impact must be evaluated from both sides.

### 5.1. Parts of an API Contract

- Method and path.
- Request fields, types, formats, and required/optional status.
- Response fields, types, nullability, and defaults.
- Status codes and error schemas.
- Headers, authentication, and authorization.
- Pagination, sorting, and filtering.
- Idempotency and retry semantics.
- Ordering, consistency, and timeouts.
- Rate limits and quotas.
- Versioning and deprecation policies.

### 5.2. Additive Changes Are Not Always Safe

Adding a response field is usually compatible with consumers that ignore unknown fields. However, some clients using strict schema validation or deserializing enums against a fixed list may fail when encountering new values.

Adding an enum value can be a breaking change for generated client code or switch statements without a default branch.

Adding a required request field is a breaking change for old callers that do not send that field.

### 5.3. Common Breaking Changes

- Removing or renaming a field.
- Changing type, format, or precision.
- Changing nullable to non-nullable.
- Changing optional to required.
- Changing semantics while keeping the same name.
- Changing status codes or error codes.
- Changing pagination or ordering.
- Changing authentication scope.
- Changing defaults or validation constraints.

### 5.4. Checking Consumers and Providers

For each consumer, identify:

- Currently used version.
- Consumed fields or operations.
- How unknown fields/enums are parsed.
- Behavior when fields are missing or null.
- Retry and timeout policies.
- Ability to deploy multiple versions concurrently.

Provider tests can pass while consumers still fail if client deserialization is incompatible.

### 5.5. Contract Tests

Use provider contract tests to verify responses and semantics published by the provider. Use consumer-driven contract tests when consumers have specific expectations that must be protected.

Contract tests should verify the exact parts consumers use without locking the entire response to unstable metadata. Integration tests are also required for behaviors that cannot be proven by schema alone.

### 5.6. Versioning and Deprecation

If a breaking change is unavoidable:

- Create a new version or an agreed compatibility mechanism.
- Announce the deprecation timeline.
- Define the parallel support window.
- Monitor consumers still using the old version.
- Establish a sunset and rollback plan.

Do not remove an old version simply because the provider has deployed the new version.

### 5.7. API Compatibility Test Matrix

| Provider | Consumer | Objective |
|---|---|---|
| Old | Old | Baseline |
| New | Old | Verify backward compatibility |
| Old | New | Verify forward compatibility if needed |
| New | New | Verify new contract |

Not every system requires all cells. Select combinations based on deployment order and whether two versions can coexist.

## 6. Impact Analysis When Data Models Change

A data model change can affect existing data, queries, indexes, reports, events, and consumers.

### 6.1. Types of Schema Changes

- Adding or removing a table/collection.
- Adding, removing, or renaming a column/field.
- Changing data type or precision.
- Changing nullability/default.
- Adding unique, foreign key, or check constraints.
- Changing primary keys or relationships.
- Splitting/merging entities.
- Normalizing or denormalizing data.
- Changing enum or state representations.

### 6.2. Impact on Existing Data

For each change, ask:

- Do old records have values for the new field?
- Is the default value business-valid?
- Is a backfill needed?
- Which records violate the new constraint?
- Are there duplicate keys or orphan records?
- Must historical data retain old semantics?
- Can the migration run multiple times safely?

### 6.3. Null, Missing, and Default

These three states are not always equivalent:

- Null: the field exists but has no value.
- Missing: the field is not stored or absent from the payload.
- Default: the system assigns a value according to a rule.

When adding a field, determine how old records are read and whether new writers populate the value. If null means "unknown" while default means "confirmed," they must not be conflated.

### 6.4. Type and Precision

Changing integer to decimal can affect rounding, sorting, indexes, and client parsers. Changing timestamp to date can lose timezone or precision. Changing string enums to numeric codes can affect events, reports, and exports.

Tests should cover boundary values, large values, null values, and mappings between old/new representations.

### 6.5. Constraints and Indexes

Adding a unique constraint can cause migrations to fail if existing data contains duplicates. Adding an index can improve queries but increase write cost and storage. Changing foreign keys can affect migration ordering and cleanup.

Do not only test that the migration succeeds; verify data invariants after migration and performance of critical queries.

### 6.6. Queries and Derived Data

Review all usages in:

- Joins and filters.
- Views and stored procedures.
- ORM mappings.
- Search indexes.
- Cache keys/values.
- Materialized views.
- Reports and analytics pipelines.
- Exports/imports and data warehouses.

Changing a schema while forgetting a query or mapping can cause responses to miss data even when the migration succeeds.

## 7. Migration and Compatible Deployment

In a live system, application versions and schema versions may not change simultaneously. Migration design must account for the transition period.

### 7.1. Expand-and-Contract

A common strategy:

1. **Expand:** add new fields/tables in a way compatible with old code.
2. **Controlled dual-read or dual-write:** gradually shift logic to the new representation.
3. **Backfill:** migrate historical data.
4. **Verify:** compare old/new data and check invariants.
5. **Switch:** move consumers to the new representation.
6. **Contract:** remove old fields only when no consumers remain and rollback paths are safe.

Not every migration needs dual-write. When used, consistency, retries, and idempotency must be handled.

### 7.2. Backfill

Backfill must define:

- Target record set.
- Batching strategy.
- Ordering and checkpoints.
- Retries and resumption.
- Handling records modified concurrently.
- Avoiding overwriting newer updates.
- Progress tracking and error detection.

Test backfill on a representative data snapshot as well as anomalous data cases.

### 7.3. Migration Idempotency

If a migration is retried, it must not create duplicates or corrupt data. Test re-running migrations per contract, verifying checkpoints and partial failure handling.

### 7.4. Rollback

Not all migrations are reversible. If schema rollback is unsafe, a forward-fix or backup/restore plan is needed. Tests must verify:

- Can the app version be rolled back?
- Is the new schema still compatible with old app code?
- Can backfilled data be converted back?
- Is information lost when reversing?
- Who decides whether to halt or continue migration?

### 7.5. Migration Test Matrix

| Schema | Application | Scenario |
|---|---|---|
| Old | Old | Pre-deployment baseline |
| Expanded | Old | Old code running against new schema |
| Expanded | New | New code reading/writing new schema |
| Backfilled | New | Historical data migrated |
| Contracted | New | Only after old consumers are removed |

Run only combinations matching the deployment strategy. Document clearly which combinations are unsupported.

## 8. Impact Analysis for Events and Messages

Events are asynchronous contracts between producers and consumers. A schema or semantic change can cause old consumers to ignore, misparse, or misprocess data.

### 8.1. Parts of an Event Contract

- Event type and version.
- Event ID and aggregate/entity ID.
- Timestamp and ordering semantics.
- Required/optional fields.
- Types, formats, nullability, and defaults.
- Business meaning of each field.
- Partition key and routing key.
- Delivery semantics: at-most-once, at-least-once, or equivalent mechanisms.
- Retry, dead-letter, and idempotency.

### 8.2. Adding Fields or Enum Values

Adding an optional field can be safe for consumers that ignore unknown fields. However, consumers using strict schemas or generated classes may reject the new payload.

Adding an enum value is usually riskier than adding an extra field. Consumers with exhaustive switches, strict parsers, or fixed database mappings may fail on encountering the new value.

### 8.3. Semantic Changes

Keeping the same event or field name while changing its meaning can be more dangerous than renaming it. For instance, an `amount` field previously representing pre-tax total now represents post-tax total. Schema validation still passes, yet consumers calculate incorrectly.

Every semantic change must be documented in the contract, versioning, and consumer impact review.

### 8.4. Ordering and Duplicates

If a change emits more events, changes the partition key, or adds consumers, verify:

- Does the consumer assume global ordering or per-aggregate ordering?
- Can duplicates be received?
- Can older events arrive after newer events?
- Does the consumer handle event replay?
- Are state updates idempotent?

Do not assert ordering if the broker/contract does not guarantee it. When ordering is required, specify the exact ordering scope and key.

### 8.5. Event Compatibility Tests

Tests should cover:

- Producer emitting payloads under the new schema.
- Old consumer handling new payloads per compatibility policy.
- New consumer handling historical events.
- Unknown fields/enums handled per contract.
- Duplicates/replays producing no duplicate side effects.
- Events missing required fields rejected or routed to dead-letter per policy.

### 8.6. Replay and Historical Data

New consumers may have to read events emitted months earlier. Test fixtures should include old-version events, missing fields, old enums, and legacy timestamp formats. Do not test only newly generated post-deploy events.

## 9. Impact Analysis for Consumers and External Integrations

Not all consumers live in the same repository or deploy at the same time.

### 9.1. Building a Consumer Inventory

For each consumer, record:

- System or application name.
- Owner and confirmation channel.
- Contract/version currently in use.
- Consumed fields, endpoints, events, or tables.
- Usage frequency and criticality.
- Release cadence.
- How compatibility errors are detected.
- Upgrade plan.

### 9.2. Internal Consumers

References can be found in source code, configs, schema registries, and pipelines. Still, runtime paths, feature flags, and deployed versions must be confirmed.

### 9.3. External Consumers

Partners, mobile clients, and customer integrations may update slowly. A compatibility window, deprecation notice, version support, and usage telemetry are required.

Do not assume clients update immediately after server deployment.

### 9.4. Hidden Consumers

Commonly overlooked consumers:

- Data warehouse ingestion.
- Scheduled reports.
- BI dashboards.
- Export jobs.
- Webhook subscribers.
- Search indexers.
- Notification services.
- Support/admin tooling.
- Operational and data repair scripts.

Search configs, topic subscriptions, SQL views, and operational documentation as well.

### 9.5. Checking Actual Consumer Contracts

If a consumer only uses a subset of a response, document that subset. If a consumer uses a field via mapping or transformation, trace it to its final point of consumption. A field might not be displayed in the UI yet still control filters, permissions, or billing.

## 10. Impact on the Test Suite

After identifying dependencies, turn the impact map into a concrete test plan.

### 10.1. Classifying Tests by Change Status

For each existing test, choose one status:

- **Keep:** requirements and behaviors are preserved; the test remains valid.
- **Update:** expected results, fixtures, or contracts changed intentionally.
- **Add:** tests needed for new behaviors or new risks.
- **Retire:** tests protecting removed behaviors with no replacement requirement.
- **Investigate:** insufficient evidence to decide yet.

Do not delete an old test solely because it fails after a change. First determine whether it indicates a regression or an assertion describing the old contract.

### 10.2. Classifying by Test Level

| Test Level | Impacts to Consider |
|---|---|
| Unit | Rules, branches, defaults, type conversions, and boundaries |
| Component | Internal contracts, mappings, and side effects |
| API | Request/response, validation, status, auth, and compatibility |
| Contract | Consumer/provider expectations and schema versions |
| Integration | Database, broker, cache, external providers |
| Migration | Schema, backfill, idempotency, and rollback |
| End-to-end | User journeys and displayed states |
| Performance | Queries, payloads, serialization, latency, and capacity |
| Security | Permissions, data exposure, tenant boundaries, and audit |

### 10.3. Updating Test Data and Fixtures

Data model changes often cause old fixtures to miss fields or produce invalid states. Check:

- Factories and builders.
- Seed data.
- Snapshots and golden files.
- Mock responses.
- Contract fixtures.
- Historical event fixtures.
- Test database migrations.

Do not merely fix fixtures to make tests pass; verify that new defaults have accurate semantics and do not mask missing-field cases.

### 10.4. Checking Outdated Assertions

Assertions may need updates if:

- Response fields change.
- Error codes are reclassified.
- New state transitions alter expected sequences.
- Events are versioned.
- Values are rounded or normalized differently.
- Side effects are extracted into async jobs.

Preserve assertions for unchanged invariants even when expected details differ.

### 10.5. Checking Test Doubles

Mocks or fakes might keep returning old schemas, causing unit tests to pass while integration fails. Review:

- Are mock responses updated to the new contract?
- Do fake repositories simulate new null/default behaviors?
- Are stub events using the right version?
- Do contract tests verify against real providers?
- Do mocks hide new logic?

### 10.6. Verifying Active Test Execution

Verify that tests are discovered and executed in the appropriate pipeline. Skipped, quarantined, or manual-only tests must be documented separately in coverage. A test existing in source code that never runs is not regression evidence.

## 11. Selecting Regression Scope by Impact and Risk

Not every change requires running the entire test suite, but a narrowed scope must have a rationale and evidence.

### 11.1. Three Regression Rings

**Focused regression**

- Tests directly covering the changed element.
- Related boundary and partition tests.
- Contract tests of immediate providers/consumers.
- Tests for defects that previously occurred in the same area.

**Dependency regression**

- Tests for components reading/writing the changed element.
- Tests for related event consumers, queries, reports, and workflows.
- Migration and historical data tests.
- Tests for dependent permissions or side effects.

**Broad regression**

- Critical end-to-end journeys.
- Modules sharing contracts or data models.
- Integration tests with widespread risk.
- Performance, security, or resilience tests if the change may impact them.

### 11.2. When Is Broad Regression Needed?

- Shared schemas or common APIs used by many consumers.
- Changes to enum/state semantics.
- Large migrations or data backfills.
- Authentication/authorization changes.
- Changes to transactions, idempotency, or event ordering.
- Dependency graphs with many unknowns.
- Defect history showing wide impact propagation.

### 11.3. When Can Focused Regression Suffice?

- The change is isolated to a single component.
- Contracts are unchanged and the dependency map is confirmed.
- Relevant tests have high reliability.
- No data migrations or external consumers are involved.
- Indirect risk is low and appropriate monitoring/rollback exists.

### 11.4. Risk Score

An internal scoring scale can evaluate:

- Impact if a defect occurs.
- Likelihood of a defect.
- Difficulty detecting before production.
- Propagation level across dependencies.
- Difficulty of rollback or recovery.

For example, on a 1–5 scale, total score could be the product of impact, likelihood, and propagation. The formula is a prioritization aid, not a substitute for engineering judgment. Document criteria and classification thresholds clearly.

### 11.5. Do Not Use Change Size as a Proxy for Risk

A one-line change in a shared enum can affect dozens of consumers. A large change inside an isolated component can have a low blast radius. Prioritize by semantics and dependencies, not merely file or line counts.

## 12. Traceability From Change to Test

Traceability helps reviewers understand why a test is in the regression scope and what would be lost if it were omitted.

### 12.1. Traceability Chain

A complete chain may look like:

~~~text
Change ID
   |
   v
Requirement / API / Schema element
   |
   v
Affected component and consumer
   |
   v
Risk / invariant / contract
   |
   v
Test case and assertion
   |
   v
Execution evidence
~~~

### 12.2. Change-to-Test Matrix

| Change item | Affected element | Dependency | Risk | Test ID | Action |
|---|---|---|---|---|---|
| CHG-01 | Order.status | Order API | Enum compatibility | API-COMP-04 | Add |
| CHG-01 | OrderChanged event | Analytics consumer | Unknown status | EVT-OLD-02 | Add |
| CHG-02 | orders.refund_total | Refund repository | Backfill accuracy | MIG-REF-03 | Add |
| CHG-02 | Order detail UI | Web client | Display wrong amount | UI-ORD-11 | Update |

IDs and data in the table are illustrative. Real projects should use actual IDs and owners.

### 12.3. Bidirectional Traceability

- From a change, locate all related risks and tests.
- From a test, identify the change or requirement it protects.
- From a consumer, identify its contract and version.
- From a data field, identify writers, readers, and derived outputs.

If a test has no link, determine whether it is a shared foundational test or an obsolete test.

### 12.4. Recording Evidence

Evidence may include:

- Links to requirements/change requests.
- API schema diffs.
- Migration plans and validation results.
- Consumer inventory.
- Test runs and artifacts.
- Data verification queries.
- Approvals or compatibility confirmations.

Do not just write "reviewed." Record who/what was checked and the result.

## 13. End-to-End Example: Adding a Partial Refund Status

Suppose `Order` currently has `Pending`, `Confirmed`, `Cancelled`, and `Refunded`. A new requirement allows multiple partial refunds, so `PartiallyRefunded` is added.

### 13.1. Identifying the Change

- Add state `PartiallyRefunded`.
- Add refund amount and remaining refundable amount.
- Add endpoint to create a refund.
- Emit event `RefundRecorded`.
- Update UI and reports.

Invariants to preserve:

- Total refunded amount does not exceed total captured amount.
- Cannot refund a voided order.
- Each refund transaction is recorded only once.
- Remaining refundable amount is non-negative.
- Refund permissions depend on actor and order status.

### 13.2. Dependency Map

| Component | Impacts to Consider |
|---|---|
| Refund API | Amount validation, auth, idempotency |
| Order service | State transitions and remaining amount |
| Payment provider adapter | Refund request and provider result |
| Database | Refund ledger, amounts, and constraints |
| Event publisher | `RefundRecorded` schema |
| Analytics | Gross/net/refund aggregations |
| Notification | Refund notification content |
| Web/mobile | Displaying state and remaining amount |
| Support tooling | Looking up refund transactions |

### 13.3. Partitions and Boundaries

Amount partitions:

- Null or missing.
- Zero.
- Negative.
- Less than remaining amount.
- Equal to remaining amount.
- Greater than remaining amount.
- Precision exceeding supported currency units.

Boundaries:

- Remaining amount - 0.01.
- Remaining amount.
- Remaining amount + 0.01.

Values must comply with currency precision and rounding contracts.

### 13.4. State Transitions

| Current State | Action | Expected State |
|---|---|---|
| Confirmed | Refund less than captured amount | PartiallyRefunded |
| PartiallyRefunded | Refund remaining amount | Refunded |
| Refunded | Further refund | Rejected |
| Cancelled | Refund | Per policy, typically rejected |
| Pending | Refund | Rejected if not yet captured |

Test both valid and invalid transitions, while verifying events and ledger entries.

### 13.5. API Compatibility

Old clients may only recognize the `Refunded` enum. Determine:

- What state does API v1 map `PartiallyRefunded` to?
- Can v1 clients ignore unknown enums?
- How does API v2 return the new state?
- Do reports and partner integrations use exhaustive enums?
- Is a versioned endpoint or new field needed?

Do not automatically map `PartiallyRefunded` to `Refunded` if it misleads clients into thinking the full amount was refunded.

### 13.6. Migration

If adding a refund ledger:

- Create tables and indexes.
- Preserve existing order data.
- Backfill `refund_total` for previously refunded orders if source data is reliable.
- Reconcile refund totals between the ledger and historical data.
- Check for duplicate transactions.
- Verify old apps continue working during the expand phase.

If accurate backfill is not possible, define a legacy status or reconciliation process.

### 13.7. Regression Scope

Focused:

- Refund amount partitions and boundaries.
- State transitions and idempotency.
- Provider adapter contracts.
- Refund event schema.

Dependency:

- Order detail API/UI.
- Analytics and reports.
- Notifications.
- Authorization and support tooling.
- Migration/backfill.

Broad:

- Checkout and payment capture.
- Cancel and void.
- Order history.
- Reconciliation and financial reporting.

### 13.8. Expected Evidence

- Refund ledger consistent with provider results.
- Does not exceed captured amount.
- Duplicate requests do not create a second refund.
- Old consumers do not crash on new events per compatibility policy.
- UI accurately displays partial/full refunds.
- Reports do not double-count refunds.

## 14. Example: Changing an API Field From Optional to Required

Suppose a create-customer API has an optional `countryCode` field. A new requirement mandates `countryCode` for all new customers.

### 14.1. Caller Analysis

Locate:

- Web forms.
- Older mobile app versions.
- Partner API clients.
- CSV import jobs.
- Admin consoles.
- Test factories and seed data.

### 14.2. Semantics Analysis

Determine:

- Is a missing field treated differently from null?
- Is there a default based on IP address or locale?
- Which ISO standard does `countryCode` follow?
- Do existing customers need backfill?
- Must customer updates re-send the field?
- Is clearing `countryCode` allowed?

### 14.3. Tests to Consider

- Valid field.
- Missing field.
- Null.
- Empty string.
- Invalid format.
- Unsupported country code.
- Old callers omitting the field.
- Imports containing rows missing the field.
- Historical customers lacking the value.
- Partial updates omitting the field.

### 14.4. Compatibility

If API v1 remains supported, old behavior may need to be preserved or version-based validation applied. Do not switch a field to required in a schema without assessing old clients.

## 15. Analyzing Changes Over Deployment Time

Impact depends not only on the end state, but also on the deployment sequence.

### 15.1. Deployment Sequence

For each version, determine:

- Has the schema been expanded?
- Has the new provider been deployed?
- Has the new consumer been deployed?
- Are new event versions being emitted?
- Is backfill running or completed?
- Has the feature flag been enabled?

### 15.2. Mixed-Version Behavior

During rolling deployments, old and new instances may run concurrently. Tests must verify:

- Old instances reading new data.
- New instances reading old data.
- Whether concurrent writes by both versions conflict.
- Which version emits events.
- Whether caches retain old schemas.

### 15.3. Feature Flags

If new behavior is gated by a feature flag:

- Flag off keeps old behavior.
- Flag on enables new behavior.
- What are the semantics of toggling while a request is in flight?
- How is data created under flag on read when flag is off?
- Can the flag be rolled back without data loss?

### 15.4. Rollout and Canary

Canaries help detect defects on a subset of traffic. Choose appropriate metrics and stop conditions: error rate, latency, consumer lag, migration errors, or business invariants. Do not rely solely on process health checks.

### 15.5. Rollback and Forward Recovery

Verify rollback paths before release:

- Can old code read the new schema?
- Can new data be safely interpreted by old code?
- Must new writers be disabled before rollback?
- Which migrations are irreversible?
- Is there a reconciliation or restore plan?

## 16. Non-Functional Changes and Performance Impact

A contract or data model change may not alter functional results yet increase processing cost.

### 16.1. Queries and Indexes

Adding filter fields or joins can alter query plans. Check:

- Critical queries and frequencies.
- Existing indexes.
- Cardinality and selectivity.
- N+1 queries.
- Lock and transaction duration.
- Read/write amplification.

### 16.2. Payloads and Serialization

Adding nested fields or expanding responses can increase payload size, serialization cost, and network transfer. Check response sizes on small/large datasets.

### 16.3. Event Volume

Emitting more events or increasing update frequency can raise consumer lag, queue depth, and storage. Check throughput and backlog.

### 16.4. Migration Performance

Large backfills can compete for I/O with production workloads. Check batch size, throttling, lock duration, replication lag, and completion time.

### 16.5. When to Add Performance Regression Tests?

Add performance tests when changing:

- Query paths or indexes.
- Large payloads.
- Serialization or parsing.
- Event counts.
- Transaction boundaries.
- Locking or concurrency.
- Data volume or cardinality.

Full load tests are unnecessary for minor changes if dependencies and risks do not warrant them.

## 17. Impact on Security, Privacy, and Audit

Changes to requirements, APIs, or data models can alter access controls and data lifecycles.

### 17.1. Authorization

When adding new fields, actions, or states, determine:

- Which actors can read the field?
- Which actors can update the state?
- Do permissions depend on tenant, owner, or resource scope?
- Do admin overrides apply?
- Do API, UI, and background workers enforce the same policy?

Test at the true enforcement boundary. Hiding a UI button does not prove the backend rejects unauthorized requests.

### 17.2. Data Exposure

New fields may contain sensitive information. Check:

- API responses by role.
- Event payloads sent to consumers.
- Logs, traces, and metric labels.
- Exports, reports, and search indexes.
- Cache keys and cache invalidation.
- Data warehouses and retention.

A field not appearing on the UI is insufficient proof that data is not exposed.

### 17.3. Privacy and Retention

If a data model adds or modifies personal data, review:

- Purpose of collection.
- Consent and legal basis per applicable policy.
- Retention and deletion.
- Data exports.
- Masking and anonymization.
- Backups and replicas.
- Event replay and downstream copies.

Deleting data from a primary table does not guarantee removal of copies in caches, search indexes, event stores, or warehouses.

### 17.4. Audit Trail

Changes to states, permissions, or transactions may require audit events. Tests should verify actor, action, target, timestamp, correlation, and reason per contract—not merely whether a log string appears.

### 17.5. Security Regression

Prioritize tests for:

- Cross-tenant access.
- Mass assignment when adding fields.
- Over-posting or property-level authorization.
- Privilege escalation via new states.
- Data leakage through events or exports.
- Validation bypasses via background jobs or imports.

## 18. Impact on Historical Data and Data Quality

New schemas are typically applied to existing data. Historical data may contain missing values, invalid formats, or old semantics.

### 18.1. Profiling Data Before Migration

Gather statistics on:

- Total record count.
- Null/missing record count.
- Duplicates and orphans.
- Values outside the new domain.
- Distribution across states and time.
- Oldest/newest records.
- Percentage of unconvertible data.

Do not run migrations only against a few clean records.

### 18.2. Mapping Old Data to New

Define explicit mappings:

| Old Representation | New Representation | Rule |
|---|---|---|
| status = paid | Captured | If payment capture succeeded |
| status = refunded | Refunded | If total refund equals captured amount |
| status = refunded | PartiallyRefunded | Only when ledger proves partial refund |
| status = unknown | NeedsReview | Do not guess status |

This example is illustrative. Mappings must be confirmed by business owners, and ambiguous cases lacking evidence must stay in a dedicated review state.

### 18.3. Reconciliation

After migration, reconcile:

- Record counts before/after.
- Total amounts or quantities.
- Counts per state.
- Referential integrity.
- Aggregate and ledger totals.
- Sample records across data classes.

If data can change during backfill, reconciliation must specify snapshots, watermarks, or delta sync mechanisms.

### 18.4. Unconvertible Data

Do not assign arbitrary defaults just to let a migration pass. Route unconvertible records to an exception report, quarantine, or manual review workflow per policy. Tests must verify such records are neither lost nor misinterpreted.

### 18.5. Historical Behavior

A new rule change may apply only to new transactions. Determine whether historical data retains old semantics or is recalculated. If reports mix both periods, distinguish rule versions/effective dates.

## 19. Change Impact Analysis Process

The process below produces reviewable outputs before finalizing implementation and regression.

### 19.1. Step 1: Record the Change Request

Record Change ID, owner, reason, effective time, acceptance criteria, and expected scope.

### 19.2. Step 2: Identify Changed Elements

List modified requirements, fields, endpoints, schemas, events, states, rules, or configurations. Document before/after semantics.

### 19.3. Step 3: Find Producers and Consumers

Locate where changed elements are created, read, mapped, stored, emitted, received, displayed, and aggregated. Use source search, schema registries, configs, query inventories, and consumer inventories.

### 19.4. Step 4: Build the Dependency Graph

Trace direct and indirect dependencies. Assign statuses `Confirmed`, `Likely`, `Unknown`, or `Not affected` with evidence.

### 19.5. Step 5: Assess Compatibility

Evaluate API versions, event versions, schema migrations, mixed-version deployments, old clients, and rollback paths.

### 19.6. Step 6: Review Data and Migrations

Profile current data, define backfill/defaults/constraints, mappings, idempotency, reconciliation, and exception handling.

### 19.7. Step 7: Build a Risk Register

Assess impact, likelihood, propagation, detectability, and recovery. Record new risks and mitigations.

### 19.8. Step 8: Map Existing Tests

Link changed elements and affected behaviors to test IDs, assertions, test levels, and execution statuses.

### 19.9. Step 9: Decide Test Actions

For each test choose `Keep`, `Update`, `Add`, `Retire`, or `Investigate`. Every decision requires a rationale.

### 19.10. Step 10: Select Regression Scope

Choose focused, dependency, or broad regression based on risk and blast radius. Explicitly state which tests are not run and why.

### 19.11. Step 11: Confirm With Owners

Confirm external consumers, migrations, compatibility windows, policies, and unproven assumptions.

### 19.12. Step 12: Store Evidence and Update Traceability

Save diffs, dependency maps, test matrices, execution results, and limitations. Update links from changes to requirements, risks, and tests.

## 20. Change Impact Report Template

~~~text
Change ID:
Title:
Owner:
Reason / business objective:
Effective date:

Changed elements:
  - Requirement / rule:
  - API contract:
  - Data model / schema:
  - Event / message:
  - State / workflow:

Current behavior:
New behavior:
Behavior that must remain unchanged:

Direct dependencies:
Indirect dependencies:
External consumers:
Unknown dependencies:

Compatibility:
  - Old provider / new consumer:
  - New provider / old consumer:
  - Mixed-version deployment:
  - Deprecation window:

Data migration:
  - Backfill:
  - Default / null handling:
  - Constraints:
  - Reconciliation:
  - Rollback / recovery:

Risks and mitigations:
Affected requirements / invariants:
Affected tests:
  - Keep:
  - Update:
  - Add:
  - Retire:
  - Investigate:

Regression scope:
Execution evidence:
Open questions / assumptions:
Approvals / owner confirmations:
Limitations:
~~~

## 21. Test Impact Matrix Template

| Change ID | Changed element | Affected behavior | Risk | Test level | Test ID | Action | Evidence |
|---|---|---|---|---|---|---|---|
| CHG-01 | Order status enum | Parse new state | Consumer crash | Contract | API-COMP-04 | Add | Pending |
| CHG-01 | Refund transition | Partial refund | Ledger mismatch | Integration | REF-INT-12 | Add | Pending |
| CHG-01 | Order detail | Display state/amount | Incorrect UI | UI | UI-ORD-11 | Update | Pending |
| CHG-01 | Historical orders | Backfill status | Data corruption | Migration | MIG-REF-03 | Add | Pending |

IDs are illustrative. In real projects, each row should reference actual requirement/risk IDs and specific test results.

### 21.1. Action Statuses

- **Keep:** the test still protects the right behavior.
- **Update:** the test or fixture needs modification per the new contract.
- **Add:** a new test is needed for an uncovered behavior or risk.
- **Retire:** the test no longer protects a valid requirement.
- **Investigate:** dependencies or expected behaviors are still unclear.

### 21.2. Evidence Statuses

- Not run.
- Passed.
- Failed.
- Blocked.
- Invalid run.
- Waived with owner and reason.

Do not mark Passed when a test has not run or only underwent code review.

## 22. Anti-Patterns in Impact Analysis

| Anti-pattern | Consequence | Appropriate Practice |
|---|---|---|
| Searching only direct usages | Misses indirect consumers | Trace data flows, events, reports, and runtime configs |
| Assuming added fields are always backward compatible | Strict parser clients may fail | Verify against actual consumers |
| Changing semantics while keeping the same name | Consumers misinterpret while schema passes | Version or provide explicit mapping |
| Testing only the provider | Consumers may fail to parse | Two-sided contract tests |
| Checking only that migration completes | Data may be wrong or missing | Reconciliation and invariant checks |
| Non-idempotent backfill | Retries cause duplicates or overwrites | Test retries, checkpoints, and partial failures |
| Removing old fields right after deploy | Old instances or slow consumers break | Expand-and-contract |
| Fixing fixtures just to pass | New defaults hide missing data | Test null/missing/legacy cases separately |
| Running the full suite without risk mapping | Wastes time yet still misses gaps | Select regression by dependencies and impact |
| Running only focused tests for shared contracts | Misses blast radius | Dependency/broad regression |
| Retiring tests because they fail | May silence regression signals | Distinguish old contract vs. new bug |
| Omitting unknown dependencies | False assumptions about scope | Keep `Unknown` and assign owner to verify |
| Using change size to rank risk | Underestimates small, far-reaching changes | Rank by semantics and propagation |
| Untested rollback | Unable to recover safely | Test mixed-version and recovery paths |

## 23. Pre-Approval Change Checklist

- [ ] Change statement clearly describes before and after behavior.
- [ ] Changed elements have IDs and owners.
- [ ] Related requirements, APIs, schemas, events, and states are listed.
- [ ] Direct and indirect dependencies are identified.
- [ ] Producers, readers, writers, and consumers are identified.
- [ ] Runtime/configuration dependencies are considered.
- [ ] External consumers and their current versions are inventoried.
- [ ] API backward/forward compatibility is evaluated.
- [ ] Enums, nullability, defaults, and error contracts are checked.
- [ ] Event versions, ordering, duplicates, and replay are evaluated.
- [ ] Data model migrations have mapping and backfill plans.
- [ ] Null, missing, default, and historical data have clear semantics.
- [ ] Constraints, indexes, queries, and derived data are reviewed.
- [ ] Migrations include idempotency, checkpoints, and reconciliation.
- [ ] Mixed-version deployment and rollback are evaluated.
- [ ] Security, privacy, authorization, and audit are reviewed.
- [ ] Performance impact is considered when queries/payloads/events change.
- [ ] Existing tests are classified as Keep, Update, Add, Retire, or Investigate.
- [ ] Regression scope is based on risk and blast radius.
- [ ] Test data, fixtures, mocks, and contract fixtures are updated deliberately.
- [ ] All critical tests have assertions and execution evidence.
- [ ] Change-to-test traceability is complete bidirectionally.
- [ ] Unknown dependencies and assumptions have assigned owners.
- [ ] Open questions, limitations, and approvals are documented.

## 24. Principles for Concluding Impact

A good change impact report does not need to claim every component is affected. It must specify which components are affected, what evidence supports the conclusion, which tests verify it, and which parts remain uncertain.

When requirements change, compare rules and scenarios. When APIs change, check the provider alongside all consumers and versions. When data models change, inspect historical data, migrations, queries, and derived data. Then select regression scope according to blast radius and risk, maintaining traceability from change to tests and execution evidence.

Without a complete dependency map, impact cannot be declared closed. Keep unverified items in the `Unknown` state, request owner confirmation, and bound conclusions to available evidence. This practice helps teams detect regressions early, roll out changes compatibly in stages, and keep test suites focused on behaviors that can genuinely be affected.
