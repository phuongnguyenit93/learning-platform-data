# On-Demand Provisioning of Databases, Caches, Queues, and Object Storage

> **Chapter:** Shared Services  
> **Context:** Internal Developer Platform (IDP) in Platform Engineering.  
> **Focus:** Designing shared data services as a set of **self-service offerings** with clear contracts—from provisioning, binding, and operations to backup, scaling, and decommissioning.  
> **Scope:** Databases, caches, queues/event streaming, and object storage supporting golden paths for service creation, resource provisioning, and safe deployment.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain why backing data services must be delivered as **internal products with a lifecycle**, rather than just a button to create cloud resources.
2. Distinguish between the needs for **database**, **cache**, **queue/event stream**, and **object storage** based on data characteristics, access semantics, latency, durability, and scalability.
3. Design a service offering with clear scope, class/tier, permissions, quotas, inputs/outputs, READY conditions, support commitments, and boundaries.
4. Organize self-service through a portal, service catalog, software templates, CLI, and APIs with asynchronous workflows, idempotency, reconciliation, and auditing.
5. Integrate IAM, network isolation, secret management, encryption, data classification, backup/restore, and policy-as-code at trusted boundaries.
6. Divide responsibilities across application teams, platform teams, specialized data teams, and managed service providers.
7. Design **day-2** operations: monitoring, scaling, credential rotation, upgrades, backups, restores, migrations, decommissioning, and handling orphaned resources.
8. Evaluate cost and value using coverage, self-service completion rate, time-to-ready, support operations, idle resources, and guardrails.
9. Practice selecting offerings and designing a golden path for an application with a database, cache, queue, and object storage without rebuilding every data system from scratch.

## 1. Why Self-Service for Backing Services?

An application development team typically needs more than a repository and a pipeline. An order service, for example, might need:

- PostgreSQL to store transactions and relational business data.
- Redis or a suitable cache to reduce latency on repeated read queries.
- A queue to process email sending, invoicing, or tasks that do not need to complete synchronously within an HTTP request.
- Object storage to store file attachments, PDF invoices, or product images.

If every need requires filing a ticket, negotiating sizing, waiting for permissions, hunting down connection details, and wondering who operates backups, application teams struggle to focus on product logic. An IDP can provide a **golden path**: select an offering, declare minimal requirements, let the platform provision through existing systems, and receive bindings secure enough to use.

However, creating a database is only the **first step of the lifecycle**. If a platform allows creating resources without managing backups, credentials, ownership, monitoring, cost limits, or deletion when no longer needed, the organization may take on more risk than benefit.

### 1.1. A Product Problem, Not Just an API Problem

A valuable self-service experience must answer:

1. **Which service should I choose?** Database, cache, queue, or object storage suited to the job?
2. **What am I supported for?** Which environments, data types, capacities, regions, and classes?
3. **What parameters do I need to provide?** Only information the user has authority to decide.
4. **What does the system control?** Permissions, quotas, networking, encryption, retention, data policies.
5. **When can it be used?** Do not treat HTTP 202 or infrastructure existence as the READY state.
6. **How does the application connect?** Identity, secret reference, endpoint, TLS, network path, runtime configuration.
7. **What happens on failure?** Step-by-step status, cause, safe retry, support.
8. **Who is responsible after creation?** Backups, schema, queries, message processing, cost, incidents.
9. **Can it be modified or deleted?** Scaling, version upgrades, rotation, restores, decommissioning, and data preservation.

**Principle:** An IDP sells developers a **usable capability with stated accountability**, not a freshly created IaC object.

### 1.2. Separating Three Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Backend provider** | The system that actually operates the resource | Managed PostgreSQL, Redis-compatible service, message broker, object store |
| **Platform offering** | A self-service contract with defined limits and support levels | PostgreSQL dev/test standard, background processing queue, private object bucket |
| **Service instance** | A resource created for a specific application/owner | Database **orders-dev**, queue **orders-email-dev**, bucket **orders-files-dev** |

One provider can sit behind several different offerings. For example, dev/test might use a standard database with a TTL, while production requires HA, backup/restore, on-call, and dedicated data checks. Do not advertise both cases as a single offering if their operational contracts differ.

## 2. Choosing the Right Service by Jobs to Be Done

Do not start with "which cloud is the team using?" or "which plugin does the portal need?". Start with the nature of the data and how the application uses it.

| Need | Starting Service to Consider | Reason | Questions to Clarify |
| --- | --- | --- | --- |
| Store orders, payments, transactions with constraints | **Relational database** | Queries and transactions with consistency constraints | Data relationships, transactions, schema, restore |
| Fast reads of reproducible results | **Cache** | Avoid repeated queries/compute cost, reduce latency | TTL, eviction, stale data, cache miss |
| Run background tasks and decouple processing time | **Queue** | Producer does not have to wait for consumer to finish | Retry, duplicates, DLQ, processing time |
| Distribute a replayable sequence of events | **Event stream/log** | Multiple consumers, replay, partitioning, and retention | Ordering, partitions, offsets, retention, schema |
| Store files, images, backup artifacts, or blob data | **Object storage** | Large objects, key-based access, lifecycle | Permissions, versioning, retention, size, download |
| Full-text search, specialized analytics | **Specialized service** may be needed separately | Not necessarily part of the four default offerings | Data source, indexing, consistency, TCO |

**A cache does not replace a source database** unless data design and durability levels are specifically evaluated. **A queue does not automatically guarantee exactly-once processing**. **Object storage does not replace a relational database system** when joins and transactions are required. These differences must be explained directly in the catalog.

### 2.1. A Short Selection Questionnaire

1. Are transactions and constraints across multiple records required?
2. Can the data be lost or regenerated if the cache evicts everything?
3. Can the work be performed after the HTTP response?
4. Does each consumer need to receive its own message, or does a worker group process together?
5. Is time-based event replay or multiple independent reader groups required?
6. Is the object a large file/blob or a record requiring multi-attribute search?
7. How long must the data be retained; are there sensitive classifications or deletion requirements?
8. What are the acceptable latency, throughput, availability, RPO/RTO, and cost?

If requirements are unclear, the offering should steer toward **discovery/assisted** rather than allowing arbitrary cluster creation that the platform team cannot sustain.

## 3. Reference Architecture for Backing Services in an IDP

Organizations usually already have cloud providers, IaC, Kubernetes/operators, IAM, secret managers, and observability. An IDP should **reuse specialized capabilities**, adding only the necessary contract, policy, orchestration, and experience layer.

~~~mermaid
flowchart TB
    subgraph UX["Developer Experience"]
      P["Developer portal / Service catalog"]
      T["Software templates"]
      C["CLI / Self-service API client"]
    end
    subgraph PLATFORM["IDP Product Layer"]
      O["Offering catalog + eligibility"]
      V["Validation, authz, quota, and policy"]
      W["Workflow, status, audit, reconciliation"]
      B["Service binding + lifecycle"]
    end
    subgraph BACKEND["Specialized Systems"]
      I["IaC / Cloud APIs / Operators"]
      IAM["IAM / Secret manager / Network"]
      D["Managed database"]
      R["Managed cache"]
      Q["Queue / Event stream"]
      S["Object storage"]
      OBS["Monitoring / Backup / Cost"]
    end
    P --> O
    T --> O
    C --> O
    O --> V
    V --> W
    W --> I
    W --> B
    I --> D
    I --> R
    I --> Q
    I --> S
    B --> IAM
    I --> OBS
~~~

The diagram is a responsibility model; it **does not require every box to be a microservice**. An MVP can use existing portal actions, templates, and IaC pipelines. Build a custom workflow engine only when current tools are proven insufficient for durable state, retries, auditing, and reconciliation.

### 3.1. Keep the Source of Truth in the Right Place

| Data | Appropriate Source of Truth | What the IDP Should Typically Store |
| --- | --- | --- |
| Actual database/broker/bucket state | Provider, operator, or resource management system | Resource ID, offering ID, lifecycle refs |
| IaC desired state | Managed repository/state backend with accountability | Run ID, module version, reconciliation state |
| Identity and entitlement | IAM/SSO and policy engine | Actor, policy decision, approved scope |
| Secret values | Secret manager | Secret reference and non-sensitive metadata |
| Owner and dependencies | Service catalog / authoritative ownership source | Link from instance to application and team |
| Metrics/logs/traces | Observability platform | Dashboard URL, correlation IDs |
| Self-service requests | IDP workflow/state store | Idempotency key, step states, errors, audit |
| Cost and billing | Cloud/FinOps data source | Service/team/cost-center mapping for querying |

**Do not create extra copies of operational data** without a synchronization mechanism and a clear reason. A new "database catalog" storing different names/owners than the service catalog can break permission and accountability policies.

## 4. A Service Offering Is a Contract, Not Just a Display Label

An offering helps users know **what they can do, under what conditions, and what level of service they can expect**.

A capability card should include:

| Component | Question |
| --- | --- |
| Purpose | What job is the service used for? |
| Audience | Which teams, roles, and users are eligible? |
| Class / tier | How do small dev/test, standard production, and critical production differ? |
| Provider abstraction | Which parameters does the user need to know? |
| Input | Name, owner, environment, size, region, data class, retention |
| Output | Request ID, resource ref, endpoint, identity/secret ref, status URL |
| READY | What check results prove the resource is usable? |
| Guardrails | IAM, network, encryption, quota, audit, policy, owner |
| Ops contract | Backup/restore, monitoring, maintenance, SLI/SLO, support |
| Lifecycle | Scale, rotate, upgrade, export, delete, retention |
| Exclusions | Workload types, production, data, or features not yet supported |
| Cost | Tier, quota, and cost allocation method |
| Version | Offering/API/module version, breaking changes |

### 4.1. Example of Two-Tier Scoping

*The values below are hypothetical to illustrate how to define scope; they are not standard benchmarks.*

| Attribute | PostgreSQL Dev/Test | PostgreSQL Production Standard |
| --- | --- | --- |
| Purpose | Development and testing with approved data | Production applications within published scope |
| Region | Designated dev region | Approved production region |
| Availability | Maintenance interruptions acceptable | Specific SLO targets and tier-based HA approach |
| Backup | Per dev/test policy; PITR may not be guaranteed | Backup, PITR/restore if required by contract |
| Data | Synthetic/approved data | Evaluated classification with corresponding guardrails |
| Permissions | Team/workload-scoped identity | Isolated identity, auditing, and tighter controls |
| Support | Business hours per offering | On-call/incident per published level |
| Decommissioning | TTL/cleanup per environment policy | Approval workflow, data preservation, and retention |

Do not assume "production" automatically includes HA, cross-region backups, or 24/7 support. Those exist only if the organization has designed, tested, and published them.

### 4.2. Mandatory Guardrails Differ from Recommended Defaults

Example cache offering:

- **Mandatory:** valid identity, controlled network access, quota, owner, no secrets appearing in logs.
- **Default:** 15-minute TTL, small size, eviction policy suited to supported use cases.

Users may change TTL or size within the allowed range. Changing a valid default is not a policy exception. Conversely, requesting public internet access for a private database may be blocked by policy or require separate evaluation, and cannot be solved by overriding a template.

## 5. Database Offering: Provisioning Durable Data Responsibly

Databases typically carry valuable data and long-lived state. Provisioning a database is not just creating an endpoint; it requires a contract covering **storage, access, consistency, backup, recovery, upgrades, and schema**.

### 5.1. Choosing Database Type by Need

A relational offering such as PostgreSQL/MySQL is suitable when relationships, transactions, schemas, and SQL queries are needed. Key-value/document needs or distributed systems may require other database types.

The platform team should not advertise "one database for every workload." Characteristics like transactions, indexing, partitioning, queries, replicas, durability, and operations have real differences; clearly state which types are tested and supported.

### 5.2. Inputs for a Database Request

Example of reasonable fields:

| Field | Purpose | Rule |
| --- | --- | --- |
| Service/owner | Accountability, cost allocation | Required and verified via catalog/team registry |
| Environment | Determines permissions, network, tier | Accepts only environments supported by the offering |
| Engine/version | Application compatibility | Chosen from supported versions, with EOL schedule |
| Size class | vCPU/RAM or resource package | Presets within quota |
| Storage/quota | Data capacity and growth limit | Has a ceiling or expansion request path |
| Data classification | Triggers data guardrails | Do not rely solely on self-declared strings for high-obligation data |
| Backup/retention tier | Selects valid data protection capability | Disallow turning off mandatory controls |
| Region/network | Location and connection path | Within allowed regions and networks |
| Application binding | Associates access permissions with workload | Per-service identity and least privilege |

Do not push every low-level parameter onto the form. Settings like subnets, engine flags, endpoint discovery, monitoring presets, or maintenance defaults can be determined by the offering within approved policy.

### 5.3. READY Conditions for a Database

A provider reporting an instance as "available" does not mean the app can use it. READY at the offering level may require:

1. Instance/cluster exists with the right engine/version.
2. Network path from the in-scope workload has been checked or verified via an appropriate mechanism.
3. Identity/role and secret reference are created properly; TLS is enforced where required.
4. Basic database/schema initialization per scope, if promised by the offering.
5. Monitoring, ownership, cost tags, and backup policy are attached.
6. Endpoint/reference and connection guidance are provided.
7. Secure access check using an appropriate identity passes; do not use admin accounts as application credentials.

**READY does not mean the application's business schema or migrations have run.** Typically, the application team owns migrations; if the IDP provides a migration workflow, it must publish a separate contract.

### 5.4. Backup and Restore Are Two Different Capabilities

Saying "backups are enabled" does not prove recoverability. When designing an offering, define:

- What data is backed up; which snapshots, logs, and metadata are involved?
- Backup frequency and how recent a point can be recovered.
- Retention and storage location, encryption, and backup access permissions.
- Point-in-Time Recovery (PITR) capability if supported.
- Who can request a restore and who approves it for production data.
- Can it restore to a separate instance for verification without overwriting current data?
- How often are restore drills needed; where is evidence of success stored?
- What are the target RPO/RTO, and how are they measured and tested?

\[
RPO = \text{maximum acceptable data loss measured in time}
\]

\[
RTO = \text{maximum desired time to restore service after an incident}
\]

RPO/RTO are **recovery objectives**, not automatically guaranteed merely by choosing a managed database or enabling backups. Publish them per workload/tier and verify via restore drills.

### 5.5. Database-Specific Day-2 Concerns

- Schema migrations and compatibility during rolling deploys.
- Connection pooling and connection limits; avoid every pod creating an unbounded pool.
- Indexes/slow queries, lock contention, and capacity.
- Scaling storage/compute, replicas, and impacts on lag.
- Engine upgrades and maintenance windows.
- Credential rotation without excessive application disruption.
- Schema/database permissions, avoiding admin roles for applications.
- Restore, export/import, and deletion with procedures to prevent data loss.

A good golden path provides documentation and minimum operational signals for these tasks instead of ending support right after provisioning.

## 6. Cache Offering: Reducing Latency Without Mispromising Durability

Caches typically hold **reproducible data** to reduce database load or speed up access. They carry distinct risks: stale data, cache stampedes, misses, eviction, and source load spikes when the cache fails.

### 6.1. Semantic Questions

| Question | Design Implication |
| --- | --- |
| Is the data reproducible? | If not, consider another durable storage system |
| Cache-aside, write-through, or another strategy? | Who is responsible for synchronization and invalidation? |
| Required TTL and freshness? | How long is stale data acceptable? |
| What happens on a miss? | How is the source re-read and load limited? |
| What happens when the cache is unavailable? | Fallback, degrade, or block requests? |
| How many keys, sizes, and throughput are needed? | Choose size class and quota |
| Is the cache used for sessions or locks? | Must clarify consistency, durability, and failure semantics |

### 6.2. Defaults and Guardrails

A dev/test cache offering might define:

- Small size presets and a limit on instances per team.
- Private network, IAM, or engine-specific credentials.
- Appropriate encryption and secret management.
- Suggested TTL for reproducible data.
- Published eviction policy.
- Endpoint, hit/miss dashboard, memory utilization, and errors.
- How to flush/reset the cache and support boundaries.

**TTL and eviction do not replace source-of-truth data rules.** Clearly state if an engine has different persistence/replication across tiers. Do not call a cache a durable store equivalent to a database unless the offering genuinely commits to those properties and the application is designed around them.

### 6.3. READY and Post-Provisioning Responsibilities

A cache is READY when the resource is usable within scope, network/identity are valid, the endpoint is provided, and connectivity checks pass. However, **correctness of cached data** belongs to application design: key selection, invalidation, thundering-herd prevention, miss/fallback handling, and mitigating cache poisoning.

The platform can provide SDKs/templates suggesting safe retries and timeouts, but cannot automatically ensure business data is not stale if the application lacks an invalidation strategy.

### 6.4. Cache-Aside Example

~~~text
function loadProduct(productId):
    value = cache.get("product:" + productId)
    if value exists:
        return value

    value = database.getProduct(productId)
    if value exists:
        cache.set("product:" + productId, value, ttl=300s)
    return value

function updateProduct(productId, change):
    database.updateProduct(productId, change)
    cache.delete("product:" + productId)
~~~

This is only illustrative. In concurrent systems, invalidation after a write can still encounter races and stale data; real designs must consider commit ordering, cache versioning, TTL, retries, and consistency according to business requirements.

## 7. Queue and Event Stream Offerings: Decoupling Producers from Consumers

Message queues support asynchronous work: producers create messages, consumers receive and process them. Event streams typically focus on partitioned/offset event sequences, retention, and multi-consumer replay capabilities depending on the technology.

Do not use the single word "queue" to obscure differences among:

- **Work queue:** One unit of work is typically processed by one worker in a group; includes appropriate retry/visibility timeout or ack.
- **Pub/sub:** An event is distributed to multiple subscribers according to the provider's supported model.
- **Event stream/log:** Consumers can track offsets, replay within the retention period, and process partitioned events.

### 7.1. The Contract Must State Delivery Semantics Clearly

| Aspect | Mandatory Questions |
| --- | --- |
| Delivery guarantee | At-most-once, at-least-once, or what specific guarantee per provider/tier? |
| Duplication | Do consumers need idempotency or deduplication? |
| Ordering | Per message, per group/partition, or not guaranteed? |
| Ack/visibility | When is a message considered processed; what happens if a worker fails? |
| Retry | Backoff, attempt count, which errors are retryable? |
| Dead-letter | When does it move to DLQ; who monitors and replays it? |
| Retention | How long do messages remain in the system? |
| Payload | Size limits, schema/versioning, sensitive data? |
| Throughput | Publish/consume rates, bursts, and backpressure? |
| Consumer ownership | Who operates workers, lag, and business errors? |

Many systems have "exactly-once" features within a specific scope or operation, but **do not infer that all business side effects are always processed exactly once**. For example, receiving an event twice can send an email twice if the application is not idempotent.

### 7.2. A Safe Queue Offering

Hypothetical example:

- Create queues per namespace/team and environment.
- Separate publish/consume permissions via policy.
- Default retention, timeout, retry, and DLQ within supported limits.
- Metrics for depth, oldest age, processing failures, and DLQ count.
- Quotas, alerts, and cost tags.
- Guidance for handling poison messages and controlled replay.
- Use HTTPS/TLS or provider-protected transport.
- Do not place full sensitive payloads into telemetry.

The application team owns **message processing semantics**: idempotency keys, side-effect control, schema compatibility, and business error handling. The platform team owns the offering, permissions, integrations, and broker/queue health within the contract scope.

### 7.3. Designing an Idempotent Consumer

~~~text
function handle(message):
    if processedStore.has(message.eventId):
        acknowledge(message)
        return

    beginTransaction()
    if not processedStore.has(message.eventId):
        applyBusinessChange(message)
        processedStore.save(message.eventId)
    commitTransaction()
    acknowledge(message)
~~~

The pseudocode assumes the idempotency store and the business change can share a transaction. If not, an appropriate design is needed (such as transactional outbox/inbox), acknowledging after commit and accepting controlled retries.

### 7.4. Do Not Assume "Database Write + Queue Publish" Is Atomic

An order processing flow:

1. Save the order to the database.
2. Publish the **OrderCreated** event to the broker.

If step 1 succeeds and step 2 fails, the system has an order without an event. If published before commit, consumers might see an event before the order is persisted. When consistency between state and event is required, **transactional outbox** can be used: write the order and an outbox record in the same database transaction; a worker publishes events from the outbox with retries and idempotency.

This is an application-level pattern; an IDP can provide templates, documentation, and queue integrations, but **does not automatically create atomic guarantees across services** simply by provisioning a queue automatically.

## 8. Object Storage Offering: Managing Blobs and Data Lifecycles

Object storage is well-suited for files, images, documents, backup artifacts, blob data, and key-accessed objects. It does not inherently provide POSIX filesystem or relational database semantics.

### 8.1. What to Understand Before Creating a Bucket/Container

- **What data?** Product images, invoices, log artifacts, or user data?
- **Who reads/writes?** Workload identities, application teams, external consumers?
- **Public or private?** Private by default and opened only per policy.
- **Size and traffic?** Average volume, object sizes, request rates.
- **Retention and deletion?** TTL, lifecycle tiering, legal hold, or deletion requirements.
- **Versioning?** Is restoring old versions needed; cost of old versions?
- **Encryption/key management?** Who manages keys and decryption permissions?
- **Data locality?** Region, cross-region replication, and regulatory requirements.
- **Download/upload?** Direct-to-object-store, presigned URLs, or proxied through the app?
- **Consistency?** What guarantees does the provider give for read/list after write or delete? Do not generalize from one engine to every provider.

### 8.2. Safe Defaults for Object Storage

A dev/test private bucket offering should typically have:

- Public access blocked by default policy.
- Clear owner/service identity, permissions scoped only to the right prefix or bucket.
- Encryption at rest and in transit per applicable standards.
- Deployment region within supported scope.
- Versioning and retention per need/tier; do not force every bucket to retain indefinitely.
- Lifecycle rules to transition or delete expired objects per policy.
- Quotas/cost limits and storage/request metrics.
- Auditing for administrative actions and access where required.
- A controlled bucket decommissioning path so production data is not accidentally deleted.

**File-sharing capability does not mean making the bucket public.** A presigned URL can grant access scoped by action and expiration, but note the permission scope, validity window, and risk of URL sharing. Signed URLs do not replace user authorization checks in the application.

### 8.3. Object Storage READY

For a private bucket offering, READY can mean the bucket is created in the right region, access policies are applied, encryption/lifecycle are configured, the app identity has necessary permissions, and a properly scoped access test succeeds. Uploading real user data is not necessary for verification; a safe test object can be used and cleaned up after verification.

The application team is responsible for content, key naming, data classification, business deletion workflows, untrusted file handling, and business-layer access policies. The platform is responsible for bucket configuration, IAM, offering lifecycle, logs/audit, and infrastructure health per commitment.

### 8.4. Specific Pitfalls

| Pitfall | Consequence | Control |
| --- | --- | --- |
| Unintentionally public bucket | Data leak | Block public access, provider-side policy checks |
| Old objects never expire | Rising cloud cost, retention beyond purpose | Lifecycle, TTL, and data reviews |
| Versioning enabled without cleaning old versions | Silent storage growth | Separate retention for versions/delete markers |
| App using admin credentials | Over-privileged across entire bucket or account | Workload identity, least privilege by action/prefix |
| Proxying every file through the app | Higher compute/egress load and cost | Consider controlled direct upload |
| Deleting a bucket with critical data | Hard-to-recover data loss | Approvals, data lifecycle, delete protection |
| Using object listing like a database transaction | Unsuitable race/consistency/atomicity | Design state/index according to data and provider guarantees |

## 9. A Clear Service Catalog for the Four Service Groups

In the portal, each offering should help developers **compare capabilities and limitations accurately**, rather than just seeing tool names.

| Offering | When to Choose | When Not to Choose | Key Metadata |
| --- | --- | --- | --- |
| Relational DB | Transactional data, schema, SQL | Temporary cache or high-volume blob storage | Engine, version, storage, backup, RPO/RTO, connection |
| Cache | Repeatedly read values, reproducible, low latency | Data that must not be lost on eviction | TTL, eviction, size, hit/miss, persistence tier |
| Work Queue | Background tasks, retries, decoupling | Needs database queries or default atomic write+publish | Retry, DLQ, retention, ordering, visibility |
| Event Stream | Multiple consumers, event log, replay | Simple tasks not needing long-term event storage/replay | Partitions, offsets, schema, retention, lag |
| Object Storage | Files/blobs, artifacts, upload/download | Transactional records and SQL relations | Region, encryption, access policy, lifecycle |

### 9.1. Offerings and Instances Must Not Be Conflated in the Catalog

An **offering** might be "PostgreSQL Dev Standard." An **instance** is "postgresql/orders-dev-01" owned by team-orders and created from that offering. Instance information should include:

- Owner and associated application/workload.
- Environment, data class, cost center, and resource ref.
- READY/DEGRADED/DELETING status and recent events.
- Offering/module/engine version and upgrade path.
- Links to dashboards, runbooks, support, and cost.
- Creation date, expiration/TTL, and protection policies.
- Backup/restore scope, retention, and how to request changes.

Do not expose sensitive endpoints, usernames, or secret values broadly on catalog pages. Display only metadata authorized for the viewer; secrets always flow through identity/secret management mechanisms.

## 10. Self-Service API Contract and Asynchronous States

Provisioning a database or broker can take several minutes. An appropriate API returns a request ID and status URL rather than holding an HTTP connection open until all steps finish.

### 10.1. Hypothetical Database Request

~~~http
POST /v1/data-services
Idempotency-Key: team-orders-postgres-dev-2026-001
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "offeringId": "postgresql-dev-standard",
  "serviceId": "order-api",
  "ownerTeam": "team-orders",
  "environment": "dev",
  "region": "approved-dev-region",
  "size": "small",
  "dataClassification": "test"
}
~~~

**The payload is a design example**, not a real product API. Credentials must be stored/transmitted securely; do not put sample tokens into logs or real documentation as usable values.

### 10.2. Accepted Response

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req-data-201
Content-Type: application/json

{
  "requestId": "req-data-201",
  "state": "PENDING",
  "offeringId": "postgresql-dev-standard",
  "statusUrl": "/v1/requests/req-data-201"
}
~~~

**202 Accepted is not READY.** The IDP must confirm results from the provider and verification steps before reporting completion.

### 10.3. READY State with Secure Binding

~~~json
{
  "requestId": "req-data-201",
  "state": "READY",
  "resourceId": "db-orders-dev-01",
  "serviceId": "order-api",
  "binding": {
    "kind": "postgresql",
    "endpointReference": "internal/db-orders-dev-01",
    "credentialReference": "secrets/team-orders/db-orders-dev-01",
    "workloadIdentity": "workload/team-orders/order-api",
    "tlsRequired": true
  },
  "operations": {
    "dashboardUrl": "https://observe.example.org/db/orders-dev-01",
    "documentationUrl": "https://docs.example.org/data/postgresql-dev",
    "supportRoute": "platform-data-support"
  }
}
~~~

Do not include passwords, access keys, or plaintext secrets in the payload. **References** can still be sensitive in some environments; apply authorization before returning them.

### 10.4. Actionable Failure

~~~json
{
  "requestId": "req-data-201",
  "state": "FAILED",
  "failedStep": "network-access-validation",
  "error": {
    "code": "NETWORK_POLICY_DENIED",
    "message": "Workload is not within an allowed network scope",
    "retryable": false,
    "remediation": "Select a supported environment or request a network policy review"
  },
  "createdResourceReferences": [
    "db-orders-dev-01"
  ],
  "cleanupState": "PENDING_RECONCILIATION"
}
~~~

Users need to know whether partial resources were created, who is responsible for cleanup, and whether to retry. Do not return raw stack traces, overly detailed internal network topology, or secret data to arbitrary clients.

### 10.5. State Contract

| State | Meaning | Possible Actions |
| --- | --- | --- |
| **PENDING** | Accepted, awaiting processing | Track request ID |
| **VALIDATING** | Checking entitlement, quota, policy | Wait or receive request for additional input |
| **PROVISIONING** | Calling IaC/provider | Track progress, do not send duplicates |
| **BINDING** | Creating identity, network, secret reference | Verify permissions and connectivity |
| **READY** | Meets usable conditions per offering | Application uses service binding |
| **FAILED** | A step failed | Review remediation, controlled retry |
| **DEGRADED** | Resource exists but quality is degraded | Check incident/runbook and impact scope |
| **DELETING** | Decommissioning per procedure | Await result, preserve data per policy |
| **DELETED** | Resource removed, metadata/audit per retention | Stop using binding |

Not every API needs every one of these states. What matters is a **consistent** contract with clear terminal milestones that does not hide partial failures.

## 11. Idempotency, Reconciliation, and Partial-Failure Management

A data-service provisioning workflow may cross multiple systems and create resources with real cost. If a timeout occurs mid-flow, blind retries easily create **duplicate databases/buckets/queues**, orphaned permissions, or ownerless secrets.

### 11.1. Idempotency

Suppose a developer submits a PostgreSQL creation request, the browser times out, and they submit it again. With the same Idempotency-Key and the same valid payload, the server should return the same recorded request/result within the contract's idempotency window instead of creating a new database.

Requirements:

- Scope keys by actor/team/operation.
- Reject reusing the same key with a different payload.
- Persist request-resource mappings durably for an appropriate duration.
- Check authorization on every access to the result.
- Handle retries after timeouts when the provider operation actually succeeded.

### 11.2. Reconciliation

**Reconciliation** compares the desired state of an offering/request against the actual state at the provider. For instance, if the workflow records "PROVISIONING" while the database was actually created and binding is incomplete, the system should resume from the appropriate step rather than creating another instance.

This can use IaC state, operators/controllers, or a workflow engine with built-in reconciliation. There is no need to write a new engine if existing tools suffice.

### 11.3. Partial Failures and Compensation

A process may create an instance successfully while secret binding fails. Many steps cannot roll back like a single database transaction:

- Keep the instance in **UNBOUND / FAILED** state and allow safe resume.
- Or delete the instance if it has no data, does not violate retention, and deletion is permitted.
- For production data or instances where users have written data, do not auto-delete when a retry fails.
- Record created artifacts, the accountable owner, and a resolution deadline.

Cleanup rules must be based on **data risk level**, not simply "roll back everything on error."

### 11.4. Workflow Diagram

~~~mermaid
flowchart TD
    A["Receive request + idempotency"] --> B["Authn/Authz and eligibility"]
    B --> C["Validate input + quota + data policy"]
    C -->|Denied| R["Reject + remediation"]
    C -->|Allowed| D["Create IaC/provider resource"]
    D --> E{"Provider ready?"}
    E -->|Not yet| F["Retry/backoff or reconcile"]
    F --> E
    E -->|Cannot complete| G["FAILED + partial resource inventory"]
    E -->|Yes| H["Identity + network + secret binding"]
    H --> I{"Connectivity/READY checks pass?"}
    I -->|No| G
    I -->|Yes| J["Register instance + monitor + audit"]
    J --> K["READY + refs + runbook"]
    G --> L["Resume / compensate / support"]
~~~

Retry arrows in the diagram are conceptual; in practice, there must be **attempt limits, timeouts, and dead-letter/stuck-state handling** to prevent infinite loops.

## 12. IAM, Network, Secrets, and Data Classification

A self-service workflow cannot rely solely on hiding form options. Trusted enforcement points must control access, networking, data, and lifecycle.

### 12.1. Identity and Least Privilege

- Developers authenticate through SSO or an organization-managed identity system.
- The IDP checks create/modify/delete permissions at the offering, owner, environment, and quota levels.
- Workloads receive dedicated identities to access resources; do not share common admin credentials.
- Queue publish/consume permissions are separated; object storage read/write/delete permissions are separated.
- Application database roles differ from admin or migration roles when required by contract.
- When revoking permissions, check remaining active bindings and credentials.

### 12.2. Network and Connectivity

A READY private database means in-scope apps **have a verified connection path**, not that the database is open to the internet.

- Grant network access by workload/environment or approved segmentation.
- Use TLS when required by policy; verify certificates/servers appropriately.
- Do not treat "in the same cluster" as sufficient security proof.
- Separate dev/test and production per organizational architecture/guardrails.
- Restrict egress/ingress and integrate DNS/service discovery.
- Ensure connectivity probes do not accidentally use admin accounts or bypass policy.

### 12.3. Secret Management and Credential Rotation

- Prefer workload identity/short-lived credentials where the provider supports and fits.
- If passwords/tokens are required, generate and store them in a secret manager; applications access them via approved mechanisms.
- Do not put secrets into the catalog, API responses, tickets, or logs.
- Assign an owner for rotation, revocation, and handling old consumers.
- Consider dual credentials/overlap when applications need zero-downtime transitions.
- After revocation or resource deletion, remove bindings and check for leftover accounts.

### 12.4. Policies by Data Classification

A production offering holding sensitive data may require different encryption, storage region, backup retention, auditing, authorized deletion, and approvals than a dev offering using synthetic data.

The IDP must ask for or derive the proper context, evaluate policies **server-side/provider-side**, record audit trails, and route out-of-scope cases. Do not treat a user-selected dropdown as legal/compliance proof.

### 12.5. Guardrail Matrix

| Service | Common Risks | Platform Guardrails |
| --- | --- | --- |
| Database | Exposed endpoint, admin role, data loss | Private network, least privilege, backup tier, restore test |
| Cache | Open port, sensitive data stored, source degradation on miss | Private access, memory quota, TTL, monitoring |
| Queue/stream | Unauthorized publish/consume, long-lived messages, poison messages | Entitlements, DLQ/retry, retention, audit |
| Object storage | Public bucket, leaked links, wrong retention | Block public access, scoped identity, lifecycle, encryption |
| All types | Ownerless resources, rising costs, no deletion path | Owner required, quotas, tags, expiry, lifecycle |

## 13. Service Binding: From "Resource Created" to "Usable by the Application"

In an IDP, **service binding** describes how an application or workload receives permissions and connection details for a service instance.

A good binding:

1. Links **application/service ID**, **resource ID**, and **owner**.
2. Grants permissions only to the authorized workload identity in the right environment.
3. Provides endpoint/configuration references without distributing raw secrets.
4. Automatically configures or verifies network policy.
5. Allows the application to verify connectivity safely.
6. Displays binding status and actionable errors.
7. Supports permission changes, credential rotation, and rebinding when scaling or changing environments.
8. Revokes the binding when the application or instance is retired.

### 13.1. Example Binding Without Credentials

~~~yaml
apiVersion: platform.example.org/v1
kind: ServiceBinding
metadata:
  name: order-api-postgresql-dev
spec:
  application: order-api
  ownerTeam: team-orders
  environment: dev
  resourceRef: db-orders-dev-01
  identityRef: workload/team-orders/order-api
  connection:
    endpointRef: internal/db-orders-dev-01
    secretRef: secrets/team-orders/db-orders-dev-01
    tls: required
  permissions:
    - connect
    - read-write-application-schema
  lifecycle:
    revokeOnApplicationDeletion: true
~~~

This is a **conceptual schema**, not a claim of a pre-existing Kubernetes CRD or Service Binding API standard. If the organization already uses a suitable binding standard, leverage it instead of inventing another model.

### 13.2. Do Not Create Database Credentials by Copying Passwords into Pipelines

An anti-pattern:

~~~text
# Avoid:
create database -> print password to CI log
-> paste password into repository environment file
-> share password in team chat
~~~

A better flow:

~~~text
create resource -> create least-privilege identity
-> store/refer credential in managed secret system
-> bind workload identity and network scope
-> validate access -> return references and documentation
~~~

Secret references and endpoints must also be authorized for viewing, and crucially, secret values **are not normal outputs of the resource provisioning API**.

## 14. Sample Golden Path: Creating an HTTP Service with Data Dependencies

Suppose a developer creates **order-api** in the dev environment, needing PostgreSQL, a background queue, and object storage; a cache is optional depending on need. A golden path can:

1. Initialize the repository, pipeline, and owner metadata from a template.
2. Check permissions, data classification, and scope for each offering.
3. Provision dev PostgreSQL with appropriate size and backup policy.
4. Provision an email processing queue with retry, DLQ, and publish/consume permissions.
5. Provision a private bucket for test documents with lifecycle TTL and scoped access.
6. Create bindings from the service identity to each resource; never print credentials.
7. Deploy the application using configuration refs and run smoke tests.
8. Register instance/resource refs in the service catalog and link dashboards/runbooks.
9. Return READY once mandatory conditions pass; if a dependency fails, report partial failure and how to resume/clean up.
10. Track cost, quotas, ownership, and decommission dev resources per policy when no longer used.

~~~mermaid
flowchart TD
    A["Developer: Create order-api"] --> B["HTTP template + owner + policy"]
    B --> C["PostgreSQL Dev"]
    B --> D["Work Queue + DLQ"]
    B --> E["Private Object Bucket"]
    B -. "When needed" .-> F["Cache"]
    C --> G["Workload identity + bindings"]
    D --> G
    E --> G
    F --> G
    G --> H["Build / deploy / health check"]
    H --> I["Catalog + dashboard + runbook"]
    I --> J["READY + lifecycle + support"]
~~~

If the queue fails to provision, the path can mark **FAILED/PARTIALLY_READY** rather than claiming the service is complete. The contract must state which dependencies are required, which are optional, and when degraded operation is safe.

### 14.1. Why Not Rebuild Databases, Caches, and Brokers Yourself?

Specialized systems carry complex responsibilities: replication, durability, backup, patching, networking, security, performance tuning, and incident response. The platform team should consider using **managed services, operators, or existing tools** and adding:

- A service catalog and clearly scoped offerings.
- Templates and APIs capturing user intent.
- Guardrails, entitlements, and quotas.
- Provisioning + binding workflows.
- Status, auditing, observability, and lifecycle.

Only operate or build components in-house when demand, risk, cost, and operational capacity are proven. "The portal has a Create Database button" does not mean the platform team should write a database server.

## 15. Day-2 Operations: Responsibility Starts After READY

For stateful data services, **completion of provisioning is not the end of accountability**. A self-service offering must specify which actions users can perform, which require approval, and which are handled by operations teams.

| Activity | Database | Cache | Queue/Stream | Object Storage |
| --- | --- | --- | --- | --- |
| Health monitoring | CPU, storage, connections, replication, queries | Memory, hit/miss, eviction, latency | Depth/lag, age, retries, DLQ | Requests, errors, storage, egress |
| Scaling | Compute/storage/replicas per tier | Memory/nodes/shards where supported | Consumers, partitions/throughput where appropriate | Largely elastic capacity; control throughput/cost |
| Backup/restore | Critical per data tier | Depends on durability and cache role | Retention/replay per technology | Versioning/replication/restore per policy |
| Credential rotation | DB roles, workload identity | Access keys/identity per engine | Producer/consumer identity | IAM keys/roles, signed URLs |
| Upgrades | Engine and schema compatibility | Engine/protocol/client | Broker/client/schema and message versions | SDK/API/configuration |
| Handling stale data | Retention, archival, deletion | TTL, eviction, invalidation | DLQ/replay, retention | Lifecycle rules, deletion/version cleanup |
| Deprovisioning | Needs data protection | Clear and revoke bindings | Drain/retention/consumer impact | Handle objects, versions, retention/holds |

### 15.1. A Useful Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Provisioning: Allowed
    Validating --> Rejected: Policy denied
    Provisioning --> Binding: Provider available
    Provisioning --> Failed: Provisioning error
    Binding --> Ready: Access + checks passed
    Binding --> Failed: Binding error
    Ready --> Updating: Scale / rotate / upgrade
    Updating --> Ready: Reconciled
    Updating --> Degraded: Partial impact
    Ready --> Degraded: Incident
    Degraded --> Ready: Recovery verified
    Failed --> Provisioning: Safe resume
    Ready --> Deleting: Approved deprovision
    Degraded --> Deleting: Approved deprovision
    Deleting --> Deleted: Cleanup verified
    Deleted --> [*]
~~~

Not every provider supports every transition. Specify in detail how to handle **cancellation requests during provisioning**, unbound instances, resources containing data, or in-progress restore jobs.

### 15.2. Deprovisioning Cannot Be a Blind Delete Command

Before deleting a resource:

1. Verify the requester has deletion permission and the instance matches the right owner/environment.
2. Determine whether the data has classification, retention, legal hold, or approval workflows.
3. Check remaining active service bindings and consumers.
4. For queues/streams, decide how to handle remaining messages and DLQs.
5. For databases, decide on final snapshots/exports/backups per contract.
6. For object storage, check old versions and lifecycle/delete markers; buckets may fail to delete while objects remain.
7. Revoke permissions, secrets, networking, catalog refs, and alerts after the provider completes deletion.
8. Record audit logs along with outcomes, costs, or dangling resources.

A dev queue might be auto-deleted by TTL; a production database containing business data cannot follow the same rule. **Self-service deletion** requires tiered permissions and risk controls just as much as self-service creation.

### 15.3. Rotation and Upgrades Are Product Journeys

If a provider changes secrets, engine versions, or endpoints, consuming applications can lose connectivity. An offering should publish:

- Whether zero-downtime rotation is supported and under what conditions.
- Notice period before upgrades.
- Supported versions, EOL dates, and compatibility levels.
- Ability to test upgrades in dev/test.
- Backout, restore, or migration paths when rollback is infeasible.
- Responsible actor, support channel, and impact level.

Measure both the upgrade completion rate and the number of services not yet migrated, not merely whether a new version is available.

## 16. Service Levels, Reliability, and Recovery

A managed service may carry its own vendor commitment, but **an IDP cannot automatically copy that commitment as the offering's end-to-end SLO**. If an application lacks a connection path or has a broken binding, the provider may be "healthy" while the user still cannot work.

### 16.1. SLI, SLO, and SLA Across Three Layers

| Layer | Metrics / Targets to Track | Owner |
| --- | --- | --- |
| **Self-service workflow** | Rate of eligible requests reaching READY, request-to-ready time | IDP/platform workflow |
| **Managed resource** | Availability/latency/replication per service and tier | Provider/resource operations team |
| **Application experience** | Business function health, app latency, and end-user impact | Application team and dependencies |

- **SLI:** Technical or outcome measurement.
- **SLO:** Target for an SLI over a defined window and scope.
- **SLA:** Formal agreement, potentially carrying binding obligations/consequences, not automatically equal to every SLO.

Hypothetical example: "Within a 28-day window, at least 95% of valid standard dev PostgreSQL requests reach READY within 30 minutes, excluding policy rejections or user cancellations per published measurement rules." This is **an example of how to write a target**, not a recommended SLO for every organization.

Do not arbitrarily exclude all provider errors from the denominator just to make SLOs look good; rules for errors within support responsibility must be clearly agreed upon.

### 16.2. RPO, RTO, HA, Durability, and Backup

Often-conflated concepts:

- **High availability (HA):** Reduces downtime when a component fails; does not automatically prevent accidental data deletion.
- **Backup:** A copy for recovery per policy; does not inherently guarantee recovery time.
- **PITR:** Restores data to a point in time within the system's supported window.
- **RPO:** Target limiting data loss measured in time.
- **RTO:** Target limiting service recovery time.
- **Durability:** Ability of written data to survive failures per service commitment, distinct from availability.
- **Replication:** Copies/propagates state; can propagate accidental deletions or corruption if protective mechanisms are absent.

A queue with retention or an event stream with replay does not automatically guarantee reprocessing all business side effects safely. A bucket with versioning does not automatically replace a comprehensive data backup strategy when deletion/retention policies, key management, and administrative permissions must still be governed.

### 16.3. Runbook Templates by Service

| Group | Minimum Runbooks |
| --- | --- |
| Database | Connection failures, storage full, connection exhaustion, replication lag, restore drills |
| Cache | Memory pressure, hit-rate drop, cache stampede, failover, stale data |
| Queue/Stream | Consumer lag, DLQ growth, poison messages, publish throttling, controlled replay |
| Object storage | Access denied, public access policy, 4xx/5xx, upload failures, lifecycle/retention |
| Common IDP workflow | Stuck requests, provider timeouts, idempotency conflicts, cleanup failures |

Runbooks must have an owner and escalation path. For broad incidents, provide status updates covering impact scope and next update times; do not give a recovery ETA without evidence.

## 17. Responsibility Matrix: Platform, Application, and Provider

The platform team cannot take responsibility for the SQL query quality of every application, nor can it claim "self-service means applications handle everything." The contract must divide duties clearly.

| Work | Platform Team | Application Team | Data/SRE/Provider |
| --- | --- | --- | --- |
| Offering and self-service UX | Leads scope, APIs, docs, templates | Contributes requirements, tests use cases | Contributes system limits |
| Resource creation & access | Policies, workflows, bindings, audits | Selects permitted parameters | Provider/operator executes |
| Database schema & queries | Templates and connection support | Designs schemas, migrations, queries | Specialist support per contract |
| Business cache keys/TTL | Presets and documentation | Invalidation, fallback, stale control | Engine health |
| Message handlers | Provisions queues, DLQs, metrics | Idempotency, ack, business retry, schema | Broker availability and support |
| File/object content | Buckets, IAM, lifecycle guardrails | Content, classification, business authz | Storage durability and infra |
| Backup / restore | Designs integrations and tier policies | Selects appropriate tier, verifies data post-restore | Technical execution per contract |
| Platform incidents | Triages capability and provides status | Provides symptoms, mitigates app impact | Investigates provider/resource per role |
| Cost | Quotas, tags, observability, reporting | Sizing, deleting unused resources, data | Billing and infrastructure optimization |
| Decommissioning | Safe deletion workflows and audits | Data approval and consumer notice | Executes deprovisioning/retention |

Actual RACI must be tailored to the organization. A "managed database" might be owned by an internal data team while Platform Engineering only provides the orchestration API. In that case, the support route must direct to the right owner rather than making users guess.

## 18. Quotas, Sizing, and Operating Costs

Self-service can increase resource counts because creation is easier. Product design must allow development teams autonomy **within acceptable usage bounds**, rather than merely shifting old tickets onto the cloud bill.

### 18.1. Cost Drivers by Service

| Service | Costs Typically Tracked | Often-Overlooked Items |
| --- | --- | --- |
| Database | Compute, storage, IOPS, backups, replicas, networking | Retained backups, connections/load, maintenance |
| Cache | Nodes/memory, replicas, throughput | Overprovisioned memory, running idle |
| Queue/Stream | Requests/messages, brokers/partitions, throughput, storage | Retry storms, long retention, accumulating DLQs |
| Object storage | GB-month, requests, retrieval, egress, replication | Old versions, incomplete uploads, lifecycle tiers |
| IDP integration | Workflow engine, audits, logs, support/on-call | CI runners, retries, reconciliation, and migrations |

A service advertised at a "per-GB unit price" might exclude requests/egress/replication. In the UI, show **estimated ranges and assumptions** rather than asserting an unverified fixed cost.

### 18.2. Controlled Quotas and Choices

An offering can constrain:

- Number of instances/queues/buckets per team or environment.
- Tier sizes, CPU/memory/storage, and rates.
- Connection counts, retention, TTL, replicas, and regions.
- Message counts or throughput per period.
- Permitted data classifications and production environments.
- Budgets and approvers when limits are exceeded.

Limits can be **mandatory policies**, while default presets are **recommendations**. Changing from small to medium within quota requires no policy exception, though selecting a new tier may be required when workloads outgrow scope.

### 18.3. Sample Cost Calculation for Unreclaimed Dev Resources

Assume a test database environment costs **15 currency units for 30 days** at steady usage with no surcharges. A team creates 12 identical instances and forgets to delete them all month:

\[
12 \times 15 = 180\ \text{currency units}
\]

If each instance was only needed for 10 days, and cost is assumed proportional to lifetime, the estimated cost is:

\[
12 \times 15 \times \frac{10}{30} = 60\ \text{currency units}
\]

The difference in this simple model is **120 currency units**. In practice, billing may have minimum charges, residual storage/backup fees, capacity reservations, and non-linear items; reconcile against real bills before claiming savings.

### 18.4. TTL Must Not Accidentally Delete Data Subject to Retention Obligations

TTL suits temporary dev/test environments, test queues, or synthetic data. For production and data requiring retention, deletion mechanisms need data classification, owner confirmation, and approval.

Example signals to monitor:

- Instances past expiration still running.
- Buckets still holding data after the application retired.
- Queues with no consumers but growing DLQs.
- Databases with no connections over a long window that still have backups/replicas.
- Caches occupying large nodes despite low hit rates.

Do not auto-delete merely due to a few days of inactivity; DR needs or periodic batches may exist. Cleanup proposals must be verified with owners and policy.

## 19. Evaluating Experience Quality and Return on Investment

To prove shared services truly help application teams, measure **demand coverage, self-service adoption, completion rate, time to outcome, operational quality, and cost**.

### 19.1. Measurement State Definitions

- **Demand:** An independent need, deduplicated of retries.
- **Eligible:** Need falling within supported offerings, environments, permissions, and quotas.
- **Adopted:** User selects self-service instead of tickets/alternatives.
- **Completed:** Resource is READY and bindings are usable.
- **Self-served:** Completed without platform staff manually intervening on the user's behalf.
- **Out of scope:** Valid need without an offering yet or unsupported.
- **Denied:** Request violates a mandatory rule; distinct from out-of-scope.
- **Failed:** Workflow/provider/binding error on an accepted journey.

### 19.2. Example Denominator Chain

In a month, there are 100 backing-service creation needs after deduplicating retries:

- 75 fall under supported offerings.
- 60 of 75 choose self-service.
- 54 of 60 reach READY without manual intervention.

| Metric | Formula | Result |
| --- | --- | ---: |
| Coverage | 75 / 100 | **75%** |
| In-scope adoption | 60 / 75 | **80%** |
| Success among IDP starts | 54 / 60 | **90%** |
| In-scope self-service completion | 54 / 75 | **72%** |
| Total demand self-served | 54 / 100 | **54%** |

Reporting only **90% success** hides the 25 out-of-scope requests and 15 eligible requests that did not choose the IDP. Reporting only **54% total** can obscure workflow quality within scope. Present both perspectives.

### 19.3. Shared Services Scorecard

| Perspective | Metric | Used to Decide |
| --- | --- | --- |
| Application team | p75 request-to-READY with verified connectivity | Is the workflow fast and usable? |
| Application team | Self-service completion / eligible journeys | Are handoffs reduced? |
| Application team | Retries/tickets per 100 jobs | Are UX, policies, and errors actionable? |
| Application team | Task-based survey and offering discoverability | Is it easy to pick the right resource type? |
| Organization | Resources with owner and cost-center allocation | Is there accountability and cost governance? |
| Organization | Resources past TTL, unused instances | Is easy provisioning causing waste? |
| Organization | Backup/restore drills passed and tier coverage | Is recoverability proven? |
| Organization | Policy bypasses, credential exposure, audit gaps | Is self-service secure? |
| Organization | Support/on-call load and TCO/100 successful jobs | Is it scalable? |
| Operations | Provider failures, stuck jobs, DLQs, cache pressure | Are there platform issues to fix? |

Segment by database/cache/queue/storage, dev/test/production, runtime, service owner, version, and criticality. A single overall average easily masks slow production databases or high-volume simple object storage requests.

## 20. Scenario: An Application Team Wants to Provision All Four Services

**Hypothetical context:** An Lac Company has an IDP providing repo templates, a service catalog, pipelines, and provisioning APIs. Team **team-orders** needs to run **order-api** in dev/test.

The team's job:

> Create an environment for the ordering service, durably store order records, offload email processing to the background, store synthetic documents, and speed up repeated read queries—without asking SRE to manually configure permissions or resources.

### 20.1. Requirements Analysis

| Need | Offering | Evidence / Questions to Ask |
| --- | --- | --- |
| Store orders and transaction state | PostgreSQL Dev Standard | Transactions, schema, test data, restore |
| Reduce product catalog read latency | Cache Dev Small | TTL, invalidation, miss fallback |
| Send confirmation emails asynchronously | Work Queue Dev | Retry, duplicates, DLQ, ordering if needed |
| Store synthetic PDF invoices | Private Object Storage Dev | Access, retention, encryption, lifecycle |

The team must not pick Redis as the primary order store simply because Redis is "fast" without evaluating workload durability and consistency. Nor should they convert every PDF file into a relational database row when object storage suits the access pattern better.

### 20.2. Self-Service Journey

1. The developer selects the **HTTP service** template and declares the owner.
2. The portal displays the four offerings with scope, default sizes, and data conditions.
3. The user selects PostgreSQL, queue, and bucket; cache is optional.
4. The IDP evaluates permissions, quotas, region, network, and data classification.
5. The workflow uses IaC/provider APIs to provision resources and records request IDs.
6. Workload-scoped identities and bindings are created; secrets are stored in the secret manager.
7. CI/CD deploys order-api with references and smoke tests.
8. The service catalog displays resource refs, owner, dashboards, and lifecycle.
9. The user receives READY once mandatory dependencies are usable.
10. When the trial ends, resources are reviewed for decommissioning per TTL policy.

### 20.3. Hypothetical Real Error and Handling

During testing:

- PostgreSQL is created successfully.
- The bucket has a valid private policy.
- The queue hits provider throttling and lacks a DLQ.
- Cache was not provisioned because it is optional.

**Poor response:** "HTTP 200, service is ready."

**Better response:** "Request is FAILED/PARTIAL; PostgreSQL and bucket created, queue has not met conditions; retain existing resources in a controlled state, retry with the idempotency key when the provider recovers, or clean up if the request is canceled and no data needs preservation."

If the application requires the queue to send emails, do not mark the whole golden path READY just because the database was created. Return **PARTIALLY_READY** if the contract allows, stating explicitly which functionality is degraded.

### 20.4. Product Decision After Pilot

Suppose 20 eligible journeys start:

- 16 complete end-to-end without intervention.
- 3 fail due to missing binding/network info.
- 1 gets stuck due to a queue provisioning retry error.
- Several dev databases remain past TTL.

The platform team should not immediately add a new broker because "queues are hard to use." Analyze state transitions, retries, policy errors, and lifecycle first. For binding failures, ship smaller improvements: validate network/identity early and show specific remediation. For TTL, prioritize owner notifications and reliable cleanup before opening production.

## 21. Maturity-Based Offering Rollout Roadmap

Do not launch all four service types for all production workloads from day one.

| Stage | Recommended Scope | Acceptance Criteria |
| --- | --- | --- |
| **Discovery** | Analyze JTBD, ticket counts, data types, risks, existing providers | List of eligible needs and owners |
| **Single-offering MVP** | E.g., standard dev/test PostgreSQL, one size/tier | Create, bind, READY, actionable errors, safe deletion |
| **Golden path pilot** | One app team uses resources in a real journey | End-to-end completion, IAM/quota/audit pass |
| **Expand backing types** | Cache, queue, object storage by demand | Each offering has contract, metrics, lifecycle |
| **Standardize day-2** | Restore, rotate, scale, upgrade, delete, runbooks | Incidents and changes handled per accountability |
| **Evaluate staging/production** | Data class, SLO, HA, RPO/RTO, on-call | Controls and restore drills pass, clear owners |
| **Lifecycle management** | Versioning, migration, deprecation, cleanup | No abandoned resources or consumers |

**Narrow scope does not mean lax security.** Even a dev/test pilot still needs proper permissions, quotas, auditing, ownership, and data restrictions.

## 22. Anti-Patterns to Avoid

| Anti-Pattern | Why It Is Dangerous | Better Solution |
| --- | --- | --- |
| Portal only has a Create DB button | No bindings, status, or lifecycle | End-to-end offering through READY and support |
| Treating provider available as app READY | Missing permissions, network, or secrets | Verify connectivity/binding within scope |
| Generating credentials into API/logs | Privilege leaks and hard rotation | Workload identity / secret references |
| Self-service sharing an admin account | Cross-team/environment over-privilege | Entitlements and dedicated service identities |
| Creating duplicate resources on HTTP timeout | Higher cost, ambiguous state | Idempotency + reconciliation |
| Rollback deleting a database that has data | Data loss | Distinguish partial success, approved cleanup |
| Using cache as the sole data source | Data loss on eviction/failure | Durable DB or transparent durability design |
| Promising queue "exactly once" for all side effects | Duplicate processing and business errors | Idempotent consumers, outbox/inbox |
| Disabling DLQ or having no owner monitor it | Poison messages stuck indefinitely | Retry policy, DLQ ownership, replay runbook |
| Public bucket for "easier uploads" | Data leak risk | Private bucket, scoped access, controlled signed URLs |
| Backups enabled without testing restores | May be unrecoverable | Restore drills, tiered RPO/RTO |
| TTL auto-deleting production too | Data loss or retention violation | Lifecycle by data class and approval |
| Measuring only created resource counts | Unknown whether apps can use them | Completion to READY, adoption, and cost |
| Copying every provider option onto the form | Complex UX and hard maintenance | Job-based presets and clear scope |
| Rebuilding database/broker engines | High cost and operational risk | Reuse suitable providers/operators |
| No upgrade/deprecation plan | Engine/runtime EOL and stuck consumers | Versioned offerings, migrations, and owners |
| Not separating dev/test and production | Misleading promises on backup, HA, data | Separate tiers, SLOs, and exclusions |

## 23. Quantitative Practice Exercise

You are a platform engineer designing data-service offerings for 12 application teams. The company already has IAM, a secret manager, managed database, queue service, object storage, and IaC; caching can be provided via a managed service.

In one month, you observe:

- 120 independent backing-resource creation needs after deduplicating retries.
- 84 needs fall within the current dev/test offering scope.
- 63 of the 84 eligible needs choose self-service.
- 54 of the 63 IDP journeys reach READY with valid bindings without platform intervention.
- 9 IDP journeys do not complete: 4 due to permission/network, 3 due to quota, 2 due to provider timeouts.
- 8 dev database instances and 4 dev caches are left behind after testing.
- A team needs to store test invoices and process emails asynchronously in order-api.

### Requirements

1. Select appropriate offerings for **order records, product cache, email sending, and PDF invoices**; state the rationale and data risks for each.
2. Write the minimum input list and READY conditions for a dev database.
3. Distinguish between **recommended defaults** and **mandatory guardrails** for size, IAM, secrets, backups, and quotas.
4. Design an asynchronous self-service API, error state, and idempotency key to prevent duplicate resources.
5. Define the division of responsibilities for database schema, cache invalidation, message idempotency, and bucket lifecycle.
6. Propose how to handle a **provider timeout after a resource has already been created**, without accidentally deleting data.
7. Calculate coverage, in-scope adoption, success among IDP journeys, and the overall self-served demand rate.
8. Set three outcome metrics and four guardrails for the pilot.
9. Draft a preliminary TCO table including support, backups, telemetry, retained storage, and cleanup.
10. Describe criteria for an offering to graduate from dev/test to production.

### 23.1. Calculation Guide

\[
\text{Coverage}=84/120=70\%
\]

\[
\text{In-scope adoption}=63/84=75\%
\]

\[
\text{Success among IDP journeys}=54/63\approx85.7\%
\]

\[
\text{In-scope self-service completion}=54/84\approx64.3\%
\]

\[
\text{Overall self-served demand rate}=54/120=45\%
\]

**Interpretation:** 85.7% success on started IDP journeys does not mean 85.7% of all demand was served. Analyze the 36 out-of-scope requests, 21 eligible requests that did not choose the IDP, and 9 incomplete journeys.

### 23.2. Design Hints

- **Order records:** Relational DB with transactions, schema migrations, least privilege, and tiered backups.
- **Product cache:** Cache with TTL/invalidation, not treated as the sole source of truth.
- **Background email:** Work queue with retries, DLQ, and idempotent consumers.
- **Test PDFs:** Private object storage with encryption, scoped IAM, and appropriate lifecycle.

For provider timeout errors, look up the resource by request ID/idempotency key before retrying, reconcile state, and proceed with binding if the resource already exists. Do not blindly create a new instance; do not delete an instance containing data before assessing risk.

Abandoned dev resources indicate the need for TTLs, owner notifications, and cleanup, while still protecting data per policy. When preparing for production, require appropriate RPO/RTO, restore tests, SLOs, on-call, data-class policies, migrations, and a support framework.

## 24. Checklist Before Publishing a Data Services Offering

| Question | Passing Evidence |
| --- | --- |
| Are JTBD and data types stated accurately? | Justified choice among DB/cache/queue/stream/object storage |
| Is the offering distinguished from provider/instance? | Clear capability catalog and service instance metadata |
| Does scope cover environment, data, tier, and exclusions? | No promising production when only dev/test is supported |
| Do users know which configuration to pick? | Understandable presets, alternatives, and quotas |
| Does READY mean usable? | Provider state + identity + network + binding |
| Does the API have idempotency and request status? | Retries do not create duplicates |
| Is partial failure handled? | Controlled resume, reconcile, or cleanup |
| Are IAM, secrets, network, and encryption appropriate? | No distributing shared credentials or admin privileges |
| Are ownership and auditing present? | Traceable actor, team, resource, and policy version |
| Are tiered backup/restore clear? | Retention, restore drills, RPO/RTO when committed |
| Does data have lifecycle and retention? | TTL, delete protection, and class-based approvals |
| Are rotation, scaling, and upgrades supported? | Runbooks, versioning, maintenance, and support |
| Are message semantics transparent? | Retry, DLQ, duplicates, ordering, replay per provider |
| Is object access controlled? | Private, scoped identity, policies, and lifecycle |
| Are monitoring and error support in place? | Metrics, alerts, correlation IDs, escalation |
| Are TCO/costs transparent? | Storage, backup, requests, egress, licenses, support |
| Are coverage/adoption/completion measured? | Accurate denominators, deduplicated retries, verified READY |
| Are guardrails preserved rather than traded for adoption? | IAM, quotas, owners, cost, orphan resources |
| Is there a retirement/deprecation path? | Deprecation, migration, revocation, and cleanup |
| Was it piloted in a verifiable scope? | Real developers completed jobs, outcomes and risks recorded |

## 25. Key Takeaways

- **Self-service backing services are lifecycle products**, not merely operations to create a database, cache, queue, or bucket.
- Choose the right resource type by **data semantics**: durable databases for transactions; caches for reproducible data; queues/streams for asynchronous work and events; object storage for blobs/files and lifecycle.
- Every offering must describe **audience, scope, presets, quotas, policies, READY conditions, support, and day-2 operations**. One provider can serve multiple tiers without sharing the same commitments.
- **API 202 Accepted does not mean the resource is usable.** Step-by-step status, identity/network/binding checks, idempotency, and reconciliation are required.
- Guardrails such as IAM, private networking, secret references, encryption, ownership, auditing, and retention must be enforced at trusted boundaries.
- Databases need backups **and** verified restores; caches need TTL/invalidation strategies; queues require understanding duplicates, ordering, and DLQs; object storage requires access, version, and lifecycle controls.
- Do not delete data just to roll back a failed workflow. Distinguish reproducible resources from critical state and design decommissioning by risk level.
- **Managed services do not replace the application team's responsibility** for schemas, message handlers, object contents, and business behavior. Platform, application, and provider need a clear responsibility matrix.
- Self-service can **increase costs** without quotas, TTLs, and cleanup. Measure completion alongside reliability, security, support, and TCO.
- Start with narrow offerings that work end-to-end; expand to production once operational evidence, data policies, RPO/RTO, SLOs, and support are proven.

**Self-check question:** If an IDP provisions PostgreSQL and a queue in 8 minutes, but the application cannot connect to the database, the queue repeatedly redelivers messages, and dev resources are never deleted, how would you change the READY contract, service binding, operational responsibilities, and guardrails before marking the offering "supported"?
