# Versioning a Capability While Maintaining Compatibility with Existing Services

An Internal Developer Platform (IDP) provides a self-service capability to create databases for services. The current API lets developers select a profile, environment, and owner. Many services already integrate this API into pipelines, templates, or custom automation. The platform team wants to add a backup policy, encryption profile, and automatic cleanup expiration. If the existing contract is changed directly, older clients may send requests missing new fields, parse responses against an old schema, or fail to understand new events. A single upgrade could break dozens of services even while the new portal works normally.

This hands-on lab walks you through upgrading a capability from version v1 to v2 while continuing to serve existing consumers. You will inventory consumers, define a compatibility promise, extend the contract additively, implement expand-migrate-contract, test across versions, roll out by cohort, monitor errors, and retire v1 only when sufficient evidence exists. The lab uses database provisioning as an example, though the method applies to service catalogs, templates, deployment workflows, self-service APIs, and platform events.

An **Internal Developer Platform** is an internal product enabling developers to self-serve service creation, resource provisioning, and deployment via standardized paths. The **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module explores service catalogs, templates, self-service APIs, guardrails, platform operations, and measuring developer experience. This lab belongs to the **Hands-on Labs** chapter and demonstrates executing a controlled capability version upgrade without disrupting active services.

This is a guided lab. Endpoint names, payloads, data, commands, and policies are illustrative examples; replace them with your organization's sandbox and contracts. Never run resource-creation/deletion commands on production. Before any migration with side effects, ensure you have a test environment, owner, backup/restore plan, and appropriate permissions.

> **Principle:** A capability may be upgraded multiple times while consumers migrate at their own pace. Keep the old contract working during the transition window, add new capabilities safely, measure per-version usage, and remove the old path only after verifying consumer migration, owner sign-off, and rollback/contingency plans.

## 1. Lab objectives and outcomes

After the lab, you will be able to:

1. Distinguish platform release, capability version, API version, schema version, template version, and event version.
2. Inventory consumers of an IDP capability.
3. Define backward compatibility and compatibility windows.
4. Evaluate breaking vs non-breaking changes.
5. Design a v2 contract that coexists with v1.
6. Apply expand-migrate-contract to APIs, database schemas, and event consumers.
7. Write contract tests and compatibility tests across multiple versions.
8. Use an adapter/translation layer to keep legacy consumers working.
9. Roll out by feature flag, canary, and cohort.
10. Monitor adoption, errors, latency, fallbacks, and consumer migration.
11. Design deprecation notices and retirement gates.
12. Build a rollback plan accounting for irreversible changes.
13. Complete a reviewable change plan and release record.

**Expected outcome:** a proposed v2 contract, compatibility matrix, consumer inventory, test matrix, rollout plan, dashboard/alert criteria, and v1 deprecation conditions. The lab does not require deploying to production.

## 2. Context and assumed architecture

Rental App has an IDP capability named **database-provisioning**. The capability lets developers request development databases using approved profiles. Current consumers include:

- Portal UI calling the API.
- Internal CLI used by developers.
- Service templates generating bootstrap workflows.
- Pipeline automation creating databases for integration tests.
- Several services calling the API directly.
- Event consumers receiving provisioning status to update the catalog.

API v1 has been running stably. The platform team wants to add:
- **backupPolicy:** approved backup profile.
- **encryptionProfile:** encryption configuration by data class.
- **expiresAt:** expiration timestamp for development resources.
- **ownerRef:** canonical owner identifier replacing free-form name strings in some workflows.

Legacy consumers do not send the new fields. Some parse responses using saved schemas; event consumers may reject events if they encounter unknown fields or event types.

### 2.1. Current-state diagram

~~~mermaid
flowchart LR
    P[Portal] --> API[Database Provisioning API v1]
    C[CLI] --> API
    T[Service Templates] --> API
    CI[CI Pipelines] --> API
    S[Existing Services] --> API
    API --> O[Provisioning Orchestrator]
    O --> DB[Database Provider]
    O --> E[Provisioning Events]
    E --> CAT[Service Catalog Consumer]
~~~

### 2.2. Lab boundaries

The lab focuses on the contract between consumers and the capability, plus associated workflows. Providers can be mocked or sandboxed. Do not alter the identity model, production IAM, or real data.

### 2.3. Assumptions to confirm before real-world application

- Consumers can be identified via gateway logs, client registries, repository searches, and owner records.
- v1 can still be served during the transition period.
- Providers support the new profiles or have mapping options.
- Staging environments and test data exist.
- Event consumers can be upgraded independently.
- Someone holds authority to approve deprecation.

If an assumption does not hold, adjust the plan prior to rollout.

## 3. Distinguish version types

Not all version numbers denote the same thing.

| Version | Scope | Example |
| --- | --- | --- |
| Platform release | Overall IDP release | 2026.12 |
| Capability version | Behavior/contract of a capability | database-provisioning v2 |
| API version | Endpoint contract | /api/v2/databases |
| Request/response schema | Payload structure | DatabaseRequestV2 |
| Event schema | Message structure | DatabaseReady.v2 |
| Template version | Generated scaffold/workflow | database-service-template 3.1 |
| Provider adapter version | Mapping to cloud/provider | managed-db-adapter 2.4 |

### 3.1. Intentional version independence

A platform release can contain many capability versions. Template versions can change without API versions changing. Event schemas can evolve under their own consumer contracts.

### 3.2. Do not bump versions for every single change

An optional field added to a response can be an additive change under your organization's compatibility policy. Changing a meaning or default can break behavior even when the schema is unchanged. Versioning decisions must rest on contract semantics and compatibility promises.

### 3.3. Record versions in metadata

Every request, job, and event needs enough metadata to identify the contract/capability version used. This helps investigate errors and analyze migrations.

## 4. Define the compatibility promise

Before designing v2, explicitly state what the system promises consumers.

Example compatibility policy:
- v1 consumers continue working during the published transition period.
- New response fields must not break consumers following tolerant-reader contracts.
- New request fields are optional or have clearly defined defaults in the v1-compatible path.
- Semantics of existing fields do not change silently.
- Do not delete/rename v1 fields before deprecation finishes.
- v1 events continue to be published or adapted during the support window.
- Breaking changes require a version boundary and migration guide.

### 4.1. Compatibility along which dimensions?

- **Backward compatibility:** new implementations continue understanding old requests/data.
- **Forward compatibility:** old consumers can handle certain unknown new data when contracts are designed for tolerant reading.
- **Source compatibility:** consumer code still compiles after SDK updates.
- **Behavioral compatibility:** outcomes and side effects match what consumers expect.
- **Operational compatibility:** SLOs, retries, idempotency, and support behaviors do not shift unexpectedly.

Never assume a change is compatible across all dimensions.

### 4.2. Compatibility matrix

| Producer | Consumer | Question |
| --- | --- | --- |
| API v1 | Client v1 | Can old clients call endpoints/parse responses? |
| API v2 | Client v2 | Can new clients use the new contract? |
| API v2 adapter | Client v1 | Do old clients keep working during the compatibility window? |
| Event v2 | Consumer v1 | Do old consumers reject unknown fields/types? |
| Template v3 | Previously generated services | Do existing services need regeneration? |
| Provider adapter v2 | Orchestrator v1 | Does the internal contract preserve semantics? |

### 4.3. Supporting multiple versions carries cost

Each supported version expands the test matrix, docs, observability, and maintenance. Compatibility windows need an owner, end conditions, and a retirement plan.

## 5. Inventory consumers before making changes

Do not start by editing the API. Start by finding out who uses the capability and how.

### 5.1. Inventory sources

- API gateway/client ID logs.
- Internal developer portal configurations.
- CLI release/installation telemetry.
- Template catalog and generated repository metadata.
- CI/CD pipeline definitions.
- Repository searches and dependency manifests.
- Event bus subscriptions.
- Service catalog ownership.
- Support tickets and integration docs.

### 5.2. Sample consumer inventory

| Consumer | Owner | Current version | Criticality | Migration approach |
| --- | --- | --- | --- | --- |
| Portal UI | Developer Experience | v1 | High | Update client to v2 |
| Internal CLI | Tooling team | v1 | Medium | Release compatible CLI |
| Template generator | IDP team | v1 | High | Publish new template version |
| Integration pipeline | Team Alpha | v1 | High | Coordinate pipeline update |
| Existing service A | Team A | v1 | Medium | Migrate with owner |
| Catalog event consumer | Catalog team | Event v1 | High | Tolerant reader/adapter |

### 5.3. Record consumers lacking clear owners

Old clients may sit in low-activity repositories or scheduled jobs. If owners are unidentified, migration cannot be declared complete simply because active usage dashboards look low.

### 5.4. Distinguish direct and transitive consumers

The portal may call the API directly; templates generate pipelines that call the API. A consumer may hide behind an SDK, shared library, or other automation. Map dependency chains where needed.

### 5.5. Account for unobservable consumers

Where client IDs or telemetry are insufficient, use repository searches and owner attestations. Log unknown consumers as a risk rather than assuming zero.

## 6. Define the v1 contract

Assume v1 accepts a request like:

~~~json
{
  "serviceId": "svc-rentals-api",
  "environment": "development",
  "profile": "standard",
  "region": "region-a"
}
~~~

v1 response:

~~~json
{
  "requestId": "req-1001",
  "status": "provisioning",
  "databaseId": "db-rentals-dev",
  "connectionStatus": "pending"
}
~~~

### 6.1. Document semantics, not just schema

- **serviceId:** canonical service ID.
- **environment:** accepts only policy-permitted environments.
- **profile:** profile published in the catalog.
- **region:** supported region.
- **status:** workflow state, not synonymous with database usability.
- **connectionStatus:** separate verification status.

### 6.2. Document invariants

For example:
- Every request has an idempotency key.
- `requestId` stays invariant across retries of the same logical request.
- `databaseId` appears only after the provider resource is created.
- `status=ready` occurs only after health/connection verification passes.
- Resources must have an owner and TTL per policy.

### 6.3. Document error behavior

Consumers need to know:
- HTTP status.
- Stable error codes.
- Retryable vs non-retryable.
- Retry-after/backoff guidance.
- Correlation IDs.
- How to check final state.

Changing error semantics can also be a breaking change.

## 7. Design the v2 contract additively

One option is creating a dedicated v2 API with an explicit schema while keeping a v1 facade during the transition window.

Illustrative v2 request:

~~~json
{
  "serviceId": "svc-rentals-api",
  "environment": "development",
  "profile": "standard",
  "region": "region-a",
  "backupPolicy": "dev-basic",
  "encryptionProfile": "managed-default",
  "expiresAt": "2026-12-15T00:00:00Z",
  "ownerRef": "team-rentals"
}
~~~

v2 response:

~~~json
{
  "requestId": "req-2001",
  "capabilityVersion": "2",
  "status": "provisioning",
  "database": {
    "id": "db-rentals-dev",
    "profile": "standard",
    "backupPolicy": "dev-basic",
    "encryptionProfile": "managed-default",
    "expiresAt": "2026-12-15T00:00:00Z"
  },
  "verification": {
    "connectionStatus": "pending"
  }
}
~~~

### 7.1. Optional fields need clear semantics

If a new field is omitted:
- Which default is applied?
- Does the default differ by environment/data class?
- Is it safe under policy?
- Does the consumer receive the effective value in the response?

Never use vague defaults or defaults dependent on UI state.

### 7.2. Server-side defaults

Defaults must be computed in the backend from trusted policy/catalog sources rather than trusting client declarations. Responses should return the effective configuration so consumers know exactly how the resource was created.

### 7.3. New fields must not alter old fields

If `profile=standard` previously implied specific backup behavior, do not silently change semantics when v2 adds `backupPolicy`. To change behavior, document and version separately.

### 7.4. Avoid arbitrary null and absent handling

Distinguish:
- Absent: consumer did not provide it.
- Null: consumer explicitly requested no value, if permitted by contract.
- Empty string: empty value, usually rejected if invalid.
- Defaulted: server selected a value.

Schemas and implementations must agree.

## 8. Classify breaking and non-breaking changes

| Change | Usually is | What to verify |
| --- | --- | --- |
| Add optional request field | Non-breaking if default is safe | Old server/SDK behavior |
| Add response field | Often non-breaking | Strict JSON/schema parsers |
| Add enum value | Potentially breaking | Exhaustive switch/enum validation |
| Rename/remove field | Breaking | Consumer migration |
| Change field type | Breaking | Serialization/SDKs |
| Change field meaning | Behaviorally breaking | Business logic |
| Change default | Potentially behaviorally breaking | Existing consumers |
| Change error code/status | Potentially breaking | Retry/error handling |
| Switch sync to async | Behaviorally/API breaking | Timeouts, polling, idempotency |
| Add required field | Breaking | Existing requests |
| Tighten validation | Potentially breaking | Historical payloads |
| Change event ordering | Behaviorally breaking | Consumer state machines |

### 8.1. Open enums

Consumers should handle unknown enum values when allowed by contract. For example, an unknown status can be displayed as unknown and prompt a refresh instead of crashing.

### 8.2. Unknown fields

Tolerant readers can ignore unused fields. However, strict schema validators or generated clients may reject them. Check real consumers before relying on tolerant behavior.

### 8.3. Semantic compatibility

Adding a field is not automatically safe if that field alters resource lifecycle or side effects. Compatibility reviews must cover both schema and behavior.

## 9. Expand-migrate-contract

A safe way to upgrade contracts is splitting into three phases.

~~~mermaid
flowchart LR
    E[Expand: add v2 and additive fields] --> M[Migrate: update consumers gradually]
    M --> C[Contract: retire v1 after evidence]
    E --> OLD[Keep v1 path working]
    M --> OLD
    C --> DONE[Single supported contract]
~~~

### 9.1. Expand

- Add v2 endpoints/schemas.
- Keep v1 endpoints running.
- Add new fields to internal models.
- Add adapters/default mappings.
- Publish docs and compatible SDKs.
- Add metrics distinguishing versions.

### 9.2. Migrate

- Move portal/CLI/templates first in priority order.
- Invite owners of critical consumers to migrate.
- Roll out by cohort.
- Run contract tests against v1/v2.
- Monitor errors, latency, fallbacks, and usage.

### 9.3. Contract

- Verify no valid consumers still use v1.
- Handle unknown/ownerless consumers.
- Send deprecation notices per policy.
- Maintain an exception process with expiries.
- Shut down v1 on the published schedule.
- Delete legacy adapters/code after retirement completes.

### 9.4. Why not do everything in one release?

Consumers have different lifecycles. A pipeline might update in days; a service might release quarterly. Coexistence avoids synchronized mass upgrades and overly large coordinated deployments.

## 10. Adapters and translation layers

Adapters let legacy consumers continue using the v1 contract while internal backends transition to the new model.

~~~mermaid
flowchart TD
    V1[Client v1] --> A[Compatibility adapter]
    V2[Client v2] --> B[v2 API handler]
    A --> N[Canonical capability model]
    B --> N
    N --> O[Orchestrator]
    O --> P[Provider adapter]
~~~

### 10.1. Adapter responsibilities

- Validate v1 payloads.
- Resolve default values per policy.
- Map v1 requests to the canonical internal model.
- Preserve promised error semantics.
- Convert responses back to v1 schemas.
- Emit version/client telemetry.
- Never elevate permissions or bypass policies.

### 10.2. Do not let adapters become a second business-logic layer

Business rules belong in the canonical service/domain layer. Adapters strictly translate contracts. If logic forks in two places, v1 and v2 may provision resources with unexpectedly different behaviors.

### 10.3. Mappings must be tested

For instance, v1 omits `backupPolicy`; the adapter maps it to the approved policy default. Test that v1 and v2 with equivalent effective configurations produce identical expected behavior given equivalent inputs.

### 10.4. Adapters need a sunset plan

Record owner, usage, error rate, cost, and retirement triggers. Do not leave adapters around forever simply because no one owns deleting them.

## 11. Upgrade database schemas safely

If a capability has an internal storage schema, schema migrations must also be compatible with both old and new code.

For example, adding `backup_policy` and `encryption_profile` to the database requests table.

### 11.1. Expand phase

- Add nullable columns or safe defaults per migration strategy.
- Deploy code that reads both old and new data.
- Do not drop or rename columns still read by old code.
- Backfill in bounded batches.
- Monitor locks, replication lag, and errors.

### 11.2. Migrate phase

- New code writes new fields.
- Read new fields with controlled fallback for legacy records.
- Backfill historical data if needed.
- Verify counts and effective values.
- Run dual-read/dual-write only with clear justification, idempotency, and reconciliation.

### 11.3. Contract phase

- Confirm all old instances stopped using legacy columns.
- Confirm backfill is finished.
- Only then drop/rename legacy columns in a separate release.
- Have backup/restore and rollback strategies.

### 11.4. Do not assume simple rollbacks

After writing new data or dropping old columns, rolling back a binary may not suffice. Migrations must stay compatible with both prior and subsequent code versions during the transition window.

## 12. Event schema evolution

Capabilities may emit events like `DatabaseProvisioningRequested`, `DatabaseReady`, and `DatabaseFailed` consumed by catalogs, notifications, or automation.

### 12.1. Adding fields to events

If adding `backupPolicy`, old consumers may:
- Ignore unknown fields.
- Reject under strict schemas.
- Fail deserialization.
- Misbehave due to generated enums/schemas.

Check actual consumer contracts.

### 12.2. Stable envelopes

An event envelope can include:
- `eventId`.
- `eventType`.
- `schemaVersion`.
- `occurredAt`.
- `producer`.
- `correlationId`.
- `subject`/`resourceRef`.
- `data`.

Keep shared metadata stable so routing and auditing do not depend on detailed payloads.

### 12.3. Version events when semantics change

If `DatabaseReady` changes meaning from provider-created to connection-verified, that is a semantic change. Create a new event type/version or retain the old event and emit a separate verification event.

### 12.4. Tolerant-reader consumers

Consumers should:
- Ignore unknown fields when safe.
- Handle unknown enums/states.
- Never assume optional fields are always present.
- Validate required fields.
- Quarantine invalid messages instead of crashing the whole consumer.

### 12.5. Schema registries and compatibility modes

If using a schema registry, pick the right compatibility mode (e.g. backward/full per contract and serialization format). Never choose a mode solely because it permits publishing; test with real consumers and version history.

## 13. Templates and generated services

Templates are a special kind of consumer: they produce code/configurations that outlive template updates.

### 13.1. Version templates independently

For example, `database-service-template` moving from 2.x to 3.x. Already-scaffolded services do not automatically change when the template catalog publishes a new version.

### 13.2. Generated code dependencies

Inventory:
- SDK/package versions.
- API endpoint versions.
- Event schemas.
- Workflow actions.
- CI pipeline steps.
- Configuration fields.
- Runtime libraries.

### 13.3. Do not blindly regenerate whole services

Generated repositories hold local customizations. Migrations need controlled patches, diff reviews, codemods where appropriate, and owner approvals.

### 13.4. Template migration guide

State:
- What changed.
- Which consumers/services need migration.
- Which fields/configs to add.
- Example commands/patches.
- Tests to run.
- Rollback paths.
- Support end date.

## 14. Compatibility tests

The test matrix must cover supported producer and consumer versions.

| Producer | Consumer | Expected |
| --- | --- | --- |
| API v1 | Client v1 | Pass |
| API v2 | Client v2 | Pass |
| API v2 adapter | Client v1 | Pass during compatibility window |
| Event v2 | Tolerant consumer v1 | Pass if contract permits |
| Event v2 | Strict consumer v1 | Must decide upfront; often needs adapter/dual publish |
| Template v3 | Newly generated service | Pass |
| Template v2 | Existing generated service | Existing workflows keep passing |
| Expanded DB schema | Old application instance | Pass |
| Expanded DB schema | New application instance | Pass |

### 14.1. Consumer-driven contract tests

Consumers specify the request/response/event behaviors they rely on. Providers run contract tests pre-release to catch incompatibilities.

### 14.2. Golden fixtures

Save representative v1/v2 payloads and expected behaviors. Use fixtures to test serialization/deserialization, defaults, and error mappings.

### 14.3. Negative tests

- Missing required fields.
- Unknown enums.
- Invalid profiles.
- Unsupported regions.
- Expired `expiresAt`.
- Wrong owner scope.
- Duplicate idempotency keys.
- Retries after timeouts.
- Consumers sending old schemas.

### 14.4. Test behavior, not just schema validation

A payload can pass JSON validation yet provision a resource with the wrong TTL/backup behavior. Verify effective configurations in the provider sandbox.

## 15. Hands-on: build a compatibility matrix

Create a table in the issue/change record with these columns:

| Consumer | Owner | Current version | Target version | Criticality | Test evidence | Migration status |
| --- | --- | --- | --- | --- | --- | --- |
| Portal | DX team | v1 | v2 | High | Contract + E2E | Planned |
| CLI | Tooling | v1 | v2 | Medium | CLI integration | Planned |
| Template | IDP | v1 | v2 | High | Generated repo test | Planned |
| Pipeline | Team Alpha | v1 | v2 | High | Sandbox pipeline | Pending |
| Catalog event consumer | Catalog team | Event v1 | Event v2 | High | Schema contract | Pending |
| Legacy service | Team Beta | v1 | v2 | Medium | Owner attestation | Unknown |

### 15.1. Exercise

1. List all consumers of `database-provisioning`.
2. Assign owners and criticalities.
3. Distinguish active, dormant, and unknown consumers.
4. Identify current versions and dependency paths.
5. Record required test evidence.
6. Set migration statuses.
7. Identify which consumers need manual coordination.

### 15.2. Inventory completion condition

Never let an `Unknown` row automatically flip to `Migrated`. Every unknown needs investigation, an owner, or documented risk acceptance.

## 16. Rollout by feature flag and cohort

Once v2 passes contract tests, rollout can proceed incrementally.

~~~mermaid
flowchart TD
    DEV[Internal dev sandbox] --> INT[Platform integration tests]
    INT --> PILOT[Small pilot cohort]
    PILOT --> CANARY[Canary consumers]
    CANARY --> WIDE[Broader rollout]
    WIDE --> DEPRECATE[Deprecation window]
    DEPRECATE --> RETIRE[Retire v1]
    PILOT -->|Guardrail breach| STOP[Pause / rollback]
    CANARY -->|Error or latency regression| STOP
    WIDE -->|Critical incident| STOP
~~~

### 16.1. Feature flag scope

Flags can be scoped by:
- Team.
- Consumer client ID.
- Capability.
- Environment.
- Service class.
- Percentage/cohort.

Flags must be enforced server-side, not purely in the UI.

### 16.2. Canary selection

Pick consumers with cooperative owners, solid test coverage, and representative workloads. Do not choose only the easiest consumer; include one with a different integration path to test generality.

### 16.3. Shadow validation

If safe, compute the v2 effective configuration in parallel without triggering side effects and compare with v1 results. Never send two provisioning commands creating two real resources without clear idempotency and cleanup.

### 16.4. Dual-run and dual-publish

Use only when needed and strictly controlled:
- Prevent duplicate resources.
- Link correlation IDs.
- Consumers must be idempotent.
- Define a single source of truth for state.
- Set a clear stop condition for dual-run.

### 16.5. Rollout gates

Each cohort expands only when tests, error rates, latency, task success, and guardrails meet agreed criteria.

## 17. Telemetry and migration dashboards

You need visibility into both capability health and migration progress.

### 17.1. Version usage

- Request count by API/capability version.
- Unique consumer IDs by version.
- Event consumer/schema versions.
- Template versions scaffolded.
- CLI/SDK versions.
- Legacy adapter request count.

### 17.2. Reliability

- 4xx/5xx by client/version.
- Contract validation failures.
- Provider failures/retries.
- p50/p90 latency.
- Queue age.
- Idempotency conflicts.
- Event lag/dead-letter count.
- Resource verification failures.

### 17.3. Compatibility signals

- Unknown field/enum handling.
- Consumer parse errors.
- Fallback/default usage.
- Adapter conversion errors.
- Missing required v2 values.
- Uninventoried consumers.
- v1 traffic from unidentified clients.

### 17.4. Business/workflow outcomes

- Request-to-usable time.
- Manual interventions.
- Task success.
- Rework.
- Support contacts.
- Resource cleanup compliance.

### 17.5. Dashboard segmentation

Segment by consumer, owner, environment, capability version, region, and service class. Aggregate traffic can hide a single critical consumer failing.

## 18. Deprecation and retirement of v1

Deprecation announces that a version will stop being recommended/supported on a schedule. Retirement is when the endpoint/event/contract actually stops working.

### 18.1. Before announcing

- Inventory has owners.
- Migration guide is ready.
- Replacement path is running.
- Contract tests pass.
- Support channels and exception processes are clear.
- Timeline is approved.

### 18.2. Deprecation notice

The notice must state:
- Version being deprecated.
- Reason.
- Affected consumers.
- Replacement version.
- Breaking changes.
- Migration steps.
- Support end date.
- Retirement date.
- Contact/owner.
- How to request an exception.

### 18.3. Deprecation headers/metadata

For HTTP APIs, use headers or API catalog metadata to signal deprecation/sunset per organizational convention. Ensure clients and gateways do not strip important metadata.

### 18.4. Retirement gate

Do not retire v1 solely because traffic share is low. Require:
- Zero active critical consumers.
- Consumer owners confirm migration or exception.
- Unknown consumers investigated.
- Sufficient v2 capacity/SLOs.
- No unresolved compatibility incidents.
- Approved rollback/contingency.
- Audit/log retention requirements met.

### 18.5. Time-bound exceptions

If a consumer cannot migrate yet, exceptions need an owner, reason, risk assessment, compensating controls, and an expiry date. Avoid indefinite exceptions.

## 19. Rollback and recovery

Rollback strategies must be designed prior to rollout.

### 19.1. Application rollback

- Disable feature flags for the cohort.
- Route consumers back to the v1 adapter/path.
- Revert API deployment if schemas are compatible.
- Keep the v1 traffic path active during the compatibility window.

### 19.2. Data/schema rollback

If columns were added, you can usually keep new columns and run old code when expand migrations are compatible. Do not rush to drop columns or run destructive reverse migrations.

### 19.3. Provider behavior rollback

If v2 changed backup/encryption/TTL defaults, never auto-delete resources or reset configurations. Corrective migrations and owner approvals may be needed.

### 19.4. Rollback is not always reversal

Some side effects are irreversible, such as creating external resources, rotating credentials, or changing data formats. Use forward-fix/reconciliation when reversal is unsafe.

### 19.5. Recovery checklist

- Stop rollout.
- Preserve logs/correlation IDs.
- Identify affected consumers/resources.
- Restore compatible routing.
- Reconcile resource states.
- Verify permissions/data/backups.
- Notify owners.
- Document incident and follow-ups.

## 20. Lab execution: hands-on steps

Execute in the sandbox. Record results in a change record or lab document.

### Step 1 — Capture current state

1. Identify the v1 API/capability contract.
2. Gather a few sanitized request/response fixtures.
3. Document endpoints, auth model, error codes, and idempotency behavior.
4. List event types and schema versions.
5. Record relevant template/SDK/CLI versions.
6. Establish baseline metrics and current dashboards.

**Deliverable:** v1 contract snapshot and baseline notes.

### Step 2 — Build consumer inventory

1. Inspect gateway/client logs.
2. Search repositories for SDK/API references.
3. List templates, pipelines, and event subscribers.
4. Assign owners, criticalities, and versions.
5. Flag dormant/unknown consumers.
6. Finalize proposed compatibility window.

**Deliverable:** consumer inventory and dependency map.

### Step 3 — Design the v2 contract

1. Add `backupPolicy`, `encryptionProfile`, `expiresAt`, and `ownerRef`.
2. Define required/optional/default semantics.
3. Define error/status semantics.
4. Choose endpoint/version boundaries.
5. Define event schema/version behaviors.
6. Review the breaking-change matrix.
7. Draft a migration guide.

**Deliverable:** v2 request/response/event contract.

### Step 4 — Build adapters and implementation

1. Keep the v1 handler.
2. Create the v2 handler.
3. Translate both to the canonical internal model.
4. Map v1 defaults from trusted policy sources.
5. Preserve v1 error semantics.
6. Emit client/capability versions.
7. Enforce idempotency and policies on both paths.

**Deliverable:** compatibility adapter and canonical model.

### Step 5 — Write tests

1. v1/v2 contract tests.
2. Consumer-driven tests for critical clients.
3. Schema/event compatibility tests.
4. Unknown field/enum tests.
5. Idempotency/retry tests.
6. Policy/authorization tests.
7. Provider sandbox verification.
8. Rollback smoke test.

**Deliverable:** test matrix with evidence and known gaps.

### Step 6 — Canary rollout

1. Enable v2 for the internal sandbox.
2. Select a pilot cohort.
3. Monitor errors/latency/fallbacks.
4. Verify effective configurations at providers.
5. Expand cohort by cohort as gates pass.
6. Pause on guardrail breaches.
7. Record issues and decisions.

**Deliverable:** canary report and rollout decision.

### Step 7 — Migrate consumers

1. Update the portal.
2. Publish new CLI/SDK.
3. Publish new template version.
4. Coordinate with pipeline/service owners.
5. Migrate event consumers.
6. Monitor v1 traffic and owner confirmations.
7. Handle unknown/exception consumers.

**Deliverable:** migration tracker.

### Step 8 — Deprecate/retire decision

1. Check retirement gates.
2. Send notices per policy.
3. Confirm exceptions have expiries.
4. Review SLO/incident history.
5. Approve retirement.
6. Disable v1 in the sandbox.
7. Verify zero remaining dependencies.
8. Only then open a separate change for production retirement.

**Deliverable:** deprecation/retirement decision record.

## 21. Acceptance criteria

The lab is complete when the following conditions are met:

- [ ] Consumer inventory has owner, version, and criticality.
- [ ] Unknown consumers are documented with a verification plan.
- [ ] v1 contract snapshot is saved.
- [ ] v2 contract defines semantics for optional/default/null fields.
- [ ] Breaking/non-breaking review is complete.
- [ ] v1 path stays operational during the compatibility window.
- [ ] v1 and v2 map to a canonical internal model.
- [ ] Event consumer behavior with unknown fields/types has been tested.
- [ ] Database schema migrations use expand-migrate-contract where needed.
- [ ] Contract/consumer/provider tests have evidence.
- [ ] Rollout defines cohorts, gates, and pause conditions.
- [ ] Dashboards differentiate versions and consumers.
- [ ] Rollback/recovery plan is reviewed.
- [ ] Deprecation notice includes migration guide and dates.
- [ ] Retirement gate has owner approvals and an exception process.
- [ ] No policy/security guardrails were weakened to preserve compatibility.

## 22. Extension exercises

### 22.1. Introduce an intentional breaking change

Suppose v3 wants to change `profile` into a `databasePlan` object and alter the status model. Do the following:
1. Write the breaking-change rationale.
2. Pick the API version boundary.
3. Design v1/v2 adapters to the canonical model.
4. Set the migration order.
5. Define retirement gates.

### 22.2. Strict-schema event consumers

An old consumer rejects unknown fields. Compare:
- Dual-publishing v1/v2 event types.
- Separate topics.
- Adapter/transformer.
- Updating consumers before producers.

Discuss trade-offs in ordering, duplication, operational complexity, and deprecation.

### 22.3. Forked templates

A team forked template v1 and heavily customized it. Do the following:
- Identify remaining dependencies.
- Compare the generated repository against upstream.
- Choose manual migration vs codemod.
- Write post-migration tests.
- Record owner approval.

### 22.4. Ownerless consumers

A v1 client still sends traffic, yet no owner can be found. Propose how to:
- Correlate client IDs with sources/repositories.
- Distinguish automation traffic from user traffic.
- Escalate contacts per governance.
- Bound risks and exceptions.
- Avoid retiring before understanding side effects.

## 23. Common mistakes when upgrading versions

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Mutating v1 contract in place | Old clients fail | Version boundaries/coexistence |
| Inventorying only the portal | Misses API/CLI/pipelines | Multi-source consumer discovery |
| Adding a required field | Old requests become invalid | Optional/defaults or new version |
| Silently changing defaults | Behavior drift | Effective config and explicit contracts |
| Adding enum values with strict consumers | Deserialization failures | Unknown enum tests/versioning |
| Removing fields too early | Consumer runtime failures | Deprecation gates |
| Breaking error semantics | Retry storms or silent failures | Stable error contracts |
| Testing only schemas | Wrong side effects | Provider behavior tests |
| Testing only new consumers | Legacy consumers break | Compatibility matrix |
| Non-idempotent dual-runs | Duplicate resources | Idempotency/reconciliation |
| Updating templates while forgetting generated repos | Old services never migrate | Generated consumer inventory |
| Unversioned event schemas | Hard for consumers to evolve | Envelope/schema policy |
| Rolling back destructive migrations | Unrecoverable state | Expand-first/forward recovery |
| Not measuring version usage | Unknown who still uses v1 | Per-client telemetry |
| Retiring based on low traffic | Misses dormant consumers | Owner attestation/unknown handling |
| Ownerless adapters | Legacy path lives forever | Sunset triggers |
| Frontend-only feature flags | API bypasses rollout gates | Server-side feature control |
| Exceptions without expiry | Indefinite legacy support | Time-bound exceptions |
| No published sunset | Consumers caught by surprise | Deprecation notices |
| Mixing platform and capability versions | Hard to debug compatibility | Independent version metadata |

## 24. Sample release/change record

~~~yaml
change:
  id: idp-database-capability-v2
  capability: database-provisioning
  fromVersion: "1"
  toVersion: "2"
  compatibility:
    v1Supported: true
    coexistenceWindow: "90 days (example)"
    deprecationNoticeAt: "2027-01-15"
    plannedRetirementAt: "2027-04-15"
  rollout:
    strategy: cohort
    initialCohort:
      - platform-sandbox
      - team-alpha-dev
    pauseConditions:
      - critical-authorization-failure
      - provider-error-budget-breach
      - duplicate-resource-detected
  validation:
    contractTests: pending
    consumerTests: pending
    providerSandbox: pending
    rollbackExercise: pending
  ownership:
    capabilityOwner: team-idp
    apiOwner: team-platform-api
    consumerCoordination: team-developer-experience
  decision: proposed
~~~

Dates and statuses are illustrative examples. Never treat an illustrative change record as an actual deprecation schedule.

## 25. Summary

Upgrading an IDP capability version is more than changing an endpoint or adding a field. Consumers can live in portals, CLIs, templates, generated repositories, pipelines, services, and event subscribers; each consumer has its own owner, lifecycle, and upgrade pace. Therefore, inventory first, define a compatibility promise, and separate platform release, capability, API, schema, event, and template versions.

Expand-migrate-contract lets a new capability coexist with the old contract: expand the backend and adapters, migrate consumers by cohort, and retire v1 only with evidence of usage, owner sign-off, test coverage, exception handling, and rollback readiness. Schema/API/event evolution must keep semantics clear; optional fields, defaults, unknown enums, error behaviors, and async workflows can all cause breaking behavior even when payloads look compatible.

In this lab, you inventoried consumers, captured a v1 contract, designed v2, built a compatibility matrix, defined tests and rollout gates, and structured a retirement decision. In practice, monitor errors per consumer/version, maintain security and reliability guardrails, and never use low traffic as sole proof that no consumers remain.

When service catalogs, templates, self-service APIs, and deployment workflows have clear versioning policies, consumer migrations have owners, and compatibility is verified through tests and telemetry, **an Internal Developer Platform can evolve continuously while keeping active services running smoothly, reducing big-bang upgrade risk, and creating controlled transition paths**.
