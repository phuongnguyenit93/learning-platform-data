# Establishing the Allowed Coexisting Version Range

## 1. Why Define the Allowed Coexisting Version Range?

During deployment, old and new versions are rarely replaced at the exact same moment. Rolling deployments update batches of replicas; workers may deploy after APIs; mobile clients may keep using older versions for weeks; messages already sitting in queues may have been produced by earlier producers. Consequently, a real-world system usually must support multiple coexisting versions for a period of time.

The allowed coexisting version range (compatibility window) defines the set of versions that can communicate, read/write data, or participate together in a workflow while upholding technical and business contracts. This window can apply to APIs, applications, database schemas, messages/events, clients, workers, agents, runtimes, and inter-service protocols.

For example, `orders-api` is running version 4.6 and preparing to deploy 4.7. During the rolling update, both 4.6 and 4.7 may receive requests. If 4.7 writes a data format that 4.6 cannot read, a subsequent request routed to 4.6 may fail. Likewise, if producer 4.7 emits a new event that consumer 4.6 does not understand, the queue may accumulate unprocessable messages even after the API rollout completes.

Establishing a compatibility window helps teams determine in advance:

- Which versions are permitted to run concurrently during rollout.
- Which versions can communicate via APIs or protocols.
- Which versions can read and write the same schema or data format.
- Which producers and consumers can exchange messages during transition.
- The minimum version level clients, agents, or workers must reach.
- How long rollback remains possible without losing data readability.
- When old versions can be retired and old contracts removed.

A compatibility window is not merely a version-naming convention. It is an operational policy verified by contracts, data, behavior, and recoverability. A higher version number is not automatically compatible with prior versions; teams must explicitly establish which version pairs have been tested and permitted to coexist.

## 2. Distinguishing Version Range, Compatibility, and Support Policy

Three concepts that are often confused:

| Concept | Meaning | Example |
|---|---|---|
| Version range | A span of version numbers expressed via comparison rules | `>=4.6.0` and `<5.0.0` |
| Compatibility | The ability of two components to work together under a specific contract | API 4.7 still accepts requests from client 4.6 |
| Support policy | An operational commitment covering tested, patched, and supported versions | Supporting the current version and one prior minor version |

A version range can express a policy, yet does not prove compatibility. For example, `>=4.6 <5.0` describes a syntactic set of versions; it does not prove every 4.x release shares the same schemas, events, or configurations.

Also distinguish **allowed to coexist concurrently** from **officially supported**. An older version may continue operating during transition despite being past its patch-support lifetime. Conversely, an old client may be supported long-term without running concurrently alongside the old server, because the new server preserves a compatible API contract.

A clear policy typically defines:

- **Current version:** the latest released version.
- **Previous supported version:** the prior version still tested or supported.
- **Minimum supported version:** the lowest version permitted to connect or upgrade directly.
- **Maximum compatible version:** the upper bound verified as understood by a consumer.
- **Concurrent deployment window:** the set of versions allowed to serve together during a rollout.
- **Rollback window:** the time frame during which reverting to the previous version requires no extra data conversion.
- **Deprecation window:** the notice period before stopping acceptance of an old version or contract.

These bounds can vary by component. An API may support clients for years; an internal worker may need only current and N-1; a database schema may need to stay compatible with two application generations over a short period.

## 3. Compatibility Dimensions to Evaluate

A distributed system has multiple independent contracts. Checking only application version numbers is insufficient.

| Compatibility dimension | Question to answer | Risk example |
|---|---|---|
| API request/response | Do client and server understand each other's fields, statuses, and semantics? | Server drops a field old clients require |
| Database schema | Can old and new versions read/write the same schema? | Old code cannot read new data |
| Message/event | Do producer and consumer understand event schemas and meanings? | Old consumer fails on new enum |
| Runtime/protocol | Are components compatible in protocol and runtime versions? | New agent cannot connect to old control plane |
| Configuration | Do versions understand the same keys, types, and defaults? | Old binary rejects new config field |
| Authentication/secrets | Are credentials, tokens, certificates, and algorithms compatible? | Old client does not trust new CA |
| Behavior/feature flags | Do versions handle flag states and workflows consistently? | Request routes to a replica lacking the new branch |
| File/artifact format | Can versions read files or snapshots created by the other? | New version upgrades format, making it unreadable to old version |
| Operational tooling | Do migration, backup, restore, and monitoring tools understand new states? | Old restore tool cannot read new backup metadata |

List producers, consumers, and contracts for each dimension. For example, a service may have an API server, web client, mobile client, background worker, scheduler, event producer, event consumer, and migration tool. Each component has its own upgrade cycle and can establish a different compatibility window.

### Directional Compatibility

Compatibility is not always symmetric. A new server may accept requests from an old client, while the old client cannot understand new responses. A new schema may read old data, while the old schema cannot read new data. A new producer may emit events old consumers do not understand, while old producers still create events new consumers process cleanly.

Therefore, state the compatibility direction explicitly:

- **Backward compatibility:** the new version continues supporting contracts or data from the old version.
- **Forward compatibility:** the old version can ignore or safely handle data/fields created by the new version.
- **Read compatibility:** a component can read another version's data format.
- **Write compatibility:** a component can write data understood by other consumers.
- **Wire compatibility:** parties can exchange messages over the protocol and schema.
- **Operational compatibility:** upgrades, rollbacks, backups, or restores can run in a supported sequence.

Never mark a version pair as simply `compatible` without specifying direction and scope. For instance, application 4.7 may read data written by 4.6, yet 4.6 may not read data written by 4.7.

## 4. Establishing N, N-1, and N-2 Policies

`N/N-1` is a straightforward way to bound the number of supported generations. `N` is the current version; `N-1` is the immediately preceding version. Some systems must additionally support `N-2` due to slow-upgrading clients or extended maintenance cycles.

Example internal policy:

| Component group | Supported range | Reason |
|---|---|---|
| Internal API server | Current and N-1 during rolling updates | Ensure two versions serve concurrently |
| Background worker | Current and N-1 while transitioning consumers | Prevent errors when jobs or messages hit differing worker versions |
| Web client | Current and several prior builds per cache/release policy | Users may keep old tabs or bundles open |
| Mobile client | Wider range based on real-world adoption timelines | Users do not update simultaneously |
| Database schema | Compatible with current and N-1 apps during rollback window | Ensure app rollback preserves data readability |
| Deployment agent | Current agent and one prior version accepted by control plane | Allow upgrading agents in batches |

`N/N-1` is only a starting point. If clients have long lifecycles, support a wider API contract range. If an internal system deploys completely within minutes without external clients, the window can be narrower, though workers, queues, and rollback must still be considered.

### Rules for Sizing the Window

Base window size on:

- Duration of a single rollout and likelihood of pausing mid-way.
- Maximum duration rollback must remain available.
- Lifetimes of requests, sessions, jobs, and messages.
- Execution cadence of batch jobs or low-activity consumers.
- Update speed of clients and agents.
- Vendor/runtime support timelines.
- Audit, retention, and data recovery requirements.
- Cost of maintaining multiple code branches and contracts.

A window that is too narrow disconnects lagging consumers. A window that is too wide bloats test matrices, compatibility branches, and maintenance overhead. Pick the smallest window that satisfies real needs, backed by evidence that out-of-range consumers have upgraded or have a migration path.

## 5. SemVer and Expressing Version Ranges

Semantic Versioning typically expresses versions as `MAJOR.MINOR.PATCH`:

- `MAJOR` increments for incompatible changes per project convention.
- `MINOR` increments when adding backward-compatible functionality.
- `PATCH` increments for backward-compatible bug fixes.

Examples:

- `4.6.2`: patch release in the 4.6 line.
- `4.7.0`: compatible feature addition in the 4.x line.
- `5.0.0`: major change, potentially removing old contracts.

SemVer communicates change intent, yet is meaningful only when teams follow the convention. A breaking change shipped as a `PATCH` still causes failures; version numbers do not replace contract testing.

Example version range:

~~~text
>=4.6.0 <5.0.0
~~~

This expression includes versions from `4.6.0` up to—but not including—`5.0.0`. It does not imply every version in that range has been tested. Policies may require tighter bounds, such as permitting only `4.6.x` and `4.7.x` during a single rollout.

For package dependencies, range operators like caret or tilde carry ecosystem-specific rules. For instance, caret ranges in some package managers allow SemVer-compatible updates within the same major version; exact interpretation depends on the tool. Never copy range syntax across npm, Composer, Cargo, Maven, or Python without verifying ecosystem rules.

### Do Not Infer Capabilities from Version Strings Unless Certain

Two builds sharing the same display version may be compiled with different features, backports, or internal patches. Conversely, two different versions may support the exact same contract. When routing or targeting needs to know capabilities, use explicit capability metadata such as `supports_order_v2` or `event_schema_max=3` rather than comparing version strings alone.

## 6. Building a Compatibility Matrix

A compatibility matrix lists component pairs and their permitted statuses. It is an essential reference aligning development, operations, and release teams around one set of rules.

Example API server and client matrix:

| Server | Client 4.5 | Client 4.6 | Client 4.7 |
|---|---|---|---|
| Server 4.6 | Supported | Supported | Unverified |
| Server 4.7 | Supported | Supported | Supported |
| Server 4.8 | Deprecated client 4.5 | Supported | Supported |

Example application and database schema matrix:

| Application | Schema 12 | Schema 13 (expanded) | Schema 14 (contracted) |
|---|---|---|---|
| App 4.6 | Supported | Supported if old fields remain | Unsupported |
| App 4.7 | Supported | Supported | Unsupported if old fields dropped |
| App 4.8 | Not needed under new plan | Supported | Supported |

The matrix should state explicit statuses:

- **Supported:** tested and permitted in production operations.
- **Conditionally supported:** safe only when specific conditions are met.
- **Deprecated:** still operational but with an end-of-life deadline.
- **Unsupported:** not permitted to deploy or connect.
- **Unknown:** lacking evidence; never assume it is supported.

### Matrices Must Be Scoped

Do not build a single matrix labeling everything simply "compatible." Split into scoped views:

- App version ↔ API version.
- App version ↔ schema version.
- Producer version ↔ consumer version.
- Client version ↔ server version.
- Agent version ↔ control plane version.
- Backup format ↔ restore tool version.
- Runtime version ↔ application artifact.

Each matrix should specify an owner, verification date, environment, tested versions, and known limitations. Whenever a contract changes, update the matrix and corresponding tests before releasing.

## 7. Defining Compatibility Windows by Rollout Phase

The allowed coexisting version range shifts across rollout phases. Before rollout, only the old version serves traffic. During rolling updates, old and new coexist. After rollout, old workers, running jobs, or old queued messages may persist. Within the rollback window, the system must continue supporting the recoverable version.

Sample timeline:

| Phase | Coexisting versions | Conditions |
|---|---|---|
| Pre-deployment | N | Current baseline and contracts stable |
| Rolling update | N and N+1 | N reads/writes data N+1 understands; APIs/events compatible |
| Post-rollout | N+1 alongside N workers or clients | Old contracts kept for active consumers |
| Rollback window | N or N+1, depending on decision | Schemas, messages, and configs permit reverting |
| Contract cleanup | N+1 and upgraded consumers | No consumers depend on contract N |
| Post-cleanup | N+1 or next supported versions | Old version dropped from scope |

### Preconditions Before Expanding Rollout

- New version is compatible with the running old version.
- All schema/config/message changes are in a compatible state.
- Dependencies and runtimes support both versions.
- Sufficient capacity exists to run two versions concurrently.
- Health checks and metrics distinguish errors by version.
- The rollback plan has been tested within the planned window.

### Preconditions Before Narrowing the Window

- No instances, workers, jobs, or clients strictly require the old version.
- No long-lived requests or sessions rely on the old contract.
- Queues and dead-letter queues hold no messages needing the old consumer.
- Backups and snapshots needing restoration have supporting tools.
- The defined rollback window has elapsed.
- Telemetry confirms no active consumers on the retired version.
- Owners and operators approve retiring support.

## 8. API Compatibility Between Client and Server

APIs are the most common contract between versions. Compatible changes are usually additive: adding optional fields, adding endpoints, or adding headers old consumers can ignore. Breaking changes include removing fields, changing types, changing meanings, altering status codes, or changing authentication rules.

### Generally Compatible Changes

- Adding optional response fields that old clients ignore.
- Adding new endpoints without altering old endpoints.
- Adding optional query parameters with compatible defaults.
- Adding enum values if all consumers handle unknown values.
- Expanding limits without changing existing semantics.
- Adding new headers old clients can ignore.

### Potentially Breaking Changes

- Deleting or renaming a field used by clients.
- Changing data types, such as number to string.
- Changing units or field meanings without changing names/versions.
- Changing status codes or error schemas clients depend on.
- Making an optional field required.
- Altering ordering or semantics of business steps.
- Enforcing a new authentication scope old clients lack.

### Unknown Fields and Enums

Clients should ignore unknown fields when contracts permit. For enums, clients need a handler branch for unknown values rather than crashing or falling back to dangerous defaults. Servers must keep responses understandable to clients inside the compatibility window.

If adding a new enum that old clients cannot handle, use a new endpoint/API version, capability negotiation, or emit the new value only to clients confirmed to support it.

### Version Negotiation

Options include URL versioning (`/v1`, `/v2`), media types, headers, or capability negotiation. Avoid creating excessive versions over a single new field. API versions should change when contracts or semantics become incompatible, while additive changes can ship under the same version if policy permits.

Gateways and services must agree on version selection. If a gateway transforms requests/responses, test mappings and errors; gateways cannot automatically resolve every business-logic discrepancy.

## 9. Database Schemas and the Compatibility Window

Databases are often the hardest component to roll back because multiple application versions can read and write data concurrently over long periods. A schema change is safe only when all versions inside the window understand the corresponding schema and data state.

Expand-and-contract transitions changes incrementally:

1. **Expand:** add tables, columns, or indexes without breaking old code.
2. **Deploy compatible code:** deploy application versions able to work with both old and new schemas.
3. **Migrate data:** backfill data in batches, safely repeatable and progress-monitored.
4. **Switch reads/writes:** gradually shift reads or writes to the new structure, optionally via feature flags.
5. **Verify:** validate data completeness and confirm no old consumers depend on old fields.
6. **Contract:** remove old fields, tables, or compatibility paths only after the rollback window closes.

### Read/Write Compatibility

| Schema state | Old application | New application |
|---|---|---|
| Old schema | Reads/writes under old contract | Safe only if new code supports old schema |
| Expanded schema | Continues reading/writing old fields | Can read old and new; writes per phase |
| Migrated schema | Must retain compatibility path if old app exists | Reads/writes new data per policy |
| Contracted schema | No longer supported if old app needs dropped fields | New version supported |

Never run contract migrations while an old version may still roll back. Dropping a column can cause application rollback to fail even when the old binary still sits in the registry.

### Migrations Need Compatibility Contracts

Migrations should document:

- Before and after schema versions.
- Application versions capable of reading/writing that schema.
- Whether locks affect live requests.
- Whether backfills are idempotent and resumable.
- Checkpoints for pausing or resuming.
- Expected duration and load on the database.
- Preconditions before dropping old structures.
- Data recovery options if migration fails.

## 10. Message, Event, and Queue Compatibility

Messages can outlive a deployment. A new producer may send events to a queue, after which an old consumer restarts and picks up the new messages. Thus, the compatibility window must cover queued messages, retry queues, dead-letter queues, and replayable historical data.

Principles:

- Add optional fields with clear defaults or semantics.
- Consumers ignore unknown fields when safe.
- Do not change the meaning of active fields without changing schema/version.
- Add enum values only when old consumers handle unknown values.
- Use schema registries or contract tests if supported by the platform.
- Version events when semantics change incompatibly.
- Keep new consumers able to read old events during transition.
- Determine retention and replay windows to know how long old decoders must remain.

### Producer-Consumer Matrix

| Producer | Old consumer | New consumer |
|---|---|---|
| Old producer | Supported | Supported if new consumer reads old schema |
| New producer | Supported only if event is backward compatible | Supported |
| Replay old events | Must retain supporting decoder | New consumer must handle historical events |

If a new producer emits version 2 events while old consumers only understand version 1, do not switch the producer before compatible consumers are deployed or proper routing/schema translation is in place. Conversely, new consumers can generally be deployed first because they can support both old and new events.

### Pending Events and Deprecation

Before retiring an old schema, confirm queues, retries, dead-letter queues, and archives hold no old events needing processing. If retention is 30 days, waiting one day is not enough to prove the old schema can be deleted. You may need to retain old decoders longer or run controlled event data migrations.

## 11. Configuration, Feature Flags, and Secret Compatibility

New binaries may add config keys, change types, or require new secrets. During rolling updates, old processes may read from the same configuration source as new processes.

Requirements:

- Add new config keys with compatible defaults before new binaries depend on them.
- Never change the type or meaning of an active key.
- Keep old keys while old versions run or rollback remains permitted.
- Validate config schemas per version.
- Use revisions to track which replicas received configurations.
- Define fallbacks when the config service or secret manager is unreachable.
- Rotate credentials with overlap if both versions must authenticate concurrently.
- Never enable data-mutating feature flags before all consumers are compatible.

Secret rotation also requires a compatibility window. For example, old and new credentials remain valid concurrently for a window; new versions adopt the new credential, old consumers are replaced or updated, and only then is the old credential revoked. Revoking too early disconnects still-running versions.

## 12. Runtime, Protocol, and Agent Compatibility

Deployed components often depend on runtimes or control planes with separate lifecycles, such as application runtimes, container runtimes, orchestrator APIs, deployment agents, node agents, service mesh sidecars, and monitoring agents.

Determine:

- Minimum and maximum runtime versions supported by artifacts.
- Protocol/API versions between agents and control planes.
- Ability of old agents to read new configurations or metadata.
- Ability of a new control plane to continue managing old agents.
- OS, kernel, architecture, and system library versions.
- Compatibility between sidecars/proxies and application protocols.
- Backup/restore compatibility across tool versions.
- Upgrade ordering supported by the vendor or project.

Some systems require upgrading the control plane before worker/node agents; others require step-by-step agent upgrades. Never deduce upgrade order solely from version numbers. Consult the platform's compatibility matrix and verify in staging.

### Agents and Control Planes

If an agent sends a new heartbeat or report schema, an old control plane may fail to understand it. If a new control plane sends new commands, an old agent may ignore or mis-execute them. Preserve protocol versions, capability negotiation, and compatibility paths during upgrades. When an agent is too old, the control plane should reject connections with clear messages and upgrade instructions rather than failing obscurely.

## 13. Rollback Windows and Post-Rollback Data Readability

Application rollback is safe only when the restored version can operate against current data, configurations, and dependencies. Not every change can be reversed merely by swapping container images.

Determine the rollback window based on:

- Post-release observation duration.
- Time to detect delayed failures.
- Time required to restore the prior version.
- Lifetimes of old requests, jobs, and messages.
- Duration schemas remain compatible.
- Validity duration of old credentials if switching back.
- Backup recoverability and restore time.

For instance, if a database schema was expanded but not contracted, application rollback is usually safer because old fields remain. If the schema was contracted and old fields were dropped, the prior version may fail to start or query. Hence, contract migrations typically wait until the rollback window closes.

### Rollback vs. Forward-Fix

- **Rollback:** returning to the prior version while contracts and data remain compatible.
- **Forward-fix:** deploying a new bug-fix release when data has shifted to a format the old version does not support.
- **Compensation:** executing compensating actions for business effects that cannot be directly reversed.

Compatibility policies should state clearly when rollback is permitted and when only forward-fix is viable. Never promise unconditional rollback if migrations have altered semantics or data.

## 14. Deprecation and Narrowing the Version Range

A compatibility window needs an endpoint. Supporting every version forever inflates testing and maintenance costs while blocking cleanup of obsolete contracts.

A deprecation workflow should include:

1. Identify the version or contract slated for retirement.
2. Inspect real usage across clients, tenants, agents, and consumers.
3. Announce deprecation and end-of-acceptance dates.
4. Provide upgrade guides, replacement endpoints, or contracts.
5. Set up metrics and alerts for consumers still on old versions.
6. Support migration in cohorts and verify afterward.
7. Stop accepting old versions once criteria are met.
8. Delete old compatibility code, schemas, or configs after rollback/retention windows end.

### Do Not Use Calendar Dates as the Sole Criterion

An end date is a governance milestone, whereas actual removal must be evidence-based. If critical clients still use an old version, teams must know the owners, impact, and exceptions. You can set a target cutoff date paired with a controlled extension process. Never remove a contract simply because a date arrived without checking data, queues, and consumers.

### Telemetry to Identify Who Still Uses Old Versions

Collect version/capability signals at appropriate granularity:

- Client version and API version.
- App build or deployment revision.
- Agent/control plane version.
- Producer/consumer schema version.
- Config revision and schema version.
- Last-seen timestamp and environment.
- Request counts, errors, and tenants using old contracts.

Do not place personal identifiers or sensitive data in metric labels. Use controlled groups, tenant identifiers, or aggregated counts. Telemetry needs freshness; a client absent for a few hours may not be retired if it connects only periodically.

## 15. Testing the Compatibility Window

Testing a single version in isolation does not prove multiple versions can coexist. Test the pairs and upgrade/rollback sequences inside the window.

Test types:

- **Contract tests:** verify requests/responses, schemas, and semantics between producers and consumers.
- **Consumer-driven contract tests:** consumers publish contracts that providers must continue satisfying.
- **Schema compatibility tests:** check backward/forward compatibility of API, database, or event schemas.
- **Version skew tests:** run old and new versions simultaneously.
- **Upgrade tests:** upgrade in the exact production order.
- **Downgrade/rollback tests:** revert to the prior version once data is in a transitional state.
- **Replay tests:** read old events/messages with new consumers and test old consumers with new events if policy permits.
- **Config skew tests:** new binary with old config and old binary with new config.
- **Runtime matrix tests:** verify supported runtime, agent, or protocol versions.

### Prioritizing High-Risk Combinations

With many components and versions, combinations grow rapidly. You do not need to test every theoretical permutation, but you must test combinations that can appear during rollout and rollback:

- `N` alongside `N+1` in the same service pool.
- Producer `N+1` with consumer `N`.
- Producer `N` with consumer `N+1`.
- App `N` with expanded schema.
- App `N+1` with expanded schema.
- App `N` with new config revision.
- Old agent with new control plane and vice versa if supported.
- App rollback after migrations ran.
- Backup restoration using supported tool versions.

Each test should record versions, contract/schema revisions, environment, outcomes, and limitations. Any untested matrix cell must remain `Unknown` or `Conditionally supported` rather than being automatically promoted to `Supported`.

## 16. Example: Establishing a Compatibility Window for orders-service

An `orders-service` system currently runs version `4.6.2`. The team prepares to release `4.7.0`, adding a `delivery_window` field and updating the `OrderUpdated` event. The system has API replicas, background workers, and consumers from the warehouse system.

Proposed policy:

- During rolling updates, app `4.6.2` and `4.7.0` are allowed to run together.
- Database schemas expand first, keeping old fields.
- App `4.7.0` can read both old and new data; initially it still writes under the compatible contract.
- API responses add `delivery_window` optionally; old clients ignore it.
- Event `OrderUpdated` v2 is emitted only after all processing consumers support schema v2.
- Workers `4.6.2` and `4.7.0` read from the queue together during transition; new workers must read v1 events.
- Rollback to `4.6.2` is permitted only before old schema contracts are removed.
- After the rollback period, the team switches all producers/consumers to the new contract and schedules removal of old fields.

| Component | Version or schema | Coexistence status |
|---|---|---|
| API app | `4.6.2` + `4.7.0` | Supported during rolling window |
| Database | Schema 21 + expanded 22 | Supported for both apps |
| API client | Clients 4.5 through 4.7 | Supported if using published contracts only |
| Event producer | v1 and v2 | Enable v2 only after consumers are compatible |
| Worker | `4.6.2` + `4.7.0` | Supported if new workers read v1 events |
| Rollback | `4.7.0` to `4.6.2` | Supported before contract migration |
| Schema cleanup | Remove old fields | Only after rollback ends and no old consumers remain |

During canary, the team monitors API errors, `OrderUpdated` processing rates, consumer lag, deserialization errors, and old-client request counts. If new workers fail to read v1 events, halt worker rollout and keep producers on v1. If the new API causes errors while the schema stays expanded, the app can roll back to `4.6.2` without reversing migrations.

This example shows compatibility windows are defined per layer—API, database, events, and workers. Never treat the entire system as having a single version.

## 17. Handling Versions Detected Outside the Window

A client or agent may connect with an unsupported version. The system should respond diagnostically without triggering cascading failures.

Applicable measures:

- Return clear errors listing the minimum supported version and upgrade instructions.
- Reject incompatible commands or operations before creating side effects.
- Keep upgrade endpoints or necessary health/status endpoints reachable so clients can recover.
- Record metrics by rejected version and alert owners.
- Never silently misinterpret unknown fields or enums.
- Maintain a temporary exception workflow with clear owners and expiration dates.
- Never automatically delete client data or sessions solely because of an old version.

For write requests, if contract compatibility is uncertain, reject before executing side effects. For read-only endpoints, legacy-compatible responses can be returned if policy allows. The choice depends on correctness requirements and business risk.

### Behavior When Version Is Unidentified

If a client sends no version or capability metadata, the server needs a clear default rule. It may treat the client as legacy and return only the stable contract, or require a version for new endpoints. Never assume an un-versioned client supports the new contract.

## 18. Governance and Ownership of Compatibility Policies

Compatibility windows impact multiple groups: application engineering, databases, platform, security, API consumers, and operations. Define who owns each contract and who approves widening or narrowing windows.

A sound policy includes:

- Owners for each service and contract.
- Current version, minimum/maximum supported versions, and support duration.
- Dimensional compatibility matrices.
- Release notes and migration guides.
- Test evidence and most recent verification date.
- Deprecation and retirement thresholds.
- Rollback window and closure criteria.
- Approved exceptions with approver, rationale, and expiry.
- Dashboards/alerts for out-of-window consumers.

Policies can live as documentation or structured metadata in release management systems. If using machine-readable configs, enforce schema validation, reviews, and version control. Never allow version ranges to diverge across gateways, SDKs, workers, and docs without a unified source of truth.

## 19. Checklist for Establishing and Maintaining Compatibility Windows

**Defining Scope:**

- [ ] Listed apps, APIs, clients, workers, producers, consumers, agents, and runtimes.
- [ ] Identified contracts and compatibility directions for each pair.
- [ ] Distinguished version range, compatibility, and support policy.
- [ ] Selected N/N-1 or a window aligned with consumer lifecycles.
- [ ] Documented minimum/maximum supported versions, rollback window, and deprecation window.

**Before Rollout:**

- [ ] Built compatibility matrix for old and new versions.
- [ ] Verified APIs, database schemas, events, configs, secrets, and runtimes.
- [ ] Checked read/write compatibility in both required directions.
- [ ] Expanded schemas or contracts before deploying new consumers.
- [ ] Verified workers, periodic jobs, queues, and active clients.
- [ ] Ran contract, version skew, upgrade, and rollback tests.
- [ ] Defined stop conditions if incompatible consumers appear.

**During Rollout and Rollback Window:**

- [ ] Tracked actual versions/capabilities of all consumers.
- [ ] Distinguished supported, conditional, deprecated, unsupported, and unknown states.
- [ ] Enabled new producers/schemas only after consumers were compatible.
- [ ] Retained old data structures and configs throughout rollback.
- [ ] Monitored requests, events, queues, and sessions still using old contracts.
- [ ] Logged all exceptions and expiration dates.

**Before Narrowing the Window:**

- [ ] No active consumers still require the old version.
- [ ] No messages, jobs, or sessions still require old decoders/contracts.
- [ ] Backup and restore tools support current schemas/formats.
- [ ] Rollback window has elapsed and owners confirmed.
- [ ] Deprecation notices and upgrade guides published.
- [ ] Fresh telemetry proves old-version usage dropped to acceptable thresholds.
- [ ] Old contracts removed only after all dependencies migrated.

## 20. Connecting the Compatibility Window to Deployment Reliability

Defining an allowed coexisting version range turns the assumption "the new version is compatible with the old version" into a testable policy. The policy must span APIs, data, events, configurations, secrets, runtimes, and consumers with differing upgrade cadences. Compatibility matrices show permitted pairs; version ranges describe scope; contract tests and telemetry provide evidence.

During rollout, running old and new versions together is safe only when all relevant contracts support the transitional state. During the rollback window, schemas, messages, and configs must stay compatible enough for the prior version to continue operating. Narrow the window only after old consumers have migrated, data is verified, and no tasks still need the old contract.

When every component has a clear owner, support range, compatibility conditions, test evidence, and deprecation dates, teams can deploy incrementally, manage version skew predictably, and minimize the risk of a new release disrupting active consumers.
