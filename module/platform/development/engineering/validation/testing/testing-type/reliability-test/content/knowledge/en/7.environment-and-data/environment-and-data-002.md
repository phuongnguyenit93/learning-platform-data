# Maintaining Fidelity Across Versions, Configuration, and Topology to Verify

A reliability test can pass in a test environment yet fail in live deployment because the two environments differ on details that govern behavior: database version, connection pool limits, feature flags, replica count, traffic routing, or data distribution. In that case, test results only prove the system works in the tested environment, not that it can withstand production conditions.

**Environment fidelity** is the degree to which a test environment accurately reflects the properties that affect the hypothesis being verified. The goal is not to copy every production detail mechanically. The team must identify which properties influence failure modes, SLIs/SLOs, data consistency, and recoverability; then maintain fidelity on those properties or explicitly document limitations if they cannot be reproduced.

In the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, environment fidelity is the foundation for testing dependency failures, overload, long-running soak tests, fault injection, failover, and recovery to RTO/RPO. This lesson focuses on software versions, configuration, topology, and data that must be recorded, compared, and verified before trusting test results.

## 1. Why the Test Environment Needs Fidelity

Each environment can produce different behavior even when running the same source code. For example:

- Production database has three replicas and quorum, whereas the test environment has only one node. The test cannot prove failover or behavior when losing a failure domain.
- Production runs a newer message broker version with different defaults or semantics for retries, persistence, and consumer groups.
- Connection pools in test are larger than in production, so the test misses connection exhaustion under increasing load.
- Production enables a feature flag that alters the execution path, whereas test uses a different default configuration.
- Test data is small and evenly distributed, whereas production has very large tenants, hot keys, and long data history.
- Inter-region network latency in production does not appear in a single-machine test environment.

These discrepancies can make results overly optimistic or overly pessimistic. If a test fails because the test environment is much weaker than the target, the team may draw wrong conclusions about the product. If a test passes because the environment is easier than production, the team may miss real risks.

A test conclusion is always tied to the conditions under which it ran: version, configuration, topology, dependencies, data, load, and observability. Therefore, reports must record not only PASS/FAIL results, but also the environment that produced them.

## 2. Identifying Properties That Require Fidelity

Not all differences matter equally. Start from the failure mode and hypothesis, then list the properties that could alter the outcome.

| Category | Properties to Record | Risk If Different |
|---|---|---|
| Application | Version, build ID, commit, image digest, runtime, and libraries | Different logic, runtime errors, or library behavior |
| Application config | Timeouts, retries, pool sizes, queue limits, circuit breakers, cache TTLs | Alters load thresholds and failure propagation |
| Features and policies | Feature flags, routing rules, rate limits, auth policies | Test exercises a different code path than production |
| Infrastructure | CPU, memory, disk, network, container/VM limits, autoscaling | Different capacity, contention, and exhaustion behavior |
| Topology | Node/replica count, zones, quorum, leader election, load balancers | Fails to reproduce failover, split-brain, or failure domains |
| Dependencies | Version, endpoint class, protocol, quotas, timeouts, and semantics | Different external behavior or interaction errors |
| Data | Size, distribution, skew, history, relationships, and churn rate | Fails to produce representative query load, contention, or data faults |
| Observability | Agents/collectors, sampling, dashboards, alerts, and time synchronization | Cannot measure the same signals or misses failures |

Prioritize fidelity for properties directly related to the hypothesis. If testing connection exhaustion, pool size, file descriptor limits, worker count, and incoming load are critical. If testing failover, topology, quorum, replication mode, and routing are mandatory. If testing data durability, database version, transaction settings, write acknowledgements, and backup/restore mechanisms must be compared.

## 3. Comparing by Risk Level Rather Than Demanding Identical Environments

Properties can be grouped into three categories:

- **Mandatory fidelity:** differences that directly alter the conclusion. For example, replica count and quorum in failover tests; transaction isolation in consistency tests; timeouts and retry budgets in dependency failure tests.
- **Controlled substitution:** production infrastructure cannot be used, but equivalent behavior can be simulated. For example, using a network emulator to inject latency/packet loss or a mock service with verified contracts and limits.
- **Acceptable differences:** do not affect the specific hypothesis, but must be documented. For example, different hostnames or smaller historical data volume in a test checking only retry logic, provided those differences do not alter the execution path.

| Test Objective | Properties Requiring Fidelity or Simulation | Acceptable Differences If Documented |
|---|---|---|
| Retries and timeouts | Per-hop timeouts, deadlines, retry budgets, dependency latency | Domain names and endpoint addresses |
| Capacity/overload | CPU/memory limits, workers/pools, queues, incoming load, equivalently distributed data | Smaller cluster scale if it still reproduces the tested bottleneck |
| Failover | Node count, failure domains, quorum, routing, replication, and write permissions | Different infrastructure provider if semantics and failure behavior are verified |
| Soak test | Version/runtime, bounded resources, batch/backup schedules, data accumulation rate | Shortened duration only if not claiming longer cycles were tested |
| Data consistency | Database version/settings, replication mode, transaction boundaries, data and oracle | Anonymized data values that preserve required structure and distribution |
| Backup/restore | Tools, backup format, encryption, dependency order, and recovery procedure | Alternative storage backend if verified to have the same required behavior |

A smaller environment can be useful for component or contract tests, but is not automatically valid for conclusions on capacity or failover. Conclusions must clearly state what was verified and what was not.

## 4. Locking Software and Dependency Versions

Recording only labels like `latest` or `v2` is insufficient to reproduce a run. Record specific versions and immutable artifact identifiers:

- Application commit or release ID.
- Image digest or checksum of the deployed artifact.
- Runtime, base OS, key library, and observability agent versions.
- Database, broker, cache, proxy, service mesh, and migration tool versions.
- Dependency schema/API/event contract versions.
- Load generator and fault injector versions if results depend on them.

If production and test use the same image tag but tags can be overwritten, both sides are not guaranteed to run the same artifact. Image digests or checksums confirm actual content. When testing a database or broker upgrade, record both before/after versions and migration configuration, as changed defaults can affect durability, replication, or timeouts.

External dependencies may change without team control. In such cases, record endpoint class, API version, contract, quotas/rate limits, connection region, and inspection timestamp. When using a sandbox or stub, describe limitations relative to the real provider; sandbox tests do not prove capacity or failure behavior of the production provider.

## 5. Controlling Configuration and Detecting Configuration Drift

Configuration drift occurs when actual configuration diverges from expected configuration or between environments. Discrepancies can arise from manual changes, environment variables, secret references, feature flags, new defaults after upgrades, or unsynchronized deployments.

Configurations that matter in reliability testing:

- Timeouts, deadline propagation, retry counts, backoff, jitter, and retry budgets.
- Connection pools, thread/worker pools, queue capacities, rate limits, and concurrency limits.
- Circuit breaker thresholds, open duration, half-open probes, and fallback policies.
- Cache TTLs, eviction, replication lag thresholds, and consistency modes.
- Autoscaling targets, min/max replicas, health checks, and termination grace periods.
- Database durability, transaction isolation, replication acknowledgements, and backup schedules.
- Feature flags, routing, traffic splits, authentication, and authorization policies.

Manage configuration using versioned sources such as Infrastructure as Code or a configuration repository. Each test run should save a snapshot of the applied configuration, not just the desired config files. For secret values, store only reference names, versions, or appropriate fingerprints; do not put passwords, tokens, or private keys into reports or test artifacts.

A drift control workflow can include:

1. Creating an approved configuration baseline for the target environment.
2. Collecting actual post-deployment configuration, including resolved default values.
3. Comparing fields that affect failure modes; classifying differences as mandatory, simulatable, or acceptable.
4. Blocking or flagging the test as invalid if mandatory fields drift from baseline.
5. Recording diffs, who/what process made changes, and when they were applied.

Do not compare secret values directly. Verify secret references, versions, and access permissions; verify that secrets load properly without printing sensitive values to logs.

## 6. Verifying Topology and Failure Domains

Topology describes how components are deployed and connected: nodes, replicas, zones, regions, load balancers, quorum, routing, and network paths. In reliability tests, topology determines which faults can be reproduced.

For example, to test database failover, you need to know:

- How many nodes exist, and which are primary vs. replicas?
- Is replication synchronous or asynchronous; how many replicas are required for write acknowledgement?
- What is the mechanism for detecting primary failure and electing a leader?
- How is quorum formed when losing a node or zone?
- What fencing or mechanism prevents the old primary from continuing writes?
- How long does it take the load balancer or clients to update routes?
- Does the new replica have sufficient capacity to handle the load?

```mermaid
flowchart TD
    C[Client / Service] --> LB[Load Balancer]
    LB --> P[Primary - Zone A]
    P --> R1[Replica - Zone B]
    P --> R2[Replica - Zone C]
    P --> L[(Replication / quorum state)]
    R1 --> L
    R2 --> L
```

The diagram only illustrates a multi-failure-domain topology. Each system may use different replication and quorum mechanisms. If the test environment has only one database node, local restart and recovery can be tested, but multi-node failover cannot be concluded as passing.

Topology must also include shared dependencies. Two services running in two zones might still depend on a single broker or DNS resolver. If that shared component fails, the failure can affect both zones. Identify single points of failure and check indirect dependency paths.

## 7. Test Data Must Be Representative of Risk

An environment with matching topology but overly small or overly clean data can still yield misleading results. Data must reflect properties that alter load, query plans, contention, and consistency:

- **Scale:** record count, index size, object size, event count, and retention history.
- **Distribution:** large/small tenants, hot keys, popular values, skewed data, and null/optional ratios.
- **Relationships:** foreign keys, cross-references, event ordering, and business constraints.
- **Time:** fresh/old data, hourly bursts, batches, retention, TTL, and generation rate.
- **State:** in-flight records, pending transactions, retries, dead-letters, and data requiring reconciliation.
- **Payload size:** small/large records, large files, events with many attributes and optional fields.

Copying all production data is not strictly necessary. Synthetic or anonymized data can be generated, provided distributions and relationships affecting the hypothesis are preserved. Anonymization must prevent re-identification; do not put personal information or real sensitive data into test environments without approved mechanisms.

With synthetic data, verify that the generator produces the expected cardinality, skew, relationships, and time series. Uniformly random data can miss hot partitions or tenants generating most traffic. Record seeds and generator parameters so datasets can be recreated.

## 8. Testing Backup, Restore, and Data Reproducibility

RTO/RPO are meaningful only when the test environment can reproduce the recovery path and verify data state. Record:

- Backup tools and format, encryption, retention, and storage location.
- Timestamps of full/incremental backups and transaction logs.
- Dependencies across databases, object storage, event logs, and application configs.
- Restore order, how replicas are rebuilt, and how consistent data points are determined.
- Reconciliation procedure for acknowledged writes, emitted events, and business transactions.

A restore test is not complete simply because the database starts up. You must run verification queries, verify data relationships, check access permissions, reconcile counts and business keys, and then run representative user journeys. For asynchronous systems, verify queues are processed properly without drops or duplicate transactions.

RTO measures the time for a service to return to acceptable operation per defined SLIs/SLOs. RPO measures the acceptable limit of data loss, typically expressed as the time window of data that could be lost. Tests must identify the start point, service restoration point, last consistent data point, and operations acknowledged before the incident.

If the test environment uses a different storage or backup backend than production, state the difference explicitly. That test may prove the logical recovery procedure, but may not prove the recovery duration or durability of the production backend.

## 9. Pre-Test Environment Preparation and Verification Workflow

A practical checklist can follow these steps:

1. **Define the hypothesis:** state the failure mode, user journey, SLIs/SLOs, invariants, and RTO/RPO targets to verify.
2. **Build a fidelity matrix:** list versions, configs, topology, dependencies, resources, data, and observability; mark mandatory fields.
3. **Deploy immutable artifacts:** use the selected build/image digest and record versions of related dependencies.
4. **Apply versioned configuration:** load configs from controlled sources, resolve defaults, and capture actual snapshots; check for drift.
5. **Verify topology:** inspect nodes/replicas, zones, quorum, routing, network paths, and failure domains.
6. **Prepare data:** generate or load representative data, verifying distribution, relationships, validity, and reconcilability.
7. **Check observability:** verify metrics, logs, traces, alerts, collector heartbeats, and time synchronization.
8. **Run smoke/health checks:** confirm components are ready before generating load or injecting faults.
9. **Freeze run manifest:** save all identifiers and parameters so results are reproducible.
10. **Assess deviations:** if a mandatory property is not met, fix the environment or narrow the conclusion scope; do not treat the test as evidence for un-reproduced conditions.

## 10. Environment Manifest Template for Reliability Testing

The following template illustrates how to record the factors to compare. Values must be replaced according to the specific system and test objective.

```yaml
environment_manifest:
  run_id: reliability-run-001
  target_profile: production-relevant
  application:
    version: approved-release
    image_digest: sha256:approved-digest
    runtime: approved-runtime-version
  configuration:
    source_revision: config-revision
    timeout_profile: approved-timeout-profile
    retry_policy: approved-retry-policy
    feature_flags_revision: flags-revision
    secret_references:
      - name: database-credential
        version: approved-secret-version
  topology:
    application_replicas: approved-count
    database_nodes: approved-count
    failure_domains: approved-zone-layout
    replication_mode: approved-mode
    routing_profile: approved-routing
  dependencies:
    - name: message-broker
      version: approved-version
      contract: approved-contract-version
  data_profile:
    generator_version: approved-generator
    seed: reproducible-seed
    record_count: representative-volume
    tenant_skew: representative-distribution
  observability:
    collector_version: approved-version
    trace_sampling_policy: approved-policy
    time_sync_verified: true
  deviations:
    - item: external-payment-provider
      test_representation: sandbox
      impact_on_conclusion: provider-capacity-not-validated
```

The manifest should be stored with test results. Do not include secret values, tokens, or personal data in the manifest. Placeholder fields must be replaced with verified actual values before using as evidence.

## 11. Practical Example: Test Environment Fails to Reproduce Failover

Suppose the team runs a database failover test. Production has three database nodes across three zones, asynchronous replication, primary election, and fencing to prevent the old node from continuing writes. The test environment has only one database node and one storage volume.

When the team stops the database in the test, the service restarts afterward and all requests work normally. This result proves the restart and reconnect procedure in a single-node environment. It does not prove:

- Leader election when the primary loses connectivity.
- Quorum behavior when losing a zone.
- Fencing and split-brain prevention.
- Replication lag and data recovery point.
- Traffic routing to the replica and post-failover capacity.
- RTO/RPO of the production topology.

To verify failover, build a test topology with representative node counts and failure domains or use a dedicated environment with verified equivalent semantics. Then run order-creation load, inject a fault into the primary, record the failover timeline, reconcile acknowledged operations, verify single-writer authority, check queue/replica catch-up, and measure time for the journey to return to SLO.

If an equivalent topology cannot be built, the report must limit conclusions to restart/reconnect. Do not write "production failover passed" based solely on single-node environment results.

## 12. Evaluating Results and Managing Deviations

Before concluding, classify each deviation:

| Deviation | Handling |
|---|---|
| Application version differs from target build | Stop or deploy the right artifact; do not merge results into the same baseline |
| Timeout/retry/pool diverges from mandatory config | Synchronize configuration and rerun; otherwise, narrow conclusion scope |
| Missing replicas or failure domains | Do not use results to claim failover/quorum; add topology |
| External dependency is sandboxed | Document limitations regarding unverified provider quotas, latency, availability, and behavior |
| Test data too small or lacks skew | Add representative data before concluding on capacity or query performance |
| Different collector or trace sampling | Verify measurement coverage; result may be INCONCLUSIVE if required evidence is missing |
| Difference unrelated to hypothesis | Document acceptance rationale and keep in manifest |

A deviation does not necessarily invalidate the entire test. It limits the conclusions that can be drawn. For example, a test may validly verify retry logic even with a mocked database, but is insufficient to prove database failover. Reports must tie each conclusion to the environment properties actually verified.

## 13. Common Mistakes

- **Comparing only application versions.** Runtimes, databases, brokers, proxies, and observability agents can also alter behavior.
- **Using desired configuration instead of actual configuration.** Defaults, environment variables, and feature flags can cause the running environment to differ from the manifest.
- **Treating equal node count as equal topology.** Zones, quorum, replication mode, routing, and failure domains govern much of failover behavior.
- **Using small, clean data.** Fails to reproduce hot keys, large tenants, queue backlogs, indexes, and realistic data history.
- **Copying production data verbatim.** Can leak sensitive data; controlled synthetic or anonymized data is required.
- **Using a sandbox to conclude about real providers.** Sandboxes do not represent production capacity, quotas, or availability unless verified.
- **Not documenting deviations.** Readers cannot know which environment conditions results cover and where risk remains.
- **Treating database restart as complete recovery.** Data, write permissions, queues, replicas, and user journeys must be verified.

A reliability test result is only trustworthy within the scope of the environment it verified. Maintaining intentional fidelity in versions, configurations, topology, dependencies, and data narrows the gap between test and production. When a property cannot be reproduced, document the deviation and limit the conclusion. This approach helps the team understand what the test proved, which risks remain untested, and what additional evidence is needed before relying on the results for release.
