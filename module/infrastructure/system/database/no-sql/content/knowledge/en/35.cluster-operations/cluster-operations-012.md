# Managed Services and Provider Responsibility Boundaries

When deploying NoSQL, an engineering team can either self-manage a cluster on virtual machines or use a managed service. A managed service reduces database installation work, server monitoring, OS patching, node replacement, and partially automates backups, scaling, or recovery. However, **reducing operational toil does not mean transferring all responsibility for security, reliability, and data correctness to the provider**.

Consider a rental application running a Java Booking API. The team decides to migrate from a self-managed NoSQL cluster to a managed service. After migration, the provider may take over database version updates and operating the replication infrastructure. Yet who chooses the partition key, grants application permissions, enables PITR, verifies backups actually restore, defines RPO/RTO, fixes queries creating hot partitions, determines which legal jurisdiction must hold customer data, or plans for an entire region outage?

That is the substance of the **responsibility boundary**. This lesson belongs to the **Cluster Operations** chapter in the **NoSQL Database** module, covering the *shared responsibility* model, the control-plane/data-plane split, decisions remaining with the application, backup/DR operations, availability/SLAs, security, observability, resource limits, cost, vendor lock-in risks, and how to evaluate a managed service before production launch.

> **Core takeaway:** *Managed* is a commitment about **what the provider operates and which capabilities they supply**; it is not a promise that every customer configuration, query, dataset, access rule, and recovery procedure is automatically right.

## 1. What Is Managed NoSQL?

**Managed NoSQL** is a service offering NoSQL storage and querying where the provider assumes a substantial portion of platform management. The degree of management varies widely:

~~~text
Self-managed
  |
  | Install DB, upgrade, patch, monitor, backup, repair
  v
Database on VMs / Cloud IaaS
  |
  v
Managed database cluster
  |
  | Provider handles many database-host operations
  v
Serverless / API-oriented managed NoSQL
  |
  | Node/VM internals largely abstracted from customer
  v
Customer still manages data, access, workloads,
and business quality requirements.
~~~

Real-world service families include MongoDB Atlas, Amazon DynamoDB, Azure Cosmos DB, Google Cloud Firestore/Bigtable, managed Cassandra offerings, managed Redis, and search services. **Do not treat product names as interchangeable**: database APIs, consistency models, backups, access controls, networking, pricing, and customer-managed scope vary by provider, product, version, region, and tier.

## 2. A Responsibility Matrix Is Better Than “The Provider Handles Everything”

| Layer / Category | What the Provider Typically Does | What the Customer Must Still Decide / Verify |
| --- | --- | --- |
| Datacenter, hardware | Operates physical infrastructure | Select region, compliance requirements |
| Host / VM / OS | On many managed tiers, operates/patches | Understand maintenance schedules and impact |
| Database software | Installs/upgrades within tier scope | Choose feature versions, check compatibility |
| Replication | Supplies and runs the mechanism | Choose topology/consistency/failover policy if configurable |
| Backup / PITR | Supplies features, possibly automated | Enable properly, retention, restore tests, permissions |
| Network | Provides endpoints / VPC integration | Block public exposure, routes, firewalls, TLS |
| Identity | Provides IAM/roles/ACL primitives | Design least privilege, credentials, and reviews |
| Encryption | Provides at-rest/in-transit mechanisms | Enable right mode, manage keys for CMK/BYOK |
| Schema / keys / indexes | Provides tools and service limits | Data modeling, indexes, partition keys, TTL |
| Queries | Executes per engine contract | Optimize queries, bound scans/hot partitions |
| Application | Does not own business code | Idempotency, validation, transactions, retries |
| Availability / SLA | Contractual commitment | End-to-end SLOs, topology, synthetic probes |
| Monitoring | Exposes metrics/logs/events | Build alerts, ownership, runbooks, and response |
| Cost | Provides billing/quota model | Budgets, forecasts, chargeback, prevent bill shock |
| Data governance | Provides controls per contract | Data classification, residency, retention, deletion |

The word “typically” is intentional: **actual contractual boundaries must be read from the specific product and service tier documentation**. Some features must be explicitly enabled by the customer; some are operated by the provider for an extra fee; some failure modes sit outside SLA coverage.

## 3. Shared Responsibility Does Not Mean Splitting Duties 50/50

~~~text
                       PROVIDER
              Physical infra / service
              Control plane / database engine
                         |
                    SHARED LAYER
       Service config / topology / encryption / observability
                         |
                       CUSTOMER
        Data, identities, access, business rules, workloads
~~~

Duties are never split evenly down the middle. For example, the provider executes the backup job, yet the customer must configure retention, ensure backups stay in the right account, define who can restore, and **drill recovery to verify RTO**.

### Distinguish Three Types of Obligations

1. **Operate:** who executes day-to-day tasks?
2. **Configure:** who selects and updates policies?
3. **Assure:** who is responsible for proving outcomes meet requirements?

A single capability may be **operated** by the provider, **configured** by the customer, and **assured** jointly via logs, tests, and SLA/support processes.

## 4. Running Example: Migrating Booking API to Managed NoSQL

~~~text
Users
  |
  v
Java Booking API
  |   ├── validate user & tenant
  |   ├── enforce booking invariant
  |   └── retry with idempotency key
  |
  v
Managed NoSQL endpoint
  |   ├── provider-operated database engine
  |   ├── managed replication
  |   └── backup / monitoring features
  |
  +--> Change stream / CDC --> Search projection
                                    |
                                    v
                              User search
~~~

One day, a reservation is recorded twice because a retry generated two distinct business IDs. The database faithfully persisted every request it received, and all provider infrastructure remained healthy. This is primarily an **application/business contract bug**, not a provider outage.

Another day, the database endpoint suffers an infrastructure failure. The provider must fulfill their commitments; meanwhile, the application still needs timeouts, bounded retries, a degraded-mode policy, and incident communications.

## 5. Control Plane vs. Data Plane

The **control plane** typically manages:

- Creating/deleting instances, tables, clusters, or databases.
- Changing tiers/capacity, network policies, IAM/roles.
- Configuring backups, restores, and encryption keys.
- Scaling or altering topology.
- Patching/upgrades and administrative actions.

The **data plane** serves live requests:

- Put/Get/Query/Update/Delete.
- Read/write consistency.
- Supported transactions or conditional writes.
- Change capture streams and query execution.

~~~text
         Operator / IaC
                |
                v
          Control plane
                |
          Configuration
                v
Java API ----> Data plane ----> Data storage
~~~

Some services continue serving existing data-plane requests during a control-plane API outage; others have tighter coupling. **Never assume complete independence** without verifying via documentation and testing.

## 6. When the Control Plane Is Unavailable

Suppose reads and writes are healthy, yet APIs to create tables or scale capacity fail:

~~~text
Data plane:     currently HEALTHY
Control plane:  CREATE/UPDATE operations unavailable
Peak forecast:  capacity needed within 20 minutes
~~~

The system can still suffer an incident because it cannot scale in time. Operational planning must account for:

- Pre-peak headroom.
- Quotas and provisioning lead times.
- Manual/auto-scaling behavior during control-plane failures.
- Runbooks when backups cannot be toggled or network rules updated.
- Which SLOs remain guaranteed and which are at risk.

**Control-plane availability is an operational dependency**, not merely an admin convenience.

## 7. Managed Offering Types and Their Impact on Decisions

| Offering Type | Visible to the Customer | Questions to Ask |
| --- | --- | --- |
| Managed cluster with node sizes | CPU/RAM/disk, shards/replicas | Upgrades, patches, placement, failover |
| Serverless request-based | APIs, consumed capacity, quotas | Bursts, hot partitions, cost per request |
| Dedicated database service | Private endpoints, storage/capacity tiers | Replica guarantees, backups, maintenance |
| Managed cache | Memory, eviction, replication, durability options | Cache recovery, persistence, TTL |
| Managed search | Shards/replicas or capacity abstractions | Indexing vs. query performance, segment merges |
| Managed document database | Document APIs, indexes, query plans | Transaction scope, storage/index costs |

**“Serverless” does not mean “limitless.”** Quotas, per-partition limits, concurrency ceilings, request/response size caps, and throttling still apply.

## 8. SLA Boundaries: Read the Contract Instead of Guessing from the Product Name

A provider may offer an SLA for **database service availability** under defined terms. Your application, however, depends on:

~~~text
User → DNS → API gateway → Java service
                         → Managed NoSQL
                         → Search projection
                         → Payment provider
~~~

**Database SLA does not equal application SLO.** The provider does not guarantee your Java code, custom DNS, cache, payment processor, or booking rules.

### What to Check in an SLA

- Which services, tiers, and regions are covered?
- What prerequisites apply (e.g., mandatory HA configuration)?
- How is the availability metric calculated?
- Is scheduled maintenance excluded?
- Does quota exhaustion or throttling count as an outage?
- How are support cases opened, and what claim deadlines apply?
- Are remedies limited solely to service credits?
- Are data loss/durability covered by separate terms?

Never write “99.99%” into architecture docs without verifying the exact SLA for the active tier and conditions.

## 9. Availability Percentages and Corresponding Minutes

Over a **30-day window = 43,200 minutes**, in a simple availability calculation:

\[
AllowedDowntime=(1-A)\times43{,}200
\]

| Illustrative Target | Approximate Downtime in 30 Days |
| --- | ---: |
| 99.0% | 432 minutes |
| 99.9% | 43.2 minutes |
| 99.95% | 21.6 minutes |
| 99.99% | 4.32 minutes |

This math is illustrative, **not an actual provider SLA**. Real SLAs specify measurement intervals, eligible request types, excluded downtime, and other terms.

### Dependency Chains

If a user action crosses multiple services, end-to-end availability can fall below any single component's SLA. Never multiply naive probabilities to predict real uptime when failures correlate. **Measure SLOs at the user boundary** and fault-test dependency chains.

## 10. SLA, SLO, SLI, and Response Ownership

| Measure | Who Defines It? | Who Must Observe It? |
| --- | --- | --- |
| Provider SLA | Provider / contract | Provider + customer |
| Application SLO | Product/service owner | Customer |
| Request SLI | Application team | Customer |
| Replication/restore contract | Provider + customer config | Both per boundary |
| Business correctness | Customer / domain owner | Customer |

For instance, the provider may meet its SLA while the application times out 10% of requests due to an undersized connection pool—the customer must fix app config. Conversely, if the app uses the SDK properly and the provider's data plane fails, engage support while activating app-side mitigations.

## 11. Durability Is Different from Availability

- **Availability:** under what conditions and latency can reads/writes succeed?
- **Durability:** under what guarantee is acknowledged data retained persistently?
- **Consistency:** which read/write histories may clients observe?
- **Freshness:** how current are replicas or search indexes?
- **Recoverability:** can state be restored after faults or human mistakes?

A highly available service can still return eventual/stale data. A heavily replicated system can propagate mistaken deletes or application-induced corruption almost instantly.

**Never use an uptime metric alone to prove durability, consistency, or restorability.**

## 12. Choosing Consistency Levels: An Application Right and Responsibility

Providers expose configurable consistency levels, conditional writes, or transactions depending on the product. The application must pick them based on **business invariants**:

~~~text
Search listing:
  Can tolerate data lagging by a few seconds.

Inventory reservation:
  Must never oversell due to two writers reading cached availability.

Payment ledger:
  Requires idempotency and unambiguous authority.
~~~

Even when a provider guarantees atomic conditional writes per key/item, the app must still choose the right key, write the right condition, and define retry semantics. Selecting eventual reads for a decision demanding linearizable or transactional state breaks correctness even while the provider honors its contract.

## 13. Data Models, Partition Keys, and Indexes Still Belong to the App

A managed service executes queries, yet typically **bears no responsibility for choosing a sound data model for you**.

Example:

~~~text
Table: booking_events
Partition key: date

All writes today → one hot logical partition
~~~

Even with provider auto-scaling, heavily skewed keys still hit throttling and latency limits.

Decisions to verify:

- Partition/shard keys aligned with access patterns.
- Item/document sizes and maximum size limits.
- Secondary indexes and write amplification.
- TTL/retention rules.
- Query fan-out and full scans.
- Transaction and conditional-update scopes.
- Business-appropriate read/write consistency.

**Buying a more expensive tier will not automatically fix a broken partition key or unindexed full scans.**

## 14. Customer-Side Failures Even While the Database Is Healthy

| Symptom | Why the DB Could Still Be Behaving Correctly |
| --- | --- |
| Double booking on same inventory | App omitted atomic conditional writes |
| High latency from scans | Unsuitable query shape or missing index |
| Throttling on a hot key | Skewed partition key distribution |
| Data lost after DELETE | Authorized app issued valid deletes |
| Search shows stale records | CDC consumer lag or index freshness delay |
| Tenant B data leaked | App lacked per-resource authorization checks |
| Unexpectedly huge bill | Excessive query scans or cross-region transfers |
| Restore takes too long | Recovery strategy never selected or drilled |

This does not absolve providers from engine bugs or breached guarantees. Determining root cause requires **evidence of requests, configurations, metrics, and contracts**, rather than guessing blame.

## 15. Identity: Who Authenticates Where?

~~~text
End user
  | user session / OIDC access token
  v
Booking API
  | validates user and ownership
  | workload/service identity
  v
Managed NoSQL
  | IAM/DB user/role authorization
  v
Records
~~~

The provider operates IAM/ACL mechanisms, while the customer must:

1. Provision separate principals per service.
2. Enforce least-privilege permissions.
3. Safeguard secrets and tokens.
4. Rotate and revoke credentials.
5. Enforce tenant isolation.
6. Monitor for anomalous access.

**A database service role never replaces end-user authentication and per-booking authorization.**

## 16. Least-Privilege Model

| Principal | Permissions Needed | Permissions Never Granted |
| --- | --- | --- |
| Listing reader | Read published listings | Delete entire cluster |
| Booking writer | Conditional read/write bookings | Manage database admins |
| CDC connector | Read stream/change feed | Drop collections/tables |
| Analytics ETL | Read/append specific datasets | Mutate booking authority |
| Backup automation | Backup/restore per policy | Read arbitrary secrets |
| Operator | Admin via approval/SSO | Embed admin identity in app code |

Keep identities separate across **production and staging**, per service, with clear owners and audits. Sharing one admin credential across all Java services drastically expands blast radius.

## 17. Network Boundaries: Private Is Not Automatic

Managed databases typically expose endpoints and network-access controls. Customers must determine:

- Should public endpoints be disabled?
- Is a private endpoint or VPC integration available?
- Are firewalls, security groups, and IP allowlists configured?
- Are TLS and server certificate validation enforced?
- How do DNS, failover, and regional routing behave?
- What egress paths and proxies exist?
- Can anything bypass the API and call the database directly?

~~~text
Public internet
      |
   API gateway
      |
   Private app network
      |
   Private managed DB endpoint
~~~

**Never expose database ports to the entire Internet just because authentication is enabled.** AuthN and network segmentation are complementary layers of defense, not substitutes.

## 18. TLS and Data Encryption

Distinguish:

- **In transit:** TLS for app→DB connections, plus replica, backup, and cross-region links per contract.
- **At rest:** encryption of data on storage volumes and backups.
- **Customer-managed key (CMK/BYOK):** gives the customer extra lifecycle control and obligations where supported.
- **Application-level encryption:** hides payloads before the DB sees them, at the cost of query/index limitations.

### Customer-Managed Keys Carry Extra Responsibility

If a customer accidentally disables/deletes a key or revokes KMS permissions, databases and backups can become inaccessible even when the database engine is completely healthy.

Require:

- Explicit key owner and change approvals.
- Suitable rotation policies.
- KMS availability and quota checks.
- Verification of backup/restore key dependencies.
- Recovery playbooks for accidental key disablement.
- Audit logging of key access.

**“Encryption enabled” does not prove data is protected against your threat model** if credentials, application logs, or unencrypted exports leak.

## 19. Sensitive Data and Data Residency Obligations

Providers offer region selection, data-protection controls, and contractual certifications. Customers must:

1. Classify data: PII, financial records, tokens, logs.
2. Select approved storage and processing regions.
3. Verify whether replication, backups, diagnostics, or support access move data outside the region.
4. Define retention, deletion, and access controls.
5. Ensure logs/telemetry exclude sensitive payloads.
6. Confirm legal and compliance obligations with specialists.
7. Maintain exit capabilities to export, migrate, or purge data upon contract termination.

Picking “region A” in the console **does not automatically prove every replica, support dump, and backup complies with data residency**; verify the exact product terms.

## 20. Backups, Snapshots, and PITR: Who Actually Does What?

A managed service may provide:

- Scheduled snapshots.
- Continuous/PITR recovery.
- Backup policies and retention settings.
- Cross-region copies.
- Restore to a new database/cluster.
- Exports to object storage.

Yet the customer must confirm:

| Question | Actual Responsibility |
| --- | --- |
| Is the feature actually enabled? | Customer must verify |
| How long is retention? | Config/policy must match needs |
| Who has permission to delete backups? | Customer controls IAM/ACLs |
| Which encryption key is needed for restore? | Customer or provider per key model |
| How long does restore take? | Must measure via drills |
| Does restore preserve roles/network config? | Check product semantics |
| Can backups recover logical deletions? | Yes, if valid recovery points exist |
| Do backups satisfy RPO/RTO? | Only known after tests and dependency math |

**Seeing “Backup: Enabled” in the console does not equal “proven successful recovery.”**

## 21. Replication Does Not Replace Backups

~~~text
Application accidentally deletes 500,000 records
           |
           v
Managed NoSQL primary
           |
           +→ Replica A receives deletion
           +→ Replica B receives deletion
~~~

Replication rapidly propagates valid deletes. Backups and PITR allow returning to a timestamp before the mistake, subject to retention and restore semantics.

Distinguish:

- **Replicas:** provide availability and fault tolerance by design.
- **Backups:** allow restoring historical state.
- **Archives:** long-term retention for compliance or cost reasons.
- **CDC/change logs:** propagate and replay changes within retention, not always a full backup.

Never rely solely on a cross-region replica as your protection against accidental deletes or ransomware.

## 22. RPO and RTO Must Be Measured

- **RPO (Recovery Point Objective):** maximum acceptable data loss measured in time between current state and the recovery point.
- **RTO (Recovery Time Objective):** maximum acceptable time to restore service to target levels.

Suppose:

~~~text
Booking authority:
  RPO target: near-zero or explicit bound
  RTO target: 30 minutes

Analytics projection:
  RPO: rebuild from source/CDC
  RTO: several hours may be acceptable
~~~

Different systems carry different targets. Numbers above are discussion assumptions, not default recommendations.

### Restores Involve Multiple Steps

~~~text
Detect incident
  → Decide recovery point
  → Provision restore target
  → Restore data
  → Validate consistency and permissions
  → Reconnect Java services
  → Replay/reconcile events
  → Resume traffic
~~~

**End-to-end RTO includes detection, decision, restore, data validation, and cutover**—not merely the elapsed time until the provider reports “restore completed.”

## 23. Example Recovery Timeline and RTO

~~~text
10:00  Wrong deletion detected
10:07  Incident commander chooses recovery point
10:12  Restore job started
10:34  New dataset available
10:43  Validation and replay completed
10:48  Traffic cut over
~~~

The actual outcome here is roughly **48 minutes** from detection to service recovery, excluding time elapsed before the bug was spotted. Against a 30-minute RTO target, the workflow **missed its goal** even though the provider's restore job itself only took 22 minutes.

### Capture During Drills

- Restored data volume.
- Cross-region transfer duration.
- Snapshot/PITR timestamp.
- Index build and cache warm-up time.
- Auth, role, and network checks.
- SDK endpoint updates.
- CDC catch-up and correctness validation.

## 24. Cross-Region and Multi-Region Are Never Self-Explanatory

An offering may support:

- Read replicas.
- Cross-region replication.
- Active-passive failover.
- Active-active multi-region under specific conflict models.
- Asynchronous links with consistency tradeoffs.

### Questions to Ask

1. Where are writes acknowledged, and what is the durability contract?
2. What is the actual RPO during a regional outage?
3. Is DNS/endpoint failover automatic or manual?
4. How is replication lag measured?
5. How are concurrent write conflicts resolved?
6. Can clients read stale data right after failover?
7. Does data residency cover cross-region replicas and backups?
8. What are the cross-region transfer and storage costs?

**A provider marketing “multi-region” does not guarantee RPO=0 or sub-minute RTO for every workload.**

## 25. Quorum, Failover, and Consistency Under Faults

Clusters use replication factors, quorums, leader elections, or consensus. Even when managed, the app must understand:

~~~text
Normal:
  Reads and writes accepted.

AZ failure:
  Leader may move.
  A replica may be unavailable.
  Latency can rise during recovery.

Region failure:
  Failover policy and data freshness matter.
~~~

If business rules prohibit double-booking, never silently downgrade consistency or skip conditional checks to avoid timeouts during faults. Specify explicitly which writes preserve strict invariants and which requests should fail closed or degrade gracefully.

### Failure Domains

- Node.
- Rack / availability zone.
- Region.
- Account / project / IAM / KMS.
- Network / private endpoint.
- Control plane.

**A multi-AZ replicated database can still fail due to an IAM/KMS outage or malformed application traffic**, because those belong to separate fault domains.

## 26. Scaling: Providers Supply Primitives, Customers Bring Workloads

Managed services often support:

- Capacity autoscaling.
- Changing tiers/node classes.
- Adding shards/replicas.
- Storage autoscaling.
- Request-based billing and throttling.

Verify:

- Scaling triggers and reaction lag.
- Quotas and maximum scale rates.
- Hot partition behavior.
- Rebalance/resharding overhead.
- Maintenance windows or brief interruptions.
- How tier rollbacks work.
- Impact on Java connections/endpoints.
- Costs during scale-up and scale-down.

**Autoscaling is neither infinite nor instantaneous.** A traffic spike ramping over two minutes can outpace capacity allocation and rebalancing.

## 27. Evaluate Capacity by the Narrowest Bottleneck

A workload has:

~~~text
API needs:             8,000 operations/s
Provisioned capacity: 10,000 nominal ops/s
Hot partition limit:   2,000 ops/s for one tenant
~~~

Aggregate capacity appears adequate, yet a tenant hammering one partition key still gets throttled.

Mental model:

\[
ActualThroughput\le
\min(CPU,IOPS,Network,Quota,PartitionLimit,\ldots)
\]

This illustrates bottleneck reasoning, not an exact predictive formula when resources interact.

### Capabilities the Customer Must Maintain

- Baselines per read/write/query shape.
- Hot-key detection.
- Index and partition-design reviews.
- Benchmarking on representative datasets.
- Testing sustained peaks, bursts, and cold caches.
- Error-rate and p95/p99 SLO tracking.
- Capacity and quota alerting.

## 28. Throttling Is Not a Provider Outage

Managed DBs intentionally return throttle errors when contractual limits are exceeded:

~~~text
Client request
    |
    v
Service capacity/partition limit reached
    |
    +→ Throttling response
~~~

Throttling can be **designed-in behavior**, not a provider incident. You need to:

1. Classify exact error codes and reasons.
2. Retry safely with exponential backoff and jitter when operations are idempotent.
3. Cap retry attempts and overall request deadlines.
4. Prevent duplicate business effects via stable idempotency keys.
5. Add client-side rate limiting and admission control.
6. Investigate hot partitions and quotas.
7. Monitor SDK retry counts alongside end-to-end latency.

**Unbounded retries are self-inflicted load amplification**, not a reliability strategy.

## 29. Java SDK: Obtain Credentials from Workload Identity

For IAM-integrated managed APIs, avoid hardcoding access keys in source code. Example using **AWS SDK for Java v2** and DynamoDB:

~~~java
import java.util.Map;
import software.amazon.awssdk.auth.credentials
        .DefaultCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model
        .AttributeValue;
import software.amazon.awssdk.services.dynamodb.model
        .GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model
        .GetItemResponse;

public final class ManagedDbAccess {
    public static void main(String[] args) {
        try (DynamoDbClient client =
                DynamoDbClient.builder()
                    .region(Region.AP_SOUTHEAST_1)
                    .credentialsProvider(
                        DefaultCredentialsProvider.create())
                    .build()) {

            GetItemRequest request = GetItemRequest.builder()
                    .tableName("Listings")
                    .key(Map.of(
                        "pk", AttributeValue.builder()
                            .s("LISTING#L42").build(),
                        "sk", AttributeValue.builder()
                            .s("PROFILE").build()))
                    .build();

            GetItemResponse result = client.getItem(request);
            System.out.println("Found=" + result.hasItem());
        }
    }
}
~~~

### Why Is This Managed-Friendly?

- The application talks to the API via an **SDK** instead of opening raw sockets to a self-managed process.
- The credentials provider fetches short-lived credentials from the assigned workload identity/role.
- Region and table selection stay configured by the client/deployment.
- IAM policies still must restrict actions to the exact target tables and operations.

### Caveats

This example assumes the project includes the SDK dependencies, matches the table/key schema, and grants `GetItem` via IAM. `DefaultCredentialsProvider` can also pick up static credentials if the environment is misconfigured; production deployments must enforce proper role trust and verify static keys are absent.

This snippet only illustrates connection/read usage; production code requires timeouts, retries, telemetry, authorization, proper data modeling, and error handling. **Never infer from SDK usage alone that security and reliability requirements are met.**

## 30. Client Retries and Data Correctness

A booking flow:

~~~text
1. Client sends Reserve(reservationId=R42).
2. Managed DB commits write.
3. Network drops response.
4. Java service sees timeout.
5. Client retries Reserve.
~~~

If every retry mints a fresh reservation ID, the system books twice even though the provider never lost data.

### Client-Side Safeguards

- Stable business idempotency keys.
- Conditional writes or transactions where supported by the DB.
- Status queries when outcomes are unknown.
- Retry budgets and backoff.
- Reconciliation for operations with external side effects.

A retry after timeout might succeed, hit a conditional conflict, or reflect an already-committed write. **A timeout never proves a write failed to commit.**

## 31. Version Changes and Maintenance: Who Checks Compatibility?

Providers patch runtimes, database engines, or networking per tier policies. Customers must:

1. Monitor maintenance notices.
2. Know which changes can trigger failovers or reconnects.
3. Read release notes and API compatibility advisories.
4. Test drivers, query plans, TLS, and certificates.
5. Validate retry/reconnect and connection pool behavior.
6. Maintain upgrade, cutover, and rollback plans within allowed bounds.
7. Set change freezes around peak business events when supported.

**Managed never means “upgrades are guaranteed zero-disruption.”** SLOs must reflect maintenance semantics and application resilience.

## 32. API/SDK Compatibility and Feature Gaps

A managed service claiming “compatibility” with a protocol or engine may still:

- Omit certain commands or extensions.
- Impose stricter limits on transactions, indexes, or aggregations.
- Exhibit different consistency semantics.
- Return different error codes or retry characteristics.
- Expose different change stream / CDC formats.
- Lag upstream versions or rely on proprietary APIs.

### How to Evaluate

Build a **feature-usage matrix**:

| Feature Needed by the App | Supported in Product / Tier? | Verification Test |
| --- | --- | --- |
| Conditional writes | Must confirm | Concurrent update test |
| Multi-document transactions | If business requires | Atomicity under faults |
| Secondary indexes | Per query shape | Explain plans / latency |
| CDC / change streams | For projections | Resume and duplicate test |
| Backup / PITR | Per RPO | Restore drill |
| IAM / private networking | Per security policy | Allow and deny tests |

**Never assume compatibility just because query syntax looks identical.**

## 33. Observability: Provider Metrics Plus Application Metrics

Providers typically expose metrics for requests, errors, capacity, storage, and health. Customers must correlate them with application-side telemetry:

~~~text
API:
  Good request ratio, p95/p99, retry count
  |
  v
SDK:
  Client-side latency, auth failures, throttling
  |
  v
Managed NoSQL:
  Provider request latency, capacity, storage, replica lag
  |
  v
CDC / Search:
  Backlog age, visible freshness, apply errors
~~~

Never use provider server latency as your sole gauge: a Java call spends additional time in connection pools, DNS, network hops, retries, and deserialization.

## 34. Tracing an Incident Across the Boundary

Structured logs should link:

~~~text
correlationId: req-801
operation: reserve
region: region-A
logicalAttempt: 1
sdkAttemptCount: 3
dbRequestId: provider-reference
businessKey: reservation:R42
status: THROTTLED_THEN_SUCCESS
endToEndLatency: 800ms
~~~

### Protect Sensitive Data in Telemetry

- Never log access keys, DB passwords, or bearer tokens.
- Never place raw PII in metric tags.
- Bound log sampling and retention.
- Use query fingerprints and correlation IDs.
- Follow audit and security policies.

Providers often request the **provider request ID, timestamp, region, and exact error message** to investigate issues. Capturing these fields upfront makes support escalations vastly more effective.

## 35. Who Owns the Alert?

| Alert | Typical First Owner | When to Escalate to Provider? |
| --- | --- | --- |
| App p99 latency spike | Application on-call | When evidence points to managed DB |
| IAM AccessDenied after deploy | Application / security | If policy service shows confirmed bugs |
| Hot partition throttling | Data / platform team | When breaching published behavior/docs |
| Managed endpoint unavailable | Platform / on-call | Immediately upon confirming provider outage |
| Backup job failure | Data / platform team | When managed backup mechanism fails |
| PITR restore failure | Incident commander / platform | Urgent support escalation |
| Provider maintenance | Platform change owner | When violating notice or contract |
| Data residency violation | Security / legal / data owner | Per incident and contract terms |

Every alert needs a **clear triage owner**, even when root cause belongs to the provider. Do not wait for the provider to discover every impact on your API.

## 36. Incident Management: Boundaries of Support

Provider support investigates the underlying platform and guides product-level actions. Customers still own end-to-end incident response:

1. Quantify user and SLO impact.
2. Collect evidence (metrics, error codes, request IDs).
3. Triage application vs. configuration vs. provider issues.
4. Apply safe mitigations.
5. Engage provider support per severity and plan.
6. Communicate internally and externally per process.
7. Monitor recovery and eventual consistency / freshness.
8. Reconcile data where necessary.
9. Run postmortems and corrective actions.

### Never Blur Ownership

A provider can restore the data plane without knowing your retry logic created duplicate bookings; **the customer must validate business data**, rather than stopping once the status page turns green.

## 37. Triage Errors Before Opening a Support Case

| Signal | Hypotheses to Check |
| --- | --- |
| `AccessDenied` | IAM/ACL, role trust, resource scope |
| `InvalidCredentials` | Secret rotation, token expiry, `authSource` |
| `Throttling` | Quotas, hot keys, capacity mode |
| `Timeout` | Network, client deadlines, retries, DB service |
| `Connection refused` | Endpoints, routing/firewalls, service health |
| `ConditionalCheckFailed` | Potentially legitimate business conflict |
| `InvalidQuery` | Unsupported API, query, or index |
| High CDC lag | Consumers, queues, source/target throughput |

Never “fix” errors indiscriminately by granting `admin`, raising timeouts to minutes, or blindly scaling up. Diagnose the exact error class first.

## 38. Runbook: Suspected Managed DB Data-Plane Outage

~~~text
1. Confirm user SLO impact.
2. Compare region/service/tenant scope.
3. Check telemetry is not missing.
4. Inspect SDK errors and provider request IDs.
5. Test minimal known-safe read from authorized identity.
6. Check network/private endpoint/DNS/IAM.
7. Check provider health/advisories and open support case.
8. Apply bounded retry/load shedding/degraded mode.
9. Do not bypass business correctness checks.
10. Reconcile writes with unknown outcomes after recovery.
~~~

A synthetic read can pass while conditional writes fail; test the **exact operations and consistency scopes** your application relies on rather than a basic ping.

## 39. Runbook: PITR Restore / Accidental Deletion

1. Confirm deletion scope and earliest affected timestamp.
2. Pause or isolate jobs causing ongoing damage.
3. Select recovery point and quantify data loss under RPO.
4. Restore into an isolated target—never overwrite live production blindly without evaluation.
5. Verify encryption keys, IAM, and networking.
6. Restore and validate records, relationships, and invariants.
7. Plan how legitimate writes after the recovery point will be merged or replayed.
8. Rebuild search/cache/CDC projections and reconcile IDs.
9. Cut over per runbook; verify p99, error rates, and freshness.
10. Document actual RTO, warnings, data fixes, and lessons learned.

**Restoring a full snapshot can wipe valid writes made after the recovery point.** Never swap production datasets with an older backup before planning reconciliation.

## 40. Runbook: Region Failover

Before an incident:

- Map primary and secondary endpoints.
- Know RPO/RTO and replication semantics.
- Maintain DNS/traffic routing mechanisms.
- Define data-integrity and conflict policies.
- Rehearse in safe environments.
- Be ready to fence writes to the old primary when needed.

During an incident:

~~~text
Detect primary-region failure
   |
   v
Verify secondary readiness and data position
   |
   v
Make authorized failover decision
   |
   v
Route clients + refresh connections
   |
   v
Verify write safety, SLO and data freshness
   |
   v
Reconcile after old region returns
~~~

If two regions accept writes simultaneously without conflict discipline, split-brain or duplicate business effects follow. Failovers must honor **database consistency protocols and business invariants**, not just DNS switches.

## 41. Cost: Managed Does Not Mean “Flat Fixed Pricing”

Depending on the product, bills can include:

- Compute / nodes / tiers.
- Provisioned or consumed capacity / request units.
- Storage per GB-month.
- Secondary indexes.
- Backup, snapshot, and PITR storage.
- Cross-AZ/cross-region transfers and data egress.
- CDC/streams and exports.
- Monitoring and audit logs.
- Support plans.
- Restores, data migrations, and search/indexing.

### Preliminary Cost Model

\[
MonthlyCost\approx
Compute+Requests+StoredData+Backup+
Network+Streams+Observability+Support
\]

This identifies **cost drivers**, not exact pricing. Rates and quotas vary by provider, region, currency, tier, and contract date; consult current pricing schedules when budgeting.

## 42. Read Amplification and Bill Shock Example

Suppose `searchListings` runs a full scan instead of an index-targeted query:

~~~text
API request count: 1,000 / minute
Requested result: 20 items each
Actual scanned: 100,000 items per query
~~~

Providers bill based on consumed reads, CPU/capacity, I/O, egress, or tier size. Even though users receive only a few KB, database resource consumption explodes.

Customers must:

- Inspect query explain plans where supported.
- Track items scanned vs. returned.
- Configure cost budgets and anomaly alerts.
- Review index and partition-key design.
- Rate-limit dangerous admin or export endpoints.

**A provider cannot tell whether an “expensive yet valid” query matches your business intent.**

## 43. TCO: Count People and Risk Too

Comparing self-managed vs. managed requires looking beyond VM and disk prices:

| Cost Factor | Self-Managed | Managed |
| --- | --- | --- |
 DB setup/upgrade | Internal team directly executes | Potentially reduced |
 On-call/repair | Team handles most steps | Provider handles portions |
 Cloud compute/storage | Paid directly per infra | Bundled or billed separately |
 Backup/DR | Build and drill internally | Built-in features, still must drill |
 Monitoring | Deep custom deployment | Some metrics included, still need SLOs |
 Compliance/audits | Internal ownership | Provider certifies portions |
 Custom tuning/control | Broad control | May be restricted |
 Provider dependency | Low managed-API lock-in | Vendor-specific APIs/contracts |
 Migration/exit | Operational effort | Possible egress/format conversion |

**Managed services reduce routine operational risk while increasing provider dependency and switching costs.** Weigh time-to-market, capabilities, staffing, recoverability, and total cost of ownership together.

## 44. Quotas, Rate Limits, and Service Ceilings

Limits that may apply:

~~~text
Max item/document size
Max request/transaction size
Max index count
Max partitions/collection/table count
Max request units or throughput
Max connections/in-flight requests
Max backup/restore jobs
Max stream retention/consumer throughput
Max regional capacity/scale rate
~~~

For bursty workloads:

1. Inventory **hard and soft limits** for your region and tier.
2. Flag which quotas allow increase requests.
3. Alert well ahead of ceilings.
4. Factor in provider approval/provisioning lead times.
5. Load-test near limits safely.
6. Implement graceful degradation instead of retry storms.

Never wait until hitting 95% quota to request an increase if approval lead times exceed projected growth.

## 45. Shared Monitoring: More Than the Provider Console

A complete observability stack covers:

| Layer | SLIs / Metrics |
| --- | --- |
| User / API | Availability, end-to-end p95/p99, error budget |
| SDK | Attempt counts, timeouts, throttling, client latency |
| DB | Operation latency, capacity, storage, replica health |
| Query model | Index usage, scanned/returned ratios, hot partitions |
| Backups | Last successful backup, retention, last restore drill date |
| Security | Auth failures, privileged changes, key/cert expiry |
| CDC | Source-to-visible lag, retries, DLQs, backlog |
| Cost | Requests, storage, egress, forecast/anomalies |
| Dependencies | IAM/KMS/DNS/endpoint/control-plane health |

A provider alert saying “database available” never tells you whether the app is returning **correct bookings**.

## 46. Actionable Alerting

Do not page on high CPU or consumed capacity if expected by design. Conversely, critical risks must alert **before users feel broad impact**:

~~~text
PAGE:
  SLO fast burn, write outage, imminent quorum/data risk.

TICKET:
  Index regression, approaching quota,
  growth above forecast.

RUNBOOK:
  Owner, impact, scope, evidence, mitigation, escalation.
~~~

Managed NoSQL alerts must clarify **when internal teams mitigate**, when to contact provider support, and what evidence to attach.

## 47. Runbook: Throttling After Traffic Surge

1. Identify affected operation, table/index/collection, region, and tenant.
2. Inspect throughput/capacity, item sizes, and partition skew.
3. Distinguish throttling from timeouts and network errors.
4. Review SDK retries/backoff and request deadlines.
5. Check whether capacity increases are fast and feasible.
6. Spot expensive indexes, queries, or hot partition keys.
7. Reduce batch concurrency, rate-limit hot tenants, or buffer non-critical writes safely.
8. Never relax business constraints just to boost throughput.
9. Record cost implications and quota headroom.
10. Verify SLO, backlog, and p99 recovery.

### When to Escalate?

When evidence shows traffic stays within published limits/contracts yet throttling persists anomalously—or provider telemetry contradicts client behavior—open a support case with request IDs, timestamps, region, and metrics.

## 48. Change Management and Infrastructure as Code

Managed services are configured via console, API, or IaC. Critical settings include:

- Public access / private endpoints.
- IAM users, roles, and policies.
- Encryption keys.
- Backup retention and PITR.
- Region/replica topology.
- Capacity modes and tiers.
- TTLs and indexes.
- Deletion protection.
- Audit and logging.

### Workflow

~~~text
Change proposal
   |
   v
Review security + reliability + cost
   |
   v
Plan / diff / staging test
   |
   v
Apply with controlled identity
   |
   v
Observe SLOs and alerts
   |
   v
Record change / rollback or follow-up
~~~

**IaC only makes changes reviewable and repeatable**; a flawed IaC commit can still disable backups or open a DB to the Internet. Pair IaC with policy-as-code, peer approvals, and drift detection tied to clear owners.

## 49. Internal Operational Contract Template

~~~yaml
service: "booking-managed-nosql"
environment: "production"
dataClassification: "sensitive customer data"
businessOwner: "booking"
technicalOwner: "data-platform"
providerSupportOwner: "cloud-platform"
managedProduct:
  family: "managed NoSQL"
  region: "approved-region"
  tier: "to-be-validated"
responsibilities:
  provider:
    - "underlying service operation per contract"
    - "managed engine maintenance within service scope"
  customer:
    - "schema and partition design"
    - "IAM, networking, application authorization"
    - "SLO monitoring and incident response"
    - "restore verification and data reconciliation"
security:
  workloadIdentity: "per-service least-privilege role"
  privateConnectivity: "required by policy"
  keyPolicy: "reviewed with security"
reliability:
  availabilitySlo: "team-defined"
  rpo: "team-defined"
  rto: "team-defined"
  backupRetention: "team-defined"
  failoverDrill: "scheduled"
capacity:
  loadProfile: "peak, burst, background"
  quotaAlerts: true
operations:
  runbooks:
    - "db outage"
    - "throttling"
    - "restore"
    - "region failover"
  escalationPath: "internal oncall then provider support"
exit:
  exportFormat: "to-be-tested"
  migrationRunbook: "required"
~~~

**This is an illustrative template**, not YAML understood natively by any managed provider. Replace `team-defined` and `to-be-validated` fields with formally approved decisions before adopting it as an operational contract.

## 50. Administrative Privilege Separation and Duties

An operator reading metrics does not need permission to:

- Delete clusters.
- Disable backups.
- Rotate or revoke KMS keys.
- Enable public endpoints.
- Export all records.

### Role Model

| Role | Responsibilities | Boundaries |
| --- | --- | --- |
| Observer | View dashboards/configs | No mutations |
| Application deployer | Deploy apps and approved configs | Cannot delete data |
| DB operator | Scale, restore with approval | Cannot alter security permissions |
| Security admin | IAM, keys, audits | Cannot arbitrarily edit business records |
| Break-glass | Emergency privileged actions | Separate audit, approval, and rotation |

**Audit trails should distinguish provider actions, customer operators, and service identities** wherever supported. Never share one root account across automation, developer laptops, and incident response.

## 51. Vendor Lock-In Risks

Sources of coupling:

1. Proprietary query/transaction APIs.
2. Provider SDK-specific exceptions and retry models.
3. Partition/index semantics.
4. IAM/role and encryption key models.
5. CDC formats and resume tokens.
6. Backup/export formats.
7. Managed network integrations.
8. Observability, quota, and billing APIs.
9. Cross-region replication behavior.
10. Contracts, egress fees, and pricing models.

Lock-in is not inherently bad: managed capabilities often deliver major value. What matters is **quantifying and managing switching costs**, never promising you can swap databases by editing one connection string.

## 52. Portable Architecture: Decouple Domain Logic from SDKs

~~~text
BookingService
      |
      v
BookingRepository (domain interface)
      |
      +--> ManagedProviderAAdapter
      |
      +--> FutureMigrationAdapter
~~~

A clean interface hides API syntax without erasing underlying semantic differences:

- Transaction scopes.
- Conditional-write guarantees.
- Consistency levels.
- Query and index capabilities.
- Pagination and ordering semantics.
- Error and retry models.

### Java Interface Example

~~~java
public interface BookingRepository {
    /**
     * Creates a booking only if the inventory condition
     * still holds. Implementations must preserve this
     * domain invariant, not just issue an unconditional put.
     */
    ReserveResult reserve(ReserveCommand command);
}

record ReserveCommand(
        String reservationId,
        String listingId,
        String idempotencyKey) {}

record ReserveResult(
        boolean committed,
        String status) {}
~~~

This interface is **not an implementation** and does not express every transaction model. It establishes a domain invariant that every adapter must prove through contract tests.

## 53. Exit Strategy: Test Before a Crisis Hits

At minimum, a provider exit plan must answer:

- How is the full dataset exported?
- Can we export a consistent cut?
- Can snapshot + CDC minimize downtime?
- Who holds export permissions and pays egress costs?
- Do export formats preserve indexes, timestamps, versions, and TTLs?
- Does the target DB match transaction and consistency semantics?
- How are mutations occurring during migration caught up?
- Are rollback, cutover, and reconciliation ready?
- Will legacy backups, credentials, and logs be purged per policy?
- How long does the full export take at production scale?

Do not wait for a contract dispute or quota squeeze to discover export throughput is too slow to leave.

## 54. Two-Phase Migration: Snapshot Then CDC

~~~text
Old managed NoSQL (authority)
       |
       +---- Snapshot at known watermark --> New target
       |
       +---- CDC changes after watermark --> New target
                                                |
                                           Validate/reconcile
                                                |
                                           Controlled cutover
~~~

Design considerations:

- Source snapshot boundary and CDC resume position.
- Duplicate and out-of-order events.
- Idempotent apply logic.
- Version/sequence guards.
- TTL expirations, deletes, and tombstones.
- Target index rebuilds.
- Whether bidirectional writes are needed and how split-brain is prevented.
- Verifying row/key counts, business identities, and checksums.

**“Equal copied record counts” does not prove state equivalence** if one record was duplicated and another dropped.

## 55. Data Contracts: Portability Is More Than JSON Export

A JSON document:

~~~json
{
  "reservationId": "R42",
  "amountMinor": 125000,
  "currency": "VND",
  "expiresAt": "2026-12-31T23:59:59Z",
  "version": 12
}
~~~

When migrating databases, preserve:

- Exact integer precision and currency minor units.
- Timestamps and timezones.
- Null vs. missing fields.
- Uniqueness and conditional-write semantics.
- Sorting and collation.
- TTL/expiration semantics.
- Change capture and ordering.
- Idempotency and business keys.

Even when JSON serializes identically, **query semantics and concurrency correctness** can still diverge.

## 56. Evaluating Providers with RACI

**RACI** assigns:

- **R (Responsible):** executes the task.
- **A (Accountable):** holds ultimate ownership for the outcome.
- **C (Consulted):** provides input.
- **I (Informed):** kept updated.

Internal example (not a substitute for legal contracts):

| Activity | Platform Team | App Team | Security | Provider |
| --- | --- | --- | --- | --- |
| Choose partition keys | C | A/R | I | C |
| Set IAM policies | R | C | A | I/C |
| Patch cluster per managed tier | C/I | I | I | R per contract |
| Define app SLOs | C | A/R | C | I |
| Enable backup/PITR | R | A/C | C | C/R per service |
| Run restore drills | R | A/C | C | C |
| Investigate provider outage | R | A/C for app impact | I | R for provider side |
| Data residency review | C | A/C | R | C |

No single RACI matrix fits every organization. What matters is **never leaving an essential duty ownerless** because both sides assumed the other handled it.

## 57. Supplier Due Diligence Before Selecting a Service

Evaluation checklist:

1. Database API and feature compatibility.
2. Consistency, transaction, and conditional-write guarantees.
3. Regional/AZ topology and failover contracts.
4. SLAs and every exclusion or prerequisite.
5. Backup/PITR capabilities and real restore throughput.
6. Data residency, compliance, subprocessors, and support access.
7. IAM, private networking, TLS, and CMK support.
8. Metrics/audit log coverage and export options.
9. Capacity limits, hot-partition rules, and autoscaling lag.
10. Quota increase processes and lead times.
11. Change and maintenance notice policies.
12. Support tiers, severity levels, and escalation paths.
13. Billing, egress, backup, network, and monitoring fees.
14. Export and migration options.
15. Long-term product lifecycle and deprecation policies.
16. Testability and fault-injection rules.

Replace every vague claim of “vendor supported” with **“supported on which tier/region, configured how, and verified by what test?”**

## 58. Proof of Concept Must Test the Real Product

A minimal managed NoSQL PoC:

~~~text
Representative data model
        |
        v
Production-like dataset
        |
        v
Application SDK + IAM + private networking
        |
        v
Read/write/scan peak test
        |
        v
Replica failure / restore / key rotation
        |
        v
SLO, cost and responsibility evaluation
~~~

### Scenarios to Include

- Peak/burst load with realistic key skew.
- Indexed query performance.
- Concurrent conditional writes.
- SDK timeouts and retries.
- Throttling and autoscaling response lag.
- Backup and PITR restores.
- Maintenance/failover behavior (within allowed test scope).
- CDC lag and replay.
- IAM deny tests and network isolation.
- Cost projection and observability.

Never inject destructive faults in production without formal approval and safety controls. Provider-managed fault testing may also be governed by service terms.

## 59. Comparing Self-Managed vs. Managed Options

### Scenario

A team of three engineers runs a Cassandra cluster, handling repairs, node replacements, backups, disk saturation, and upgrades. A managed offering could offload portions of that work.

### Tradeoff Table

| Criterion | Self-Managed | Managed |
| --- | --- | --- |
| Storage engine control | Broad | Restricted by tier |
| OS/engine patching team | Internal | Provider within scope |
| Custom tuning flexibility | High | Potentially narrower |
| Repair/rebalance effort | Internal | Potentially provider-managed |
| Query model correctness | App team | Still app team |
| Audit / IAM | Internally configured | Provider primitives, app config |
| Backup restore testing | Internal | Still must test |
| Operating cost | Labor + infra | Service fees + remaining labor |
| Switching providers | Migration work | Potentially harder due to APIs |

**Decisions cannot rest solely on “managed has fewer knobs.”** Weigh features, SLOs, staffing, costs, data semantics, and operational control.

## 60. Case Study: Healthy Provider, Application Loses Logical Integrity

### Context

The Booking API receives the same booking request twice after a timeout. On each attempt, the app generates a fresh `reservationId`. The managed database accepts both writes because their keys differ.

### Outcome

~~~text
Request intent: book one night once
First write:  R100 committed
Response:     lost
Retry write:  R101 committed
Outcome:      duplicate booking
~~~

### Responsibility Analysis

The provider executed valid API writes as instructed. The application owns **stable idempotency keys**, conditional uniqueness, and reconciliation. (If an engine bug violated a documented atomicity guarantee, that becomes a provider issue requiring evidence and support.)

### Lesson

**Managed availability never replaces proper business transaction design.**

## 61. Case Study: Backups Exist, Yet Restore Misses Target Time

### Context

The team enables daily backups and trusts that “managed backups keep us safe.” Following an accidental deletion, they must restore 2 TiB, rebuild indexes, and replay CDC.

### Illustrative Outcome

~~~text
Provider restore job: 2 hours
Index rebuild:         1 hour
CDC catch-up:          45 minutes
Validation/cutover:    30 minutes
Total:                 4 hours 15 minutes
Business RTO target:   1 hour
~~~

### Analysis

Backups functioned strictly per contract, yet **application RTO failed** because recovery was never rehearsed or optimized. Separate hot/critical data tiers, revisit snapshot strategies, size recovery resources, and align runbooks with business targets.

## 62. Case Study: Disabled CMK

### Context

The security team manages the customer-managed encryption key. A policy update accidentally disables the key or revokes the database service's KMS access.

### Potential Impact

Depending on the product and key-caching behavior, reads, writes, backups, or restores begin failing. The provider generally cannot re-enable a customer's key unilaterally.

### Lesson

Key rotation and revocation are direct **dependencies of database availability and recoverability**. Require clear key owners, change controls, safe policy rollbacks, and test drills.

## 63. Case Study: Costs Spike from Query Scans

A release turns a targeted read into a scan-and-filter query, multiplying physical records read by thousands of times. The managed DB keeps serving responses cleanly, yet latency and consumed capacity/costs surge.

### Response Steps

1. Diff query fingerprints before vs. after release.
2. Measure scanned vs. returned ratios and consumed capacity.
3. Inspect index and key design.
4. Roll back the release if needed.
5. Configure budget and quota alerts.
6. Gate query cost regressions in CI and performance staging.

**Cost optimization is application engineering work**, not merely procurement.

## 64. Fault-Injection Matrix

| Test | Simulated Fault | What Must Be Proven |
| --- | --- | --- |
| F1 | SDK timeout after write commit | Retries create no duplicate side effects |
| F2 | IAM permission denied | App does not silently escalate privileges |
| F3 | Expired secret | Clean credential refresh and alerts |
| F4 | Private endpoint / DNS failure | Fail closed, accurate network triage |
| F5 | Peak throttling | Backoff, rate limiting, and SLO behavior |
| F6 | Hot partition | Per-key visibility and data-model mitigation |
| F7 | Control-plane scale API unavailable | Headroom and degraded-mode plan |
| F8 | Managed DB endpoint unavailable | Escalation and app resilience |
| F9 | Restore from PITR point | RPO/RTO, keys/roles, consistency |
| F10 | CDC consumer paused | Freshness and backlog alerts |
| F11 | Provider maintenance / failover simulation | Connections, retries, SLIs behave safely |
| F12 | Region failover drill | Data positions, routing, conflict safety |
| F13 | CMK unavailable (in test env) | Key dependency handling and runbook |
| F14 | Backup deletion attempt | IAM deny and deletion protection |
| F15 | Query scan regression | Cost and performance detection |
| F16 | Export / exit rehearsal | Data portability and export throughput |

**Every fault test must specify environment, authorization, and rollback controls.** Never use real production data in destructive experiments without approved safeguards.

## 65. Practice Exercises

### Exercise 1 — Shared Responsibility Matrix

For a Booking API using managed NoSQL, map 15 operational duties and assign provider vs. customer across **operate, configure, and assure**.

**Hint:** backups may be operated by the provider while configured and restore-tested by the customer.

### Exercise 2 — Managed Is Not “Zero Ops”

List five ongoing tasks owned by the application team even when the provider patches the database automatically.

**Hint:** indexes, partition keys, IAM, SLOs, business invariants.

### Exercise 3 — Control Plane

The data plane is running while the control-plane scaling API fails ahead of a traffic peak. Why can this still cause an incident? Propose mitigations.

### Exercise 4 — SLAs

Calculate allowed downtime for 99.9% and 99.99% over 30 days. Why doesn't that bound real application downtime?

**Hint:** 43.2 and 4.32 minutes; end-to-end dependency chains.

### Exercise 5 — Availability vs. Durability

A database boasts high availability, yet the application accidentally deletes a collection. Why are backups/PITR still essential?

### Exercise 6 — RPO/RTO

The provider restore job takes 22 minutes, while detection, decision, validation, and cutover add 26 minutes. What is the actual RTO from detection?

**Hint:** 48 minutes.

### Exercise 7 — PITR

You restore data to 10:00, yet valid writes arrived between 10:00 and 10:15. Design a reconciliation workflow instead of blindly replacing the live production database.

### Exercise 8 — Backups and Keys

Backups are encrypted with a disabled customer-managed key. Who restores key access, and what must be checked before restoring?

### Exercise 9 — Multi-Region

Provider cross-region replication does not guarantee RPO=0. Explain asynchronous replication lag and failover implications.

### Exercise 10 — IAM

The Booking API uses a role allowed to delete all tables. Design a least-privilege role scoped to exact actions and resources.

### Exercise 11 — Tenant Isolation

The service DB role can read the entire bookings table. Could User U1 read User U2's booking? Specify the mandatory authorization layer.

### Exercise 12 — Networking

The database has a strong password, yet its public endpoint is open to `0.0.0.0/0`. Design a plan to reduce network exposure.

### Exercise 13 — Encryption

Distinguish at-rest, in-transit, CMK, and application-level encryption. When does CMK increase customer operational burden?

### Exercise 14 — Data Residency

The primary region sits inside the required country. Name four other paths through which data or metadata might leave the jurisdiction.

### Exercise 15 — Hot Partitions

One tenant generates 80% of writes against a single partition key. Why won't aggregate autoscaling solve it alone? Propose a data-model fix.

### Exercise 16 — Throttling

The managed DB returns throttling responses. Design bounded exponential backoff, idempotency, and rate limiting.

### Exercise 17 — Java SDK

Replace static access keys with a workload IAM role and SDK credentials provider. Which trust boundaries must you verify?

### Exercise 18 — Unknown Outcomes

The database committed a booking, yet the response dropped. Why shouldn't a timeout let retries mint a new booking ID?

### Exercise 19 — Version Compatibility

A managed service implements only a subset of the MongoDB protocol. Design a feature-usage matrix and pre-migration tests.

### Exercise 20 — Maintenance

The provider announces an upgrade during a peak holiday week. What driver, failover, retry, and contractual checks must the app team run?

### Exercise 21 — Observability

Trace the monitoring path from API latency to SDK retries, provider throttling, database storage, and CDC lag.

### Exercise 22 — Support Cases

The provider asks for evidence. Choose useful fields to share without leaking tokens or PII.

### Exercise 23 — Root-Cause Ownership

Latency spikes because an application script dropped an index, with no provider outage. Who owns the fix, and what evidence proves it?

### Exercise 24 — Backup Restore Drill

Design a PITR test for 1 TiB of data involving index rebuilds and CDC catch-up. Define pass/fail criteria using RPO/RTO.

### Exercise 25 — Cost

A new query scans 100,000 records to return 20. Identify the cost drivers and the query/index metrics to measure.

### Exercise 26 — Quotas

A soft limit needs provider approval taking 5 days, while traffic will cross the limit in 3 days. Design headroom and escalation steps.

### Exercise 27 — IaC

Design a review policy blocking database changes that open public endpoints or disable backups. Which automated controls should enforce it?

### Exercise 28 — RACI

Build a RACI matrix covering patching, backups/PITR, IAM, app SLOs, incident triage, and provider escalation.

### Exercise 29 — Vendor Lock-In

Name five dependencies beyond query syntax encountered when migrating off a managed NoSQL service.

### Exercise 30 — Domain Adapters

`BookingRepository.reserve` hides SDK calls, yet does not inherently guarantee atomic conditional writes. Write the required contract tests.

### Exercise 31 — Exports

Design an exit rehearsal for a large dataset covering snapshot watermarks, CDC catch-up, reconciliation, and network egress.

### Exercise 32 — Search Freshness

The managed source DB is healthy, yet search indexing lags 30 minutes behind. Who owns the user-facing freshness SLO?

### Exercise 33 — CMK Case Study

The security team disables a CMK while the database is live. Design role ownership and recovery along the trust boundary.

### Exercise 34 — Self-Managed vs. Managed

Compare TCO across both options for identical SLOs, covering compute/storage, on-call, repairs, backups, support, networking, and migration costs.

### Exercise 35 — Managed PoC

Outline a PoC covering peak load, hot keys, index regressions, SDK retries, IAM denials, backup restores, provider maintenance, and cost tracking.

### Exercise 36 — Data-Plane Outage

The Java application suffers widespread timeouts. Build a checklist distinguishing network/IAM/client bugs from a provider outage.

### Exercise 37 — Failure Modes

An AZ goes down, yet replica placement preserves quorum. Why must you still monitor p99, cache warm-up, failovers, and remaining capacity?

### Exercise 38 — Security Incident

A CDC worker's credential leaks. List steps to revoke/rotate, audit, and tighten permissions in the managed service.

### Exercise 39 — Combined Failure

The control plane goes down while disk usage climbs and one node drops. Propose immediate customer-side actions alongside questions for the provider.

### Exercise 40 — Capstone Design

A rental platform runs a Java Booking API on managed NoSQL, managed Redis cache, CDC, and managed search. Produce a production design covering:

1. Operate/configure/assure matrix and RACI.
2. User-facing SLIs/SLOs and provider SLA assumptions.
3. Consistency/idempotency rules preventing double-booking.
4. IAM, private networking, TLS, encryption, and key ownership.
5. Backups/PITR, RPO/RTO, and restore drills.
6. Multi-AZ/region failover and data reconciliation.
7. Quotas, autoscaling, hot partitions, and cost controls.
8. Metrics, alerts, runbooks, and provider escalation.
9. Feature-compatibility and maintenance testing.
10. Snapshot+CDC exit strategy with validation.

**Hint:** translate every statement of “the provider handles it” into a contractual clause, an owned configuration, or a repeatable test.

## 66. Managed NoSQL Adoption Checklist

1. Have exact product, tier, region, and applicable service limits been documented?
2. Is there a responsibility matrix covering operate, configure, and assure?
3. Are owners assigned for application SLOs and provider escalations?
4. Has the SLA been reviewed alongside exclusions, support workflows, and eligibility rules?
5. Are control-plane and data-plane dependencies clearly separated?
6. Have data models, partition keys, and indexes been benchmarked under real workloads?
7. Do transactions and conditional writes uphold business invariants?
8. Is there a plan for timeout unknown outcomes and idempotency?
9. Do IAM roles and service identities enforce least privilege?
10. Have private networking and TLS been verified against live configs?
11. Do encryption and key lifecycles have clear ownership?
12. Are data residency, retention, deletion, and backup regions verified?
13. Are backups/PITR enabled with retention matching RPO?
14. Have full restore tests run at realistic scale to measure end-to-end RTO?
15. Are cross-region replication, lag, failover, and conflicts understood?
16. Have consistency and quorum behavior been tested under failure scenarios?
17. Does capacity planning cover quotas, hot partitions, and autoscaling lag?
18. Do SDK retries enforce backoff, jitter, deadlines, and idempotency?
19. Are end-to-end request SLOs measured independently of provider dashboards?
20. Is CDC/source-to-visible freshness monitored?
21. Can provider request IDs be captured for incident triage?
22. Does on-call know when to mitigate internally vs. escalate to the provider?
23. Do runbooks exist for outages, throttling, restores, failovers, and IAM/KMS failures?
24. Have maintenance and version compatibility been tested?
25. Do IaC changes undergo peer review, guardrails, and drift detection?
26. Are billing alerts active for requests, storage, backups, egress, and streams?
27. Has vendor lock-in been quantified across APIs, consistency, and exports?
28. Has an exit rehearsal measured real data-export throughput?
29. Are tenant isolation and business correctness tested independently?
30. Is the responsibility matrix scheduled for review whenever tiers or providers change?

## 67. Summary

1. **Managed NoSQL reduces operational toil without removing product accountability.** The provider runs infrastructure per contract; the customer still owns data, access control, workloads, and user outcomes.
2. **Shared responsibility is layered:** who *operates*, who *configures*, and who *assures*. Provider-executed backups still need customer-verified restores and RTO drills.
3. **Control plane and data plane are distinct dependencies.** An app can serve traffic cleanly while unable to scale, or the control plane can work while user queries fail.
4. **Provider SLAs do not equal end-to-end SLOs.** Measure at the application boundary and understand SLA exclusions and support paths.
5. **Availability, durability, consistency, freshness, and recoverability are separate guarantees.** Replication never replaces backups, and provider uptime never stops logical duplicates.
6. **IAM, networking, TLS, encryption, data classification, and residency demand explicit configuration.** Feature availability never proves security compliance.
7. **Data modeling, key distribution, queries, and idempotency stay with the customer.** Throttling and hot partitions still happen even while the service honors its contract.
8. **Backups/PITR, RPO/RTO, and region failovers require drills.** A provider reporting “restore complete” does not mean the application is recovered and reconciled.
9. **Managed systems still need telemetry, alerts, runbooks, change control, and incident commanders.** Internal teams must gather evidence to partner effectively with support.
10. **Costs, quotas, maintenance, compatibility, and lock-in are architectural concerns**, not afterthoughts handled post-launch.
11. **Evaluate providers through PoCs, fault tests, and responsibility matrices**, not marketing comparison tables.
12. **Early exit planning** protects data control, switching costs, and architectural leverage.

**Practical rule:** before moving a NoSQL cluster onto a managed service, stop asking only **“what does the provider handle?”** Ask **“who blocks bad business writes?”, “who authorizes a region failover?”, “who recovers logical data loss?”, “who proves user SLOs?”, “who leads first response during provider trouble?”, and “if we must leave, who can extract our data safely?”** Only when every answer carries an owner, configuration, proof, and runbook are responsibility boundaries clear enough for reliable managed NoSQL operations.
