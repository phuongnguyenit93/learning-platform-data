# Creating Ephemeral Environments and Isolated Data per Session

Reliability testing often requires injecting faults, sending many concurrent requests, restarting dependencies, filling queues, or testing recovery processes. If multiple CI sessions share a single database, cache, queue, or namespace, one session's run can mutate another session's state. One test might read records created by another, cleanup might delete resources still in use, or fault injection in one session might affect all workers.

Ephemeral environments and isolated data per session give each run an independent resource scope. The test session provisions an environment with a unique identifier, loads a reproducible dataset, runs scenarios, collects evidence, and tears down resources. When sessions run in parallel, fail mid-run, or require re-running for investigation, other sessions' data and state remain protected.

This lesson covers designing ephemeral environments for reliability testing and CI: session identification, infrastructure and data isolation, deterministic fixture creation, dependency management, parallel execution handling, safe cleanup, TTLs for orphaned resources, and evidence preservation. The goal is independent, reproducible test sessions with clearly managed lifecycles.

## 1. What Is a Per-Session Ephemeral Environment?

A per-session ephemeral environment is a set of resources provisioned for a single test run or a group of tests sharing a lifecycle. Resources may include:

- Dedicated cluster namespace or project.
- Dedicated database, schema, or database user.
- Dedicated queues, topics, and consumer groups.
- Dedicated cache namespace or key prefix.
- Dedicated object storage bucket or prefix.
- Dedicated network, containers, and service dependencies.
- Scoped secrets and credentials.
- Session-specific seed data, fixtures, and artifacts.
- Metrics, logs, traces, and reports tagged with the same session ID.

Environments can be created from containers, Kubernetes namespaces, cloud resources, database schemas, or CI-platform sandboxes. Isolation level must match test risk. A read-only test might use a separate schema; a failover or network-partition test may require a dedicated cluster or network to avoid impacting other sessions.

### 1.1. Unit of Isolation

Before designing, choose the unit of resource ownership:

| Unit | Scope | Appropriate When |
|---|---|---|
| Test case | A single test method | Tests create private state and need strong isolation |
| Test class/suite | A group of related tests | Resettable dependencies can be shared |
| CI job | A single job in a pipeline | Tests inside the job share an environment |
| CI run/session | One pipeline run or shard | Centralized traceability and cleanup are needed |
| Ephemeral environment | A temporary service stack | Integration, failover, or load tests span multiple components |

You do not have to spin up a new cluster for every test method. A single temporary cluster can serve a CI session while each test uses its own namespace, tenant, schema, or key prefix. Boundaries must be strong enough that one test cannot corrupt another test's data.

## 2. Why Does Every Session Need Separate Data?

Shared data creates hidden couplings:

- Test A deletes a record that Test B is asserting against.
- Test B consumes messages published by Test A.
- A cache key populated by another session prevents a test from exercising a cache miss.
- Sequences or counters continue from a previous run.
- A fault rule from one test stays active when another test starts.
- A failover test switches the primary that other tests are using.
- Cleanup deletes a commonly named bucket or queue.
- A rerun encounters data mutated by the prior attempt.

These issues make tests flaky, hard to reproduce, and capable of masking reliability bugs. When each session owns separate data, results can be traced directly to exact inputs, configurations, and environment states.

### 2.1. Isolation Sharpens Causal Conclusions

If a test builds a backlog and measures drain time, the queue must contain only that session's messages. If messages from other sessions sit in the queue, completion rate and drain time no longer reflect the scenario. Similarly, if a test checks idempotency but a key was already used in an earlier run, the outcome no longer represents a fresh request.

### 2.2. Isolation Does Not Replace Shared-Resource Testing

Some incidents only occur when multiple tenants or services contend for a shared resource. After verifying behavior in isolation, a separate test may be needed to explicitly exercise shared-resource contention. That test must deliberately establish sharing and bound its blast radius; accidental sharing should not occur across ordinary tests.

## 3. Assigning Stable, Unique Session IDs

Every session needs a unique identifier for resource naming, log tagging, and accurate teardown. A session ID can combine:

- CI run ID.
- Job or matrix shard ID.
- Attempt number.
- Commit or build reference.
- A short random suffix to avoid collisions.

Example identifier:

~~~text
reliability-48271-shard-03-attempt-1
~~~

The ID must satisfy:

- No collisions across concurrent sessions.
- Valid under platform resource-naming rules.
- Contains no secrets or personal data.
- Traceable back to the CI run and commit.
- Passed consistently across provisioning, testing, telemetry, and cleanup.
- Immutable across steps of the same session.

### 3.1. Generate the ID Once at Session Start

Do not let individual scripts generate different UUIDs for the same environment. The pipeline should generate the session ID once, store it in job outputs or metadata, and pass it to every step.

### 3.2. Distinguish Session ID and Attempt ID

When retrying a CI job, decide whether to reuse the old environment or create a new attempt. If a test may leave partial state behind, a fresh attempt is usually safer. Linking parent run ID and attempt ID preserves retry traceability without mixing resources.

### 3.3. Never Use Hardcoded Names for Temporary Resources

Names like test-db, shared-queue, or temp-bucket invite collisions. Use session IDs or scoped namespaces and verify resource ownership before deletion.

## 4. Designing the Environment Lifecycle

A test session typically follows these stages:

1. Generate session ID and metadata.
2. Validate quotas, permissions, and targets.
3. Provision environment and dependencies.
4. Wait for readiness and verify versions.
5. Create isolated data, seed, and validate fixtures.
6. Execute tests or fault injection.
7. Collect logs, metrics, traces, and test reports.
8. Reconcile results and data state.
9. Clean up resources.
10. Verify cleanup and publish final results.

~~~mermaid
flowchart TD
    A[Create session ID] --> B[Validate quota and permissions]
    B --> C[Provision isolated resources]
    C --> D[Wait for readiness]
    D --> E[Seed session data]
    E --> F[Run reliability scenarios]
    F --> G[Collect evidence]
    G --> H[Reconcile results]
    H --> I[Cleanup session resources]
    I --> J[Verify cleanup and publish report]
~~~

Every stage needs status tracking and timeouts. If provisioning fails partway, the pipeline must know which resources were already created so it can reclaim them. If tests fail, evidence must still be collected before tearing down the environment.

## 5. Choosing Isolation Levels per Resource Type

Not every resource needs the same level of isolation. Choose based on cross-impact potential and resettability:

| Resource | Isolation Option | What to Verify |
|---|---|---|
| Database | Separate database/schema/user | Constraints, migrations, connection limits |
| Queue/topic | Session- or tenant-scoped name | Message routing, retention, consumer groups |
| Cache | Namespace or key prefix | Bounded invalidation and eviction |
| Object storage | Separate bucket/prefix | Policies, versioning, and lifecycle |
| Container | Dedicated container/network | Ports, volumes, and resource quotas |
| Kubernetes | Dedicated namespace | RBAC, quotas, network policies |
| Service endpoint | Dedicated URL or route | DNS, certificates, and routing |
| Secret | Job-scoped secret | Do not reuse broad credentials |
| Telemetry | Session/run label with controlled cardinality | Queryability and retention |

If a backend lacks namespace support, a separate instance or an adapter layer enforcing non-colliding names may be needed. Do not assume key prefixes provide sufficient isolation if a flush or wildcard delete can affect keys outside the prefix.

## 6. Per-Session Databases and Data

Common approaches:

### 6.1. Dedicated Database

Creating a new database per session isolates schemas, transactions, and migrations. However, provisioning can be slower and consume quotas. Suitable for tests that alter schemas or test database-level recovery.

### 6.2. Dedicated Schema

One database can host multiple per-session schemas. This is lighter weight but requires ensuring every query, migration, and connection targets the right schema. A shared connection pool with poorly managed search paths can accidentally access the wrong schema.

### 6.3. Dedicated Tenant or Partition

If the application supports multi-tenancy, a unique tenant ID can be attached to every record and request. Tenant isolation must be verified at the application layer, database policies, and background workers. A single query missing a tenant predicate can expose or mutate another session's data.

### 6.4. Deterministic Seed Data

Seed data should:

- Have stable IDs within session scope.
- Maintain valid referential integrity.
- Be generated via versioned migrations/fixtures.
- Have sufficient volume and distribution for the scenario.
- Support checksum or invariant verification after seeding.
- Have no dependency on leftover data from previous runs.

Never use raw production data containing personal information directly in ephemeral environments. Use synthetic data or data sanitized according to security policies.

## 7. Reproducible Data

A test must be repeatable under identical conditions to distinguish system changes from input changes.

Factors to pin or record:

- Fixture version.
- Random number generator seed.
- Clock or logical timestamp.
- Operation IDs and idempotency keys.
- Workload profile and operation mix.
- Record/message counts.
- Schema version and migration state.
- Dependency versions and image digests.

If a test uses random data to explore states, save the seed and generated inputs. When a bug appears, reproduce it with the same seed before broadening fuzzing scope.

### 7.1. Using Controlled Seeds

A simple approach is deriving the seed from the session ID or test config and recording it in the report. Do not generate fresh seeds inside individual helpers when a test relies on a cohesive dataset. When multiple datasets are needed, create named sub-seeds with clear roles.

### 7.2. Avoiding Test Order Dependencies

Every test should create its own fixtures or receive fixtures in a known state. Never rely on a prior test having populated records, warmed caches, or opened queues. If a suite shares an environment, resets or namespacing must happen before each test.

### 7.3. Verifying Seed Data Before Execution

After loading data, check row counts, relationships, and invariants. If seeding fails to complete, abort the test. Never let a test run on a partial dataset and misinterpret a seed failure as an application bug.

## 8. Large Datasets and Snapshots

Some reliability tests require enough data to expose issues in indexing, compaction, backups, restores, or replication. Options include:

- Deterministic seed-generated synthetic datasets.
- Checksum-verified baseline snapshots.
- Copy-on-write cloned template databases where platform-supported.
- Versioned object fixtures with manifests.
- Deterministic-sequence simulated log/message streams.

Snapshots reduce seed time but require managing versions, capacity, and freshness. Never let multiple sessions write to a shared snapshot or volume if operations could mutate the underlying source.

### 8.1. Clones and Copy-on-Write

Fast clones share initial blocks and diverge on write. Verify platform semantics: deleting a clone must not delete the source snapshot, and quotas must account for copy-on-write growth.

### 8.2. Data Manifests

Each dataset should have a manifest recording schema version, record counts, object counts, checksums, seed, creation time, and purpose. Tests verify the manifest before running and record the manifest ID in reports.

## 9. Isolating Queues, Topics, and Consumer Groups

Message brokers easily cause cross-contamination if sessions share topics or consumer groups without explicit routing.

Options:

- Dedicated topic per session.
- Dedicated queue or routing key.
- Session ID header with enforced consumer filtering.
- Dedicated consumer group so offsets are never shared.
- Prefixes for dead-letter queues and retry queues.

Dedicated topics give strong isolation but increase metadata and quota usage. Shared topics with session headers are lighter, but every producer and consumer must honor the filter; one unfiltered consumer can steal another session's messages.

### 9.1. Message Reconciliation

Attach message IDs, session IDs, and sequences. After the test, reconcile accepted, processed, retried, dead-lettered, and pending message counts. Never check only that queue depth equals zero, as messages may have been stolen or dropped.

### 9.2. Consumer Cleanup

Stop consumers, wait for in-flight messages to settle or be nacked per semantics, and only then delete queues/topics if allowed. Never delete a topic still used by another session or before evidence is exported.

## 10. Dedicated Caches and Key Namespaces

Shared caches can cause tests to read another session's data or flush keys out of scope. Use namespaces/prefixes containing the session ID:

~~~text
reliability:<session-id>:inventory:<sku>
reliability:<session-id>:config:<name>
reliability:<session-id>:idempotency:<operation-id>
~~~

Ensure that:

- All reads, writes, and invalidations use the namespace.
- Pattern deletes stay within session scope.
- TTLs and freshness metadata are preserved accurately.
- Cache warm-up loads only session data.
- Stampede tests do not generate unbounded load on shared backends.
- Cleanup does not delete another session's keys.

Prefixes organize keys but are not security boundaries. If cache ACLs are supported, grant permissions per namespace or credential.

## 11. Container-Based Environments

Containers work well for fast-starting dependencies like databases, brokers, caches, mock object stores, or service stubs. A fixture can own multiple containers and private networks:

~~~java
try (ReliabilityEnvironment env = ReliabilityEnvironment.start(sessionId)) {
    env.database().seed(dataset);
    env.broker().createSessionQueues(sessionId);
    env.cache().useNamespace(sessionId);

    runReliabilityScenarios(env);
}
~~~

`ReliabilityEnvironment` is a project-defined abstraction, not a built-in Java API. It should implement `AutoCloseable`, register each resource immediately upon creation, and tear them down in reverse order. If startup fails partway, the factory must close resources already created.

### 11.1. Pinning Images and Configurations

Use pinned image versions or digests rather than floating tags. Record:

- Image name and digest.
- CPU/memory limits.
- Non-sensitive environment variables.
- Port and network mappings.
- Volume mounts.
- Health/readiness conditions.
- Schema and fixture versions.

If an image changes between runs, results are no longer directly comparable.

### 11.2. Resource Limits

Ephemeral containers still consume host or worker CPU, memory, disk, and network. Set quotas so a stress-test session does not destabilize concurrent sessions. Document whenever container limits differ from production configs, as this affects result interpretation.

## 12. Ephemeral Environments on Kubernetes

Per-session namespaces can group deployments, services, config maps, secrets, jobs, and network policies for a single run.

Illustrative manifest example:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: reliability-run-48271
  labels:
    app.kubernetes.io/part-of: reliability-test
    test-session: run-48271
  annotations:
    cleanup-after: "2026-12-10T08:00:00Z"
~~~

Actual namespace names must respect cluster constraints and be derived from normalized session IDs. Expiration annotations are only metadata; an active controller or janitor must read them and reclaim expired resources.

### 12.1. ResourceQuota and LimitRange

Each namespace should enforce CPU, memory, pod, PVC, and related resource quotas. LimitRange sets default container limits. This protects the cluster if a test accidentally spawns excessive workloads.

### 12.2. NetworkPolicy

If a test injects network faults, apply policies only to pods or namespaces belonging to the session. Verify selectors do not hit shared services or other namespaces. A misconfigured selector can expand blast radius unexpectedly.

### 12.3. RBAC

Test service accounts should have permissions restricted to required namespaces and resources. Avoid granting cluster-admin rights merely to create or delete an ephemeral environment.

## 13. Data and Environments in CI Pipelines

Pipelines should express the lifecycle explicitly rather than letting test scripts guess whether resources exist.

Conceptual pipeline:

~~~yaml
jobs:
  reliability-test:
    runs-on: linux
    strategy:
      matrix:
        shard: [1, 2, 3]
    steps:
      - name: Create session identity
        run: ./ci/session-create.sh
      - name: Provision isolated environment
        run: ./ci/environment-up.sh
      - name: Wait for readiness
        run: ./ci/environment-wait.sh
      - name: Seed session data
        run: ./ci/seed-data.sh
      - name: Run reliability tests
        run: ./ci/run-reliability-tests.sh
      - name: Collect evidence
        if: always()
        run: ./ci/collect-evidence.sh
      - name: Cleanup environment
        if: always()
        run: ./ci/environment-down.sh
~~~

This is an illustrative pipeline structure; syntax and execution conditions must be adapted to your CI provider. The key is running evidence collection and cleanup even when tests fail, time out, or are canceled, insofar as the runner can still execute.

### 13.1. Propagating Session Metadata

Session ID, namespace, dataset version, and endpoints created during provisioning must be passed via outputs or controlled artifacts. Never let seed and test steps independently recompute differing namespace names.

### 13.2. Ensuring Cleanup Across All Outcomes

Use CI `finally`/`always` hooks to run collection and cleanup. If a runner is killed or a host loses power, cleanup steps may not run; independent TTLs and janitors remain essential.

### 13.3. Distinguishing Test Retries from Job Retries

Retrying a test inside the same environment may inherit dirty state. Retrying the whole job should mint a new attempt ID or verify complete environment reset. Record attempt numbers so reports never blend results from different states.

## 14. Parallel Execution Without Cross-Contamination

When CI runs matrices or parallel shards, each session needs dedicated resources or controlled sharing.

Checklist points:

- Non-colliding namespaces, schemas, queues, and cache prefixes.
- No port binding collisions.
- Temporary files isolated in separate directories.
- Separate consumer groups and offsets.
- Session-scoped test data IDs.
- Cleanup deletes only resources with matching owner/session labels.
- Fault injection hits only identified targets.
- Telemetry carries session labels without causing unbounded cardinality.

### 14.1. Bounded Shared Dependencies

Sharing a database server or broker cluster saves cost, provided each session gets separate schemas/queues/credentials and quotas. If a test explicitly measures shared-dependency capacity, coordinate aggregate load across sessions so offered load is known accurately.

### 14.2. Never Use Global Resets in Parallel Tests

Flushing caches, truncating databases, purging queues, or resetting clusters can break concurrent sessions. In parallel environments, prefer namespace/session-scoped deletion. If a global reset is unavoidable, run the test in an exclusive environment or hold an exclusive scheduler lock.

### 14.3. Deliberate Collision Testing

Run multiple sessions of the same reliability suite concurrently and verify there are no duplicate resource names, cross-read records, or erroneous cleanups. An isolation test can launch two simultaneous sessions and assert each sees only its own data.

## 15. Designing Fixtures and Data with Clear Lifecycles

Fixtures should encapsulate:

- Resources owned by the test.
- Seed data and IDs.
- Dependency clients.
- Fault controllers.
- Telemetry contexts.
- Cleanup actions.

Fixtures should expose an API so tests do not manually construct resource names or remember teardown steps.

Example interface:

~~~java
public interface SessionFixture extends AutoCloseable {
    String sessionId();
    DatabaseHandle database();
    QueueHandle queue();
    CacheHandle cache();
    FaultController faults();
    EvidenceCollector evidence();
}
~~~

This interface is an illustrative contract. Implementations must specify thread safety, resource ownership, and `close` exception behavior.

### 15.1. Register Resources Immediately Upon Creation

If a fixture creates a database successfully but broker startup fails, the database must be reclaimed. Do not wait until the end of setup to register resources. Every factory must also clean up partially created resources if it throws before returning a handle.

### 15.2. Dependency-Ordered Cleanup

Typically you must stop traffic and workers first, remove faults, collect evidence, close clients, and only then delete databases, queues, containers, and networks. Exact ordering depends on the dependency graph and retention policy.

### 15.3. Idempotent Cleanup

Cleanup may run after timeouts or retries. It should verify whether resources still exist and touch only session-owned resources. Calling cleanup twice must neither delete unrelated resources nor corrupt collected evidence.

## 16. TTLs and Orphan Resource Reclamation

Cleanup cannot be guaranteed in every scenario. Runners can be killed, jobs canceled, networks dropped, or hosts crashed. Ephemeral environments need independent reclamation:

- Attach owner, session ID, creation time, and `expires-at` tags to resources.
- TTLs for namespaces, databases, buckets, queues, and containers.
- Scheduled janitor scanning for expired resources.
- Lease renewal while a session remains active.
- Maximum age cap even if heartbeats continue.
- Audit logging before deletion.
- Quarantine mechanism if ownership cannot be determined.

Never delete a resource just because its name contains `temp`. The janitor must verify labels, owner, expiration, and scope. Resources of unknown origin should be reported or quarantined rather than deleted arbitrarily.

### 16.1. TTL vs. Lease

TTL is the duration after which a resource is considered expired. A lease represents usage rights renewed periodically. An active session renews its lease; if the runner dies, the lease expires and the janitor reclaims resources. A max lifetime cap is still needed so a hung session cannot hold resources forever.

### 16.2. Safe Janitor Execution

A janitor should:

1. List resources via managed labels/indexes.
2. Check owner and expiration.
3. Verify whether the session still holds a valid heartbeat or lease.
4. Transition resources to a cleanup/quarantine state.
5. Reclaim in dependency order.
6. Record outcomes and errors.
7. Verify resources no longer exist.

Provide a dry-run mode and metrics tracking resources found, deleted, failed, or skipped.

## 17. Data and Credential Security in Ephemeral Environments

Ephemeral does not mean unprotected. Temporary environments may contain sensitive test data, tokens, certificates, or production-like simulation outputs.

Principles:

- Prefer synthetic or de-identified data.
- Never embed secrets in images, repositories, command lines, or test reports.
- Issue per-session or per-job credentials where platform-supported.
- Apply least privilege and short lifetimes.
- Restrict network egress and cross-namespace access.
- Redact sensitive data in logs, traces, and artifacts.
- Expire or delete data per defined retention policies.
- Never use production snapshots without approval and appropriate data sanitization.

### 17.1. Secret Rotation and Sessions

If a test verifies secret rotation, create session-specific secrets and log version/ID rather than secret values. Revoke credentials on cleanup. Never share one secret across all shards if a test can expose or mutate it.

### 17.2. Artifact Retention

Evidence should be kept long enough for investigation but not indefinitely. Define retention by artifact type, strip unnecessary payloads, and restrict report access.

## 18. Reliability Testing in Ephemeral Environments

Per-session environments support scenarios such as:

| Scenario | Resources/Data to Isolate | Evidence to Retain |
|---|---|---|
| Dependency timeout | Dedicated stub/proxy and operation IDs | Timeouts, retries, recovery traces |
| Database failover | Dedicated cluster or replica sandbox | Role transitions, watermarks, reconciliation |
| Queue backlog | Dedicated queue/topic and message IDs | Ingress, completion, oldest age, drain time |
| Cache loss | Dedicated namespace/cache node and dataset | Misses, rebuilds, versions, invariants |
| Overload | Dedicated quota and session workload | Offered/achieved load, SLIs, resource usage |
| Long-running soak | Dedicated dataset and session telemetry | Memory, queues, disk, and trends over time |
| Data consistency | Dedicated tenant/schema and transaction IDs | Versions, read/write order, invariants |
| Recovery/restore | Dedicated backup and isolated target | Backup ID, RPO, integrity, and RTO |
| Process restart | Dedicated container/pod and checkpoint | Startup/readiness, replay, duplicate checks |

A test may reuse an ephemeral environment across sequential faults if ordering and resets are defined. If an earlier fault alters state needed by a later fault, use checkpoints or spin up a fresh environment.

## 19. Measuring Time and Cost of Ephemeral Environments

Ephemeral environments must be fast enough for frequent CI use without cutting corners that compromise test validity.

Measure:

- Provisioning duration by resource type.
- Readiness duration.
- Seed duration and data volume.
- Test execution time.
- Evidence collection time.
- Cleanup duration.
- Resource-hours and cost per session.
- Orphan resource counts.
- Provision/cleanup failure rates.
- Wait time for quotas or schedulers.

If provisioning dominates runtime, consider snapshots/clones or reusing a worker substrate. However, reuse is safe only when state is reset or namespaces are separated with verified isolation.

### 19.1. Quota Limits

Set aggregate quotas for concurrent sessions, CPU, memory, databases, storage, and network. One stress-test suite must not starve other tests. When quota is exhausted, the scheduler should queue or reject with clear feedback rather than launching under-resourced environments.

### 19.2. Balancing Speed and Isolation

You can share a control plane or cluster while isolating namespaces/schemas/queues. For destructive or failover tests, use dedicated sandboxes. Isolation level must be chosen by blast radius, not provisioning cost alone.

## 20. Example: Two CI Sessions Running in Parallel

Suppose a pipeline runs two shards of the same reliability suite:

- Session A: `reliability-run-48271-shard-01`.
- Session B: `reliability-run-48271-shard-02`.

Each session creates its own Kubernetes namespace, database schema, queue, and cache prefix. Both share the underlying database server and broker cluster but have separate credentials, quotas, and labels.

### 20.1. Seeding

Session A creates order IDs prefixed with A and seeds 500 orders. Session B creates prefix B and seeds 500 orders. Every message carries its session ID and sequence. Test assertions query only IDs belonging to their own session.

### 20.2. Fault Injection

Session A slows down the payment stub in namespace A. Session B restarts the consumer for queue B. Proxies and fault controllers must verify the target session before applying rules.

### 20.3. Cleanup

Session A finishes first and cleans up namespace, schema, queue, and cache prefix A. Session B keeps running and must continue reading, writing, and processing messages normally. The janitor must not treat Session B's resources as orphaned simply because one shard of the parent CI run completed.

### 20.4. Acceptance Criteria

- No colliding IDs, queues, cache keys, or namespaces.
- Session A's fault does not affect Session B.
- Session A's cleanup does not delete Session B's resources.
- Both reports trace cleanly to their respective sessions and datasets.
- After both finish, no temporary resources remain outside retention policy.

## 21. Example: Rerunning a Failed Session

A failover test fails after creating its namespace, database, and queue, but before finishing seeding. The CI runner times out.

Retry flow:

1. Keep the parent run ID to link history.
2. Assign a distinct session/attempt ID to the new attempt.
3. The pipeline checks the old attempt's state and does not reuse resources in an unknown state.
4. The janitor or cleanup job reclaims old resources by owner/TTL.
5. The new attempt provisions a clean environment.
6. Seed with the same dataset version and seed number if reproducing.
7. Re-run tests and store separate evidence.

If the goal is reproducing the prior failure state, snapshots or checkpoints must be captured in a controlled way before cleanup. Never reuse a half-initialized environment just to save time if its state cannot be verified.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Hardcoded database/queue names | Concurrent sessions overwrite each other | Namespace resources by session ID |
| Using leftover data from prior runs | Order-dependent and flaky tests | Deterministic seeding and pre-test verification |
| Prefixing cache keys but flushing globally | Wipes other sessions' caches | Namespace-scoped cleanup or exclusive runs |
| Sharing consumer groups | Offsets and messages cross-consumed | Dedicated consumer groups |
| Broad wildcard cleanup | Deletes unrelated resources | Check owner/session labels before deletion |
| Missing TTLs | Orphan resources accumulate | Leases, TTLs, and janitors |
| Job retry reusing dirty environment | Stale state skews results | Fresh attempt ID or verified reset |
| Unbounded warm-up | Overloads shared dependencies | Quotas and bounded concurrency |
| Shared secret across all shards | Cross-access risk | Per-session credentials, least privilege |
| Storing evidence only on worker | Lost when cleanup runs | Upload evidence before teardown |
| Testing only isolation, never shared capacity | Misses real resource contention | Coordinated shared-resource tests |
| Reusing environments without resets | State leaks between suites | Verified resets or fresh provisioning |

## 23. Pre-Conclusion Checklist

- [ ] Isolation unit is defined: test, suite, job, session, or environment.
- [ ] Each session has a unique ID and per-retry attempt ID.
- [ ] All resources carry owner/session metadata.
- [ ] Databases/schemas/tenants and data are isolated.
- [ ] Queues/topics/consumer groups are privately scoped.
- [ ] Cache namespaces and cleanup do not impact other sessions.
- [ ] Datasets have versions, seeds, manifests, and invariant checks.
- [ ] Containers/images/dependencies are version-pinned.
- [ ] Namespaces have appropriate quotas, RBAC, and network policies.
- [ ] Pipelines cover provision, readiness, seed, test, evidence, and cleanup.
- [ ] Parallel execution causes no collisions or cross-session reads/writes.
- [ ] Fault injection is strictly scoped to intended targets.
- [ ] Cleanup is idempotent, dependency-ordered, and deletes only owned resources.
- [ ] TTL/lease/janitor handles runner crashes and job cancellations.
- [ ] Secrets, data, and artifacts follow security and retention policies.
- [ ] Evidence is saved before cleanup and traceable to the session.
- [ ] Retries, partial provision failures, and cleanup failures have been tested.
- [ ] Dedicated tests cover shared dependencies when evaluating capacity.

Ephemeral environments and isolated data give every reliability test session deterministic initial state, explicit fault scope, and traceable evidence. Achieving this requires unique session IDs, risk-appropriate resource isolation, controlled data seeding, and full lifecycle pipeline management from provisioning through cleanup. Parallel runs are safe only when every read, write, fault injection, and reclamation respects session boundaries. TTLs, leases, and janitors handle cases where runners fail to clean up; evidence must be persisted before tearing down environments. Once these guarantees are verified, CI can run multiple reliability scenarios independently without cross-contaminating results or leaking resources.
