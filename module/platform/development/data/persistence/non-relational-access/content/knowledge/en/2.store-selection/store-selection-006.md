# On-Premises, Managed Services, and Portability Constraints

Choosing MongoDB, Redis, Cassandra, or Neo4j only answers part of the question "how should data be stored?". For a Java application in production, the team must also decide **where the database runs, who is responsible for operating it, what service limits apply, and whether migrating later is feasible**. The same document or graph model can lead to two vastly different deployment options in terms of networking, security, availability, cost, and control.

This lesson belongs to the **Store Selection** topic of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. It focuses on Java applications accessing document, key-value, wide-column, and graph models via MongoDB, Redis, Apache Cassandra, and Neo4j, enabling verifiable deployment decisions, consistency preservation, and migration readiness.

After this lesson, you will be able to:

- Distinguish **self-managed on-premises**, **self-managed on cloud infrastructure**, and **managed database services**.
- Evaluate constraints around data residency, networking, security, SLA/SLO, RPO/RTO, engine versions, scaling, and total cost of ownership.
- Recognize levels of **portability** across Java APIs, data models, queries, and operational workflows.
- Plan migrations appropriately for MongoDB, Redis, Cassandra, or Neo4j without assuming protocol compatibility means functional equivalence.
- Design Java access boundaries to reduce infrastructure change cost while understanding what still must be redesigned when switching engines.

## 1. Three Deployment Models Do Not Mean Three Data Models

| Option | Where Does the Database Run? | Who Usually Operates the Engine? | Examples |
| --- | --- | --- | --- |
| **Self-managed on-premises** | Servers/clusters in a datacenter or site controlled by the organization | Internal team or contracted operations team | MongoDB replica set on internal servers; Cassandra cluster in an internal datacenter |
| **Self-managed on cloud** | VMs, containers, or Kubernetes on cloud infrastructure | Deployment team still handles engine config, upgrades, backups, restores, and monitoring | Redis running on cloud VMs; Neo4j on a team-managed cluster |
| **Managed service (managed database/DBaaS)** | Provider infrastructure under a specific tier, region, and service model | Provider handles a substantial share of provisioning, operations, node replacement, patching, or backups per contract | MongoDB Atlas, Neo4j Aura; managed Redis/Cassandra services with varying levels of support |

**On-premises describes location and infrastructure control; managed describes division of responsibility.** You can hire a team to manage an on-prem deployment, and you can also self-manage a database completely on the cloud. Therefore, do not use "on-prem" as a synonym for "self-managed", or assume running on the cloud automatically means DBaaS.

For example, a Spring Boot application using the MongoDB Java Driver or Spring Data MongoDB can connect to both self-managed MongoDB and MongoDB Atlas while keeping the document model. However, changing the connection string is just one step: the team must still verify authentication, TLS, private networking, versions, features used, replication configuration, indexes, and existing data.

## 2. Shared Responsibility: You Cannot "Outsource" the Application to a Provider

A managed service typically reduces hands-on infrastructure work, yet responsibility for protecting and using data remains shared.

| Task | Self-Managed | Managed Service: What to Confirm |
| --- | --- | --- |
| Servers, disks, OS, failed node replacement | Operations team manages | Provider usually manages, though scope depends on tier and contract |
| Installation, patching, engine upgrades | Team schedules, tests, and rolls out | May be automatic or via maintenance windows; app compatibility must still be verified |
| Replication, failover, node scaling | Team designs and monitors | May be automated; check limits, replica placement, scaling capability, and failover impact |
| Backup and recovery | Team designs schedule, retention, and restore drills | Service may create backups; customer still chooses policy and **tests restores** |
| Database user permissions | App and ops teams | Customer still manages access roles, secrets, and account scopes |
| Data model, keys, indexes, queries | Development team | Remains almost entirely the development team's responsibility |
| App SLOs, timeouts, retries, and idempotency | Dev/ops teams | Still controlled by the application, even when the provider has an SLA |
| Auditing, retention/deletion, compliance | Data-owning organization | Must align supported features with organizational and contractual obligations |

An **SLA** is the provider's service commitment under defined contract terms; an **SLO** is the operational target the team sets for its own system. A high provider SLA does not automatically give your Java API the same availability: the API also depends on DNS, network links, connection pools, application code, retry logic, and other dependencies.

~~~mermaid
flowchart TB
    A["Java application"] --> B["Driver / Spring Data"]
    B --> C["Network, DNS, TLS, auth"]
    C --> D["Database cluster"]
    D --> E["Data, indexes, replicas, backups"]
    U["Dev and ops teams"] -.->|"data design, code, secrets, SLOs, testing"| A
    U -.->|"evaluate connectivity and permissions"| C
    P["Managed provider (if any)"] -.->|"operates within service scope"| D
    U -.->|"decide retention and verify restores"| E
~~~

Even when a provider automatically replaces failed nodes, the application still needs **bounded timeouts**, pool management, exception handling, retry limits, and failover tolerance. For writes, a lost response does not mean data was not written; retries must pair with appropriate idempotency mechanisms.

## 3. Constraints to Check Before Comparing Prices

### 3.1. Data Residency, Compliance, and Control

Determine **which geographic regions** store or process primary data, replicas, backups, and logs; who has technical support access; and how data can be exported and deleted upon contract termination. Data residency or industry regulations can disqualify an option immediately, regardless of attractive pricing or latency.

For example, if an organization requires all business data and recovery copies to remain inside an approved datacenter, a DBaaS lacking a matching region option cannot meet the requirement. You cannot satisfy that constraint by placing the Java servers in the approved region while leaving the database or backups elsewhere.

Do not assume "managed" or "on-prem" automatically complies with a given regulation. Check specific requirements, data flow diagrams, data processing agreements, auditability, and data destruction procedures.

### 3.2. Network Connectivity and Latency

- **On-prem:** inspect internal networks, network segmentation, firewalls, routing, DNS, and connectivity to disaster-recovery sites.
- **Managed:** inspect deployment region, private connectivity (if supported), allowlists, TLS, certificates, DNS, and network latency between app and database.
- **Hybrid:** if on-prem apps call a remote DBaaS, dedicated links or VPNs can improve stability but cannot erase physical latency and bandwidth limits.

Suppose a Java request executes 25 **sequential** database calls, each adding 8 ms due to network placement. Waiting overhead alone is roughly **25 × 8 = 200 ms**, before query execution time. Therefore, measure round-trips, consolidate queries reasonably, and place the application near the data as required.

### 3.3. Security and Identity

Verify both application-to-database authentication and network-layer controls:

- TLS support, certificate management, and credential or token rotation.
- Authorization models for users/roles/service accounts and integration with organizational identity providers.
- Encryption at rest and key management (including customer-managed keys if required).
- Private endpoint options, network policies, and audit logs; limits vary by managed tier.
- Operational staff access, support procedures, and access revocation capabilities.

Never commit secrets, URIs containing passwords, or keys to Git or print them to logs. Use a secret manager or controlled secret injection mechanism in the deployment environment.

### 3.4. Availability and Recovery

Before selecting an architecture, define:

| Concept | Question to Answer |
| --- | --- |
| **RPO (Recovery Point Objective)** | What is the maximum acceptable data loss in an incident? |
| **RTO (Recovery Time Objective)** | What is the maximum acceptable time to restore service? |
| **Availability SLO** | What percentage of requests must succeed over what time window? |
| **Durability** | Once the engine acknowledges a write, how well is data protected against node/site loss? |
| **Failover behavior** | What must clients handle when primary/leader nodes or routing endpoints change? |

For example, **RPO ≤ 5 minutes** and **RTO ≤ 30 minutes** are hypothetical targets for a system, **not default guarantees** of MongoDB, Redis, Cassandra, Neo4j, or any managed tier. Check replication topology, backup/PITR mechanisms, actual restore times, and run fault tests.

### 3.5. Feature Limits, Tuning Control, and Versions

A managed service may restrict index types, extensions/plugins, admin commands, queries, transaction features, backups, execution timeouts, connection limits, engine tuning parameters, or available versions. Limits vary by provider, tier, and over time.

In particular, **exposing the same API or protocol does not prove functional equivalence**. A service advertised as "MongoDB-compatible", "Redis-compatible", or "CQL-compatible" must be verified against the exact commands, versions, semantics, and load your application actually uses.

## 4. What to Cross-Check Across Each NoSQL System

| Engine / Model | Self-Managed: Common Operational Work | Managed or Compatible Service: Key Questions |
| --- | --- | --- |
| **MongoDB / document** | Choosing replica set/sharding topology, managing indexes, backups, upgrades, capacity, and write/read concerns | Does it fully support required aggregations, indexes, transactions, change streams, read/write concerns, and current driver version? What are restore/cutover procedures? |
| **Redis / key-value** | Choosing RDB/AOF persistence per need, replication/failover, TTL, memory/eviction, clustering, and key protection | Does it support the exact commands, data structures, scripting, pipelining, Pub/Sub, cluster mode, persistence, and eviction policies used? |
| **Cassandra / wide-column** | Designing tokens/partitions, cross-region replication, compaction/repair, capacity, backups, schemas, and consistency levels | How do CQL support, consistency levels, LWT, TTL, partition/batch limits, DDL restrictions, and performance tuning differ from self-managed? |
| **Neo4j / graph** | Database administration, indexes/constraints, graph sizing, backups, transactions, and edition-specific clustering | Which Bolt/Cypher features, procedures/extensions, indexes, transactions, databases/roles, backup/export, and traversal scales are supported in the tier? |

For MongoDB, **MongoDB Atlas** is a managed option from the MongoDB ecosystem; other services offering only a "MongoDB-compatible API" require separate evaluation. For Redis, managed offerings can differ in supported command sets and cluster modes. Self-managed Cassandra and a CQL-providing service may share parts of a driver while differing in operational controls and semantics. Self-managed Neo4j and Neo4j Aura both belong to the Neo4j ecosystem, yet plugin permissions, admin operations, and tier features must be checked upfront; not every graph service speaking Cypher is an equivalent drop-in replacement.

### Consistency and Transactions Must Be Verified as Data Contracts

For example, the application expects to read back information immediately after writing it. That requirement must be expressed as **expected consistency behavior**, then checked against read/write concern or consistency levels, read/write paths, deployment regions, caches, and retry policies. Do not assume pointing an endpoint to a managed service preserves identical observed behavior.

Also distinguish MongoDB's multi-document transactions, Redis's single-command/MULTI-EXEC semantics, Cassandra's conditional writes, and Neo4j's graph transactions. The same word "transaction" does not imply identical atomicity, rollback, or scope across engines.

## 5. Portability Has Multiple Levels

"Portable" must specify **from which system, to which system, and what is preserved**. Changing server addresses, changing providers using the same engine, and switching to a different data model represent three different magnitudes of work.

| Portability Dimension | What Counts as Passing? | Commonly Overlooked Issues |
| --- | --- | --- |
| **Connectivity / client** | Current driver connects and authenticates at target | URI, DNS/SRV, TLS, truststores, tokens, pools, timeouts, server API/version |
| **Queries / commands** | Real commands run with equivalent outputs | Indexes, command limits, data types, Cypher/CQL versions, aggregations, cursors |
| **Data semantics** | Reads/writes preserve business guarantees | TTL, ordering, atomicity, consistency, null handling, time precision, uniqueness |
| **Schema / model** | Data maps cleanly and access patterns stay efficient | Partition keys, relationships, document embedding, key design, hot keys/partitions |
| **Historical data** | Export/transfer/import is verifiable and recoverable | Multi-TB datasets, proprietary backup formats, downtime, deletes, index rebuilds |
| **Operations** | Monitoring, backups, IAM, DR, and incident workflows work | Different metrics/alerts, restricted admin rights, SLAs, support tiers |
| **Commercial / contractual** | Legal rights, time, and budget exist to leave the platform | Egress fees, retention rules, contracts, export tooling, decommission timelines |

**Driver-level portability does not guarantee data-level or business-level portability.** For instance, two targets might accept the same basic Redis commands, yet differences in TTL semantics, eviction, or multi-key operations can cause sessions or caches to behave differently.

### Three Scenarios of Differing Difficulty

1. **Same engine, different host:** Self-managed MongoDB moving to a version-compatible managed MongoDB service. Usually retains most of the document model and Java API, yet still requires data migration, index creation, network/security setup, and behavior testing.
2. **Partial protocol retained, different implementation:** Self-managed Cassandra moving to a CQL-compatible managed service. Queries and the Java driver may be partially reusable, but DDL, consistency, LWT, throughput, and partition design must be verified.
3. **Different engine or model:** Redis session store moving to MongoDB, or a Neo4j graph moving to a document store. Representation, queries, and semantics must be redesigned; swapping Java dependencies is not enough.

## 6. Designing Java Applications for Easier Environment Changes

### 6.1. Separate Environment Configuration from Code

With the MongoDB Java Driver, Java can use the same client initialization pattern across two environments, provided the target supports the driver and required features:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import org.bson.Document;

String uri = System.getenv("MONGODB_URI");
if (uri == null || uri.isBlank()) {
    throw new IllegalStateException("Missing MONGODB_URI configuration");
}

try (MongoClient client = MongoClients.create(uri)) {
    client.getDatabase("admin").runCommand(new Document("ping", 1));
    System.out.println("MongoDB is ready for connections");
}
~~~

Locally, the URI can point to an internal server; in a managed environment, the provider-issued URI may use different TLS/DNS or authentication mechanisms. **Never hard-code real URIs containing passwords**, and never log connection strings containing secrets.

This snippet checks connectivity and a **ping** command response; it **does not prove** CRUD, indexes, transactions, or recovery behave identically. In long-running services, typically create **one shared `MongoClient` for the application lifecycle**, closing it on shutdown; do not open and close a client on every HTTP request.

Similarly, endpoint settings and authentication for **Lettuce/Jedis**, **CqlSession**, and the **Neo4j Driver** should come from environment configuration. Settings such as Cassandra's local datacenter, Redis cluster topology, or Neo4j routing URIs may require configuration changes per deployment model; do not assume every store only needs a host swap.

### 6.2. Place Business Contracts at Access Boundaries

Suppose a Java application stores sessions with a mandatory lifetime. Interfaces should describe business intent first, rather than leaking Redis `GET`/`SET` commands into every service:

~~~java
import java.time.Duration;
import java.util.Optional;

public interface SessionStore {
    void save(String sessionId, String userId, Duration ttl);
    Optional<String> findUserId(String sessionId);
    void delete(String sessionId);
}
~~~

A simple adapter using Spring Data Redis:

~~~java
import java.time.Duration;
import java.util.Optional;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisSessionStore implements SessionStore {
    private final StringRedisTemplate redis;

    public RedisSessionStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    @Override
    public void save(String sessionId, String userId, Duration ttl) {
        if (ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        redis.opsForValue().set("session:" + sessionId, userId, ttl);
    }

    @Override
    public Optional<String> findUserId(String sessionId) {
        return Optional.ofNullable(
            redis.opsForValue().get("session:" + sessionId)
        );
    }

    @Override
    public void delete(String sessionId) {
        redis.delete("session:" + sessionId);
    }
}
~~~

The benefit is that business services do not depend directly on **RedisTemplate**; adapters can be swapped when changing deployments or backends. However, **an interface does not create semantic equivalence**. If switching from Redis to MongoDB, MongoDB TTL indexes clean up documents via background sweeps and do not guarantee deletion at the exact expiration second. To preserve "expired sessions cannot be accessed", the new adapter must **check `expiresAt` on read**, alongside designing proper indexes and cleanup. Atomicity, race conditions, and uniqueness must also match business requirements.

This is a critical boundary: interfaces limit Java code changes, while **data semantics and data migration planning remain separate work**.

### 6.3. Do Not Mechanically Flatten Everything to a "Lowest Common Denominator"

If a problem requires multi-hop traversal, you can choose Neo4j and write clear Cypher inside an adapter; if you need time-ordered event streams per device, you can choose appropriate partitions and clustering in Cassandra. Forcing all queries into a generic CRUD API can forfeit the engine's core advantages.

A practical pattern is defining stable business contracts like **SessionStore**, **CustomerProfileStore**, or **RelationshipQueryService**, isolating engine-specific queries inside adapters, and writing **integration tests** for critical behaviors rather than merely checking method signatures.

## 7. Evaluating Cost and Operational Capability

Infrastructure pricing is only part of Total Cost of Ownership (**TCO**). Account for at least these categories:

| Cost Category | Self-Managed | Managed |
| --- | --- | --- |
| CPU, RAM, disk, IOPS, network | Servers or VMs, disks, networking gear, and headroom capacity | Instance/tier unit pricing, storage, throughput, and connection tiers |
| Operational staffing | Provisioning, on-call, security patching, upgrades, fixes, capacity planning | Less OS/infra work, yet still needs DBA/engine knowledge, config tuning, query work, and incident handling |
| Backup and DR | Backup storage, replica transfers, tooling, and drill effort | Backup/retention/restore pricing, cross-region fees if any; drills still required |
| Availability | Spare capacity, multi-node/site setup, observability stack | HA/replica/multi-region tier pricing, SLA limits, and transfer costs |
| Migration / exit | Data transfer labor, system swaps, testing | Potential data egress fees or proprietary tooling dependencies |

Do not compare "one small VM" against "a managed service with three replicas and backups" and conclude the former is cheaper. Both options must be normalized to **identical load, data residency, RPO/RTO targets, security level, and operational capability** before comparing costs.

Prices and quotas vary by provider and plan. When choosing a real service, model costs from measured workload metrics: peak connections, requests/s, document/key/graph sizes, data growth, IOPS, backup retention, and cross-region traffic.

## 8. Safe Migration Roadmap Between Environments

Migration must address **Java application + data + business behavior + operations**. A practical process:

1. **Inventory dependencies.** Record engine/driver versions, commands/Cypher/CQL used, indexes, constraints, triggers/procedures, TTL, transactions, consistency, cluster features, connection limits, and scheduled jobs.
2. **Define business invariants.** For instance, unique IDs, no rounding of monetary amounts, expired sessions cannot be reused, event ordering per partition is preserved, and revoked data is never returned.
3. **Test target under real workload.** Run queries and writes in a test environment, execute integration tests covering normal and edge cases, and measure p95/p99 latency, throughput, and peak load.
4. **Design initial data transfer.** Choose backup/restore, export/import, snapshots, or suitable migration tools; plan how schemas, indexes, TTLs, and relationships move.
5. **Catch up changes during migration.** For continuously written systems, establish one authoritative source; consider CDC or engine-supported change sync. Direct dual-writes can succeed on one side and fail on the other; manage idempotency, ordering, and reconciliation.
6. **Reconcile and rehearse.** Verify counts per partition/collection, spot-check keys and records, compare business query outputs, transactions/TTL, permissions, restores, and network-drop behavior.
7. **Cutover with a rollback point.** Pick a cutover window or traffic-routing mechanism, throttle/pause writes if needed, verify sync lag is zero or within tolerance, switch endpoints safely, and monitor errors/latency.
8. **Verify and close out.** Monitor post-cutover SLOs, preserve rollback capability while viable, clean up old backups/secrets, and decommission resources per retention policy.

~~~mermaid
flowchart TD
    A["Inventory dependencies and requirements"] --> B["Test parity and load on target"]
    B --> C["Snapshot / export data"]
    C --> D["Catch up changes and reconcile"]
    D --> E{"Data complete, semantics right, SLOs met?"}
    E -- "Not yet" --> B
    E -- "Passed" --> F["Cutover and observe"]
    F --> G{"Incident within rollback window?"}
    G -- "Yes" --> H["Execute rehearsed rollback plan"]
    G -- "No" --> I["Verify completion, clean up resources"]
~~~

Rollback is **not always swapping the URI back**. If the new system already accepted writes missing from the old system, reverting requires reverse synchronization or accepting data loss within an approved RPO. Therefore, define rollback feasibility and the point of no safe return **before** cutover.

### Example: Migrating Self-Managed MongoDB to Managed MongoDB

Suppose a Java Spring Boot application currently stores **orders** in a self-managed MongoDB replica set and wants to move to a managed MongoDB service. Specific checklist:

| Area | Conditions to Confirm |
| --- | --- |
| **Compatibility** | Driver/engine versions, aggregations, indexes, transactions, change streams, and read/write concerns behave as required |
| **Data** | All collections, documents, ObjectIds, indexes, validation rules, and metadata transfer cleanly; storage fits tier limits |
| **Networking** | Application reaches the new endpoint with valid DNS/TLS/auth; network latency stays within budget |
| **Security** | Secrets and least-privilege roles are provisioned; encryption in transit and at rest meets policy |
| **Consistency** | Critical reads/writes preserve semantics; test failovers, timeouts, and duplicate retries |
| **Recovery** | Backups, retention, restores, and real RPO/RTO are verified |
| **Cutover** | Plan exists for switching the write authority, pre/post reconciliation, and rollback |

If the target is not genuine MongoDB but a service implementing only a subset of the MongoDB protocol, compatibility testing must be **far deeper**, especially for advanced commands and features. Never treat a single passing **ping** as sufficient proof.

## 9. Decision Method: Hard Constraints First, Soft Criteria Second

**Hard constraints** are "fail any one and eliminate" rules, for example:

- Data and backups must reside in an approved region.
- Production networks forbid database access over the public Internet.
- A specific transaction/extension feature is mandatory and absent in the managed tier.
- Independent data export and recovery within a defined timeframe are required.

Only options that **pass all hard constraints** should be scored on soft criteria such as total cost, operational lightness, time to deploy, performance, flexibility, and vendor lock-in.

| Criterion to Score | Evidence to Gather | Example Evaluation Question |
| --- | --- | --- |
| Application performance | Java query benchmarks on representative data, p95/p99, round-trips | At peak load, does app-to-DB latency stay within budget? |
| Reliability | Failover drills, restores, RPO/RTO tests, availability SLO | If one node or an entire zone fails, how does the app respond? |
| Data features | Compatibility tests, queries, consistency, transactions, indexes | Does the target provide the exact guarantees business logic relies on? |
| Operations and security | Responsibility matrix, admin permissions, audits, patching, DR | Who takes on-call, grants access, and restores corrupted data? |
| Cost and exitability | Multi-period TCO, backup/network fees, export plan | At 5× data growth or provider switch, how much effort is required? |

**Contrasting examples:** a Java system running inside a manufacturing plant's local network that must operate during external Internet outages needs very low-latency reads near factory equipment; an on-premises store may be mandatory. Conversely, a commercial service permitted to store data in compliant cloud regions, experiencing spiky traffic with a small team lacking 24/7 cluster ops staffing, may benefit from a managed service. These are two different contexts; no single choice fits every system.

## 10. Cognitive Traps That Lead to Wrong Decisions

**"Running on the cloud means no DBA is needed."** False. Managed services reduce engine-ops toil, yet schema/query/index design, capacity monitoring, consistency configuration, security, and recovery management remain necessary.

**"Same driver support means zero-risk migration."** False. Drivers cover only part of the connection contract; features, queries, transactions, backups, and operations can differ.

**"Automatic backups guarantee meeting RTO."** False. RTO also depends on restore duration, data hydration, activating new endpoints, updating clients, and app verification. Backups only count after tested restores.

**"Putting the database in the closest region is always best."** Incomplete. You must consider data residency, permitted regions, replication, HA, other service dependencies, and end-to-end latency.

**"You can move from Redis to MongoDB just by swapping the repository."** False. Key-value-to-document modeling, TTL, conditional updates, atomic operations, and expiration behavior may require redesign.

**"Self-managed is always cheaper than managed."** You cannot conclude this without accounting for HA, backups, on-call staffing, upgrades, security, downtime, and migration labor.

## 11. Practice Exercises

**Scenario 1 — Choosing an Environment.** A Java system serves sensitive factory data, must run continuously if external connectivity drops, and mandates that data remain inside an on-premises datacenter. Should the team start with a DBaaS in a distant cloud region? Which conditions are hard constraints?

**Scenario 2 — Compatibility.** A Spring Data MongoDB service uses aggregations and multi-document transactions. A vendor advertises "MongoDB API compatible". What must the team test before migrating?

**Scenario 3 — Cassandra.** A Java application uses CQL querying by partition key. When moving from self-managed Cassandra to a managed CQL service, what can stay and what must be re-evaluated?

**Scenario 4 — Redis.** An application stores sessions with strict TTL for access control. After moving sessions to MongoDB, expired documents remain in the collection for several minutes. Is this always a bug? How do you preserve "expired sessions cannot be accessed"?

**Scenario 5 — Rollback.** While migrating Neo4j to another environment, 10,000 new relationships are written at the target. The team plans to switch the URI back to the old cluster immediately if the target errors. What is missing from this plan?

### Answer Hints

1. A distant DBaaS fails the stated hard constraints. You need an on-premises-operable store or an approved architecture with equivalent guarantees; verify backups, networking, access control, and local redundancy.
2. Test specific aggregations, transactions and read/write guarantees, indexes, data types, driver options, version limits, load, recovery, and cutover paths. API name similarity is insufficient.
3. Parts of CQL, drivers, and partition models can be kept **if** the target supports them; check LWT, consistency, DDL, partition performance, backup/restore, IAM, topology, quotas, and failover behavior.
4. MongoDB TTL indexes do not guarantee instantaneous deletion. The adapter must check expiration timestamps on every read/authorization check; background cleanup runs asynchronously afterward.
5. You must specify how to transfer or replay the 10,000 new relationships, ordering and idempotency, data reconciliation, acceptable RPO, and the cutoff point after which direct rollback is impossible.

## Practical Conclusion

A sound NoSQL selection satisfies **four consecutive decision layers**: data model and access patterns; engine and consistency/transaction guarantees; deployment environment and responsibility split; and a verifiable migration strategy. With Java, externalize connection configuration, encapsulate engine-specific queries inside adapters, test business semantics, and rehearse recovery. Consider an option "portable" only once **connectivity, data, behavior, operations, and rollback paths** are proven on the real workload.
