# Version Upgrades and Pre-Production Configuration Verification

## 1. Lesson goals and scenario

A system may use Redis to cache read-heavy data, store login sessions with TTLs, track rate-limit state, process queues via Streams, or maintain String, Hash, Set, and Sorted Set structures. Before promoting Redis to production, operations must answer two questions: **are the Redis version and related components secure and compatible to deploy?** and **does the actual running configuration meet security, availability, recovery, and performance requirements?**

For example, a Java service caching product data in Redis may pass tests cleanly yet fail in deployment because:

- The instance runs a version with known vulnerabilities or outside operational support scope.
- Redis ports are exposed to untrusted networks, and the default user retains overly broad privileges.
- The application connects unencrypted while policy mandates TLS; replicas or the cluster bus remain unprotected.
- An eviction policy suited for cache deletes keys belonging to workflows requiring persistence.
- Runtime config was altered via `CONFIG SET` without updating config files/manifests; after restart, settings revert to old values.
- A primary node upgrades prematurely before replicas catch up, causing disruption or data loss.

This lesson sits within `DATABASE_ENGINE_KEY_VALUE_REDIS`: **upgrading Redis versions and verifying configuration prior to operations**, tying into key design, TTL, RDB/AOF persistence, replication, Sentinel, Cluster, and Java clients. This is an evidence-based verification workflow with acceptance gates and recovery plans—never a mechanical version swap.

After this lesson, learners can:

1. Build a current-state Redis profile, identifying versions, configuration sources, and dependencies to verify.
2. Construct an upgrade plan with compatibility testing, data protection, and recovery procedures.
3. Audit network, ACL, TLS, persistence, memory, and topology settings against explicit requirements.
4. Execute functional, unauthorized-access denial, failover, and performance checks before opening production traffic.
5. Make a `GO / NO-GO` decision grounded in evidence and clear blocking criteria.

## 2. Separating version and configuration layers

Never equate the Redis version with the version of the Java application connecting to Redis. Every deployment spans multiple components that must remain compatible.

| Component | What to record | Risk if missed |
|---|---|---|
| Redis server | Deployment flavor, current version, target version, package/image source, loaded modules | Security flaws, command behavior changes, data format incompatibilities |
| Redis CLI and admin tools | Version, TLS/ACL support, data-inspection utilities | Incompatible administrative operations |
| Java client | Jedis/Lettuce, version, timeout/TLS/auth configs, Cluster support | Connection failures, bad redirects, post-failover reconnect failures |
| Integration framework | Spring Data Redis or cache/Streams libraries, serializers | Serialization errors, altered command/config handling |
| Infrastructure | Linux/containers, orchestration, disks, filesystems, network policies | Insufficient capacity, file permission errors, misexposed ports |
| Topology | Standalone, primary-replica + Sentinel, Redis Cluster, managed service | Upgrade sequences and failover verification differ |
| Configuration source | `redis.conf`, `users.acl`, systemd, container args, Helm/Kubernetes, managed console | Declared config diverges from effective config |

**Product distinction:** example commands in this lesson apply primarily to **self-operated Redis Open Source**. Redis Cloud/Redis Software or provider-managed Redis services may restrict `CONFIG` and `ACL` commands and enforce provider-specific upgrade workflows. In those cases, inspect via provider APIs, dashboards, and official docs rather than assuming direct `redis.conf` edit rights.

**Never pick a target version by guessing the latest version number.** At change time, check security advisories, release notes, patches, support lifecycles, and upgrade matrices for your exact product. Record the approved target version as a formal input in the change ticket.

## 3. Gathering current state: before changing anything

### 3.1. Identify topology and data types

Clarify what Redis is actually used for:

- **Rebuildable cache**: prioritize memory caps, appropriate eviction, cache-miss monitoring, and fallback handling on cache loss.
- **Sessions or TTL tokens**: verify TTLs, invalidation policies, privilege separation, and the impact of Redis data loss.
- **Counters/rate limiting**: verify atomicity of commands or scripts used by apps, timeouts, TTLs, and key limits.
- **Streams, consumer groups, job state**: typically demand stronger durability and recovery guarantees than caches; define acceptable data loss explicitly.
- **Source-of-truth data**: requires evidence-backed architecture and recovery procedures, never treating replication as the sole backup.

Record data owners, size and growth rate, key counts, read/write ratios, SLAs, RTO (maximum recovery time), RPO (acceptable data loss), data security requirements, backup scope, and deployment windows.

### 3.2. Collect evidence from the running server

Commands below are for authorized operational accounts over protected internal channels. Hostnames, ports, and certificates are illustrative; substitute your real environment values. `--askpass` avoids exposing passwords in command arguments or shell history.

```bash
# Check installed binaries locally.
redis-server --version
redis-cli --version

# Connect to Redis over TLS; example read-only audit ACL user.
redis-cli -h redis.internal -p 6379 --tls \
  --cacert /etc/redis/tls/ca.crt \
  --user ops_audit --askpass INFO server

redis-cli -h redis.internal -p 6379 --tls \
  --cacert /etc/redis/tls/ca.crt \
  --user ops_audit --askpass INFO replication

redis-cli -h redis.internal -p 6379 --tls \
  --cacert /etc/redis/tls/ca.crt \
  --user ops_audit --askpass INFO persistence
```

Capture at minimum `redis_version`, `redis_mode`, `role`, replication link status, `rdb_last_bgsave_status`, corresponding AOF fields, and startup configuration path. One application may connect to nodes running differing versions; inventory **every node**, not just a single endpoint.

With proper permissions, cross-check effective configuration:

```redis
CONFIG GET bind protected-mode port tls-port
CONFIG GET maxmemory maxmemory-policy appendonly appendfsync
CONFIG GET save dir dbfilename aclfile
INFO memory
INFO clients
INFO stats
```

`CONFIG GET` returns effective runtime configuration at query time; exact supported parameters depend on version/product. Some parameters contain secrets or sensitive paths: **never dump full `CONFIG GET *`, `ACL LIST`, or password-bearing files into CI logs/public tickets**. Filter secrets from approval evidence while keeping parameter names, non-sensitive values, versions, node IDs, and timestamps.

Reconcile at least three sources:

1. **Desired configuration**: architecture docs, policies, managed config files, manifests, or managed-service settings.
2. **Running configuration**: live query results, startup flags, nodes, and dashboards.
3. **Post-restart configuration**: restart an equivalent staging deployment and verify critical values persist.

`CONFIG SET` modifies runtime parameters, yet does not automatically update declared configuration. When using `CONFIG REWRITE`, know exact target files and how deployment automation manages configs; in containers/Kubernetes, prefer updating declarative sources under version control.

### 3.3. Build an owned baseline table

Example pre-change record:

| Attribute | Illustrative value | Approver/verifier |
|---|---|---|
| Environment/topology | `prod-eu / 3 masters + 3 replicas` | SRE |
| Consuming services | `product-api` and Streams workers | App owner |
| Current / target server version | Pulled from `INFO server` / approved post-release-notes review | Redis owner |
| Persistence | AOF + RDB, off-cluster backups | Data owner |
| Access controls | TLS + per-service ACL, app network only | Security |
| Acceptance criteria | P99, reconnect, RPO/RTO, capacity headroom | SRE + App |
| Rollback | Old image, verified backup, traffic cutover plan | Change owner |

Values above illustrate layout only; never copy them as fixed defaults across systems.

## 4. Preparing a version upgrade

### 4.1. Select target version and verify upgrade path

Before fetching packages, images, or replacing nodes:

1. Confirm product flavor and release channel: self-operated Redis Open Source or managed platform.
2. Read **release notes**, breaking changes, default shifts, vulnerability advisories, and documented supported upgrade paths.
3. Assess impacts on `redis.conf`, ACLs, TLS, extension modules, Lua/functions, RDB/AOF persistence, and application commands.
4. Check Java client versions, Spring Data Redis, serializers, and TLS/Sentinel/Cluster connectivity via integration tests.
5. Verify download origins, checksums/signatures, or artifact digests per software supply-chain policy, pinning version/digest in manifests.
6. Verify cross-version upgrade paths and **temporary mixed-version** operation in topology. Run rolling upgrades only when vendor and architecture confirm support.

Minor patches differ in scope from major upgrades, yet **never assume** any patch is risk-free. Record version rationale, change risks, and staging evidence in the change ticket.

### 4.2. Prepare backups and recovery

**Replication does not replace backups**: accidental deletions, bad writes, or app bugs replicate straight to replicas.

Prior to changes, the data team must:

- Confirm a recent successful backup stored **outside** the upgrading node/cluster under proper encryption and permissions.
- Know exact AOF/RDB mechanics, data directory paths, permissions, and target-version compatibility.
- Rehearse restoring a copy into an isolated environment; verify representative data, TTLs, consumer groups, or critical business state.
- Evaluate disk space, rewrite/snapshot duration, file counts in AOF sets, and latency spikes during backups.
- Document recovery points, tested actual RPO/RTO, and who holds restore authority.

**Rollback warning:** once a newer server writes data, persistence formats may be incompatible with older binaries. Never assume you can downgrade binaries directly and reopen newly written AOF/RDB files. To revert, use supported procedures, pre-upgrade backups, or tested traffic-switch plans, accounting for potential loss of newly written records.

### 4.3. Application compatibility testing and rollout plan

Test both data and runtime behavior:

- String/Hash/Set/Sorted Set: reads, writes, updates, TTLs, pipelining, and multi-key commands if used.
- Streams: `XADD`, `XREADGROUP`, `XACK`, pending claims, and consumer-group edits.
- Transactions, Lua scripts/functions, Pub/Sub, connection pools, serializers, and idempotency.
- Java client reconnects, retries, timeouts, circuit breakers, and topology updates on failover or `MOVED`/`ASK` in Redis Cluster.
- Commands or modules altered or deprecated in the target version.

Deployment plans should state maintenance windows, traffic limits, stop conditions, observability dashboards, and one person authorized for `GO / NO-GO`. Test using anonymized data matching realistic distributions, sizes, and TTLs; never copy sensitive production data casually to staging.

## 5. Pre-production security configuration review

A running Redis instance does not imply a securely configured one. Inspect multiple layers, since ACL, TLS, or firewalls alone cannot replace the remaining layers.

### 5.1. Network: expose only to required callers

| Check | Pass criterion | Evidence |
|---|---|---|
| Bind/listen | Redis listens only on expected interfaces; admin ports never bound publicly | `CONFIG GET bind port tls-port`, sockets/processes, manifests |
| Traffic filtering | Security groups, firewalls, Kubernetes NetworkPolicy/ingress admit only identified IPs/workloads | Network rules and tests from allowed/blocked hosts |
| Protected mode | Enabled as an added guard within appropriate architectures | `CONFIG GET protected-mode` |
| Internal traffic | Replication, Cluster bus, and Sentinel traverse trusted networks, using TLS if required | Network flows, node configs, connection tests |
| Service exposure | No unintended port-forwards, NodePorts, load balancers, or public endpoints | Manifests, cloud console, access-path audits |

Example for Redis **serving applications solely on the same machine**:

```conf
bind 127.0.0.1
protected-mode yes
```

When applications run on separate machines, bind to Redis's **exact private network address** and configure firewalls/NetworkPolicies accordingly. Never copy `bind 127.0.0.1` into multi-node environments and blame Redis. Conversely, scrutinize `bind 0.0.0.0` or `protected-mode no` tightly for network exposure, as they introduce critical risks without compensating controls.

**Protected mode does not replace firewalls, TLS, or ACLs.** It guards against a specific class of insecure default setups, not guaranteeing all unintended traffic gets blocked.

### 5.2. TLS: protecting data and credentials in transit

For TLS-capable Redis builds with PKI/certificates in place, an example **TLS-only** configuration is:

```conf
# Example config; replace paths, ports, and addresses for your system.
bind 10.20.30.40
protected-mode yes
port 0
tls-port 6379
tls-cert-file /etc/redis/tls/server.crt
tls-key-file /etc/redis/tls/server.key
tls-ca-cert-file /etc/redis/tls/ca.crt
tls-auth-clients yes
```

Meaning:

- `port 0` disables the unencrypted TCP listener; `tls-port` enables the TLS listener.
- The server certificate must carry identity names matching the endpoint clients verify; private keys need tight file permissions and secret management.
- `tls-auth-clients yes` mandates client certificates (mTLS). If your architecture selects server-side TLS plus ACL without client certs, approve and test that policy explicitly; never assume every client already has certificates.
- Never disable certificate verification in Java clients just to bypass connection errors. Fix CAs, hostnames, and certificate validity properly.
- In replication/Cluster topologies, also verify `tls-replication yes` or `tls-cluster yes` **per node's exact role and config**. For Sentinel, consult dedicated guidance on Sentinel-initiated connections.

Example verification with CA check:

```bash
redis-cli -h redis.internal -p 6379 --tls \
  --cacert /etc/redis/tls/ca.crt \
  --user ops_audit --askpass PING
```

With mTLS enabled, clients also provide valid `--cert` and `--key`. Run **negative tests**: plaintext connections rejected, invalid certificates rejected, and bad credentials barred from Redis. Receiving `PONG` confirms only one working connection; it does not verify ACLs, cert validation, replication TLS, or network segmentation.

### 5.3. ACL: authorization by identity, command, and key pattern

Redis ACL (since Redis 6) scopes permissions by username, command categories/commands, key patterns, and—on supporting versions—Pub/Sub channel patterns. Give every service its own identity; administrative and application accounts serve distinct boundaries.

Guidelines:

1. Never let applications use a passwordless `default` user with broad rights.
2. Grant **least privilege** strictly for commands the feature needs.
3. Scope key patterns by namespace, e.g., `product:cache:*`; enforce consistent key-naming conventions across services.
4. Grant Streams, scripting, or transaction commands only when backed by concrete use cases and tests.
5. Separate identities for data access, metrics reading, and administration. Audit ACL edits and maintain secret rotation plans.

Illustrative **cache application ACL file** (stored on protected volumes/secrets, never committing real secrets to Git):

```conf
# /etc/redis/users.acl
user default off
user product_cache reset on >REPLACE_WITH_STRONG_SECRET ~product:cache:* resetchannels -@all +ping +get +set +del +expire +ttl +pttl
```

Redis config line pointing to the ACL file:

```conf
aclfile /etc/redis/users.acl
```

User `product_cache` can invoke only the listed commands on keys prefixed with `product:cache:*`. This is not a universal template: if code uses `MGET`, `SETEX`, `SCAN`, pipelines, transactions, Lua, `XREADGROUP`, or module commands, analyze and grant exact permissions; avoid curing `NOPERM` with `+@all`. ACLs can live inline in `redis.conf` or in `aclfile`, yet those two modes follow distinct configuration rules—choose one consistently.

**Keep real passwords out of admin command logs, screenshots, and repositories.** Pull credentials from secret managers into restricted-read files. During rotation, verify clients authenticate with the new credential before revoking the old one.

On Redis supporting `ACL DRYRUN` (Redis 7+), admins can simulate permissions without executing commands:

```redis
ACL DRYRUN product_cache GET product:cache:42
ACL DRYRUN product_cache SET unrelated:key x
ACL DRYRUN product_cache CONFIG GET dir
```

Expected: permitted key reads succeed; out-of-scope namespaces and admin commands fail. Also test from the actual Java client with app credentials, since dry-runs do not substitute for integration tests. `ACL LOG` aids investigating auth/privilege denials, yet restrict reading to authorized identities and handle logs per policy.

Using `rename-command` to hide dangerous commands is flagged as legacy in Redis docs; prefer ACLs to govern `CONFIG`, `FLUSHALL`, `MODULE`, and other admin commands.

### 5.4. Protecting OS, storage, and secrets

Verify privileges on Redis processes, data directories, and config volumes:

- Run the service under a dedicated least-privilege account, avoiding `root` absent strict infrastructure need.
- Lock down read access to TLS private keys, `users.acl`, Sentinel/replica credentials, and backup files; encrypt backup storage and transfer channels per policy.
- Never mount the Docker socket or unrelated sensitive secrets into Redis containers.
- Restrict admin rights to alter images, ConfigMaps, Secrets, Helm values, systemd units, and network rules.
- Schedule OS/base image/OpenSSL/crypto library updates alongside the Redis binary.
- Never embed sensitive data casually inside key names, since keys appear in logs, metrics, dumps, and diagnostics.

## 6. Verifying data, durability, and resource settings

### 6.1. TTL, memory limits, and eviction

Three distinct concepts:

- **TTL**: key lifetime; trims stale entries, yet does not guarantee memory stays below thresholds.
- **`maxmemory`**: Redis's internal memory-management ceiling, not total host RAM/cgroup memory; reserve headroom for overhead, replication, persistence, and OS needs.
- **`maxmemory-policy`**: eviction rules under memory pressure; choosing poorly can evict critical business state.

| Workload type | Settings to review | Verification criteria |
|---|---|---|
| Rebuildable cache | `maxmemory` and eviction like `allkeys-lru` or a proven fit | Miss rate, evictions, latency, fallback resilience |
| Cache strictly on TTL keys | Consider `volatile-*` if semantics require; prevent non-TTL keys exhausting RAM | TTL distribution, non-expiring ratio, eviction count |
| Streams/non-evictable state | Typically needs `noeviction` or workload separation; plan full-memory write errors | OOM error handling, stream caps, ops procedures |
| Mixed workloads on one instance | Enforce the strictest data constraint or split Redis by role | Prevent cache evictions from dropping retained data |

Never apply one universal eviction policy across all systems. Load-test and track `used_memory`, `used_memory_peak`, `maxmemory`, `evicted_keys`, `expired_keys`, `mem_fragmentation_ratio`, cgroup limits, and real disk/RAM usage.

### 6.2. Persistence: choose by RPO, not habit

Redis offers persistence mechanisms like RDB and AOF. Align configuration with acceptable data loss.

| Mechanism | Meaning | Questions to verify |
|---|---|---|
| RDB snapshot | Writes point-in-time snapshots on intervals/conditions | Max data loss gap between snapshots? Any `BGSAVE` errors? |
| AOF | Appends data-modifying operations for recovery | `appendfsync` policy, rewrites, I/O errors, disk capacity? |
| Combined RDB + AOF | Serves complementary recovery goals | Has restore been rehearsed along the real ops path? |
| No persistence | May fit pure caches when total loss is acceptable | Can apps survive and rebuild full cache/sessions? |

Example checks in an AOF-enabled environment:

```redis
CONFIG GET appendonly appendfsync save stop-writes-on-bgsave-error
INFO persistence
INFO memory
```

Before and after upgrading, inspect `aof_rewrite_in_progress`, `aof_last_bgrewrite_status`, `rdb_bgsave_in_progress`, `rdb_last_bgsave_status`, and version-specific fields. If AOF rewrite or RDB snapshot is active, sequence restarts/node swaps per vetted runbook.

`appendfsync everysec` is a common balanced default, yet **does not guarantee zero data loss** on crashes. Redis replication is also typically asynchronous: having replicas does not guarantee every write replicated before a primary failed. Quantify real loss exposure via testing and data modeling rather than reading one config line.

### 6.3. Host resources and stability

Verify:

- Memory headroom for fork/Copy-on-Write, persistence, replication buffers, client buffers, and fragmentation.
- Disk space/IOPS, filesystem health, and backup/AOF write throughput, with alerts well before full.
- File descriptor limits (`maxclients` and OS limits), Java pool connections, timeouts, and keepalives.
- CPU and command latency under heavy load; alert on long-running scripts and full-keyspace scans.
- OS tuning recommendations appropriate for your Redis version, such as memory overcommit/Transparent Huge Pages where relevant, confirmed with infrastructure teams.

Check real Kubernetes runtime conditions (requests/limits, evictions, probes, persistent volumes, PDBs, topology spread) if running on Kubernetes; safe VM settings do not translate automatically to containers.

## 7. Selecting upgrade method by topology

No single restart command works safely across every Redis topology.

### 7.1. Standalone

Standalone has a single Redis server serving data. Without traffic rerouting or replicas, upgrading/restarting causes downtime.

Reference workflow:

1. Agree on the outage window and how apps behave while Redis is unreachable.
2. Confirm backups/restores are tested; read current configuration and persistence status.
3. Drain or stop writes per runbook and execute a controlled shutdown/restart per version docs.
4. Start with the target binary/image and reviewed config; inspect startup logs and data-load errors.
5. Run smoke tests, measure p95/p99, confirm Java clients reconnect, and validate TTLs/critical keys.

Even with rebuildable caches, app teams must plan for cache stampedes and DB load surges once Redis restarts.

### 7.2. Primary-replica and Sentinel

With replicas/Sentinel, inspect replication health, node counts, Sentinel quorum, automatic failover, and credentials/TLS before changing versions.

A feasible workflow **if target version docs support it**:

1. Upgrade replicas one at a time, ensuring serving capacity and replica catch-up before continuing.
2. Once an upgraded replica is eligible, perform a controlled failover via Sentinel/topology procedures.
3. Confirm the new primary, client reconnects, and write paths.
4. Upgrade the former primary after it rejoins as a replica; continue until all nodes match the target version.
5. Update Sentinels per corresponding runbook, preserving quorum and discovery continuity.

Avoid this approach if versions forbid mixed operation or lack sufficient replicas/quorum. Document clearly who may trigger failovers and what triggers an upgrade halt.

### 7.3. Redis Cluster

Redis Cluster distributes keys across hash slots; clients must support redirects and topology refreshes. Upgrades must account for inter-node links and slot health.

Common Redis Open Source approach:

1. Check `CLUSTER INFO`: `cluster_state` must be stable; inspect `CLUSTER NODES`, slot coverage, replicas, and failover readiness.
2. Upgrade each master's replicas sequentially, waiting for sync convergence.
3. To upgrade a master, trigger manual failover from an eligible replica via `CLUSTER FAILOVER` per runbook, wait for role stabilization, then upgrade the demoted former master.
4. Confirm clients handle `MOVED`/`ASK` without slot errors or prolonged disconnects.
5. Proceed to the next node only once the upgraded node's data and metrics stabilize.

**Never upgrade multiple nodes in the same failure domain simultaneously** without proven availability headroom. Never toggle `cluster-require-full-coverage` or critical guards just to mask a degraded cluster state without full impact assessment.

### 7.4. Managed Redis

On Redis Cloud/Redis Software or cloud-managed Redis services, execute version upgrades strictly through the **provider's published support matrix and upgrade tooling**. Steps for node upgrades, snapshots, failover tracking, and evidence collection can differ drastically from self-managed Open Source. Never copy an OSS Redis Cluster procedure onto a managed platform verbatim.

## 8. Pre-production verification suite

Structure checks across four layers: configuration, access control, data functionality, and behavior under load/failure.

### 8.1. Reconciling declared and runtime configurations

Run in production-like staging:

- Confirm actual binaries/images match the target version and digest.
- Confirm every node holds the approved config without unintended drift.
- Restart a matching test environment and verify critical parameters remain intact.
- Diff `CONFIG GET`, ACLs, TLS paths, replication, and persistence against baseline configs.
- Test startup failure on invalid ACL/cert files to confirm alerts and deploy halts trigger cleanly.

### 8.2. Data and TTL smoke tests

Run **strictly in staging** or an approved test namespace using a scoped test account. These steps create and remove test keys—never run on real keys:

```redis
SET product:cache:smoke:1 ok EX 60
GET product:cache:smoke:1
TTL product:cache:smoke:1
HSET product:cache:smoke:hash name sample
HGET product:cache:smoke:hash name
SADD product:cache:smoke:set alpha
SMEMBERS product:cache:smoke:set
ZADD product:cache:smoke:rank 10 alpha
ZRANGE product:cache:smoke:rank 0 -1 WITHSCORES
DEL product:cache:smoke:1 product:cache:smoke:hash product:cache:smoke:set product:cache:smoke:rank
```

Test Streams separately in a test namespace using an **account holding Stream ACLs**, because the earlier cache user lacks `XADD`/`XREAD`:

```redis
XADD test:stream:smoke * event upgrade-check
XREAD COUNT 1 STREAMS test:stream:smoke 0-0
DEL test:stream:smoke
```

When running via a shell instead of interactive Redis CLI, quote `*` so the shell does not expand it as a wildcard. Real Stream workloads must also test consumer groups and pending entries on test data, not merely `XREAD`.

Pass criteria: accurate command replies, decrementing TTLs, intact data types and serialization, authorized roles succeeding on their operations, and zero compatibility issues across reconnect/restart.

### 8.3. Security negative testing

Test from the right distinct network locations:

| Test | Expected result |
|---|---|
| Host outside allowlist dials Redis | Connection blocked by network policy |
| Unauthenticated client or wrong credentials | Cannot read/write keys |
| App user invokes `CONFIG`, `FLUSHALL`, `ACL SETUSER` | Denied by ACL |
| App user accesses out-of-scope namespace | Denied by ACL |
| Plaintext client connects to TLS-only endpoint | Handshake fails |
| Certificate with wrong CA/hostname or expired | Rejected by client/server per verification policy |
| Revoked account | Cannot establish new authenticated sessions |

Tests must never disrupt production. For destructive commands, use `ACL DRYRUN` or restricted staging users; never run an actual `FLUSHALL` to prove ACL enforcement.

### 8.4. Testing replication, failover, and Java clients

- Use `INFO replication` to verify roles and sync state on **every node**, rather than inferring from one endpoint.
- For Cluster, inspect `CLUSTER INFO` and `CLUSTER NODES`, slots, and client redirect handling.
- Simulate losing a replica and, in staging, a controlled failover; observe RTO, latency, and writes before/after role swaps.
- Verify Java clients configure sane retries, backoff, timeouts, health indicators, pool sizes, and reconnect recovery; prevent infinite retries from amplifying outages.
- For Streams, confirm producers/consumers resume cleanly post-failover, validating duplicate handling and pending-entry recovery per app design.

### 8.5. Performance and observability

Compare identical loads and representative datasets before and after changes:

| Metric group | Observations |
|---|---|
| Application | QPS, p50/p95/p99 latency, timeouts, error rate, reconnect counts |
| Redis | `INFO stats`, `INFO memory`, `INFO clients`, `INFO commandstats` |
| Data | `evicted_keys`, `expired_keys`, keyspace hit/miss, replica lag |
| Persistence | `BGSAVE`/AOF rewrite status, write errors, disk space |
| Security | Auth failures, ACL denials, near-expiry certs, ACL/config edits |
| Node/cluster | CPU, RAM, disk I/O, network, membership/quorum, slot coverage |

`SLOWLOG GET` and `LATENCY LATEST` add insight when enabled and properly authorized. Avoid running `MONITOR` continuously in production due to high load and command exposure. Acceptance thresholds must come from service baselines and SLOs, not a single hardcoded p99 across all workloads.

## 9. GO / NO-GO criteria and handoff evidence

Distinguish three states:

- **GO**: all blocking gates pass with recorded evidence, accountable owners, and post-deploy monitoring paths.
- **NO-GO**: missing mandatory checks or unresolved risks—such as exposed ports, passwordless users, unverified target compatibility, or missing recoverable backups.
- **Conditional GO with approved exception**: used only under formal risk governance with compensating controls, named risk acceptor, and remediation deadline; never self-declare as passed.

Suggested gate evidence table:

| ID | Control gate | Evidence to archive | Block deployment when |
|---|---|---|---|
| G1 | Version and upgrade path | Current/target versions, release notes, artifact digest, compatibility matrix | Target unsupported or breaking changes unassessed |
| G2 | Backup and recovery | Successful backup, restore rehearsal, measured RPO/RTO | Unable to recover data needing retention |
| G3 | Network and TLS | Topology, network policies, certificates, negative tests | Redis reachable from disallowed networks or unapproved plaintext |
| G4 | ACL and secrets | Audited ACLs, allow/deny tests, rotation mechanics | Broad `nopass` default or apps holding unneeded admin rights |
| G5 | Persistence and memory | Effective config, memory headroom, disk, RDB/AOF status | Loss risk exceeds RPO or insufficient capacity |
| G6 | Topology/failover | Replica status, Sentinel/quorum or Cluster, failover drill | Out-of-sync nodes, unhealthy cluster, or broken client reconnect |
| G7 | App and performance | Integration tests, TTL/Streams tests, p99, error rate | Business tests or SLOs fail |
| G8 | Operations plan | Upgrade runbook, stop rules, rollback/restore, on-call and alerts | Missing responder or recovery guidance during incidents |

A version meeting security rules yet breaking Streams or raising Java client connection errors is still **NO-GO**. Conversely, an app passing all functional tests while exposing Redis publicly to the Internet is also **NO-GO**.

### Minimum handoff documentation package

- Baseline profile: Redis flavor, per-node versions, topology, workload, RPO/RTO, and dependencies.
- Target proposal: upgrade rationale, release notes, config changes, upgrade path, approver.
- Test results: desired config, secret-redacted effective config, network tests, ACL/TLS tests.
- Data evidence: backup ID, restore rehearsal outcome, replication/persistence status, smoke tests.
- Load and failover report: before/after metrics, defects found, remediation plan.
- Rollout and recovery plan: stop triggers, on-call contacts, post-release enhanced monitoring window.

Never store passwords, private keys, tokens, or raw key contents inside handoff documentation packages.

## 10. End-to-end example: upgrading Redis for a Java API

Suppose `catalog-api` (Spring Boot + Lettuce) uses Redis Cluster to cache products under `product:cache:<id>` with a 10-minute TTL. Another worker processes Streams jobs on the same cluster.

**Current state:** the team wants to upgrade Redis for security patches. Investigation reveals the cache app uses the broad `default` user, one connection path hits a non-TLS endpoint, and the cluster's `maxmemory-policy` permits evicting any key. Risk: the Streams worker could lose critical job keys during cache spikes.

**Engineering decisions:**

1. Verify release notes, supported target version, Lettuce/Spring Data Redis compatibility, and Cluster upgrade path.
2. Recommend isolating durability-requiring Streams workloads onto a dedicated Redis environment, or redesigning storage and loss tolerance before finalizing memory policy.
3. Standardize key prefixes, create a dedicated ACL identity for `catalog-api`, and verify out-of-scope keys and commands fail.
4. Enable TLS for clients and Cluster links per architecture; reconfigure Java clients to enforce CA/hostname validation.
5. Rehearse backup/restore, load tests, failover, and retry/reconnect in staging.
6. Upgrade replicas and masters sequentially per Cluster runbook; proceed only as slots, replication, errors, and latency stabilize.
7. Maintain post-deploy observation alerting on auth failures, reconnect spikes, p99, evictions, persistence errors, and cluster health.

**Illustrative verification table:**

| Check | Initial test outcome | Remediation | Required outcome |
|---|---|---|---|
| `catalog-api` uses `default` user | Can run commands outside business scope | Add dedicated ACL user; disable `default` after migrating all clients | Reads/writes only granted prefix |
| Java to Redis connectivity | One config still uses plaintext | Fix TLS config, CA, and hostname validation | All required endpoints use TLS |
| Cache reaches memory limit | Eviction threatens Streams | Separate workloads or redesign storage | No Streams state evicted beyond RPO |
| Master failover | Request errors and retry storm | Backoff, timeouts, retry caps, topology refresh checks | Error rate/RTO within SLO |
| Post-upgrade restart | Risk of losing runtime edits | Sync config-as-code and run restart rehearsal | Desired config = effective config |

This illustrates why **version upgrades must pair with configuration audits**: swapping only the Redis image fails to fix overly broad privileges, unencrypted channels, or unsafe data settings.

## 11. Common errors and proper resolutions

| Misconception | Consequence | Resolution |
|---|---|---|
| "Protected mode is on so ports can open to the Internet" | Unintended attack surface | Segment networks, enforce ACL/TLS, test from blocked hosts |
| "Just share one `requirepass` across all apps" | No per-service authorization or audit | Use named ACL users and proper secret rotation |
| "Having replicas means having backups" | Bad writes/deletes replicate too | Maintain off-cluster backups and regular restore drills |
| "AOF every second means zero data loss" | Misunderstood RPO | Quantify real risk across persistence/replication and failure drills |
| "Running `CONFIG SET` is enough" | Restarts wipe changes | Update declarative configs and verify post-restart |
| "Rolling upgrades are always zero-downtime" | Outages if replicas lack capacity or clients don't reconnect | Confirm supported upgrade paths, test failover and SLOs |
| "On `NOPERM`, grant `+@all`" | Severe over-privileging | Add strictly the commands/keys/channels the use case needs |
| "Rollback is just running the old image" | May fail reading newer persistence formats | Test restores and fallbacks before upgrading |
| "Cache and Streams can share an eviction policy" | Unwanted loss of retained data | Separate workloads or enforce durability/memory isolation |

## 12. Suggested hands-on exercise

In an isolated Redis staging environment, build a pre-deployment verification sheet for a Java service using String/Hash/Set/Sorted Set/Streams and TTL:

1. Inventory server/client versions, topology, expected load, RPO/RTO, running config, and configuration sources.
2. Define the target version from official docs; list changes and incompatibility risks.
3. Create namespace-scoped ACL users, configure networking and TLS, and test allow/deny paths with recorded evidence.
4. Set memory limits and persistence mechanisms matching both workloads—cache and Streams—explaining why they differ.
5. Run smoke tests, backup/restore, restart, and failover drills in staging; measure latency, error counts, and Java client recovery.
6. Complete gates G1–G8 with `PASS / FAIL / NOT TESTED`, evidence, and owners; recommend `GO` only when zero blockers remain.

**Self-assessment questions:**

- Why is `redis-server --version` on one host insufficient to verify an entire cluster's versions?
- Why is `CONFIG GET` vital yet insufficient to prove settings survive restarts?
- When does `allkeys-lru` fit, and why be cautious if the instance stores Streams?
- Why test denied permissions, Java client reconnects, and restores together?
- If the new version is incompatible with old persistence or vice versa, what governs rollback?

## 13. Official references for practical verification

The documents below are starting points; during real deployments, check the exact Redis version and product you operate to confirm defaults and command support:

- [Redis Security](https://redis.io/docs/latest/management/security/) — network security, protected mode, authentication, TLS, and command restrictions.
- [Redis ACL](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/) — users, command privileges, key/channel patterns, ACL files, and rule edits.
- [Redis TLS](https://redis.io/docs/latest/operate/oss_and_stack/management/security/encryption/) — TLS configuration, mTLS, replication, Sentinel, and Cluster.
- [Redis Configuration](https://redis.io/docs/latest/management/config/) and [CONFIG GET](https://redis.io/docs/latest/commands/config-get/) — configuring and verifying running values.
- [Redis Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB, AOF, switching mechanisms, and recoverability.
- [Redis Cluster / Scaling](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — topology, manual failover, and per-node upgrades.
- [Redis Administration](https://redis.io/docs/latest/operate/oss_and_stack/management/admin/) — operational notes and restarts/upgrades.
- [Redis Software Upgrade](https://redis.io/docs/latest/operate/rs/installing-upgrading/upgrading/) — dedicated documentation for managed/self-managed Redis Software at the product layer.

**Lesson completion takeaway:** before deploying Redis or upgrading running Redis, operators must be able to present **supported target version + effective configuration + security evidence + recovery evidence + test results + deployment decision**. Only when all six align is there a solid basis for stable production operations.
