# Diagnosing Bugs That Only Occur When Two Versions Run Simultaneously

> **Chapter:** Incident and Diagnostics  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — comparing deployment strategies Recreate, Rolling Update, Blue-Green, and Canary by downtime requirements, resources, and risk level. Learners practice traffic shifting, health checks, release observation, ensuring data compatibility, and rolling back on Kubernetes or cloud.

## Learning Objectives

After this lesson, learners can:

1. Identify version-skew bugs when old and new versions operate concurrently during a rollout.
2. Distinguish candidate-specific defects from bugs that only appear when two versions interact.
3. Reconstruct topology, release timelines, and exact version pairs participating in a request or event.
4. Use logs, metrics, traces, deployment events, and data to isolate root causes.
5. Verify compatibility across application versions, database schemas, event schemas, caches, sessions, and protocols.
6. Reproduce bugs using pinned dual artifact digests, configurations, and data.
7. Choose impact mitigations: pause rollout, reduce candidate traffic, disable features, drain connections, or perform a controlled rollback.
8. Distinguish code rollback from recovering written data and emitted side effects.
9. Build a test matrix for mixed-version states prior to release.
10. Write an incident report and evidence-based criteria to resume the rollout.

## 1. Why Are Mixed-Version Bugs Hard to Diagnose?

During Rolling Update, Canary, or Blue-Green with traffic overlap, old and new versions can serve concurrently for a period. A single request may traverse API v2, invoke worker v1, read cache written by v1, and query a partially migrated database.

Each component may work fine when tested in isolation, yet their combination becomes incompatible.

Examples:

- API v2 adds a new field to a message, yet worker v1 does not understand the new field or enum.
- API v2 writes sessions in a new format; the next request routes to API v1, which fails to deserialize it.
- Worker v2 writes data in a new schema while API v1 still reads under old assumptions.
- Candidate and stable generate cache keys differently, spiking cache misses or reading stale data.
- Both versions process the same event during retry/redelivery and produce duplicate side effects.
- A protocol changes while old connections remain open after routing shifts.

These bugs typically share several traits:

- They appear only while both versions are active.
- Error rates shift with traffic share or replica counts of each version.
- A request succeeds when handled end-to-end by one version, yet fails when crossing both versions.
- Errors rise after a migration, config change, or feature flag change.
- Rolling back the image stops errors on new requests, yet already written data remains problematic.
- Errors appear intermittently due to session affinity, connection reuse, retries, or timing.

**The key diagnostic insight is finding the exact version pair and data state that co-participated in the failing operation.** Checking only the candidate version or Pod Ready status is rarely enough.

## 2. What Is Version Skew?

Version skew occurs when communicating components run different versions or interpret contracts according to different versions.

Version skew is not limited to API v1 and API v2. It can exist between:

- APIs and background workers.
- Message producers and consumers.
- Application and database schema.
- Application and cache format.
- Service and client SDKs.
- Control plane and data plane.
- Node agents and control servers.
- Function versions and event source mappings.
- Service mesh sidecars and application containers.
- Scheduled jobs and APIs serving job-created data.

### 2.1. Coexistence Patterns

| Coexistence Pattern | Example | Primary Risk |
|---|---|---|
| Same service, multiple replica versions | API v1 and v2 behind one Service | Requests handled by differing versions |
| Cross-dependent services | API v2 calls worker/API v1 | Incompatible inter-service contracts |
| Differing producer/consumer versions | Producer v2, consumer v1 | Incompatible events/schemas or ordering |
| App/schema phase mismatch | App v1 runs on expanded schema | Old code assumes old schema |
| Differing session/cache formats | v2 writes new format, v1 reads it | Deserialization, cache key, or stale data issues |
| Long-lived connections across releases | HTTP/2, WebSockets, gRPC | Old connections keep using old protocol/backend |
| Controller and workload revision skew | New route, old Pods or vice versa | Traffic reaches unintended backends |

### 2.2. Mixed-Version Is Not Inherently an Error

Mixed-version execution is usually an intentional state during rollouts. It is safe when versions remain compatible across the designed coexistence window.

Every version does not need to support every historical version. Precisely define which combinations can coexist during the rollout and rollback windows.

### 2.3. Compatibility Matrix

A simple matrix for application and database:

| Application | Old Schema | Expanded Schema | Contracted Schema |
|---|---:|---:|---:|
| v1 | Tested | Must be tested | Usually incompatible if v1 uses removed fields |
| v2 | Only if backward-compatible | Tested | Only after all old consumers are gone |

Another matrix for producer/consumer:

| Producer | Consumer v1 | Consumer v2 |
|---|---:|---:|
| v1 event | Baseline | Must be tested |
| v2 event | Must be compatible during overlap | Baseline |

Do not mark a cell compatible just because the service boots. Test contracts, data, and actual side effects.

## 3. Conditions That Commonly Trigger Mixed-Version Failures

### 3.1. Database Schema Changes Without Expand-Contract

For instance, v2 renames column `display_name` to `full_name` and starts writing the new column. If the migration drops `display_name` before all v1 Pods stop running, v1 can fail immediately on queries.

A safe migration typically splits into phases:

1. **Expand:** add new columns/tables/indexes while old code keeps working.
2. **Compatible application release:** deploy code capable of reading old and new data.
3. **Backfill:** migrate data with checkpoints and verification.
4. **Switch writes:** move writers to the new format once all required consumers are compatible.
5. **Contract:** drop old fields only after zero dependent versions remain and the rollback window has closed.

### 3.2. Event Schema Changes

Producer v2 might:
- Add a required field.
- Rename a field.
- Change a data type.
- Change enums.
- Alter semantics of an existing field.
- Change partition keys.
- Alter event ordering or grouping.

Consumer v1 may reject payloads, misinterpret values, or process unsafe defaults.

Prefer additive changes with explicit compatibility rules. Consumers should handle unknown fields per contract; producers must not emit new values that old consumers cannot handle safely without a rollout plan.

### 3.3. Cache Keys and Serialized Values

A version may change:
- Cache key prefixes.
- Serialization formats.
- Compression.
- TTLs.
- Invalidation rules.
- Meaning of cached values.

If v2 writes a new value under an old key, v1 may fail deserialization. If v1 and v2 use different keys, cache hit rates can plummet and overload the database.

Inspect both cache keys and value formats. Cache must not serve as the sole state store if rollback requires re-reading data.

### 3.4. Sessions and Tokens

Sessions may live in Redis, databases, cookies, or signed tokens. A new version may change:
- Session serialization.
- Claim names/types.
- Token audience/issuer.
- Encryption/signing keys.
- Expiration semantics.
- Cookie name/domain/path.
- CSRF state.

A user might send a first request to v2, receive a new cookie, and have the next request routed to v1. If v1 cannot parse that session, errors appear only in mixed-version mode.

Maintain a compatibility window for sessions/tokens or a versioned session migration mechanism. Never log tokens/secrets for diagnostics.

### 3.5. APIs and Network Protocols

Changes prone to version skew:
- REST response fields or status semantics.
- gRPC/protobuf contracts.
- GraphQL schemas.
- Headers or content types.
- TLS/cipher requirements.
- Compression.
- WebSocket message formats.
- Retry/idempotency headers.
- Pagination/cursor formats.

A request can succeed via one backend yet fail when a client or upstream relies on behavior supported only in the new version.

### 3.6. Feature Flags and Configuration Drift

Stable and candidate may share an image family while differing in config/feature flags. If config changes concurrently with a release, the cause is no longer code version alone.

Example:
- v1 enables a flag reading old cache.
- v2 enables a flag writing new cache.
- The flag flips globally before v1 stops running.
- Requests spanning both versions yield inconsistent results.

Record config revisions and flag evaluations per request. Never blame an image before comparing live applied configurations.

### 3.7. Background Workers and APIs Out of Sync

API v2 may enqueue new job payloads while worker v1 still consumes the queue. Or worker v2 writes new results while API v1 reads old data.

Determine:
- Which producer created the message.
- Which consumer version received it.
- Which queue/partition/consumer group handled it.
- Whether retries and redeliveries occurred.
- When messages are acknowledged.
- Whether safe replay is possible.

## 4. Symptoms That Identify Mixed-Version Bugs

| Symptom | Hypothesis to Test | Key Evidence |
|---|---|---|
| 5xx rises only during rollout overlap | One version is incompatible with the other | Errors by version pair and traces |
| First request succeeds, next fails | Session/cookie/token format mismatch | Session version and route history |
| API succeeds yet workers fail | Producer/consumer schema mismatch | Event schemas, consumer logs, DLQ |
| Cache misses spike sharply | Differing cache keys/versions | Cache key namespaces, hit rates |
| DB errors after migration | Old app hits new schema or early contract | Migration timeline, query errors |
| Errors on only some Pods | Config/image drift or unconverged instances | Pod digests, config revisions |
| Errors by tenant or cohort | Data shapes, routing affinity, feature flags | Tenant cohorts and data distribution |
| Errors only on long connections | Connection reuse or protocol/session state | Connection age, backend versions |
| Duplicate transactions/events | Retries, redelivery, or mixed consumer ownership | Idempotency keys, event history |
| Data errors persist after rollback | Candidate wrote incompatible state | Data audit, schema/value versions |

Symptoms are starting points, not conclusions. For instance, rising 5xx during a rollout can also stem from low candidate capacity, database saturation, or route propagation delays.

## 5. Preserving Evidence While an Incident Is Active

When errors surface, avoid destroying state needed to establish root cause.

Before making further changes:
- Record release IDs, commit SHAs, and image digests for stable/candidate.
- Record rollout start time and each traffic weight change.
- Snapshot Pod/ReplicaSet/Service/EndpointSlice or route revision states.
- Record config revisions and feature flag states.
- Save relevant logs, metrics, traces, and events.
- Record current schema/migration versions.
- Record queue lag, retries, DLQ, and consumer assignments if applicable.
- Log all manual or automated actions run.
- Preserve sanitized test/request samples.

Do not delete candidate workloads, Pods, or event evidence immediately upon seeing errors. If blast radius must be reduced, apply controlled mitigation and log timestamps/changes.

## 6. Ordered Diagnostic Procedure

### Step 1 — Assess Impact and Protect Users

Answer:
- Which endpoints, tenants, regions, or events are affected?
- How much did error rates and latencies shift from baseline?
- Is there data loss, duplicate side effects, or security impact?
- What stage is the rollout in?
- How much actual traffic is the candidate receiving?
- Does stable have enough capacity if candidate is removed?

If data loss, duplicate payments, or authorization bypass is at risk, prioritize containment per incident policy. Do not ramp exposure while impacts remain unclear.

### Step 2 — Pause Promotion

On anomalous signals:
- Stop increasing replicas/traffic weight.
- Retain release IDs and candidate digests.
- Check whether routes/aliases have converged.
- Determine whether new requests continue reaching the candidate.
- Do not delete candidate workloads before gathering evidence.

Pause is an investigation state. If hard guardrails fail, escalate to rollback/containment per runbook.

### Step 3 — Map Version Topology

Diagram the path of a failing request/event:

```mermaid
flowchart LR
    C[Client] --> G[Gateway]
    G --> A1[API stable v1]
    G --> A2[API candidate v2]
    A1 --> DB[(Shared database)]
    A2 --> DB
    A2 --> Q[Event queue]
    Q --> W1[Worker stable v1]
    Q --> W2[Worker candidate v2]
    A1 --> R[(Shared cache/session)]
    A2 --> R
```

The diagram must reflect actual topology. Note which requests reach which version, which components create data, and which read that data.

Build a table:

| Component | Stable Version | Candidate Version | Revision/Config | Status |
|---|---|---|---|---|
| API | v1 / digest A | v2 / digest B | old/new config | Ready/serving |
| Worker | v1 | v2 | consumer group | Active/lag |
| Database | Schema N | Schema N+1 | migration ID | Expand/contract |
| Gateway | Route rev R1 | Weight rev R2 | 90/10 | Programmed? |
| Cache | Format C1 | Format C2 | namespace/key | Shared/separate |

If a component lacks a version label, pull it from build metadata, image digests, deployment revisions, or release manifests.

### Step 4 — Reconstruct the Timeline

Build a timeline in a single timezone:

| Time | Event | Evidence |
|---|---|---|
| T0 | Stable baseline starts | Dashboard/logs |
| T1 | Candidate deploys | Release events |
| T2 | Candidate Ready | Pod/revision status |
| T3 | Traffic starts shifting | Route events |
| T4 | Migration/config/flag changes | Change log |
| T5 | First error | Traces/error logs |
| T6 | Pause/rollback | Operator action |
| T7 | Errors drop or persist | Metrics/data check |

Correlate errors against timing of:
- Candidate becoming Ready.
- Traffic overlap starting.
- Traffic weight changes.
- Schema migrations running.
- Config/secret/feature flag changes.
- New workers starting consumption.
- Old connections expiring/draining.

If multiple changes happen together, never conclude one change is the sole cause until isolated.

### Step 5 — Classify Errors by Version Pair

Do not filter only by candidate. Identify interacting pairs:

- API v1 → DB schema N+1.
- API v2 → DB schema N+1.
- Producer v2 → Consumer v1.
- Producer v1 → Consumer v2.
- Session v2 → API v1.
- Cache writer v2 → Cache reader v1.
- Gateway route R2 → Pod still on image v1.

Pick a representative failing request/operation and record its complete chain of version pairs.

### Step 6 — Compare Identical Inputs Across Both Versions

Where safe to replay:
- Use identical sanitized requests/inputs.
- Run in an isolated environment or read-only/shadow path.
- Compare responses, side effects, queries, and event outputs.
- Keep configs, datasets, and dependency revisions identical.
- Never replay twice onto production side effects without idempotency.

If candidate and stable yield different results, distinguish:
- Expected differences from new features.
- Incompatible contracts.
- Regressions isolated to one version.
- Regressions triggered only on data written by the other version.

### Step 7 — Verify Hypotheses with Small Experiments

Each hypothesis needs:
- Supporting signs.
- Counter-evidence.
- Reproducible test.
- Minimal isolating change.
- Stopping condition.

For example, if suspecting session format, create a session with v2 and read it with v1 in a test environment. You do not need to alter production routing to validate this hypothesis.

## 7. Using Logs, Metrics, and Traces to Find Version Pairs

### 7.1. Minimum Metadata

Attach reasonable-cardinality metadata:
- `service`
- `environment`
- `release_id`
- application version
- shortened image digest or artifact identifier
- config revision
- route/traffic track
- region/cluster
- schema/event version where meaningful

Do not put raw user IDs, access tokens, session cookies, or sensitive payloads in metric labels.

### 7.2. Request/Trace Correlation

A trace should capture:
- Which backend/version the gateway selected.
- API version handling the request.
- Downstream service versions.
- Database/schema revision if instrumented.
- Cache operations and key namespaces/versions.
- Event IDs and producer versions.
- Worker version processing events.
- Retries/attempts and correlation IDs.

Propagate trace context across HTTP, message headers, and workers where supported.

### 7.3. Metrics Separated by Stable and Candidate

Track independently:
- Request rate.
- Error rate.
- p50/p95/p99 latency.
- Timeouts/retries.
- CPU/memory/concurrency.
- Connection pool saturation.
- Cache hit/miss.
- Database queries/locks/connections.
- Queue age/lag/retries/DLQ.
- Business success/failure.
- Actual traffic share.

Service-wide metrics can hide candidate bugs when candidate receives only 5% traffic. Conversely, the candidate itself may look fine while shared dependencies saturate because both versions spin up connection pools.

### 7.4. Error Logs Need Context

Useful logs record:
- Timestamp.
- Release/version.
- Operation name.
- Error class/code.
- Dependency/endpoint.
- Retry attempt.
- Correlation/trace ID.
- Schema/protocol version if applicable.

Never log secrets for debugging convenience. Use safe identifiers and query controlled datasets.

## 8. Layer-by-Layer Compatibility Diagnostics

### 8.1. Application-to-Application APIs

Check:
- OpenAPI/protobuf/GraphQL schemas.
- Required/optional fields.
- Nullability and defaults.
- Enum additions/removals.
- HTTP status semantics.
- Error response shapes.
- Headers/content types.
- Pagination/cursors.
- Idempotency contracts.
- Timeout/retry semantics.

A frequent bug occurs when one side changes semantics while keeping field names/types intact, allowing formal contract tests to pass while business behavior breaks.

### 8.2. Producer/Consumer Events

Check:
- Schema ID/version in messages.
- Producer image/version.
- Consumer version and subscription.
- Partition keys and ordering.
- Batch sizes.
- Retry/ack/visibility timeouts.
- Dead-letter queues.
- Duplicate detection.
- Unknown field/enum handling.
- Event replay compatibility.

Consumer v1 might process a v2 event, silently drop an important field, and write corrupt data without throwing exceptions. Always verify business invariants, not just error logs.

### 8.3. Application/Database

Check:
- Schema migration timeline.
- Queries and modified columns/tables.
- Defaults/nullability.
- Indexes/constraints.
- Transaction isolation.
- Lock durations.
- Stored procedures/views.
- Backfill progress.
- Data formats and encodings.
- Reader/writer compatibility.

If v2 writes data that v1 cannot read, rolling back code is insufficient. Identify affected records and choose forward migration, forward-fix, or compensation.

### 8.4. Cache/Sessions

Check:
- Key prefixes and namespaces.
- Serialization formats.
- TTLs and invalidation.
- Cache warm-up.
- Session/token versions.
- Signing/encryption key rotation.
- Sticky sessions and client reconnects.
- Which version created shared cache state.

When changing formats, use versioned keys or time-boxed dual-read/dual-write. Set clear criteria to retire the old format once no consumers need it.

### 8.5. Network/Protocols/Connections

Check:
- Connection age and backend selection.
- HTTP keep-alive/HTTP2.
- WebSocket/gRPC streams.
- TLS/certificates.
- Protocol negotiation.
- Graceful shutdown/GOAWAY.
- Connection draining.
- Retries when backends are removed.
- DNS/endpoint propagation.

Changing route weights does not necessarily migrate open connections. Some errors clear only after old connections drain or clients reconnect.

### 8.6. Configuration/Secrets/Feature Flags

Check:
- Config revisions per Pod.
- Secret versions/references.
- Feature flag evaluations.
- Default values and fallbacks.
- Environment variables.
- Config refresh/reload behavior.
- Candidate permissions/IAM.
- Config rollout timing relative to image rollout.

Do not assume every Pod in the same namespace received new config simultaneously. Expose config revisions safely from running processes where possible.

## 9. Common Failure Patterns and Verification Methods

### 9.1. API v2 Writes Data, API v1 Cannot Read It

**Symptom:** some read requests on recently updated records error out or miss fields.

**Hypothesis:** v2 altered record format or invariants; subsequent read requests routed to v1.

**Verification:**
1. Capture the failing record ID.
2. Identify the version that wrote the record.
3. Identify the version that read the record.
4. Compare schemas/data representations.
5. Replay against cloned fixtures.
6. Check how many other records are affected.

**Mitigation:** reduce/cut candidate traffic, stop writing the new format, or deploy dual-write/compatibility fixes. Never delete new data before confirming recovery paths.

### 9.2. Producer v2 Emits Messages That Break Worker v1

**Symptom:** queue lag and DLQ rise once the candidate producer receives traffic.

**Verification:**
- Event schema/version.
- Sanitized sample messages.
- Consumer logs and attempt counts.
- Unknown field/enum handling.
- Batch failure semantics.

**Mitigation:** revert producer to compatible payloads, route the message cohort to compatible consumers, or retain messages in DLQ/retry per runbook. Never purge queues just to turn dashboards green.

### 9.3. Sessions Created on v2 Are Rejected by v1

**Symptom:** users log in successfully, then receive 401/500 on the next request depending on backend.

**Verification:**
- Route/backend of each request.
- Cookie/session versions.
- Token issuer/audience/claims.
- Key rotation timeline.
- Session store serialization.

**Mitigation:** maintain dual-read, session migration, or temporary affinity where appropriate. Do not extend affinity indefinitely to mask compatibility defects.

### 9.4. Cache Misses Spike During Rollout

**Symptom:** latency and database load rise when v2 begins taking traffic.

**Verification:**
- Cache hit/miss by version.
- Key prefixes.
- TTLs.
- Warm-up behavior.
- Cache value formats.
- Invalidation volume.

**Mitigation:** restore key compatibility or perform bounded cache warm-up. Monitor database headroom so cache misses do not trigger a secondary outage.

### 9.5. Errors Appear Only on Certain Connections

**Symptom:** fresh requests to candidate succeed, while long connections or gRPC streams fail.

**Verification:**
- Connection age.
- Backend/version selected when opening the connection.
- Protocol negotiation.
- Graceful shutdown.
- Proxy/gateway route propagation.
- Client retry/reconnect.

**Mitigation:** drain connections cleanly per protocol, emit GOAWAY/close where supported, and monitor reconnects. Avoid severing all connections at once without assessing impact.

### 9.6. Duplicate Events or Transactions

**Symptom:** side effects outnumber logical events, typically during rollouts or retries.

**Verification:**
- Idempotency keys.
- Event IDs.
- Delivery attempts.
- Producer versions.
- Consumer groups/partitions.
- Transaction commit and ack ordering.
- Whether two consumers processed the same logical input.

**Mitigation:** stop the duplicate source, preserve event evidence, and execute deduplication/compensation. Do not assume rolling back workers erases committed side effects.

## 10. Kubernetes: Inspecting Running Version States

The following commands are read-only rollout checks. Substitute namespace, labels, and resources for your environment.

### 10.1. Viewing Pods by Version Label

```bash
kubectl get pods -n production -l app=catalog-api -L version,track -o wide
```

Check:
- Which Pods belong to stable/candidate.
- Images/versions.
- Nodes and restart counts.
- Ready status.
- New Pods not yet receiving traffic.
- Old Pods still present after route switches.

### 10.2. Viewing Deployments and ReplicaSets

```bash
kubectl get deployment,replicaset -n production -l app=catalog-api
kubectl rollout status deployment/catalog-api -n production
kubectl rollout history deployment/catalog-api -n production
```

Rollout status shows controller progress, not application compatibility or business health.

### 10.3. Viewing Actual Endpoints

```bash
kubectl get service catalog-api -n production -o yaml
kubectl get endpointslices -n production -l kubernetes.io/service-name=catalog-api -o yaml
```

Match selectors and endpoint addresses against stable/candidate Pods. Never infer traffic split solely from replica counts.

### 10.4. Viewing Logs by Pod/Version

```bash
kubectl logs -n production deployment/catalog-api --all-pods=true --since=20m
kubectl describe pod catalog-api-xxxxx -n production
```

When comparing versions, fetch logs per Pod or filter in your log platform by version/release ID. Avoid mixing logs from both versions and losing context.

### 10.5. Checking Running Image Digests

```bash
kubectl get pods -n production -l app=catalog-api -o wide
kubectl describe pod catalog-api-xxxxx -n production
```

In Pod status, match `imageID` against the release manifest and approved digest. Identical image tags do not prove identical digests.

## 11. Reproducing Mixed-Version Bugs in Test Environments

A useful reproduction recreates both versions and dependency states rather than running the candidate alone.

### 11.1. Pin Inputs

Record:
- Stable image digest.
- Candidate image digest.
- Config revision per version.
- Database engine/schema version.
- Event schema version.
- Cache/session format.
- Gateway/controller version.
- Traffic profile and seed.
- Feature flag states.
- Dataset fixture and run ID.

### 11.2. Reproduction Matrix

| Experiment | API | Worker | Schema | Goal |
|---|---|---|---|---|
| A | v1 | v1 | N | Baseline |
| B | v2 | v2 | N+1 | Candidate baseline |
| C | v1 | v2 | N+1 | Consumer/reader compatibility |
| D | v2 | v1 | N+1 | Producer/old consumer compatibility |
| E | v1 + v2 | v1 + v2 | N+1 | Mixed-version coexistence |
| F | v1 | v1 | N+1 after candidate writes | Rollback compatibility |

Not every combination is needed if topology forbids it; document active combinations and why others were excluded.

### 11.3. Reproducing with Representative Data

Fixtures should cover:
- Old un-backfilled records.
- Records written by v2.
- Null/missing fields.
- New enums/fields.
- Boundary values.
- Large or rare records.
- Event retries/redeliveries.
- Old and new sessions.

Use synthetic or anonymized data. Never replay production side effects directly.

### 11.4. Replay and Shadow Mode

Shadow mode lets the candidate receive copies of requests/events without emitting side effects. Compare:
- Responses/statuses.
- Business results.
- Query shapes.
- Event outputs.
- Latency/resources.
- Error classes.

If the shadow candidate still accesses production dependencies, ensure read-only isolation or write-path fencing. A shadow request can cause real side effects unless the app enforces true dry-run mode.

## 12. Mitigation During Rollout

Choose mitigation by offending layer and reversibility.

| Action | When Appropriate | Check Before Acting |
|---|---|---|
| Pause rollout | Need to preserve topology to investigate | Confirm controllers/automation won't auto-resume |
| Reduce candidate weight | Errors scale with candidate traffic | Routes converged and stable has capacity |
| Route candidate to 0 | Hard guardrails breached | Old connections, sticky sessions, and retries |
| Disable feature flag | Bug sits in new feature path | Flag scope and compatible fallback |
| Stop new producer | Event payloads break old consumers | Queue backlog and already-published messages |
| Stop candidate consumer | Duplicates or misprocessing | Ownership, in-flight messages, and acks |
| Forward fix | State changed and code rollback is unsafe | Compatibility matrix and tests |
| Roll back image | Old version can read current state | Schema/data/event compatibility |
| Drain connections | Protocol errors on old connections | Graceful drain and client reconnect |

### 12.1. Pause Is Not Rollback

Pause freezes current state for diagnostics. Rollback changes release state. When version-pair evidence is needed, pausing preserves topology; when errors cause heavy impact, reducing exposure or rolling back may take priority.

### 12.2. Layer-by-Layer Rollback

You can roll back:
- Traffic routes.
- Application images.
- Worker versions.
- Feature flags.
- Config revisions.
- Database migrations (only if genuinely safely reversible).
- Event producer schemas.

Not every layer is reversible. If v2 wrote new data, you may need forward migrations or compensation instead of schema rollback.

### 12.3. Do Not Roll Back to an Incompatible Old Version

If the candidate wrote a new format, shifting all traffic back to v1 can worsen failures. Before rolling back, check:
- Can the old version read new state?
- Can new writers be stopped?
- Can dual-read/conversion be used?
- Is a forward fix needed so all versions read cleanly?
- Are event/transaction replays or compensations needed?

## 13. Checking Secondary Causes: Capacity and Routing

Not every mixed-version rollout failure is a contract bug.

### 13.1. Capacity

Two running versions concurrently can:
- Double total connection pools.
- Raise memory/CPU due to duplicate instances.
- Trigger cache warm-up storms.
- Double-hit dependencies in shadow mode.
- Trigger unexpected HPA scaling.
- Push queue consumer concurrency past capacity.

Compare combined stable + candidate load against baseline. Check dependency saturation before blaming code.

### 13.2. Routing

Check:
- Configured weights vs. observed request shares.
- Sticky sessions/cookies.
- HTTP keep-alive/HTTP2.
- Whether retries switch backends.
- Gateway propagation.
- EndpointSlice and readiness.
- DNS/cache TTLs.
- Connection draining.

If a user alternates between two versions, failures may occur across request sequences rather than single requests.

### 13.3. Config and Secrets

Compare live configs across Pods:
- ConfigMap/secret references.
- Secret versions.
- Environment variables.
- Feature flags.
- Runtime settings.
- Certificates/trust bundles.
- External endpoints.

An independent config rollout can create mixed config even when image digests match.

## 14. Guardrails and Criteria to Resume Rollout

Before resuming:
- Root cause is identified or risk scope is contained.
- Compatibility matrix proves support for remaining coexisting version pairs.
- Per-version errors/latency return within guardrails.
- Business invariants and data integrity pass.
- Queue lag/retries/DLQ are stable.
- Stable retains sufficient capacity for rollback.
- Routes and config revisions have converged.
- Rollback/forward recovery is verified.
- Owners and approvers agree to proceed.

Do not resume merely because overall error rate dropped when candidate weight hit 0. Understand why the bug occurred and ensure the next promotion step will not recreate the same conditions.

## 15. Incident Example: Catalog API v1 and v2 Coexisting

### 15.1. Context

Catalog API runs three v1 replicas. Release v2 adds `normalized_name` to improve search. The migration adds the new field and the candidate starts writing it. Gateway splits 90% to v1 and 10% to v2.

After a few minutes:
- Some detail requests return 500.
- Candidate metrics look normal.
- Stable error rate rises slightly.
- Cache misses rise.
- Not all products fail.

### 15.2. Initial Hypotheses

v2 writes new data, then read requests for those records route to v1. v1 assumes an old field is always populated or deserializes records under the old model.

Another hypothesis is v2 changed cache keys, spiking cache misses. Both hypotheses can be true simultaneously.

### 15.3. Evidence to Collect

1. Traces of failing detail requests.
2. Pod/version handling product write requests.
3. Pod/version handling product read requests.
4. Product records and schema state.
5. Cache key namespaces and hit/miss by version.
6. Migration events and backfill progress.
7. Gateway route weights and observed request shares.

### 15.4. Reproduction

In lab:
- Create schema N+1.
- Deploy v1 and v2 concurrently.
- Send an update via v2.
- Send a read via v1.
- Compare responses and queries.
- Disable cache to separate DB errors from cache errors.
- Re-test once v1 has dual-read compatibility.

If errors disappear when v1 reads new records cleanly, the compatibility hypothesis strengthens. If they vanish only when cache is off, inspect cache format/invalidation further.

### 15.5. Mitigation and Recovery

- Pause promotion.
- Reduce or disable v2 traffic if stable can read current state.
- If v1 cannot read v2-written data, do not blindly roll back the image.
- Deploy a compatibility patch to v1 or a forward fix so both versions read cleanly.
- Resume traffic ramping only once data correctness, cache behavior, and business metrics pass.
- Defer contract migration until zero old dependent versions remain.

### 15.6. Takeaways

A candidate can pass isolated readiness and health checks yet remain incompatible with stable. Health gates must include compatibility tests and mixed-version integration tests prior to promotion.

## 16. Preventing Mixed-Version Bugs in Release Design

### 16.1. Compatibility-First Deployment

Design release sequencing:
1. Extend schemas/protocols backward-compatibly.
2. Release versions reading both old and new formats.
3. Shift writers/traffic in steps.
4. Wait for all old consumers to exit the system.
5. Backfill and verify data.
6. Contract old fields/protocols after the rollback window.

### 16.2. Expand-Contract

Do not combine add/rename/drop into one migration if old/new apps must coexist.

Column change example:
- Release A: add `full_name`; code reads `display_name` or `full_name`.
- Backfill: copy old values to `full_name`.
- Release B: dual-write or switch writer per policy.
- Once zero old apps remain: read/write `full_name` exclusively.
- Release C: drop `display_name`.

Each step requires compatibility tests against real application versions.

### 16.3. Contract Testing

Contract tests verify producers/consumers against schemas and semantics. Include:
- Provider contracts.
- Consumer contracts.
- Backward compatibility checks.
- Forward compatibility checks when needed.
- Event schema compatibility.
- API error/field semantics.
- Session/cache serialization tests.
- Migration compatibility tests.

Contract tests do not replace end-to-end tests for connections, retries, and timing, but catch many mismatches pre-release.

### 16.4. Feature Flags

Feature flags decouple code deployment from activation. However:
- Flags need safe defaults.
- Both stable and candidate must handle flag states during rollouts.
- Flag targeting must be deterministic for stable cohorts.
- Never flip a flag making schema incompatible with old versions.
- Assign owners and expiry dates to clean up flags.
- Log flag revisions/evaluations safely.

### 16.5. Drain and Version Retirement

Before contracting:
- Confirm zero old Pods/instances remain.
- Confirm old connections have drained.
- Confirm queue backlogs from old consumers are processed.
- Confirm old scheduled jobs no longer run.
- Confirm the rollback window has closed.
- Check all regions/clusters.
- Record version retirement evidence.

Do not rely solely on Deployment desired replicas = 0. Jobs, function invocations, connections, or consumers may linger elsewhere.

## 17. Decision Matrix: Choosing Actions by Failure Type

| Evidence | Priority Action | Condition |
|---|---|---|
| Candidate fails alone, stable healthy | Cut candidate to 0 or roll back | Stable compatible with current state |
| Fails only when v2 writes, v1 reads | Stop new writer and forward-compat fix | Assess already-written records |
| Producer v2 breaks consumer v1 | Stop/revert producer payload or route events | Preserve messages and process backlog |
| Session v2 unreadable on v1 | Dual-read/migrate sessions or bounded affinity | Without weakening security |
| Cache key mismatch | Compatibility namespace/warm-up | Prevent stale/poisoned reads |
| Dependency saturation from two versions | Cap concurrency/instances, tune capacity | Preserve rollback headroom |
| Route unconverged | Wait and verify data plane | Do not raise weight further |
| Differing config revisions | Sync config cleanly | Avoid secret rotations causing outages |
| Written data cannot be rolled back | Forward fix/compensation | Clear data owner and audit |

## 18. Quick Diagnostic Runbook

### 18.1. First 5 Minutes

1. Stop promotion.
2. Confirm impact scope and hard guardrails.
3. Record release IDs, digests, and traffic weights.
4. Grab versions/config revisions of each backend.
5. Save traces and logs for a representative error.
6. Check database migrations, event producers/consumers, and feature flags.
7. Check stable capacity and rollback safety.

### 18.2. Isolation Phase

1. Diagram version topology.
2. Build deployment/config/data timeline.
3. Identify version pairs in traces.
4. Compare identical inputs on stable/candidate if replay is safe.
5. Check schemas, events, sessions, caches, and protocols.
6. Check capacity/routing to rule out secondary causes.
7. Reproduce in lab with pinned digests and fixtures.

### 18.3. Before Resuming Rollout

1. Choose mitigation or forward fix.
2. Verify data compatibility after changes.
3. Check actual traffic share and route convergence.
4. Check business invariants and error/latency.
5. Verify which old versions remain in any region/worker.
6. Record resume criteria and approvers.
7. Monitor closely during incremental promotion.

## 19. Common Mistakes

1. **Checking only candidate logs.** Failures may come from stable reading candidate-written data; trace both writers and readers.
2. **Blaming candidate because errors started post-deploy.** Migrations, configs, or routes may have changed too; build a timeline.
3. **Looking only at Pod Ready.** Readiness does not prove mixed-version compatibility; add contract and integration gates.
4. **Rolling back images immediately.** New data may be incompatible with old versions; inspect state first.
5. **Watching only aggregate error rate.** Low candidate traffic masks failures; split metrics by version.
6. **Ignoring workers/queues.** APIs may look healthy while old consumers fail; track producer and consumer versions.
7. **Skipping session affinity checks.** Sequential request failures can be hidden by random routing; log backend per request.
8. **Ignoring old connections.** New routes do not move open connections; check age/drain.
9. **Combining code and schema changes without a compatibility window.** Old apps hit new schemas; use expand-contract.
10. **Making new event fields immediately required.** Old consumers break; roll out consumers first or keep payloads compatible.
11. **Changing cache keys and values simultaneously.** Causes cache misses or deserialization errors; version keys/values and migrate.
12. **Flipping global feature flags mid-rollout.** Stable lacks new code paths; verify both versions before activation.
13. **Replaying non-idempotent requests to production.** Creates duplicate side effects; use isolated shadows/read-only or separate fixtures.
14. **Deleting Pods/events to clear errors before collecting evidence.** Destroys timelines and state; preserve evidence.
15. **Declaring recovery on route rollback alone.** In-flight connections and data persist; verify actual state.
16. **Ignoring queue lag and DLQ.** Consumer failures accumulate after API traffic stabilizes; monitor backlogs.
17. **Failing to budget combined stable + candidate capacity.** Both versions exhaust dependency limits; plan capacity for overlap.
18. **Contracting schemas before the rollback window closes.** Eliminates rollback options; wait for old versions and connections to retire.
19. **Failing to record release/config/schema revisions during incidents.** Prevents reproduction; save a Run/Release Manifest.
20. **Resuming rollout with missing telemetry.** Lacks safety proof; mark inconclusive and restore observability first.

## 20. Mixed-Version Incident Checklist

| Item | Question | Evidence |
|---|---|---|
| Impact | Which endpoints/tenants/regions/events are affected? | Incident scope |
| Release identity | Stable/candidate digests and release IDs? | Release manifest |
| Topology | Which version pairs interact? | Version map |
| Timeline | When did traffic, migrations, configs, and flags change? | Event timeline |
| Routing | Configured vs. observed traffic share? | Gateway metrics |
| Runtime | Which Pods/instances are Ready/serving? | Runtime inventory |
| API contract | Are request/response/error semantics compatible? | Contract traces |
| Database | What phase is schema/data format in? | Migration record |
| Events | Producer/consumer versions, retries, and DLQ? | Message metadata |
| Cache/session | Are key/value/session formats shared? | Cache/session diagnostics |
| Connections | Are old connections or long streams open? | Connection telemetry |
| Capacity | Does combined stable + candidate load exceed limits? | Saturation metrics |
| Reproduction | Reproducible with pinned digests/fixtures? | Reproduction report |
| Mitigation | Pause, route, flag, drain, or rollback? | Action log |
| Data recovery | Do records/events/transactions need compensation? | Data audit |
| Resume gate | Do compatibility and SLOs pass? | Gate evidence |
| Prevention | What tests/migrations/policies must be added? | Follow-up actions |

## 21. Practice Exercises

### Exercise 1 — API v2 Writes Data, API v1 Errors on Read

**Setup:**
- API v1 and v2 run behind one Service.
- Database expanded with a new field.
- v2 writes the new field.
- v1 still uses the old model.

**Tasks:**
1. Create a record via v2.
2. Send a read request via v1.
3. Capture traces for writer and reader.
4. Identify the incompatible data contract.
5. Propose a forward fix or dual-read.
6. Prove v1 and v2 both read cleanly throughout the rollback window.

### Exercise 2 — Producer/Consumer Version Skew

**Setup:**
- Producer v2 adds a field to events.
- Worker v1 processes the queue.
- Queue has retries and a DLQ.

**Tasks:**
1. Emit a new event.
2. Observe worker v1.
3. Inspect retries, queue lag, and DLQ.
4. Update workers in compatible order.
5. Replay messages in a lab environment.
6. Verify idempotency prevents duplicates.

### Exercise 3 — Session Format Mismatch

**Setup:**
- Login requests reach v2.
- Subsequent requests may reach v1.
- Session store is shared.

**Tasks:**
1. Create a session on v2.
2. Route read requests to v1.
3. Observe deserialization/auth errors.
4. Test dual-read or session migration.
5. Verify cookies/tokens do not leak into logs.
6. Determine when v1 can be retired.

### Exercise 4 — Old Connections After Traffic Shift

**Setup:**
- HTTP/2 or gRPC clients hold long-lived connections.
- Gateway shifts weight to candidate.
- Some old connections remain bound to old backends.

**Tasks:**
1. Log backend/version at connection setup.
2. Shift route weight.
3. Observe new requests vs. requests on old connections.
4. Execute graceful drain.
5. Check reconnects and error rate.
6. Confirm zero connections remain on retired versions.

### Exercise 5 — Choosing Rollback vs. Forward Fix

**Setup:**
- Candidate wrote data in a new format.
- Old version cannot read some records.
- Candidate has a regression on one endpoint.

**Tasks:**
1. Scope the affected records.
2. Assess whether image rollback is safe.
3. Compare route rollback, compatibility patch, and forward fix.
4. Propose compensation if side effects occurred.
5. Define gates before resuming promotion.

## 22. Self-Check Questions

**Question 1.** Why might mixed-version bugs fail to appear when testing the candidate alone?

*Answer hint:* The candidate may be compatible with the new schema/events yet incompatible with data or consumers created by the old version. Bugs appear only when the two versions interact.

**Question 2.** How does version skew differ from a candidate-only defect?

*Answer hint:* A candidate-only defect occurs even when running the candidate in isolation. Version skew requires a combination of versions or state produced by another version.

**Question 3.** Why must both writer version and reader version be identified?

*Answer hint:* The writer may produce a new data format that an old reader version fails to parse. Looking only at the version returning the error misses the data source.

**Question 4.** What failures does expand-contract reduce?

*Answer hint:* It keeps schemas compatible while old and new apps coexist, removing old fields/protocols only after zero dependent consumers remain.

**Question 5.** Does setting route weight to 0 immediately end all candidate requests?

*Answer hint:* No. Open connections/streams, sticky sessions, or retries may still reach the old backend; verify propagation and drain.

**Question 6.** Why can rolling back an image worsen a data incident?

*Answer hint:* The old version may be unable to read data written by the candidate. Verify compatibility first or use forward fixes/compensation.

**Question 7.** When should shadow traffic be used?

*Answer hint:* When comparing a candidate without exposing its responses or side effects to users. Ensure write paths are isolated or genuinely dry-run.

**Question 8.** What are the minimum criteria to resume a rollout?

*Answer hint:* Compatibility of remaining coexisting version pairs is proven, health/business guardrails pass, routes/configs converge, data is safe, and a rollback/forward recovery plan exists.

## Conclusion

Bugs that occur only when two versions run simultaneously typically stem from a shared contract or state: database schema, event payloads, cache/session formats, API protocols, configuration, feature flags, or connection lifecycles. Diagnosis requires reconstructing topology and timeline, identifying writer/reader versions, separating metrics by version, and tracing across dependencies.

Pause promotion on anomalous signals, preserve evidence, and reproduce using pinned artifact digests and data. Choose mitigation based on live state: reduce exposure, fix compatibility, drain connections, roll back code, or forward-fix data. Resume only once coexisting versions are tested, business invariants hold, and recovery paths are clear. The strongest prevention is designing expand-contract migrations, contract testing, and compatibility matrices before starting the rollout.
