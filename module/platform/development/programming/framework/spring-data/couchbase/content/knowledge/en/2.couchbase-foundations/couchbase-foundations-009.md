# Characteristics of Self-Managed Couchbase Server vs. Couchbase Capella

> **Chapter:** Couchbase Foundations  
> **Module:** `SPRING_DATA_COUCHBASE` — building the Couchbase access layer in Spring Data with document mapping, repositories, `CouchbaseTemplate`, and SQL++; designing buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to meet performance, consistency, and operational goals.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **self-managed Couchbase Server** from **Couchbase Capella** (*managed database service*) in terms of control and operational responsibilities.
2. Understand what stays **identical at the data layer**: documents, buckets/scopes/collections, KV, SQL++, GSIs, CAS, TTL, and transactions.
3. Select a deployment model based on infrastructure control, security, data residency, geographic region, SLOs, staffing, and total cost of ownership.
4. Design **Spring Boot / Spring Data Couchbase** connectivity for both environments, especially TLS, DNS, database permissions, and secret management.
5. Separate provider responsibilities from application-team responsibilities across backup/restore, scaling, failover, observability, and query tuning.
6. Plan a migration from self-managed to Capella without mistaking **data migration** for **changing a connection string**.
7. Recognize version, cloud/region, and service-tier dependencies rather than assuming every feature works identically in every environment.

## 2. Two Deployment Models Serving the Same Data Needs

Couchbase Server is a document database featuring **key-value (KV)** access and JSON querying with **SQL++**. Java applications can use the Couchbase Java SDK or Spring Data Couchbase to persist entities, run queries, perform CAS updates, and manage TTLs.

Two common operational choices:

- **Self-managed Couchbase Server:** the organization deploys and operates Couchbase Server on its own or rented infrastructure—such as bare-metal servers, VMs, or Kubernetes. The organization holds primary responsibility for node setup, network security, upgrades, monitoring, capacity, and recovery procedures.
- **Couchbase Capella:** a managed Couchbase database service in the cloud. The provider handles much of the infrastructure management and service operations; users configure database deployments, access, data organization, workloads, and service-supported policies.

These are **two responsibility and operational models**, not "one is SQL and the other is NoSQL." Both serve documents, KV, and SQL++ according to supported features and versions.

~~~mermaid
flowchart TD
    A["Spring Boot / Spring Data Couchbase App"]
    SDK["Couchbase Java SDK"]
    S["Self-managed Couchbase Server"]
    C["Couchbase Capella"]
    OPS["Operations team controls nodes, OS, network, upgrades"]
    MNG["Managed service handles infrastructure and many background tasks"]
    A --> SDK
    SDK --> S
    SDK --> C
    S --> OPS
    C --> MNG
~~~

**Core takeaway:** the application sees a largely similar data API, while **provisioning, connectivity, access control, and incident-response responsibilities** can differ significantly.

## 3. High-Level Comparison Table

| Aspect | Self-Managed Couchbase Server | Couchbase Capella |
|---|---|---|
| **Where it runs** | Chosen by the organization: on-premises or supported cloud/VM/container platforms | On cloud infrastructure across supported regions, providers, and service options |
| **OS / node management** | Active internal ops team handles most tasks | Provider manages underlying service infrastructure |
| **Cluster creation & scaling** | Manually design topology, provision nodes, place services, and rebalance | Via service console/API/workflows; automation level varies by deployment/tier |
| **DB upgrades & patching** | Organization plans, tests, and rolls out upgrades | Provider coordinates many tasks; team still checks compatibility and change windows |
| **Networking** | Manually configure DNS, firewalls, TLS, routing, private networks | Configure service-supported access methods such as allowlists/private connectivity |
| **Database RBAC** | Organization creates and manages roles/users | Team must still provision appropriate database privileges for apps |
| **Backup/restore** | Team sets up tooling, schedules, storage, and restore drills | Service-managed backup options per config/tier; customer selects policies and verifies restores |
| **Monitoring** | Combine Couchbase metrics with host/infra monitoring tools | Built-in dashboards/metrics and telemetry export depending on service |
| **OS / file system control** | High, per organizational infrastructure access | Typically no direct host/OS access on managed database nodes |
| **Cost structure** | Infrastructure, licenses/support, operations, headroom, backups | Service/cloud fees by configuration/consumption and related charges |
| **Best fit** | Deep control needed or strict custom infrastructure requirements | Desire to reduce day-to-day database infrastructure operations |

This table provides **directional guidance**, not a feature commitment or SLA. Specifics such as clouds, regions, private endpoints, node types, backup retention, or autoscaling must be verified against the exact version and service tier in use.

## 4. Which Data-Layer Concepts Stay the Same?

Regardless of deployment model, applications must still understand the **Couchbase document model**:

~~~text
Bucket: commerce
├── Scope: sales
│   ├── Collection: orders
│   │   └── Document ID: tenant::42::order::1001
│   └── Collection: payments
└── Scope: catalog
    └── Collection: products
~~~

Example JSON body of an order:

~~~json
{
  "tenantId": "42",
  "status": "PAID",
  "total": 1490000,
  "currency": "VND",
  "schemaVersion": 2,
  "createdAt": "2026-11-25T02:00:00Z"
}
~~~

Core principles continue to apply:

1. **KV by ID:** uses the Data Service path, typically requiring neither Query nor Index Service to read a document with a known key.
2. **SQL++ by JSON fields:** requires evaluating GSI indexes, query plans, and scan consistency.
3. **CAS:** provides optimistic concurrency control when updating a single document.
4. **TTL/expiry:** manages document lifetime; not automatically linked to a JSON `expiresAt` field.
5. **Transactions:** handle multiple documents as a single transactional unit under server/SDK preconditions.
6. **Reactive APIs:** change programming style and concurrent I/O handling, not storage semantics.
7. **Replicas/durability:** must be designed around RPO/RTO and business rules; never treated as absolute immunity to all failures.

**Moving to Capella does not magically give SQL++ perfect indexes or eliminate the need for CAS.** Data modeling and application logic remain the development team's responsibility.

## 5. Responsibility Boundaries: Managed Does Not Mean "Zero Ops"

The primary difference is **who owns** each layer.

| Task | Self-Managed: Ops Team | Capella: Provider / Service | Capella: App Team Still Owns |
|---|---|---|---|
| Provision hosts/nodes and replace hardware | Actively responsible | Largely managed by the service | Choosing appropriate sizing/capacity |
| Install Couchbase, patch OS, replace nodes | Actively plans/executes | Many steps handled by service | Tracking change schedules and testing compatibility |
| Bucket/scope/collection layout | Creates and assigns permissions | Provides tools/APIs | Designing schema, naming, and RBAC |
| SQL++ indexes and query plans | Creates and optimizes | Provides Query/Index Services | Creating GSIs, profiling queries, tuning `EXPLAIN` |
| App users and secrets | Provisions and rotates | Provides database user management | Least privilege, rotation, keeping secrets safe |
| Network security | Configures firewalls/TLS directly | Provides integrated network controls | Configuring allowed access, private routing, client TLS |
| Backup policies and restore tests | Builds full process | Provides built-in automation per tier | Choosing schedules/retention, testing restores, measuring RPO/RTO |
| Logging/incident response | Monitors both host and database | Maintains and surfaces service health | Client-side observability, retries, business metrics, escalation |
| Business data correctness | Belongs to application | Cannot infer domain invariants | Validation, CAS, transactions, idempotency |

How to read this table: on Capella, **many infrastructure tasks shift to the provider**, but ownership of data design, access security, query performance, and business logic **never disappears**.

### 5.1. Example: "Managed Yet Queries Are Still Slow"

An application executes:

~~~sql
SELECT META(o).id AS id, o.status, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "42"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

Without an index covering the filters and ordering, the query will be slow or lack an efficient execution plan. Capella manages the Index Service hosts, yet **the application designer must still create indexes** aligned with the workload:

~~~sql
CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    tenantId, status, createdAt DESC
);
~~~

Then inspect `EXPLAIN` and benchmark on realistic data. In self-managed clusters, the exact same process applies, except the ops team also manages Index node resources directly.

## 6. Self-Managed Deployment Architecture

A self-managed environment can span multiple Couchbase nodes with services placed according to workload needs:

~~~mermaid
flowchart LR
    APP["Spring Boot Application"]
    LB["DNS / application network"]
    N1["Node A<br/>Data Service"]
    N2["Node B<br/>Data + Index"]
    N3["Node C<br/>Query + Index"]
    OBS["Monitoring / Backup / Ops"]
    APP --> LB
    LB --> N1
    LB --> N2
    LB --> N3
    OBS --> N1
    OBS --> N2
    OBS --> N3
~~~

This diagram merely illustrates that services can be distributed across different nodes; **it is not a fixed production topology recommendation**. Availability of every service depends on resources, replicas, and failure domains.

### 6.1. Decisions the Operations Team Must Make

- **Infrastructure:** bare metal, VMs, or containers/Kubernetes on supported platforms.
- **OS, storage, and I/O:** adequate RAM, disk capacity, IOPS, networking, and supported filesystems.
- **Services per node:** Data, Query, Index, and any additional services matched to workload.
- **Replicas/failover:** data replica count, index replicas, graceful/hard failover runbooks.
- **Network/TLS:** DNS, certificates, firewalls, routing between SDK and all nodes.
- **Operations:** backups, restores, upgrades, rolling maintenance, rebalance, alerting.
- **Security:** database RBAC, service accounts, access auditing, secrets rotation.
- **SLOs:** monitoring KV p95/p99, Query/Index Services, and single-node-down performance.

### 6.2. Self-Managed Does Not Strictly Mean "On-Premises"

You can run self-managed Couchbase Server on cloud VMs or a supported Kubernetes platform. Even when a cloud provider manages underlying VMs, the organization still carries major responsibility for DB nodes/clusters and Couchbase configuration.

Running the **Couchbase Autonomous Operator** on Kubernetes automates many administrative tasks, yet it **is not the same as Capella**. You still operate Kubernetes, the Operator, storage, certificates, topology, and version upgrades.

### 6.3. Flexibility Comes with Operational Cost

Self-managed setups allow deeper control over hosts, topology, and private network integration, which is valuable for specialized constraints. In return, the team needs expertise to handle rebalances, disk pressure, node failures, index builds, backup validation, and upgrades.

**Never compare bare server bills directly against Capella pricing.** Engineering hours, downtime risk, on-call coverage, and maintaining DR environments are all part of TCO.

## 7. Couchbase Capella Service Architecture

Capella delivers Couchbase as a managed service. Applications connect to the **database deployment** endpoint using appropriate database users and network policies, then interact with buckets/scopes/collections via the standard Couchbase model.

~~~mermaid
flowchart TD
    APP["Spring Boot Application<br/>Cloud VPC / app platform"]
    DNS["DNS + TLS + network policy"]
    CP["Capella management plane<br/>Console / API"]
    DB["Capella database deployment"]
    DATA["Data Service / KV"]
    QUERY["Query Service / SQL++"]
    INDEX["Index Service / GSI"]
    APP --> DNS
    DNS --> DB
    CP --> DB
    DB --> DATA
    DB --> QUERY
    DB --> INDEX
~~~

In Capella, the provider manages many components of the database platform. You still need to:

- Select the cloud/region and database sizing/configuration per supported options.
- Configure allowed network access or private connectivity where available.
- Create database credentials with scoped privileges.
- Create buckets, scopes, collections, and indexes.
- Configure backup policies, retention, and restore tests.
- Monitor performance, alerts, capacity, and costs.
- Manage compatibility when upgrading versions or changing topology/service tiers.

### 7.1. Control Plane vs. Data Plane

The **control plane** is the console/API managing deployments, users/permissions, configurations, and lifecycle actions. The **data plane** is where client SDKs connect to run KV, SQL++, and data operations.

Never confuse a **Capella console login account** with the **database user** used by Spring Boot to connect. The two credential types are managed independently; production applications should use dedicated least-privilege database credentials rather than personal admin logins.

### 7.2. Environment-Dependent Service Configuration

Console labels, tier names, sizing/billing models, private endpoint options, backup capabilities, and automation scope vary over time across versions, clouds, and service tiers. When designing architecture, verify against **actual deployment capabilities** rather than assuming every feature is enabled by default.

## 8. Networking: The Most Common Source of Connection Bugs

### 8.1. A Connection String Is Not an HTTP URL

The Couchbase Java SDK uses its own Couchbase protocol connection strings. Common forms:

~~~text
couchbase://db.internal.example
couchbases://cb.example-managed.cloud.couchbase.com
~~~

These two hostnames are **examples, not live endpoints**. `couchbase://` indicates non-TLS by scheme; `couchbases://` enables TLS-secured connections. Both forms depend on environment capabilities/setup; in production, prefer TLS-encrypted connections with managed authentication.

Never change `couchbases://` to `https://` and try calling KV via `RestTemplate`—that is not the Couchbase Java SDK protocol.

### 8.2. Self-Managed: Every Node and Port Must Be Reachable

Applications can bootstrap from a **seed hostname**, after which the SDK discovers cluster topology and communicates with the relevant Data/Query nodes. If the app reaches the seed node but cannot reach other advertised nodes, requests will still time out.

Self-managed checklist:

1. DNS for the seed and all cluster nodes resolves properly from the app network.
2. Firewalls/security groups permit required Couchbase ports/services per TLS mode and topology.
3. Nodes advertise addresses reachable by clients, including across NAT or segmented networks.
4. Server certificates match hostnames and a CA trusted by the JVM/client.
5. Never open only the management UI port and assume SDK KV/SQL++ traffic will connect.

### 8.3. Capella: Controlling Access Sources and TLS

With Capella, clients connect to the database endpoint under the deployment's **network access policy**. Depending on configuration, this may involve allowed public IPs or private connectivity on supported clouds/tiers.

Verify:

- Whether the app's real egress IP is allowlisted when using public network access.
- Whether DNS resolves to addresses matching the active connectivity model.
- Whether outbound security groups/firewalls and routes allow traffic to required endpoints.
- Whether TLS trust chains and hostname verification are configured accurately.
- In cloud/Kubernetes setups, pods/nodes may exit via a NAT IP different from a developer's laptop.
- When using private networking, private routes/DNS and endpoints must align with cloud/region/project.

**Never disable certificate verification just to "make it connect."** On TLS errors, inspect the CA chain, hostname, JDK truststore, SDK version, and your specific deployment's connection instructions.

### 8.4. Dynamic IPs in Development

If a developer laptop changes IP addresses and Capella relies on IP allowlists, connections may work today and time out tomorrow. For production, use stable networking policies with tightly scoped access rather than opening access to `0.0.0.0/0` to avoid configuring networking properly.

## 9. Authentication and Authorization: Two Separate Layers

### 9.1. Platform Administration Rights

In self-managed clusters, administrators control clusters/servers via Couchbase and infrastructure tooling. In Capella, the console/API governs organizations, projects, or database deployments depending on the version.

**Capella administrative access** does not automatically grant SDK data access inside a bucket. Conversely, a database user with KV permissions cannot alter billing or control-plane network policies.

### 9.2. Database RBAC for Applications

Grant applications only the privileges they genuinely need:

| Functional Group | Privileges to Consider | Avoid Granting by Default |
|---|---|---|
| Read orders by ID | Read data access on the target collection | Cluster-wide admin role |
| Create/update orders | KV write access on the target collection | User/backup management rights |
| Run SQL++ queries | Query/read access on keyspaces/indexes per RBAC model | Index creation/deletion rights if only querying |
| Migrations / index setup | Required schema/index management privileges | Sharing the same account with runtime production APIs |
| Monitoring | Appropriate metrics/status read privileges | Database password with global write access |

Exact role/privilege names vary by Couchbase version and RBAC scope. Keep **runtime accounts**, **migration accounts**, and **operational accounts** separate.

### 9.3. Secrets Management Principles

- Store credentials in a secrets manager, vault, or protected environment variables; never commit them to Git.
- Never log passwords, connection secrets, or tokens in application logs.
- Plan credential rotation and test application reconnection during/after rotation.
- Enforce TLS and CA/hostname verification rather than bypassing authentication errors.
- Enforce **application-layer authorization** on tenant documents even when IDs include tenant prefixes.

## 10. Configuring Spring Boot for Both Environments

A major benefit is that **entities and repositories can remain unchanged** when switching deployments, provided versions and features are compatible. Typically only connection strings, secrets, bucket names, and network settings change.

Example `application.yml` using environment variables:

~~~yaml
spring:
  couchbase:
    connection-string: "${CB_CONNECTION_STRING}"
    username: "${CB_USERNAME}"
    password: "${CB_PASSWORD}"
  data:
    couchbase:
      bucket-name: "${CB_BUCKET}"
~~~

This illustrates common properties in modern Spring Boot; exact property keys and support vary by version. Never store real secrets in configuration files.

### 10.1. Self-Managed Environment

~~~text
CB_CONNECTION_STRING=couchbases://db.internal.example
CB_USERNAME=order-service
CB_PASSWORD=<provided by secret manager>
CB_BUCKET=commerce
~~~

When running local non-TLS Couchbase during development, `couchbase://localhost` is sometimes used. Never copy non-TLS lab settings into production when policy requires TLS.

### 10.2. Capella Environment

~~~text
CB_CONNECTION_STRING=couchbases://<hostname-from-Capella>
CB_USERNAME=order-service
CB_PASSWORD=<provided by secret manager>
CB_BUCKET=commerce
~~~

Always take the hostname from the **actual database connection details** rather than constructing it from organization/project names. Before connecting the app, configure network access and scoped database users, then verify TLS and DNS.

### 10.3. Java Entity Mapping Is Infrastructure-Agnostic

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String status;
    private Long total;

    // Constructors, getters/setters, or builders omitted.
}
~~~

Annotations define data mapping:

- `@Document` marks the document entity.
- `@Scope` and `@Collection` specify the keyspace.
- `@Id` maps the document ID.
- `@Version` connects to CAS optimistic locking per Spring Data version.

No annotation "knows" whether Couchbase Server runs on a VM or Capella. Selecting the environment happens through connection configuration rather than modifying the domain model.

### 10.4. Reusing Repositories Across Both Deployments

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByTenantIdAndStatus(
            String tenantId, String status);
}
~~~

~~~java
// KV access by ID.
OrderDocument order = orderRepository
        .findById("tenant::42::order::1001")
        .orElseThrow();

// Field query typically uses SQL++ and GSI.
List<OrderDocument> paidOrders =
        orderRepository.findByTenantIdAndStatus("42", "PAID");
~~~

Both environments require the `commerce.sales.orders` collection and matching SQL++ indexes. If Capella starts with a fresh empty database, swapping the connection string **does not automatically create documents, indexes, users, or permissions**.

### 10.5. `CouchbaseTemplate` and Reactive APIs

`CouchbaseTemplate` and `ReactiveCouchbaseRepository` rely on the exact same cluster connection and keyspace/service rules. Reactive APIs improve asynchronous pipeline composition, yet cannot reduce network latency if the database endpoint sits in a distant region.

When moving from local/self-managed to Capella, measure:

- Network RTT between application and database.
- Total round trips in workflows issuing multiple KV/SQL++ calls.
- SDK concurrency and connection reuse.
- Timeouts, write durability, scan consistency, and retry settings.
- Impact of cluster sizing and Query/Index Services.

**Never create a new cluster connection per HTTP request.** Rely on the Spring Boot/SDK lifecycle and reuse connections.

## 11. SQL++, Indexes, and Query Plans Across Both Environments

A SQL++ query serves the same purpose in both setups:

~~~sql
SELECT META(o).id AS id, o.status, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = $status;
~~~

It still requires an appropriate GSI:

~~~sql
CREATE INDEX ix_orders_tenant_status
ON `commerce`.`sales`.`orders`(
    tenantId, status
);
~~~

When a query is slow, separate three layers:

1. **Query/index design:** fields, predicates, covering indexes, Fetch/Sort.
2. **Resource capacity:** Query/Index Service CPU, RAM, disk I/O, network.
3. **Freshness and consistency:** asynchronous GSI updates; `request_plus` waiting on indexes.

### 11.1. Use `EXPLAIN` in Both Environments

~~~sql
EXPLAIN
SELECT META(o).id AS id, o.status, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "42"
  AND o.status = "PAID";
~~~

Inspect the chosen index, `IndexScan`, `Fetch`, `Filter`, and scan width. A SQL++ query running fast locally on dozens of documents does not prove it will perform well on millions of documents in production.

### 11.2. Self-Managed Offers Deeper System-Level Tuning

In self-managed clusters, teams can directly adjust topology, service placement, and node resources within product boundaries. On Capella, tuning typically happens through sizing/topology selections and service controls rather than direct OS access or arbitrary system config edits.

Common truth: **index design and query plans must still be tuned for the workload**. Managed hosting does not eliminate Query/Index execution costs.

### 11.3. Index Consistency Semantics Stay Unchanged

Completed KV writes do not mean GSIs immediately catch up. The three core strategies remain identical:

| Strategy | Effect | Notes |
|---|---|---|
| `not_bounded` | Query does not wait for indexes to reach a new mutation point | May miss very recent changes |
| `request_plus` | Query waits for indexes to catch up to mutations preceding request start | Can increase latency during backlogs |
| `consistentWith(MutationState)` | Waits for specific SDK mutations | Requires valid `MutationResult`/tokens |

Whether on Capella or self-managed, choose consistency from business SLAs. When you already know the ID, **KV `get`** is usually simpler than querying through an index.

## 12. CAS, TTL, Transactions, and Durability Remain Design Responsibilities

### 12.1. CAS: Detecting Lost Updates

Two requests read the same order and update its status concurrently. With `@Version`/CAS, the framework rejects writes built from stale reads. No managed service automatically knows that `PAID → CANCELLED` is a forbidden state transition.

To update safely:

- Validate allowed state transitions.
- Use optimistic locking/CAS where appropriate.
- Handle conflicts cleanly instead of retrying infinitely.
- Use deterministic IDs and idempotency for repeatable requests.

### 12.2. TTL: Data Lifecycles

Sessions can use short TTLs; orders require separate retention. `expiresAt` is an application JSON field if stored, whereas expiry metadata is managed by Couchbase.

Whether on Capella or self-managed:

- Configure expiry/`maxTTL` per bucket/collection where supported.
- Check whether updates preserve or reset TTL.
- Never treat TTL as a precision scheduler guaranteeing exact-time callbacks.
- Maintain explicit retention policies, backups, and data deletion workflows.

### 12.3. Transactions: Multi-Document Atomicity

Couchbase supports multi-document transactions under compatible versions and conditions. Transactions synchronize changes across Couchbase documents, yet **never automatically encompass** external payment APIs or message brokers.

Do not assume moving the database to Capella enables Spring `@Transactional` to coordinate every external side effect automatically. Verify transaction manager/SDK/version support and idempotency.

### 12.4. Durability: Confirming Writes at the Required Level

Synchronous durability options can include `MAJORITY`, `MAJORITY_AND_PERSIST_TO_ACTIVE`, and `PERSIST_TO_MAJORITY` where supported by bucket type and version. The right level depends on RPO, replicas, and fault tolerance.

A managed deployment reduces the work of maintaining replicas and nodes, **but never turns a KV write without durability into the strongest persistence guarantee**. Choose options based on business impact.

## 13. Scaling and High Availability

### 13.1. Self-Managed

The ops team actively plans:

- Adding/removing nodes and placing Data/Query/Index Services.
- Rebalancing vBuckets and indexes on topology changes.
- Data replicas, index replicas, and server groups/failure domains.
- Rolling upgrades and maintenance windows.
- Measuring latency/SLOs with one node down (**N-1 capacity**).

With full control comes full accountability when a node runs out of disk, loses network connectivity, or fails to rebalance.

### 13.2. Capella

Capella provides sizing controls and service-managed scaling/HA operations. **Autoscaling capabilities, service separation options, and failover policies vary by database type, tier, and region**, so inspect actual deployment capabilities.

When resizing or changing topology, still:

- Budget for cost and transition duration.
- Verify capacity across Data, Query, and Index Services.
- Monitor p95/p99 latency during and after scaling.
- Confirm replicas, index availability, and network connectivity.
- Load test critical workflows, especially hot keys, broad scans, and transactions.

Never equate "managed" with **zero downtime ever**. Applications still need proper timeouts/retries, idempotency, circuit breakers, or graceful degradation.

### 13.3. RPO/RTO and Failure Domains

Regardless of model, define:

| Term | Meaning | Example Requirement to Test |
|---|---|---|
| **RPO** | Maximum acceptable data loss | Zero loss of durably acknowledged orders in defined failure scenarios |
| **RTO** | Acceptable time to restore service | ID lookup API recovers within target after a single-node outage |
| **Availability SLO** | Success rate over a measurement window | KV reads and SQL++ measured separately |
| **Latency SLO** | Target latency for operations | p95/p99 for `findById`, `save`, and queries |
| **Failure domain** | Independent fault boundary | Host, rack, zone, or region per architecture |

Providers may publish service/tier SLAs. A vendor SLA **does not replace your application SLO**, and its terms must be read carefully before promising uptime to end users.

## 14. Backup, Restore, and Disaster Recovery

### 14.1. Self-Managed: Full Ownership Required

A complete backup strategy includes:

1. Selecting Couchbase-supported backup tools/methods.
2. Defining schedules and retention per data policy.
3. Securing backups against loss or unauthorized access.
4. Documenting schemas, collections, GSIs, RBAC, secrets, and configs needed for rebuild.
5. Testing restores in an isolated environment.
6. Measuring real RPO/RTO instead of merely trusting "backup completed" logs.

To recover from major outages, know how to redirect application traffic, re-establish connections, and validate data integrity.

### 14.2. Capella: Leveraging Service-Supported Backups

Capella offers backup/restore features depending on service type and configuration. Even when the service automates execution, the application team must verify:

- Which data is backed up and at what frequency.
- Retention windows, storage regions, and associated costs.
- Point-in-time restore availability and tier limits if offered.
- Realistic restore duration for your dataset size.
- What must be reconfigured in apps after a restore: connection strings, users/permissions, indexes, secrets, DNS, and networking.

**Never assume backups with your exact retention policy are enabled by default**; verify deployment settings and run restore drills.

### 14.3. XDCR and DR

For cross-cluster or cross-region replication, Couchbase provides **XDCR (Cross Datacenter Replication)** in supported setups. XDCR is typically asynchronous; it does not provide cross-region transactions and does not replace backups for recovering from accidental deletions.

XDCR/DR capabilities and workflows differ between Capella and self-managed setups. A complete DR plan covers data plus **applications, secrets, DNS, network access, consistency verification, and cross-region failover coordination**.

## 15. Operational Observability and Troubleshooting

A managed system may provide built-in dashboards yet cannot infer business bugs from server metrics alone. A self-managed setup can expose deeper host metrics yet requires integrating multiple monitoring tools.

### 15.1. Metrics to Monitor in Both Models

| Group | Typical Metrics | Goal |
|---|---|---|
| **KV** | p50/p95/p99 latency, timeouts, retries, ambiguous outcomes | Ensure stable ID-based APIs |
| **SQL++** | Query latency, concurrency, timeouts, Query Service CPU | Spot resource-heavy queries |
| **GSI** | Index availability, index lag/backlog, scan/Fetch counts | Separate stale indexes from bad query plans |
| **Data** | Memory, disk, network, active/replica health | Anticipate capacity exhaustion |
| **Change events** | Scaling, rebalance, failover, version changes | Correlate infra events with latency/errors |
| **Security** | Auth failures, permission errors, secret rotations | Catch misconfigured roles and access risks |
| **Business** | Duplicate orders, CAS conflicts, payment anomalies | Measure true end-to-end correctness |

Exact metric names and export channels depend on Server/Capella/SDK/versions. Verify metric definitions and sources before wiring alerts.

### 15.2. Connection Diagnostic Matrix

| Symptom | Self-Managed Checks | Capella Checks |
|---|---|---|
| Cannot bootstrap | Seed nodes, DNS, ports, cluster health | Exact endpoint, network access, TLS, database status |
| TLS handshake error | CA/truststore, hostname, cert rotation | Trust chain, JDK, hostname, SDK TLS config |
| SDK ping succeeds, KV times out | Published node addresses, Data Service, vBuckets/rebalance | Network route to data plane, allowed endpoints, cluster health |
| Queries fail to run | Query nodes/indexes/roles, keyspace, plan | Database privileges, GSI status, Query/Index availability |
| Queries are slow | Node CPU/I/O for Query/Index, `EXPLAIN` | Tier sizing/resources, `EXPLAIN`, index lag |
| Auth errors after credential change | RBAC, secret cache/restart, username | Database user/role, secret rotation, deployment state |

**Never raise timeouts indefinitely to mask TLS, permission, or routing problems.** Timeouts are symptoms; classify whether the root cause lies in networking, topology, indexes, resources, or logic.

## 16. Performance and Latency When the App Is Far from the Database

An often-overlooked factor is **geographic placement and network latency**.

Example:

~~~text
Application: Region A
Database: Region B
Each HTTP request performs:
  1. get(order)
  2. get(customer)
  3. query(items)
  4. replace(order)
~~~

If each step makes a cross-region round trip, total latency climbs regardless of database power. This affects both self-managed Server and Capella equally.

Mitigations:

1. Co-locate applications in the same region as the database when data policies permit.
2. Eliminate unnecessary sequential calls; co-locate naturally coupled data within documents.
3. Use standard SDK connection pooling and singleton lifecycle.
4. Build effective indexes and avoid large Fetches/Sorts.
5. Pick scan consistency per SLA instead of applying `request_plus` everywhere.
6. Use reactive/async when I/O concurrency helps, without expecting it to shrink single-round-trip latency.
7. Consider cross-region reads/DR only with an explicit consistency design.

**A bigger managed deployment will not fix an app issuing dozens of unnecessary sequential round trips.**

## 17. Cost: Comparing TCO Instead of Just Machine Prices

### 17.1. Self-Managed Cost Components

- Servers/VMs, disks, storage I/O, networking, and hosting/rack space.
- Licenses or commercial support per edition/contract.
- Engineering time for Couchbase admin, monitoring, security, and upgrades.
- Backup storage, restore testing, staging, and DR environments.
- Downtime cost, incident response, and on-call overhead.
- Standby capacity to keep meeting SLOs during single-node failures.

### 17.2. Capella Cost Components

- Database service tier/configuration, capacity, and uptime hours.
- Backups/retention, data transfer/egress, and private networking if billed separately.
- Additional enabled services or contractual features.
- Application/DBA engineering for schema, index, query, and security optimization.
- Application-level testing, migration, monitoring, and DR coordination.

Pricing and billing units vary by time, cloud, region, and tier; this lesson **does not include fixed price tables** as they quickly become inaccurate in practice.

### 17.3. Practical Estimation Approach

Instead of asking "Is Capella or self-managed cheaper?", build a baseline:

| Variable | Data to Gather |
|---|---|
| Workload | KV ops/s, queries/s, peak traffic, tenant count |
| Data | Current footprint, growth rate, index count, TTL/retention |
| Latency | p95/p99 SLOs for KV and SQL++ |
| HA/DR | Replicas, RPO/RTO, backup frequency, regions |
| People | DBA/SRE hours, on-call rotation, support expectations |
| Network | Traffic volume, cloud egress, private access |
| Migration | Parallel-run duration, testing/cutover effort |

Then run **representative load tests** on the target deployment rather than guessing solely from CPU/RAM specs.

## 18. Which Model Fits a Spring Data Couchbase Project?

These criteria help guide the decision:

| Question | Favors Self-Managed When... | Favors Capella When... |
|---|---|---|
| Specialized host/network requirements? | Deep OS, hardware, or topology control is needed | Managed-service access patterns satisfy requirements |
| In-house DB expertise? | Dedicated SRE/DBA team with strong HA/DR practices | Want to minimize database infrastructure toil |
| Strict data-residency environment? | Mandatory on-prem or managed cloud disallowed | Supported cloud and region meet compliance/policy |
| Speed to launch? | Mature internal automation/clusters already exist | Want rapid provisioning via a managed service |
| Changing load and sizing? | Prefer direct hands-on topology tuning | Prefer service-assisted scaling and configuration |
| Overall cost? | Measured TCO including labor/HA/backups is lower | Measured TCO and reduced operational risk win |
| Compliance ownership? | Must control low-level infrastructure layers directly | Shared responsibility model passes internal review |

Neither option is **universally better**. Both can even coexist within one organization—such as self-managed test clusters and Capella in production—provided version, configuration, and parity are tracked to prevent "works in dev, breaks in prod."

### 18.1. Example Scenarios

**Scenario A — small product team:** A Java team needs an order API with limited DB on-call capacity, approved cloud usage, and service budget. Capella can be a strong fit, after checking backup setup, networking, regions, and pricing.

**Scenario B — enterprise with private data centers:** Data must remain in tightly controlled on-prem networks with an established DBA team and maintenance standards. Self-managed Couchbase Server likely fits better.

**Scenario C — Kubernetes-centric organization:** A standard Kubernetes platform and SRE team already exist and want service-placement control. Self-managed Couchbase Server with the Operator is viable, accounting for Kubernetes and database ops costs.

**Scenario D — multi-region and DR:** Both options require verifying real replication/DR behavior against topology; never rely on marketing claims like "multi-cloud" or "replicas" alone.

## 19. Migration Plan from Self-Managed to Capella

Switching deployments is not a one-line config swap. It is an environment migration project spanning data, security, networking, and consistency.

### 19.1. Phase 1 — Compatibility Assessment

Build a verified inventory:

- Source Couchbase Server version and exact features supported by the target deployment.
- Java SDK, Spring Data Couchbase, Spring Boot, and JDK versions.
- Buckets/scopes/collections, naming, JSON schemas, document types, TTL/`maxTTL`.
- SQL++ indexes, query plans, `META()` usage, query parameterization, transactions.
- RBAC, users, network policies, TLS, certificates/truststores.
- Data footprint, document count, mutation rate, peak traffic.
- Backup/restore, DR, RPO/RTO, and downtime constraints.

Never assume every edition/version has identical capabilities. If the app depends on custom server settings, verify whether Capella exposes equivalent options.

### 19.2. Phase 2 — Preparing the Target Deployment

1. Select cloud/region meeting data residency and network requirements.
2. Provision the database deployment; configure network access and TLS.
3. Create least-privilege database users/roles.
4. Create buckets, scopes, collections, and appropriate expiry policies.
5. Create required GSIs and wait until indexes are active.
6. Enable/configure backups and retention if supported; prepare a restore plan.
7. Run SDK smoke tests (`get`/`insert`/SQL++) against test data.

### 19.3. Phase 3 — Migrating Data

Choose the migration method based on source/target characteristics, supported tools, downtime window, and SLAs. Options may include backup/restore, import/export, replication, or designed application dual-writes; **never pick a mechanism solely because its name sounds familiar**.

Items to verify:

- Document ID and keyspace mapping.
- JSON fields and schema versions.
- Expiry/TTL preservation after migration.
- Index scope, status, and build lag.
- Duplicate/conflict rules if writes continue at the source.
- Rollback capability if cutover fails.

**Warning:** If writes continue at the source while copying data, you need a delta-sync strategy and a clean cutover plan. Running a one-off copy and flipping the connection string risks losing the latest mutations.

### 19.4. Phase 4 — Testing and Cutover

~~~mermaid
flowchart TD
    A["Assess compatibility"]
    B["Provision Capella + network/RBAC"]
    C["Migrate data and build indexes"]
    D["Reconcile IDs, counts, payloads, TTL"]
    E["Run business tests and benchmarks"]
    F["Sync deltas / planned write freeze"]
    G["Cutover connection + traffic"]
    H["Observe, verify, and roll back if needed"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

Before cutover:

- Reconcile document counts per scope/collection using reliable verification rather than a single GSI query that might lag.
- Spot-check sample documents/hashes, schema versions, TTLs, and permissions.
- Exercise critical flows: login/sessions, order creation, payments, retries, index queries, and transactions.
- Define the rollback window, abort criteria, decision owners, and how to sync back if reverting to source.
- Measure KV p95/p99, SQL++, CAS conflicts, and timeouts from **the real production app network**.

Monitor closely after cutover according to your operational plan; no single fixed observation window fits every system.

## 20. Common Errors When Switching or Choosing Environments

| Symptom | Likely Cause | Resolution |
|---|---|---|
| Local self-managed works; Capella times out | Missing IP allowlist/route, wrong hostname, or TLS issue | Check network access, private endpoints, DNS, and connection string |
| SSL handshake failure | JVM untrusted CA, hostname mismatch, outdated SDK | Update truststore/SDK, verify certs; never disable TLS verification |
| Authentication failure | Confusing console user with database user, or wrong secret | Create scoped database credentials and verify secret rotation |
| `findById` works; `findByStatus` fails | Query/Index Service, missing GSI, RBAC, or keyspace mismatch | Inspect query plan, online index status, and permissions |
| Missing data after migration | Incomplete copy, ongoing source writes, wrong collection/ID | Reconcile records and sync deltas |
| Session documents expire unexpectedly | Incompatible TTL/`maxTTL` or migration reset expiry | Check expiry metadata and test end-to-end |
| CAS conflicts spike after cutover | Dual writers or altered retry logic | Check write ownership, cutover plan, and idempotency |
| Query p99 rises despite larger sizing | Higher RTT, missing index, `request_plus`, or broad scan | Benchmark from real network, run `EXPLAIN`, cut round trips |
| Permission denied creating indexes | Runtime user has least-privilege access | Use a separate migration account with required roles |
| Backup policy fails RPO | Unconfigured/untested restores or misunderstood retention | Define RPO/RTO and verify actual backup options |
| Still timing out after switching to reactive | Underlying network/index/capacity bottlenecks | Isolate the bottleneck and bound concurrency/retries |

## 21. Practice Exercises

### Exercise A — Classifying Responsibilities

A team migrates from self-managed to Capella. Classify these tasks into **primarily managed by service** vs. **still owned by the app team**:

1. Provisioning database hosts.
2. Designing GSIs for `orders`.
3. Managing database credentials for `order-service`.
4. Selecting backup retention and testing restores.
5. Validating the `NEW → PAID` state transition.
6. Tuning `request_plus` usage to match SLAs.

**Hint:** managed hosting does not replace schema/index design, application RBAC, business rules, or RPO/RTO planning.

### Exercise B — Updating Connection Config

A Spring Boot app uses `couchbase://localhost` on a laptop and needs to run on Capella. List the minimum changes beyond the connection string: TLS, DNS, network access, database user/role, bucket, and testing from the target deployment environment.

### Exercise C — Runtime User Lacks Index Permissions

Repository `findById` succeeds, while a migration pipeline running `CREATE INDEX` fails with a permission error. Should you grant cluster-wide admin rights to the runtime API? Design a separated migration account.

### Exercise D — TCO

Two solutions deliver the same target throughput. Self-managed has lower direct infrastructure cost, yet requires an on-call DBA/SRE team and separate backup infra. Capella carries a higher service fee. Build a table with at least eight variables to compare **12-month TCO** and risk trade-offs.

### Exercise E — Migrating Live-Written Data

While copying orders to Capella, the API continues receiving new writes on the source cluster. Describe the risk of losing mutations at cutover and propose a reconciliation/delta-sync strategy.

### Exercise F — SQL++ and Index Lag

After migrating to Capella, `findById` finds a newly saved order, whereas `findByTenantIdAndStatus` misses it. Can you conclude the managed service is broken? Analyze index lag, scan consistency, query filters, index availability, and how to test with `request_plus`.

### Exercise G — HA and Backups

A deployment has data replicas and survives single-node loss for KV reads. An admin claims backups are unnecessary. Rebut this using mass accidental deletes, logic bugs, and cross-region DR scenarios.

## 22. Deployment Decision Checklist

- [ ] Identify approved data storage environments per policy/compliance and region.
- [ ] Evaluate full TCO: compute, storage, networking, staffing, backups, and DR.
- [ ] Choose a model aligned with host/topology control needs and operational capability.
- [ ] Verify actual service/feature/region/tier support rather than assuming all options exist.
- [ ] Use compatible Couchbase Java SDK, Spring Data, and Couchbase Server versions.
- [ ] Configure TLS, DNS, firewall/allowlists or private connectivity, and test from the real runtime.
- [ ] Separate control-plane admin rights from application database credentials.
- [ ] Design buckets/scopes/collections, RBAC, and indexes around real workloads.
- [ ] Verify CAS, TTL, transactions, durability, and scan consistency per use case.
- [ ] Define separate SLOs for KV and SQL++; monitor p95/p99 and index lag.
- [ ] Plan failover, replicas, backup/restore, and DR aligned with RPO/RTO.
- [ ] Never mistake a managed service for full transfer of data ownership.
- [ ] During migrations, reconcile data, expiry, indexes, permissions, and cutover gaps.
- [ ] Test rollback before cutting over production traffic.
- [ ] For reactive flows, bound concurrency/retries and keep mutations idempotent.

## 23. Conclusion

**Self-managed Couchbase Server** gives organizations deep control over deployment layers and topology, in exchange for actively managing nodes, security, upgrades, backups, and incident response. **Couchbase Capella** shifts much of the infrastructure management to a cloud service so teams can focus more on applications, while still owning networking, access control, backup policies, sizing, and performance observability.

At the programming layer, **document IDs, buckets/scopes/collections, KV, SQL++, CAS, TTL, transactions, durability, and reactive APIs** share the same core semantics subject to version compatibility. With **Spring Data Couchbase**, entities and repositories remain reusable; what changes most are connection settings, permissions, networking, and operational workflows. A deployment choice succeeds not merely by how fast a database provisions, but by **business correctness, data safety, total cost, and real recoverability when incidents strike**.
