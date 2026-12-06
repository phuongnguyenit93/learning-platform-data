# Checking Compatibility Between New Versions, Old Versions, and Dependencies

A production release rarely has only a single version active at one time. During a rolling deployment, some instances already run new code while others still run old code. Background workers may be upgraded after the API. Mobile clients may continue sending requests from versions released months earlier. A dependent service may have updated its API or schema before consumers are updated.

If a new version is compatible only with a new dependency while old instances still remain in the rollout, a slice of traffic may fail. If a producer starts emitting events with values old consumers do not understand, messages may land in dead-letter queues. If a binary is rolled back after schemas or configurations changed incompatibly, the old version may fail to start or corrupt data.

**Compatibility** is the ability of two or more component versions to continue exchanging data and fulfilling defined contracts throughout a transition period. Compatibility checks must cover applications, APIs, database schemas, events/messages, configuration, runtimes, libraries, and dependent services.

In Operational Readiness, the team must prove that old and new versions can coexist under the planned rollout order, dependencies meet each version's requirements, and safe rollback or roll-forward paths exist if the release misses objectives.

## 1. Compatibility Has Multiple Dimensions

An application version does not interact solely with a single database. It may call internal and external APIs, emit messages, read configurations, rely on runtimes, native libraries, identity providers, caches, storage, and monitoring agents.

Dimensions of compatibility typically requiring verification:

| Dimension | What to Verify | Example Risk |
|---|---|---|
| Application version | Can old and new code run concurrently during rollout? | New instances write formats old instances cannot read |
| API contract | Do providers and consumers understand each other's requests/responses? | Changed field type or new enum breaks old clients |
| Database schema | Can old/new code operate against the existing schema? | A column is dropped while old workers still query it |
| Event/message schema | Do producers and consumers understand old/new payloads? | Consumers fail to handle events with new fields or values |
| Configuration | Are keys, types, defaults, and semantics compatible? | New code requires a key not yet provisioned on all instances |
| Dependency version | Do libraries, services, and providers satisfy contracts? | A new SDK drops an API still used by old code |
| Runtime/platform | Does the binary run on the target runtime, OS, kernel, or architecture? | A new image requires a libc or CPU instruction absent on nodes |
| Security/identity | Are tokens, certificates, ciphers, and permissions compatible? | Certificate rotation prevents certain clients from authenticating |
| Operations | Do agents, log formats, metrics, and health checks understand the new version? | Dashboards lose metrics after renaming labels |

Do not conclude "compatible" merely because the new application boots. Verify actual communication paths and intermediate states when multiple versions coexist.

## 2. Backward Compatibility and Forward Compatibility

These two terms describe the direction of compatibility across versions:

- **Backward compatibility:** the new version still understands or continues supporting data, requests, or behaviors from the old version.
- **Forward compatibility:** the old version can safely ignore or handle data, fields, or behaviors produced by the new version.

JSON example:

Old version sends:

~~~json
{
  "orderId": "O-100",
  "status": "PAID"
}
~~~

New version adds an optional field:

~~~json
{
  "orderId": "O-100",
  "status": "PAID",
  "source": "mobile"
}
~~~

If old consumers ignore unknown fields, the change can be forward-compatible. If consumers enforce strict schemas and reject unfamiliar fields, even an additive change can break old consumers.

Conversely, new consumers must continue reading old payloads where the `source` field does not yet exist. That is backward compatibility. It may apply a well-defined default, though it should not assume a missing field equals a specific value unless semantics allow it.

Compatibility must be assessed against actual producer and consumer contracts, not merely whether a change looks additive.

## 3. Building a Compatibility Matrix

A compatibility matrix specifies which version combinations are allowed to operate together. It forms the basis for determining deployment order and rollback limits.

Example for an API Service and Payment Service:

| Consumer | Payment API v1 | Payment API v2 | Conclusion |
|---|---|---|---|
| Order API v1 | Tested, supported | Does not support new fields/contract | Use v1 only |
| Order API v2 | Supported in compatibility mode | Tested | Can roll out incrementally |
| Worker v1 | Supported | Does not understand new responses | Upgrade worker before switching provider |
| Worker v2 | Supported | Supported | Can use both during transition |

The matrix should reflect at least:

- Application and worker versions.
- Database schema versions.
- Dependency API or event schema versions.
- Mandatory configuration and feature flags.
- Runtimes, base images, and critical libraries.
- Test results for each supported combination.
- Forbidden combinations and rationale.

Testing every conceivable combination is unnecessary when components are independent. However, test combinations that can genuinely arise during rollouts, rollbacks, failovers, and daily operations.

### Basic Rollout Matrix

For an additive schema change, a minimal matrix might look like:

| Application | Old Schema | Expanded Schema | Contracted Schema |
|---|---|---|---|
| Old app | Current operation | Must continue operating | Not allowed if still dependent on old schema |
| Compatible app | Only if designed to support | Operational | Not necessarily supported |
| New app | Only if compatible fallback exists | Target operation | Operational if legacy code is removed |

Adjust this matrix to the actual migration. After contraction, do not assume the old app can still roll back to a removed schema.

## 4. Verifying Rollout Ordering

A safe sequence typically expands compatibility first, then transitions consumers and producers step by step:

~~~mermaid
flowchart TD
    A[Inventory versions and dependencies] --> B[Expand API/schema/config contract]
    B --> C[Deploy backward-compatible consumers]
    C --> D[Verify old and new consumers]
    D --> E[Deploy new producers or providers]
    E --> F[Shift traffic progressively]
    F --> G[Observe errors and compatibility signals]
    G --> H{All consumers migrated?}
    H -->|No| G
    H -->|Yes| I[Retire old contract after support window]
    I --> J[Verify and close release]
~~~

Exact ordering depends on change direction. If a new provider still supports the old API, the provider can upgrade first. If new consumers require a new API, ensure the provider is deployed and compatible before shifting traffic to new consumers.

In message-driven systems, consumers usually must be upgraded to understand new payloads before producers emit them. If old consumers remain active, producers must continue emitting formats old consumers understand or implement separate versioning/routing mechanisms.

Do not rely on one universal deployment order for all changes. Write the specific sequence into the release plan and verify each intermediate state.

## 5. API Compatibility

An API contract encompasses methods, paths, headers, authentication, request/response schemas, status codes, error formats, pagination, ordering, and business semantics.

### Generally Compatible Changes

The following changes carry lower risk if consumers follow the contract:

- Adding a new endpoint without altering existing endpoints.
- Adding optional response fields when old consumers ignore unknown fields.
- Adding optional request fields with well-defined defaults.
- Adding non-mandatory metadata or headers.
- Increasing limits in ways that preserve current semantics.

### Potentially Breaking Changes

- Removing or renaming fields.
- Changing data types or formats.
- Changing units, timezones, or rounding behavior.
- Altering the meaning of status codes or error codes.
- Changing an optional field to required or vice versa.
- Adding enum values when consumers use exhaustive switches.
- Changing default ordering or pagination semantics.
- Altering authentication scopes, token audiences, or certificate trust.
- Lowering rate limits or timeouts without notice.

A change can preserve the schema yet still break compatibility by changing semantics. For instance, an `amount` field previously denominated in VND is returned in thousands of VND by a new version; the numeric type is unchanged, but its meaning changed.

## 6. Checking API and Message Schemas

Schema validation should be automated in CI and release workflows.

For JSON or REST:

- Check required/optional fields.
- Check types, formats, ranges, and nullability.
- Check enum values and handling of unknown values.
- Check unknown field policies.
- Check error responses and status codes.
- Check defaults and semantics when fields are missing.

For Protocol Buffers:

- Never reuse deleted field numbers.
- Mark removed fields with reserved names/numbers per rules.
- Preserve compatible wire types and semantics.
- Test how old consumers handle new fields and new enum values.

For Avro or schema registries:

- Choose backward, forward, or full compatibility per rollout direction.
- Check defaults for new fields per format rules.
- Verify registered producer and consumer schemas.
- Do not treat successful schema registration as proof that every real consumer handles payloads properly.

For events:

- Preserve event ID, aggregate ID, and version.
- Never alter the meaning of emitted event types.
- Maintain readability of historical events during replay periods.
- Define how consumers handle unknown events/fields.
- Check ordering and partition keys.

## 7. Database Schema Compatibility

New and old code often access the database simultaneously during rollout. Thus, the schema must remain compatible with both versions throughout the transition window.

Additive changes like adding nullable columns or new tables are typically easier to deploy, yet still require assessing locks, defaults, indexes, and constraints for the specific database.

Breaking changes such as renaming/dropping columns, changing data types, altering semantics, or adding incompatible constraints must be split into steps:

1. Expand the schema in a way old code still functions.
2. Deploy code compatible with both old and new structures.
3. Migrate data and verify invariants.
4. Switch read/write paths.
5. Confirm no old consumers remain.
6. Contract old structures in a separate release.

Do not bundle schema contraction into the initial deployment of new code. Allow an observation period and gather evidence that no old dependencies remain.

### Compatibility Between Migrations and Rollback

Binary rollback is safe only if the current schema still supports the old binary. Additive migrations may permit code rollback; migrations that drop data or transform it lossily can make rollback unviable.

Release plans must record:

- Before and after schema versions.
- Which binaries are compatible with each schema.
- Which migrations are reversible.
- Which migrations can only roll forward.
- The last point at which binary rollback remains safe.
- How to recover data if migrations cause discrepancies.

## 8. Event and Message Queue Compatibility

Messages can sit in brokers, retry queues, or dead-letter queues longer than the rollout duration. New consumers may receive events produced by old producers hours or days earlier.

Consumers need a multi-version reading strategy:

- Read the current event schema and older versions still within retention.
- Upcast or transform old payloads into the new internal model if needed.
- Safely ignore unfamiliar non-critical fields.
- Explicitly reject events that cannot be processed safely.
- Log unsupported versions and route them to dead-letter or controlled quarantine.
- Never drop events simply because a new consumer does not yet understand a schema.

Producers must keep contracts stable within support windows. When changing event types or semantics, create a new event version and specify when the old version will stop being emitted.

For messages with side effects, compatibility must pair with idempotency. A new consumer might read old events yet still process duplicates without deduplication.

## 9. Dependency Compatibility

A dependency can be a library, runtime, database, API service, message broker, identity provider, cloud service, agent, or operating system. Verify both direct and transitive dependencies.

For each dependency, record:

- Name, owner, version, and source.
- Supported version range.
- API or protocol used.
- Required runtime, OS, architecture, and native libraries.
- Authentication, TLS, and certificate requirements.
- Quotas, rate limits, timeouts, and retry behavior.
- Deprecations, end-of-support dates, and upgrade schedules.
- Fallback or degradation options if the dependency is unavailable.

Do not check direct packages alone. One library can pull in a transitive dependency with a major version bump or new runtime requirement. Lockfiles, dependency trees, and SBOMs help trace components actually inside the artifact.

### Version Pinning and Version Ranges

Exact version pinning supports reproducible builds and prevents unintended changes. Version ranges allow receiving patch updates within chosen bounds, yet can cause two builds to produce different artifacts if dependency resolution is not locked.

A practical approach:

- Pin or lock dependencies in released artifacts.
- Automatically update patch/minor versions in testing branches.
- Test major upgrades separately with compatibility tests.
- Monitor security advisories and end-of-support notices.
- Record actual versions in the release manifest.

Semantic Versioning helps gauge change scope if providers adhere strictly to the contract. Never rely solely on version numbers to conclude safety; inspect changelogs, API diffs, deprecations, and tests.

## 10. Runtime and Execution Platform

A binary can be API-compatible yet incompatible with the runtime or deployment environment.

Verify:

- Runtime version and language level.
- OS distribution, kernel, and libc.
- CPU architecture and instruction set.
- Container base image and native packages.
- TLS libraries, cipher suites, and CA bundles.
- Kubernetes API versions, admission policies, and CRDs.
- Database drivers and protocol versions.
- Logging, metrics, and tracing agents.

For example, a newly built image may require a newer libc version than production nodes provide. Builds and unit tests pass, yet containers crash immediately on older nodes.

With Kubernetes, a manifest might use an API version deprecated in a newer cluster. Conversely, a new controller might generate fields an older admission policy or operator does not understand. Validate manifests against the exact target cluster version and related CRDs/operators.

## 11. Configuration and Feature Flag Compatibility

New code may require new configurations, renamed keys, or altered value semantics. If keys are not provisioned across the entire environment, some instances may fail to boot.

Principles:

- Add new keys with safe defaults or optional status before code depends on them.
- Deploy configuration before enabling code paths requiring new keys.
- Retain old keys while old code remains running.
- Validate key types, ranges, and semantics.
- Record the configuration revision used by each instance.
- Never enable a feature flag before all required dependencies are ready.
- Maintain a way to disable the flag if new behavior fails.

Feature flags decouple code deployment from feature activation, but do not automatically fix schema or API incompatibilities. If new code has written data in a format old code cannot read, disabling the flag may not restore prior state.

## 12. Client Compatibility and Support Windows

Servers do not fully control when clients upgrade. Mobile apps, desktop clients, partner integrations, or customer-installed agents can span multiple versions for long periods.

Services must define:

- Which client versions remain supported.
- Deprecation notice periods.
- Minimum supported version policies.
- How old clients are detected via version headers or capabilities.
- Behavior when clients send unsupported fields or enum values.
- Communication and coordination workflows with partners.
- How to handle clients unable to upgrade immediately.

Do not rely purely on client-supplied User-Agent or version strings for authorization. Version metadata selects contracts or supports observability; it does not replace authentication and authorization.

When retiring an old API, maintain a warning phase, dashboards tracking remaining consumer volume, owner notifications, and an approved decommissioning plan.

## 13. Compatibility Testing

Unit tests for individual versions are insufficient to prove two versions interact properly. Test at the boundaries between producers, consumers, and dependencies.

Test types:

| Test | Purpose | Evidence |
|---|---|---|
| Schema compatibility check | Detect schema changes breaking contracts | API/event schema diffs in CI |
| Consumer-driven contract test | Confirm providers meet consumer expectations | Contract verification results |
| Provider contract test | Verify response and error contracts | Provider test reports |
| Integration test | Test multiple components at specific versions | Test matrix and environment manifest |
| Backward/forward compatibility test | Read data or messages from old/new versions | Old/new fixtures and results |
| Rolling deployment test | Verify old/new instances operate concurrently | Deployment simulation |
| Rollback test | Verify old binaries run against current schema/config | Rollback rehearsal |
| Runtime compatibility test | Verify artifacts run on target runtime/platform | Image/runtime test |
| Smoke test | Check main flows after rollout | Synthetic transactions and health results |

### Consumer-Driven Contract Testing

Consumer-driven contract tests capture how consumers actually use providers: endpoints, fields, headers, errors, and required semantics. Providers verify these contracts prior to release.

Contract tests catch providers inadvertently changing fields or status codes. However, they do not replace integration tests with real authentication, networks, databases, and runtimes. Update contracts when consumer needs change and ensure they represent critical consumers.

### Testing with Historical Fixtures

Store representative payloads, events, or records from supported versions. When modifying parsers or schemas, run tests reading historical fixtures to catch regressions.

Sanitize fixtures of sensitive data. Never commit tokens, personal information, or raw production data into test repositories.

## 14. Progressive Delivery and Rollout Checks

Even when pre-release tests pass, production can differ from test environments. Progressive delivery bounds change scope and creates opportunities to stop before impact widens.

Strategies:

- **Rolling deployment:** replace instances in waves; requires compatibility between old and new versions.
- **Blue/green:** run two environments and shift traffic under control; requires assessing shared databases and side effects.
- **Canary:** send a small slice of traffic to the new version; compare SLIs and error rates.
- **Ring deployment:** roll out by environment group, region, or tenant.
- **Feature flag rollout:** deploy code first, enable features by percentage or user group.

Each rollout step needs guardrails:

- Error rates and latency remain within thresholds.
- Dependency errors and timeouts do not spike abnormally.
- Queue lag and dead-letters do not rise.
- Business metrics like payment success or order completion do not degrade.
- Resource utilization and saturation stay within limits.
- No schema mismatches or unsupported event versions are detected.

If guardrails breach, halt the rollout and evaluate rollback or roll-forward. Never auto-advance simply because health endpoints still return 200.

## 15. Assessing Rollback Feasibility by Compatibility

Rollback returns the system to a prior version, yet it is safe only when that version remains compatible with the current state of databases, configs, events, and dependencies.

Before releasing, answer:

1. Does the old binary run against the current schema?
2. Has new code written data the old code cannot understand?
3. Do dependency APIs still support the old contract?
4. Have new events been emitted to queues that old consumers will consume?
5. Have configs or secrets changed in ways old code cannot read?
6. Can feature flags be disabled without leaving incompatible data behind?
7. Are there irreversible external side effects?
8. How long must dual-writes or adapters remain active to support rollback?

If the old binary is no longer compatible, rollback may require an adapter, reverse migration, or data restore. These approaches can be complex and risk losing new data.

### Rollback and Roll-Forward

- **Rollback:** revert to the artifact or config prior to the change.
- **Roll-forward:** release a new fix moving the system from its current state to a valid state.

For destructive data changes, roll-forward is often safer once a new schema is applied and data cannot be cleanly reversed. Decisions must reflect actual state, not simply a desire to revert to an old version.

Release plans must specify the last safe rollback point, conditions for switching to roll-forward, and authorized decision-makers.

## 16. Controlling Dependency Deprecation and Upgrades

Dependencies may retire old APIs, TLS versions, runtimes, or endpoints. Waiting until a provider completely removes a contract leaves insufficient time for a safe upgrade.

Maintain:

- Inventory of direct and indirect dependencies.
- Currently used versions and target versions.
- End-of-life notices, deprecation notices, and security advisories.
- Deprecated APIs/features.
- Impacted consumers and service owners.
- Upgrade plans, testing, and deadlines.
- Alternatives if providers drop support.

When performing a major version upgrade:

1. Read release notes, migration guides, and breaking changes.
2. Identify API, config, data format, and runtime changes.
3. Run static analysis and dependency tree reviews.
4. Update in a test environment using representative data.
5. Run appropriate contract, integration, load, and recovery tests.
6. Deploy a small canary or ring.
7. Monitor metrics, logs, and business behavior.
8. Expand rollout as guardrails pass.

Avoid upgrading multiple major dependencies simultaneously if regressions cannot be isolated. For urgent security dependencies, weigh upgrade risks against continuing to run vulnerable versions.

## 17. Example: Order API Upgrading Payment API Contract

Order API v1 calls Payment API v1 with `amount` and `currency` fields. Payment API v2 updates its response to add `paymentState` and standardize error codes. Several v1 workers remain running while Order API v2 rolls out.

An appropriate sequence:

1. Payment API v2 deploys while continuing to support v1 endpoints and responses.
2. Contract tests confirm v1 workers and Order API v1 keep working.
3. New workers deploy capable of reading both v1 and v2 responses.
4. Order API v2 deploys via canary and calls the new contract once the provider is ready.
5. Monitor payment success, timeouts, unknown statuses, and parse errors.
6. Gradually shift traffic to the v2 contract.
7. Confirm zero remaining v1 consumers via version telemetry and owner sign-off.
8. Retire the v1 endpoint only after the published support period ends.

If Payment API v2 dropped v1 support immediately upon deploy, old workers would fail during rollout. If Order API v2 deployed before the provider supported the new contract, the canary would fail. Compatibility matrices and rollout ordering prevent both scenarios.

## 18. Example: New Event Version and Old Consumers

Order Service emits `OrderCreated` v1 containing `orderId` and `customerId`. The new version adds `fulfillmentRegion` and emits `OrderCreated` v2. Legacy Inventory Consumer understands only schema v1.

Options:

- Deploy consumers able to read both v1 and v2 before producers emit v2.
- Use separate event versions and route to compatible consumers.
- Keep emitting v1 while old consumers remain active.
- Use a schema upcaster in consumers to transform v1 into the new internal model.

Do not emit v2 assuming old consumers will automatically ignore new fields. Consumers might enforce strict validation or exhaustive enums. Test with real payloads and monitor queues/dead-letters post-rollout.

## 19. Release Manifests and Compatibility Evidence

Each release should have a manifest so operators know exactly which artifacts and dependencies were tested.

Information to record:

- Application version, commit, and image digest.
- Schema migration version.
- API and event schema versions.
- Runtime, base image, and dependency lockfile.
- SBOM or list of critical dependencies.
- Config revision and feature flag defaults.
- Verified compatibility matrix.
- Test suites and results.
- Rollout strategy, guardrails, and rollback boundary.
- Owner, release timestamp, and change record.

Manifests aid incident tracing: which instance runs which version, uses which schema, and which dependencies changed. Do not store secrets or sensitive config values in manifests; record only safe references/versions.

## 20. Common Mistakes

- **Testing only new versions with new dependencies:** misses the old/new coexistence window.
- **Assuming new fields are always compatible:** strict-schema consumers can reject unknown fields.
- **Changing semantics without changing schema:** identical data types with altered meanings cause consumer errors.
- **Upgrading producers before consumers:** new messages or responses reach legacy consumers.
- **Overlooking workers and batch jobs:** APIs upgrade while background processes still use old contracts.
- **Not retaining historical fixtures:** new parsers fail to read stored data or historical events.
- **Trusting SemVer blindly without testing:** providers may break conventions or breaking changes may hide in transitive dependencies.
- **Not locking dependencies:** subsequent builds pull different versions despite unchanged source code.
- **Not verifying runtime/platform:** artifacts build cleanly yet crash on production nodes.
- **Rolling back binaries after data semantics changed:** old code reads or writes corrupted data.
- **Disabling feature flags while ignoring executed side effects:** newly created data does not auto-revert.
- **Lacking support sunset dates for old contracts:** legacy dependencies persist indefinitely or get removed abruptly.
- **Looking only at health checks:** APIs may appear healthy while business flows or consumers are failing.

## 21. Bringing Compatibility into Operational Readiness Review

ORR must confirm the compatibility matrix reflects version combinations that can arise, tests cover key boundaries, and plans handle failing rollouts or rollbacks.

| Review Domain | Question to Answer | Suitable Evidence |
|---|---|---|
| Version inventory | Which components and versions participate in the release? | Release manifest, dependency inventory, and SBOM |
| Compatibility matrix | Which old/new combinations are supported? | Matrix with owner and test results |
| API/schema | Do providers and consumers understand each other's contracts? | Schema diffs, contract tests, and fixtures |
| Database | Do old binaries run against the post-migration schema? | Migration plan, compatibility tests, and rollback rehearsal |
| Events | Can consumers read old/new events and handle unknown versions? | Consumer tests, replay tests, and DLQ monitoring |
| Dependencies | Are runtimes, SDKs, providers, and transitive dependencies still supported? | Lockfiles, SBOM, release notes, and EOL reviews |
| Configuration | Are new keys, defaults, and feature flags provisioned in the right order? | Config validation, revisions, and rollout plan |
| Client support | How long are legacy clients/partners supported? | Support policy, usage telemetry, and deprecation notices |
| Rollout | Which guardrails halt canary or progressive rollouts? | Dashboards, alerts, synthetic/business metrics |
| Recovery | Are old binaries compatible with current schema/config/dependencies? | Rollback rehearsal, roll-forward plan, and recovery boundary |
| Ownership | Who approves compatibility exceptions and deprecations? | Service profile, owner sign-off, and change record |

Before the review session, the Technical Owner should prepare the compatibility matrix, release manifest, contract/integration test results, list of dependencies nearing EOL, rollout guardrails, and rollback rehearsals. For external consumers, provide evidence of support windows and deprecation plans.

If a version combination has not been tested yet could arise during rollout, document the risk, rollout limits, or controls preventing that combination. Never conclude readiness solely from happy-path tests of the new version.

## 22. Pre-Release Compatibility Checklist

1. Listed all relevant applications, workers, clients, APIs, databases, events, runtimes, and dependencies.
2. Maintained a compatibility matrix for version combinations that can genuinely coexist.
3. Defined backward/forward compatibility per contract.
4. Verified API schemas, error semantics, enums, units, and defaults.
5. Ensured old consumers handle new payloads or producers hold off emitting new contracts until consumers are ready.
6. Ensured database migrations preserve compatibility across rolling deployment and rollback windows.
7. Verified event consumers read historical data, unknown fields, and retained versions.
8. Verified direct/indirect dependencies, lockfiles, runtimes, and platforms.
9. Ordered configuration key and feature flag rollouts properly.
10. Established clear support windows/deprecation policies for old clients and partners.
11. Executed contract tests, integration tests, historical fixtures, and rolling deployment tests.
12. Configured canary/progressive rollout guardrails across both SLIs and business metrics.
13. Defined rollback boundaries by schema, config, events, and executed side effects.
14. Prepared an owner-assigned roll-forward plan when rollback is unsafe.
15. Stored release manifest, test evidence, owner, and change record.

Compatibility checking helps teams understand which versions can coexist and which changes require ordered rollouts. When contracts, dependencies, runtimes, configurations, and data are verified, teams can roll out incrementally, stop at the right moment, and choose rollback or roll-forward grounded in actual production state.
