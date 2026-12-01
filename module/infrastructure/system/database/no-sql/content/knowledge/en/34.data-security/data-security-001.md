# Threat Modeling for Applications, Databases, and Administrative Tools

An application may use NoSQL to store orders, user profiles, and events. The API has HTTPS enabled and the database requires a password, yet an operations staff member might still use an administrative tool with overly broad permissions; a search endpoint might interpret user input as query operators; or a customer data backup might be readable from a misconfigured bucket. Each example sits at **a different trust boundary**, so merely "enabling database authentication" does not resolve all risks.

**Threat modeling** is a structured analysis approach for identifying assets to protect, actors and assumptions, data paths, trust boundary crossings, abuse scenarios, impact, and controls. This lesson belongs to the **Data Security** chapter of the **Database NoSQL** module, focusing on three layers that must be examined together:

1. **Application**: clients, APIs, authorization logic, sessions/tokens, input, caches, and integrated services.
2. **NoSQL Database**: collections/tables/keys, cluster/network, authentication, permissions, replicas, encryption, backups, CDC, and operations.
3. **Administrative tools**: consoles, CLIs, dashboards, query editors, migration scripts, technical accounts, administrative workstations, and permission-granting workflows.

The goal is not to list every conceivable attack. The goal is to produce a **model that can be tested, prioritized for remediation, and updated as the architecture changes**.

The system names, roles, paths, JSON, and Java code in this lesson are **hypothetical learning examples**, not complete security configurations or default descriptions of any specific vendor. Permission details and features must be verified against the actual product, version, and deployment.

## 1. Distinguishing Assets, Threats, Vulnerabilities, and Risks

Four concepts are often conflated:

- **Asset**: data, functionality, encryption keys, identities, or availability that needs protection.
- **Threat**: a situation or actor that can cause harm, such as an outsider reading another tenant's orders.
- **Vulnerability/weakness**: a condition that makes the bad event possible, such as the server trusting `tenantId` from the request without checking it.
- **Risk**: the likelihood and impact of a threat in the context of current controls.

Example:

~~~text
Asset: tenant T2's orders.
Threat: a tenant T1 user reads T2 data.
Weakness: the API uses a client-supplied tenantId.
Attack path: client -> API -> NoSQL query without principal binding.
Impact: PII leakage, contract violation, loss of trust.
Control: server-side tenant scope + database permission boundary.
Evidence: cross-tenant integration test + audit logs.
~~~

A database port may reside in a private network while the API still has an authorization flaw. Risk assessment must examine **the entire access path**, not just the firewall.

## 2. CIA Triad: Three Data Security Objectives

| Property | Meaning | Example in NoSQL |
|---|---|---|
| **Confidentiality** | Unauthorized parties cannot view data | PII is not exposed via API, backups, or logs |
| **Integrity** | Data is not modified without authorization or corrupted | Prices, balances, permissions, and order states remain accurate |
| **Availability** | The system serves requests when needed | Connections, CPU, or read capacity are not exhausted |

In practice, we also need:

- **Authenticity**: knowing which user or system a request truly came from.
- **Accountability**: being able to attribute actions to authorized identities with trustworthy audit logs.
- **Non-repudiation** when required by specific business or legal obligations.
- **Privacy**: collecting, storing, exporting, and deleting data according to purpose and regulations.
- **Safety/correctness**: not using stale or unauthorized data to make business decisions.

A backup feature that restores data but leaves backups public-read may increase availability while breaking confidentiality. All properties must be evaluated together.

## 3. Defining Scope Before Drawing Diagrams

A threat model should have a **bounded scope**:

~~~text
System: Orders and Inventory Service
Entry points: public API, worker queue, admin console
Stores: document DB, cache, event log, object storage backups
Environments: production region A, DR region B
Data: orders, addresses, inventory, payment references
Actors: customer, support operator, DBA, CI/CD, service accounts
Out of scope: payment provider internal systems (assumed external)
Review trigger: new admin export, database migration, new region
~~~

Explicitly record what is out of scope and **which assumptions must be verified**. For instance, "the cloud provider secures physical hosts" does not mean the provider is responsible for IAM policies or an application misusing keys.

An overly broad scope ("secure all NoSQL") tends to produce generic checklists; an overly narrow scope ("only the Orders collection") misses backups, consoles, and ETL pipelines that hold permissions to read the exact same data.

## 4. Assets to Protect: Beyond Database Records

Common asset categories:

| Category | Assets | Typical Impact |
|---|---|---|
| Customer data | Addresses, emails, purchase history, profile info | Privacy, compliance, reputation |
| Business data | Prices, stock, order state, ledger references | Integrity, revenue |
| Authentication credentials | API keys, JWT signing keys, client certificates | Compromise across multiple systems |
| Internal secrets | DB passwords, connection strings, encryption keys | Database/replica access |
| Administrative capability | Export all tenants, delete collection, change IAM | Very large blast radius |
| Backup/archive | Snapshots, CDC logs, data lake exports | Historical data exposure |
| Metadata | Collection names, schemas, indices, hostnames, topology | Aids system reconnaissance |
| Availability | API p99, DB read/write capacity, failover | Service disruption |
| Audit evidence | Access logs, admin activity trails, immutable events | Difficult post-incident investigation |
| Deployment pipeline | Migration scripts, images, package registry credentials | Tampering/supply chain |

**Secret keys and administrative permissions** are often more critical than a single table, because their exposure can open paths to multiple collections, tenants, environments, and backups.

## 5. Classifying Data by Sensitivity and Purpose

Before assessing threats, build a data inventory:

- Public: public product descriptions.
- Internal: operational configurations, PII-stripped metrics.
- Confidential: addresses, phone numbers, Order details.
- Highly restricted: secrets, security tokens, identity documents, or specially regulated data.
- Operational state: stock, payment status, idempotency outcomes.

These labels are **examples**; the organization must define its own policy. For each class, record:

1. Authoritative source.
2. Who may read, modify, delete, or export.
3. Retention and deletion policy.
4. Copies: cache, index, analytics, backups, logs.
5. Encryption/key ownership.
6. Permitted regions/tenants.
7. Consequences if data is lost, corrupted, or appears where unauthorized.

PII exposure cannot be fully modeled without knowing that PII also resides in search indices, CSV reports, or crash dumps.

## 6. Actors: Outsiders, Insiders, and Machine Accounts

A threat model must consider all actors that can interact with the system, without assuming everyone is an external attacker:

- Unauthenticated customers.
- Authenticated users with low privileges.
- Tenant A owners wanting to view Tenant B data.
- Support staff authorized to look up specific records.
- DBAs/SREs with cluster operations permissions.
- CI/CD bots and migration runners.
- CDC connectors/search-indexing workers.
- Partner services calling webhooks.
- A compromised workload.
- Departed employees or contractors whose credentials were not revoked.
- Outsiders who obtained a token, API key, or admin laptop.

The model must cover both **abuse of legitimate permissions** and **compromised identities**. An admin with permission to export data across all tenants can cause major impact without exploiting any database bug.

## 7. Data Flow Diagram (DFD): Mapping How Data Moves

An overview diagram:

~~~mermaid
flowchart LR
    USER["Customer"] -->|HTTPS| GW["API Gateway"]
    GW --> APP["Order API"]
    APP -->|NoSQL driver + TLS| DB[("Orders NoSQL")]
    APP --> CACHE[("Cache")]
    DB --> CDC["CDC / Outbox"]
    CDC --> BROKER[("Event log")]
    BROKER --> INDEX[("Search / reporting")]
    DB --> BACKUP[("Backup storage")]
    ADMIN["Admin staff"] --> CONSOLE["Admin portal"]
    CONSOLE --> APP
    DBA["DBA / Ops"] --> JIT["Privileged access gateway"]
    JIT --> DB
    CICD["Migration pipeline"] --> DB
~~~

This is a **data-flow view**, not an assertion that all connections in the system are permitted. For each arrow, ask: Who calls it? Which credential is used? What data flows through? Is there authentication, authorization, encryption, and auditing? Can it flow in reverse or be exported to files?

A good DFD should include **trust boundary names** and an endpoint inventory. Do not draw only the physical network while ignoring API authorization.

## 8. Trust Boundaries: Where Data Changes Trust Levels

Common boundaries:

~~~text
[Untrusted internet]
      |
      | Boundary A: public ingress / authentication
      v
[API workload]
      |
      | Boundary B: service identity / DB permissions
      v
[NoSQL production]
      |
      | Boundary C: CDC / derived data publication
      v
[Search, analytics, object storage]

[Admin workstation]
      |
      | Boundary D: privileged access / approval / audit
      v
[Admin tools -> DB or privileged API]
~~~

Important:

- A private network is not automatically an **authorization boundary**.
- TLS protects data in transit; it does not prove the caller **is authorized** to read a specific document.
- Service identity may be strong while the app queries the wrong tenant.
- Backup encryption does not guarantee bucket ACLs and decrypt permissions are right.
- An admin portal may have RBAC while a query editor bypasses API row-level checks.

Each boundary requires one or more **controls and verification evidence**.

## 9. Modeling Questions for a Data Flow

For the flow `GET /orders/O1001`, record:

1. Who initiates the request and where is authentication established?
2. How are identity and tenant from the token verified and propagated across services?
3. Can the object ID in the request point to another tenant?
4. Does the API enforce a server-side read scope?
5. Is the service's NoSQL credential allowed to read the entire collection?
6. What data types are used when turning input into filters?
7. Is there a cached version scoped by tenant/user?
8. Where do queries, indices, or logs contain PII?
9. Does the response strip unauthorized fields?
10. Do audit logs reveal anomalous access without leaking data?

These are **hypotheses to verify against code, configs, and tests**, not automatic answers like "we have JWT so it is safe."

## 10. STRIDE: A Threat-Category Analysis Framework

| STRIDE | Question | Example in a NoSQL System |
|---|---|---|
| **S — Spoofing** | Can an identity be impersonated? | Stolen service token connects to DB |
| **T — Tampering** | Can data be modified without authorization? | Admin script updates the wrong tenant |
| **R — Repudiation** | Can an action be denied due to missing evidence? | Data export occurs but audit log lacks actor |
| **I — Information disclosure** | Is confidential data exposed? | Public backup bucket or overly broad read IAM |
| **D — Denial of service** | Can resources be exhausted? | Unbounded NoSQL scan, hot partition |
| **E — Elevation of privilege** | Can higher privileges be obtained? | App credential holds administrative permissions |

STRIDE is a **prompting tool**, not an exhaustive checklist. A single threat can span multiple categories. For example, a stolen admin token is spoofing and also opens the door to information disclosure and tampering.

It is unnecessary to assign a STRIDE score to every database record; evaluate **processes, data stores, data flows, and trust boundaries** where attacks have realistic paths.

## 11. A Threat Scenario Must Be Specific Enough to Test

Writing template:

~~~text
ID: TM-012
Asset: tenant B's orders
Entry point: GET /orders/{id}
Actor: authenticated tenant A user
Precondition: knows or guesses a cross-tenant order ID
Threat: API queries by orderId without binding tenant
Impact: information disclosure
Existing controls: JWT verification, TLS
Missing control: record-level authorization query
Proposed control: server-derived tenant scope + deny-by-default
Evidence: integration test T1 cannot read T2 records
Owner: Order API team
Priority: high
Residual risk: admin path still needs separate review
~~~

A threat model is valuable when **every priority has an owner, a control, and verification**. "A bad actor could attack the database" is not specific enough to write a test or configure an IAM permission.

## 12. Risk Prioritization: Assessing Likelihood, Impact, and Preconditions

A relative approach:

| Impact \ Likelihood | Low | Medium | High |
|---|---|---|---|
| **Low** | Monitor | Scheduled remediation | Prioritize remediation |
| **Medium** | Monitor/reduce | Prioritize | Urgent |
| **High** | Prioritize | Urgent | Urgent |

This is a qualitative scale and does not replace organizational risk policy. When scoring, examine:

- Whether it is internet-facing or internal with controls.
- Whether an existing credential or network must be compromised first.
- Whether data leaked or modified affects one record or all tenants.
- Whether real auditing, alerts, and detection exist.
- Whether backups and recovery are viable.
- Impact on users, contracts, finances, and privacy.
- Likelihood of accidental operational error alongside intentional abuse.
- Whether existing controls have **actually been tested** or exist only on diagrams.

**Residual risk** after controls may differ from initial risk. Document risk acceptance decisions with an approver and review date; do not turn "low risk" into an excuse to stop monitoring.

## 13. Application-Side Threat Modeling: Authentication vs. Authorization

**Authentication** answers "who is calling?". **Authorization** answers "is this identity permitted to perform this action on this resource?".

For example, the API verified the JWT of user `u42` in tenant `t01`. That does not allow that user to read every Order in `t01`, much less Orders in tenant `t02`. An owner/customer ID, role, or relationship check may also be needed.

A common flaw:

~~~text
Authenticated user -> GET /orders/O999
Order O999 belongs to another tenant.
API queries only by orderId.
DB returns the record successfully.
~~~

What is missing is **object-level authorization**, even though authentication and TLS both work.

Controls:

- Derive user identity/tenant from a **trusted verified identity context**; never trust client body/query fields.
- Enforce permission rules by action and resource: read, update, export, delete.
- Check ownership/tenant boundaries server-side.
- Deny by default and separate support/admin privileges.
- Write policy tests for both allowed and disallowed resources.
- Keep the app's DB permissions minimal to reduce blast radius.

## 14. Multi-Tenant Isolation: Cross-Tenant Risks in NoSQL

NoSQL often optimizes queries by partition key. If the data model puts tenant as part of the key, **ensure the application always binds that tenant**.

Example:

~~~text
PK = TENANT#t01
SK = ORDER#O1001
~~~

Querying with `PK` **constructed by the server from identity** is much safer than accepting an arbitrary partition key from the client.

Illustrative Java example:

~~~java
public record PrincipalContext(
    String userId,
    String tenantId,
    java.util.Set<String> roles
) {}

public interface OrderRepository {
    OrderView findForTenant(String tenantId, String orderId);
}

public OrderView getOrder(
        PrincipalContext principal, String orderId) {
    OrderView order = repository.findForTenant(
        principal.tenantId(), orderId);
    if (order == null) {
        throw new NotFoundException();
    }
    authorization.requireCanReadOrder(principal, order);
    return order.toPublicView();
}
~~~

This is **pseudocode** and does not declare all classes and dependencies. A query with a tenant filter is one layer; a **resource-level policy** is still required if users within the same tenant cannot read every Order.

Testing: Tenant A reading an ID belonging to Tenant B; staff authorized for one tenant; switching tenant context after login; cache hits; search; and batch exports. An API using the right tenant key still has another vulnerability if an admin tool bypasses policies.

## 15. NoSQL Query Injection: Data Interpreted as Query Logic

**NoSQL injection** occurs when untrusted data is concatenated or interpreted into query structures without controlling types, field names, or operators.

Scenarios:

- Input strings parsed into filter objects.
- Clients controlling operators instead of only values.
- APIs accepting arbitrary aggregation stages or search DSLs.
- Table, collection, or sort fields taken directly from the request.
- String-concatenated queries without bound parameters.
- User-supplied structures altering authorization conditions.

The control is not blacklisting a few characters. **The server defines the query shape; the client may only supply typed, allowlist-validated values.**

### 15.1. MongoDB: Do Not Accept Arbitrary Raw Filters

Anti-pattern:

~~~javascript
// Does not constrain fields, operators, or tenant boundaries.
db.orders.find(clientSuppliedFilter);
~~~

Replace with:

~~~javascript
const trustedTenantId = authContext.tenantId;
const status = validateEnum(
  request.status, ["PENDING", "CONFIRMED", "CANCELLED"]);

db.orders.find({
  tenantId: trustedTenantId,
  status: status
});
~~~

`validateEnum` is pseudocode. In Java/Spring Data, bind typed values, allowlist sort/filter fields, and attach the tenant filter server-side. Check updates and deletes as well, not just GETs.

### 15.2. Other NoSQL Engines Also Carry Query-Structure Risks

- DynamoDB: SDK expression values/names must be built properly; clients must not choose arbitrary attributes.
- Cassandra/CQL: use prepared/bound statements for values; table/column identifiers must come from an allowlist.
- Elasticsearch/OpenSearch: restrict DSL, scripts, aggregations, sorts, fan-out, and tenant filters.
- Redis: build commands/keys from server-owned structures; never use input as arbitrary commands.
- Graph/document queries: cap traversal depth, procedures, and resource consumption.

Protect against **injection, authorization bypass, and resource exhaustion** together.

## 16. Mass Assignment: Prevent Users from Modifying Server-Owned Fields

A document contains:

~~~json
{
  "orderId": "O1001",
  "tenantId": "t01",
  "status": "PENDING",
  "discountPercent": 0,
  "approvedBy": null,
  "totalMinor": 240000
}
~~~

If a PATCH API applies every field from the request body directly, a user might affect `tenantId`, `approvedBy`, or `totalMinor`.

Controls:

1. Request DTOs contain only editable fields.
2. Build update expressions on the server.
3. Check permissions per action.
4. Perform conditional version/state checks.
5. Compute totals/prices from server-trusted sources.
6. Audit modifications to sensitive fields.
7. Do not accept arbitrary update operators from clients.

**Flexible NoSQL schemas do not mean APIs should accept uncontrolled update objects.**

## 17. Resource Exhaustion: Valid Queries Can Still Cause DoS

A syntactically valid request can be extremely expensive:

- CPU-intensive regex/filters.
- Unbounded full scans.
- High-cardinality aggregations.
- Unindexed sorts.
- Deep pagination offsets.
- Fan-out across many partitions/shards.
- Deep graph traversals.
- Exporting millions of rows inside an HTTP request.

~~~text
User is authorized to view reports.
API accepts arbitrary filters and date ranges.
A query scans the entire dataset.
100 concurrent requests drive up DB read queues.
Checkout p99 spikes even though the user has no DB credentials.
~~~

Controls: cost budgets, query templates, scan/time/byte limits, per-tenant/user rate and concurrency quotas, pagination, async report jobs, and separating reporting stores from OLTP.

**Requests-per-second limits alone are insufficient if a single request is massive.** Work and concurrency must both be bounded.

## 18. Caches and Search: Data Leakage Through Side Paths

An API may have correct authorization while the cache key omits the tenant:

~~~text
cache key = "order:O1001"
~~~

If object IDs are not globally unique or cached views depend on permissions, another tenant can read the wrong data. A search index might store private fields even when the source API omits them.

Threat scenarios:

- Cache keys missing tenant, user, or permission variants.
- Public CDN caches holding authenticated responses.
- Search queries missing tenant filters.
- Search indices containing internal notes, PII, or soft-deleted records.
- Delayed cache invalidation after permission revocation.
- CDC replay resurrecting deleted data.

Controls: separate private/public namespaces, request-time authorization, projection minimization, tenant filtering on **every** read path, versioned invalidation and deletion propagation, and integration tests for cache hits and search.

## 19. Application-Side Sessions, Tokens, and Credentials

Questions to check:

- Are tokens verified for issuer, audience, signature, expiry, and scopes?
- Are session cookies configured with appropriate protections?
- How are refresh, revocation, and logout handled?
- Do API keys have rotation, expiry, owners, and least privilege?
- Are secrets ever written to logs, traces, or source code?
- Are login abuse and credential stuffing controlled?
- Is service-to-service identity/mTLS enforced per the threat model?
- Do privileged sessions require MFA/step-up authentication?
- How are users belonging to multiple organizations constrained to a valid tenant context?

Never treat a user-provided `X-Tenant-Id` as proof of authorization unless bound to a verified identity. Successful authentication does not grant access to all data.

## 20. Webhooks and Async Workers Are Also Entry Points

~~~mermaid
flowchart LR
    PARTNER["External partner"] -->|Webhook| IN["Webhook handler"]
    IN --> Q[("Queue/Event log")]
    Q --> W["Worker"]
    W --> DB[("NoSQL source")]
~~~

Ask:

- Do webhooks validate signatures, timestamps, and replay windows?
- Do event IDs have deduplication/idempotency?
- Do payloads undergo schema/version validation?
- Do workers trust tenant values from unverified events?
- Do queue topic/consumer ACLs restrict who can publish and read?
- Do DLQs contain PII and are they protected?
- Can retries cause duplicate side effects?
- Do workers hold overly broad DB credentials?

**An internal queue does not automatically make a payload trustworthy.** Each boundary requires appropriate validation and authorization.

## 21. SSRF via Imports or Remote Fetches

An application that allows importing data from a URL or fetching external images can be abused to make the server call unintended resources.

Threat modeling:

- Are destination URLs/domains allowlisted by purpose?
- Are schemes, redirects, DNS resolution, and IP ranges controlled?
- Can it reach internal admin services or cloud metadata endpoints?
- Do egress firewalls/proxies restrict destinations?
- Could credentials accidentally be sent with the request?
- Are download bytes, duration, and redirect counts bounded?
- Do logs record redacted destinations for investigation?

A syntactically valid URL does not prove it is safe. Workloads holding DB admin credentials should never act as arbitrary remote fetch proxies.

## 22. Drivers/SDKs and Service Identity: The Path Into the Database

Drivers typically hold connection strings, credentials, TLS settings, topology discovery, and permission to send operations. When an app is compromised, the driver credential's permissions become part of the **blast radius**.

Scenarios:

- App credentials can read/write all collections.
- Connection strings containing passwords are logged or committed to repositories.
- TLS validation is disabled.
- Drivers connect to endpoints outside the intended network or region.
- Credentials run for years without rotation.
- Microservices hold permissions to create DB users or drop collections.
- Driver dependencies are outdated or lack provenance checks.
- SDK retries cause overload or duplicate writes.

Controls:

- Workload identity/secrets manager, rotation, and revocation.
- TLS + certificate validation, cluster member authentication.
- Separate credentials for read, write, migration, and admin.
- Network egress restrictions/private endpoints where appropriate.
- Least privilege per action and database/collection/keyspace.
- Dependency inventory, patch policy, and pinned/verified packages.
- Pool, retry, and query deadlines plus safe logging.

**A credential permitted to connect does not need database administrative privileges.** Authentication and operational permissions must be separated.

## 23. Direct Threat Modeling on the NoSQL Server

A table by entry point:

| Entry point | Threat | Controls |
|---|---|---|
| DB listener | Unauthorized direct access | Private networking, firewall, TLS, DB auth |
| Authentication | Credential leak/brute force | Rotation, secret policy, audit |
| Database roles | Privilege escalation or overly broad rights | Least privilege, periodic review |
| Collections/tables | Unauthorized edit/delete/export | Per-action authorization, backups, audit |
| Admin commands | Drop/alter/disable security controls | JIT, approval, separation of duties |
| Replication endpoints | Rogue node/traffic eavesdropping | Member auth, encrypted channels |
| Disk/snapshots | Out-of-scope raw data reads | At-rest encryption, key control |
| Backups/logs | Historical data exfiltration | Restricted IAM, retention, access logs |
| Extensions/plugins | Untrusted code/functionality | Hardening, provenance, patching |
| Availability | Hot partitions, disk exhaustion, overload | Quotas, rate limits, capacity |

**A role name does not tell you exact effective permissions.** You must verify permissions at the instance, database, schema, keyspace, table, collection, and command levels supported by the engine.

## 24. Least Privilege and Separation of Duties

An illustrative role matrix:

~~~text
order-api:
  read/write Orders required by app logic
  no user management, no drop DB

report-worker:
  read reporting projection
  no operational transaction writes

migration-runner:
  schema/index permissions only during approved window

support-operator:
  filtered admin API, no raw DB shell by default

dba:
  privileged admin operations
  JIT + audited session + approval for destructive changes
~~~

Controls:

1. Each service has its own identity; do not share a superuser.
2. Separate accounts, credentials, and policies between prod and non-prod.
3. Read-only jobs must not hold delete/update permissions.
4. Migration credentials use TTL/JIT or pipeline-only usage.
5. Backup accounts only need backup capabilities, not restore or drop permissions.
6. Sensitive changes require two-person review when impact warrants it.
7. Role assignments are reviewed and revoked periodically.
8. Maintain an emergency revocation procedure when a workload is compromised.

If the database lacks native row-level authorization, **do not assume app-level tenant filters are equivalent to DB-enforced isolation**. Supplement with data layout, testing, and permission partitioning at layers that can enforce them.

## 25. Network Segmentation and Zero-Trust Assumptions

A network model:

~~~mermaid
flowchart TD
    INTERNET["Internet"] --> GATEWAY["WAF / API Gateway"]
    GATEWAY --> APP["Application subnet"]
    APP --> DB["Private NoSQL endpoint"]
    OPS["Admin workstation"] --> ACCESS["JIT privileged gateway"]
    ACCESS --> DB
    DB --> BACKUP["Restricted backup endpoint"]
    DB --> CDC["Restricted CDC endpoint"]
~~~

Questions to ask:

- Does the database have any public listener or allow-all IP rules?
- Which app subnets truly need outbound DB access?
- Does the DB accept connections from developer laptops?
- Can staging environments reach the prod DB?
- How is cross-region replication encrypted and authenticated?
- Do network policies enforce east-west traffic?
- Do VPN/bastions enforce MFA and session recording per policy?
- Are backup/CDC paths unnecessarily exposed?
- Are egress restrictions in place for compromised workloads?

"Inside a VPC" is not enough if too many workloads can connect and every workload shares a DB password. Network segmentation **reduces intrusion reach**, but does not replace authentication and record-level authorization.

## 26. Encryption at Rest, in Transit, and Key Management

Three distinct concerns:

1. **In transit**: TLS protects connections among clients, apps, DB, replicas, and backup/CDC endpoints as supported.
2. **At rest**: encryption for disks, snapshots, object storage, and copies.
3. **Key management**: who can use, decrypt, rotate, or revoke keys, and logs of those operations.

Threat scenarios:

- Data is encrypted, yet a service account can read all plaintext.
- A backup bucket uses a key that too many roles can decrypt.
- The app logs plaintext PII before encryption.
- Encryption keys are stored alongside ciphertext in the source repo.
- Key rotation is untested and breaks backup restoration.
- Data passes through a connector without TLS.
- Field encryption leads the application to assume it can still query/index with the same semantics.

**Encryption does not replace authorization**; someone legitimately authorized to call decrypt can still abuse that privilege. The threat model must trace **key paths** and KMS/HSM/vault permission policies, not just check an "encrypted" box.

### 26.1. Field-Level Encryption and Searchable Data

Encrypting at the field level can reduce impact if DB storage is exposed, though querying, sorting, and aggregating on ciphertext depend on the scheme and engine. Do not assume all PII can be deterministically encrypted without affecting privacy leakage, key rotation, or query behavior.

Specify:

- Which threat is targeted: DBA seeing plaintext, storage theft, backup theft?
- Who holds keys: the app, client, or KMS?
- Which metadata still leaks: lengths, access frequency, deterministic equality?
- Rotation, re-encryption, and field migration procedures.
- Whether search tokenization or sanitized projections are needed.

## 27. Secrets and Credential Lifecycle

The threat model must follow the **full lifecycle**, not just storage:

~~~text
Create -> Distribute -> Use -> Rotate -> Revoke -> Audit -> Destroy
~~~

Control checklist:

- Never commit secrets to git, images, or test fixtures.
- Never put passwords/tokens in URL logs, metric labels, or error responses.
- Use a secrets manager or managed identity instead of hardcoding.
- Processes/containers see only the secrets they actually need.
- Never pass secrets to untrusted admin tools.
- Enforce TTLs/rotation/revocation and run key-rotation drills.
- When a credential leaks, know where it is used and the revocation order.
- Separate permission to read secrets from database administration permissions.
- Secrets for backup/DR have separate scopes and retention.
- Decommissioned service accounts are revoked and audited.

A secret "stored in a vault" is still risky if every pod in the cluster has permission to read it.

## 28. Backups, Snapshots, and Restores: Risk Persists in Copies

A NoSQL system may protect the primary database while leaving snapshots in object storage with looser IAM.

Data path:

~~~mermaid
flowchart LR
    DB[("Production NoSQL")] --> B["Backup job"]
    B --> S[("Snapshot/object storage")]
    S --> R["Restore job"]
    R --> DR[("DR / test environment")]
~~~

Questions:

- Who can create, read, download, copy, delete, and restore backups?
- Are encryption, key separation, and key lifecycle enforced?
- How are cross-region/cross-account backups authorized?
- Are versioning, immutability, or object lock enabled per policy?
- Are restores and RPO/RTO tested regularly?
- Can restoring into test environments expose PII?
- Does backup retention align with deletion and legal hold policies?
- Are access logs for download/copy/decrypt monitored?
- Could a ransomware actor delete both primary data and backups?
- Can an API or admin tool generate overly long-lived public signed URLs?

**A backup is a database copy containing extensive historical data**, so it sometimes needs stricter protection than daily read APIs. Threat modeling must include restoring into new environments, not just snapshot creation.

## 29. CDC, Event Logs, Search, and Warehouses: Expanding Exposure Points

CDC/event pipelines can replicate sensitive data across many systems:

~~~text
NoSQL source
  -> CDC connector
  -> broker topic
  -> search projection
  -> warehouse
  -> dashboard / exported reports
~~~

Threats:

- Event envelopes containing unnecessary PII.
- Topic ACLs allowing too many consumers.
- Consumer logs/DLQs holding raw payloads.
- Snapshot connectors running with overly privileged credentials.
- Search indices allowing queries across all tenant records.
- Warehouse analyst roles reading restricted fields.
- Data deleted in the source persisting in projections or archives.
- Rebuilding from an old snapshot resurrecting deleted records.
- CDC lag delaying permission or deletion enforcement.

Controls:

1. Data minimization and field masking at publisher/consumer.
2. Topic ACLs and encryption/integrity protection.
3. Separate identities per consumer.
4. Schema/version validation and idempotent event handling.
5. Retention/deletion propagation policies.
6. Restrict DLQ/error log access.
7. Lineage: know where data has been copied.
8. Reconcile permissions and deletions before publishing new projections.

**Derived data is not automatically safer than the source**; it is often overlooked in audits, retention, and incident response.

## 30. Logs, Metrics, and Traces: Telemetry Can Also Leak Data

A request may contain an order ID, email, address, or database connection string. If entire queries or requests are written to logs, telemetry becomes a data exfiltration channel.

Risks:

- Raw queries with parameters containing PII.
- HTTP Authorization headers or cookies being logged.
- Database exceptions printing secrets or URIs.
- Metric labels containing user IDs or tokens.
- Traces holding query payloads or raw documents.
- Admin export logs landing in an external system without quotas.
- Long-running debug profiling causing overhead and data exposure.
- People with access to observability logs having broader access than Orders permissions.

Controls:

- Structured logs with allowlisted fields and redaction.
- Template routes/normalized query shapes instead of raw parameter values.
- Never store secrets in metric labels.
- RBAC for logging/tracing systems.
- Retention and deletion policies, plus access audits.
- Sampling/rate limits to prevent logging-induced DoS.
- Protect security events and privileged access audits separately rather than mixing them entirely with debug logs.

Telemetry must aid incident investigation **without creating uncontrolled secret copies**.

## 31. Data Integrity and Concurrent Operations

Threat modeling does not only examine attackers reading data; corrupting data can cause financial loss or broken business logic.

Example of two concurrent requests reserving the last seat:

~~~text
Source: availableSeats = 1

Request A reads 1.
Request B reads 1.
A writes 0 and confirms.
B writes 0 and confirms.

Two confirmations for one seat.
~~~

This may be a **race condition** rather than a hacker, yet an attacker can intentionally amplify it. Controls:

- Atomic conditional writes/compare-and-set at the source.
- Transactions or reservation protocols suited to the engine and partition boundary.
- Stable idempotency keys for business intent.
- Authoritative validation at commit, never allocating inventory from stale caches.
- Auditing/quarantining unknown write outcomes.
- State machine transition validation.
- Safe retries on SDK timeouts.

**Integrity and concurrency control** are security components: an API allowing hundreds of parallel requests can break invariants even when every request is authenticated.

## 32. Data Retention and Right-to-Delete in the Threat Model

A piece of data may reside in:

- Document source, replicas.
- Search index, cache.
- Event log/CDC.
- Warehouse, analytics extracts.
- Backup snapshots.
- Report CSVs, temporary files.
- Debug logs, tracing spans.
- Developer test data.

A deletion or processing-restriction request may not mean immediate erasure from every backup under all laws; policy depends on legal obligations, evidence preservation, and technical constraints. However, **there must be a clear retention/deletion contract for every copy**, not just deleting the document at the source.

Threat scenario: a person's profile is deleted from the source, and later an operator rebuilds search from an old snapshot, accidentally restoring the profile to public search. Tombstones/deletion suppression, pipeline policy checks, and post-rebuild verification are required.

## 33. Managed NoSQL and Shared Responsibility

With a managed DB, the provider may manage hardware, some patches, availability primitives, and encryption defaults; **the customer remains responsible** for IAM, query authorization, tenant isolation, data lifecycle, configurable backups, network policies, and app logic.

Threat modeling must document:

- Who configures network endpoints and public access?
- Who manages credentials/IAM, grants, and KMS keys?
- Who controls backup destinations and retention?
- Who governs query/index costs and resource limits?
- What provider audit logs/service events exist?
- Does the provider expose OS/storage control points or not?
- Which parts cannot be observed/controlled and need compensation in the app/SDK?
- How does incident escalation to provider support work?

Never claim "it is a cloud service so it is secure by default." **Actual configuration and permissions still define the attack surface.**

## 34. Administrative Tools Are a Separate Attack Surface

A system may deploy APIs with least privilege while DBAs/superusers use tools with very broad permissions:

~~~mermaid
flowchart LR
    STAFF["Support / DBA"] --> PORTAL["Admin web portal"]
    PORTAL --> PRIV["Privileged API"]
    PRIV --> DB[("Production NoSQL")]
    DBA["DBA laptop"] --> BASTION["Access gateway"]
    BASTION --> DB
    CICD["CI/CD migration job"] --> DB
    VENDOR["Third-party support tool"] --> PORTAL
~~~

Points to model:

- Who uses the console, and is authentication/MFA enforced?
- Does the console query through a **business API with authorization** or raw DB credentials?
- Can batch updates, deletes, exports, or user management run from the console?
- Does it default to access across all tenants/regions?
- Does the tool store query history, clipboard data, exports, or screenshots?
- How long before sessions expire, and who can use an unlocked workstation?
- Are destructive actions audited and approved?
- What permissions do third-party consoles/plugins hold?
- Are break-glass mechanisms protected and tested?

**An admin tool is not safe merely because its users are internal employees.** Stolen credentials, human error, and abuse of privilege are three independent risk categories.

## 35. Admin Portals: Functional Permissions and Data Scope

For example, a support agent should only view Orders of the tenant they are assigned to, not download all data.

RBAC/ABAC must distinguish:

| Permission | Description | Recommendation |
|---|---|---|
| View one order | Look up an authorized Order | Scope by tenant/case |
| Search orders | Search within job scope | Server-side filter, rate limit |
| Export list | Bulk download | Approval, data minimization, audit |
| Change order status | Modify business state | Business command + invariant |
| Delete personal data | Execute deletion workflow | Specialized controlled flow |
| View secrets | Access credentials | Excluded from support portal |
| Database schema change | Index/collection/keyspace | Migration pipeline role |
| Grant permissions | Grant admin rights | Separate identity governance |

A single `ADMIN=true` flag is usually too broad. **Capability-based permissions** and resource constraints reduce blast radius when an account is compromised.

Policies must be enforced **on the backend**; hiding buttons in the UI only changes the experience and does not block direct HTTP requests.

## 36. Query Consoles / DB Shells: Risks from Arbitrary Query Execution

Query editors are very useful for diagnostics but dangerous because users can:

- Read many collections/tenants they do not need.
- Run full scans, joins/traversals, or expensive aggregations.
- Perform large-scale bulk updates/deletes.
- Alter indices, roles, or server configurations.
- Export raw PII to personal machines.
- Run scripts copied from untrusted external sources.
- Bypass application-layer validation and business invariants.

Controls:

1. Default to read-only for support queries.
2. Scope to appropriate reporting/replica nodes, not the primary for heavy scans.
3. Timeouts, row limits, bytes scanned, and concurrency quotas.
4. Separate DDL/destructive permissions from read permissions.
5. Use query templates/allowlists for support users where possible.
6. Require approval or JIT elevation for risky operations.
7. Log actor, reason, scope, time, and outcome without leaking PII.
8. Maintain rollback/backups/snapshot points and dry-run where the engine supports it.
9. Never treat GUI extensions/plugins as trusted by default.
10. Never let query editors store plaintext credentials on shared workstations.

**Administrative tools can bypass every API guardrail**, so equivalent or stronger controls must be enforced at the DB layer, access gateway, and process level.

## 37. Just-in-Time (JIT) Privilege and Break-Glass

**JIT access** grants elevated permissions for a short duration, for a specific purpose, with auditing.

An illustrative workflow:

~~~text
Operator requests prod read-only diagnostic access
  -> verify identity + MFA/step-up
  -> select ticket/incident and scope
  -> approval or automated policy decision
  -> short-lived credential/session
  -> session audit + action controls
  -> automatic revoke on expiration
~~~

Destructive operations may require separate elevation, shorter durations, and scope confirmation.

**Break-glass** is an emergency access path when normal authentication/approval systems are unavailable. It must:

- Have a very limited number of holders/credentials.
- Be protected with independent controls and stored per policy.
- Record and monitor every use.
- Trigger automatic alerts and post-use review.
- Have a revoke/rotate procedure after the incident.
- Be drilled so teams know it works in emergencies.

Never turn break-glass into a routine admin account used for convenience.

## 38. Admin Exports: High-Volume Data Leakage Paths

Exporting carries higher risk than point lookups because it can create **a copy of an entire sensitive dataset**.

Data flow:

~~~text
Admin requests report
  -> server verifies role, tenant scope and reason
  -> durable background export job
  -> data source / reporting projection
  -> temporary encrypted artifact store
  -> short-lived authorized download
  -> audit / cleanup at retention deadline
~~~

Threat scenarios:

- A user allowed to view 1 Order can trigger an export API for the whole tenant.
- Query filters omit server-side tenant predicates.
- Download URLs are public or remain valid too long.
- CSV files contain unmasked PII.
- Exports remain on local machines or shared drives long-term.
- One user triggers many exports causing DoS.
- Report job status has an IDOR exposing another user's artifact.
- Queries hit the DB primary and slow down checkout.
- Artifacts are backed up or replicated beyond intended retention.

Controls: per-export authorization, quotas, bounded filters/time ranges, approval when needed, encryption, short-lived URLs, file audits, tenant-scoped job IDs, expiration/cleanup, and restricted object storage IAM.

Do not equate "hidden field in UI" with "export excludes that field." Export serializers must select permitted fields independently.

## 39. Bulk Updates/Deletes: Mistakes Are Threats Too

An operator can inadvertently run an update with an overly broad filter:

~~~text
Intended:
  update only tenant=t01 AND status=PENDING

Mistake:
  filter only status=PENDING

Impact:
  many tenants' records changed.
~~~

The threat model must account for **human error**, not just attackers.

Controls:

- Scoped query helpers binding tenant from the authorized context.
- Require explicit target count previews and dry-runs where appropriate.
- Cap records per batch, rate, and deadline.
- Two-person approval for large-scale changes.
- Conditional version/state transition checks.
- Backups/restore or compensating plans.
- Immutable audit of actor, filter scope, and change ticket.
- Separate staging/test from production and make the active environment unmistakable.
- Stop/pause controls and anomaly alerts.

Avoid relying on "Are you sure?" confirmation dialogs as the sole control; someone can click through by mistake when permissions and scope bounds are missing.

## 40. Admin Workstations and Paths to Production

An admin laptop or workstation can be the weakest trust boundary even when the database is encrypted and inside a private subnet.

Threat scenarios:

- Lost laptop holding saved connection profiles/credentials.
- Hijacked browser session or SSO token.
- Clipboard holding PII or secrets.
- Console access from unmanaged devices.
- Browser extensions reading admin page content.
- SSH private keys shared among staff.
- Production access from unexpected networks.
- Screen recordings/exports saved to uncontrolled locations.
- Departed personnel retaining cloud/DB permissions.

Controls: managed device posture, disk encryption, phishing-resistant MFA where appropriate, short-lived credentials, device-bound access, bastion/privileged access gateways, session logging, conditional access, automated offboarding, and regular access reviews.

**Do not store long-lived production credentials in IDE/GUI client configuration files** when JIT/session credentials can be used.

## 41. CI/CD and Migration Runners: The Data Supply Chain

A migration script can alter indices, modify schemas, backfill data, and grant permissions. If the pipeline or artifact is tampered with, an attacker can affect the DB directly.

Questions:

- Who can merge/approve migration code?
- Which CI runners have network access and prod secrets?
- Do build artifacts have provenance, signatures, or hashes?
- Are dependencies/packages pinned, scanned, and updated?
- Are branch protections and reviews enforced?
- Do migrations have idempotency, rollback, and stop conditions?
- Are schema migration permissions granted only while running?
- Do jobs cap concurrency and connection pools?
- Do migration logs record data or credentials?
- Are environment/tenant scope, dry-runs, and planned maintenance windows enforced?

Defense-in-depth controls:

~~~text
Protected source branch
  -> code review
  -> signed/reproducible artifact where feasible
  -> restricted deployment identity
  -> scoped JIT migration grant
  -> rate-limited migration
  -> audit + post-deploy verification
  -> revoke elevation
~~~

A reviewed migration can still contain logic bugs, so a rollback plan and rate limits are needed; a strong pipeline where any developer can edit workflow files without protection still carries supply-chain risk.

## 42. Multi-Environment Administration and Misconfiguration

Common incidents:

- Using a production connection string in staging.
- Pushing unencrypted prod backups into test environments.
- Copying PII to a laptop for debugging.
- Running seed/reset scripts against the wrong cluster.
- Staging roles having trust policies allowing prod access.
- Admin dashboards failing to clearly display environment and region.
- Sharing encryption keys/secrets between dev and prod.
- Opening a temporary firewall rule and forgetting to close it.

Controls:

- Separate accounts, projects, VPCs, and credentials per environment.
- Clearly mark production UI/CLI contexts; base confirmations on identity/target.
- Default-deny cross-environment paths.
- Use synthetic/anonymized data in testing.
- Require CI approvals for production changes.
- Automated checks for IaC drift and policy misconfiguration.
- Automatic expiry for temporary access rules.
- Audit every restore or copy of production data elsewhere.

A **realistic threat model** must include "after-hours" operational paths and DR/test environments, where permissions and data are often copied with weaker controls.

## 43. Third-Party Admin Tools and Plugins

A dashboard, database GUI, or SaaS data exploration tool may require DB credentials or API tokens.

Evaluate:

- Does it need read-only access or write/admin capabilities?
- Are data/queries routed through a vendor backend?
- What OS/container privileges does any local agent run with?
- Does it store passwords, query history, exports, or screenshots?
- Does it support SSO/SCIM/offboarding and auditing?
- Are regions, retention, and subprocessors contractually bounded?
- If the vendor is compromised, what is the blast radius across databases?
- Can a temporary scoped credential be issued instead of a full admin password?
- Are network egress restrictions and supply-chain reviews in place?

Do not randomly install a GUI extension on a workstation holding prod credentials without reviewing the extension's permissions. For tools that do not need raw data, prefer **read-only APIs/reporting projections** over direct source connections.

## 44. Audit Trails: Record Enough for Accountability Without Leaking Data

An audit event for an administrative operation might look like:

~~~json
{
  "timestamp": "2026-11-14T10:00:12Z",
  "actorType": "human",
  "actorRef": "operator-opaque-42",
  "action": "EXPORT_ORDERS",
  "resourceType": "orders",
  "scope": {"tenant": "t01", "dateRangeDays": 30},
  "ticketRef": "INC-204",
  "decision": "ALLOWED",
  "jobRef": "export-job-119",
  "result": "COMPLETED"
}
~~~

Record:

- Who/what identity and role/session.
- Action + target scope and environment.
- Authorization decision, approval/ticket.
- Timestamp and outcome.
- Correlation/trace/job IDs.
- Monitoring unit able to detect anomalies.

Do not log raw PII or secrets into audit payloads unnecessarily. Enforce **append-only/tamper-resistant access policies** and appropriate retention so a user under investigation cannot easily erase their tracks.

Audit logs are only useful if **reviewed, alerted on, and owned**, not merely "enabled."

## 45. Detecting Suspicious Events via Metrics, Logs, and Alerts

Signals to monitor:

- DB login failures or unknown source IPs.
- Sudden spikes in granted permissions or credential rotation failures.
- Admin access outside normal hours per policy.
- Unusual export data volumes.
- Full-scan/read capacity spikes following an admin query.
- High update/delete counts spanning multiple tenants.
- Unusual backup download/copy/decrypt activity.
- API cross-tenant denials and enumeration patterns.
- NoSQL query execution timeouts and expensive query shapes.
- Audit logging disabled or logs stopping delivery.
- Deleted records reappearing in CDC/search.
- New public endpoints, firewall rules, or IAM policy drift.

A good alert carries **enough data to investigate, an owner, a severity, and a runbook**. Do not treat a single anomaly signal as proof of a malicious actor; it might be valid maintenance. Build escalation by impact and cross-check against tickets, approvals, and deployments.

## 46. MongoDB: Modeling Collections, Roles, and Admin Paths

A hypothetical MongoDB system:

~~~text
order-api -> MongoDB Orders
support-api -> filtered business API
DBA -> privileged gateway -> MongoDB admin
CDC connector -> change stream -> search index
Backup agent -> encrypted snapshot storage
~~~

Questions:

- Do connection strings expose credentials in logs or container env dumps?
- On which databases/collections is the app DB user granted roles, and does it have admin/DDL rights?
- Are MongoDB authentication and TLS/member authentication properly configured?
- Does a collection hold multiple tenants while app filters rely solely on the request body?
- Which aggregation pipeline stages/operators can clients select?
- Do profiler/slow query logs contain PII?
- What credentials and resume/access scope does the change stream consumer use?
- Are backup snapshots restricted for download and decrypt?
- Can admins using the shell run bulk updates/drops, and how is that audited?
- Are query scans bounded by `maxTimeMS`, rate/concurrency limits, and dedicated reporting paths where appropriate?

An example **authorization decision**:

~~~text
order-api role:
  allowed: read/write required collections
  denied: role management, cluster admin, unrelated databases

support staff:
  allowed: filtered API actions in assigned tenant/case
  denied: raw database credentials

migration pipeline:
  allowed: scoped schema/index changes during approved window
~~~

Actual RBAC mechanisms depend on supported deployment/roles; if DB-level per-tenant isolation is required, evaluate schema/data placement or separate databases/clusters per business needs rather than assuming every MongoDB role provides native row-level filtering.

## 47. DynamoDB: IAM Policies, Item Identity, and Streams

DynamoDB uses IAM/resource policies and service/account-level features. The threat model should examine:

- Which tables/indices is the API role allowed to act on?
- Do conditions restrict partition keys/tenants per the actual design?
- Can the application pass another tenant's key into `GetItem/Query`?
- Do GSI queries carry sufficient tenant constraints?
- Are unnecessary table scan/export permissions granted?
- What IAM permissions are granted for backup/export-to-object-storage?
- Can Streams consumers read the entire stream when they only need a subset?
- Are KMS key policies and decrypt permissions scoped beyond the DB role?
- Can SDK retries during throttling cause DoS or duplicate business outcomes?
- Have IAM condition logics been tested with both allow and deny policies?

Access pattern example:

~~~text
Table Orders:
  PK = TENANT#t01
  SK = ORDER#O1001

API:
  builds PK from verified principal tenant.
  does not accept arbitrary PK from request.
  checks action and record-level policy.
~~~

To **enforce tenant isolation at IAM as well**, verify which APIs/actions/keys support policy conditions and how they apply to GSIs, transactions, scans, or batch operations. Never treat one generic condition as sufficient for every DynamoDB call.

## 48. Cassandra/ScyllaDB: Keyspace Roles, CQL, and Operations

Threat scenarios:

- Service accounts having permissions across all keyspaces.
- CQL query builders concatenating strings instead of binding values.
- Operators running schema/repair commands on the wrong cluster.
- Clients using consistency levels that violate business contracts.
- Network access allowing unrelated internal hosts to reach the cluster.
- Exposed JMX/management APIs or metrics endpoints.
- Unencrypted or exfiltrated snapshot/SSTable backups.
- Tombstone/large partition scans abused for DoS.
- CDC/repair pipelines holding broad permissions without retention/deletion controls.

Controls:

- RBAC/permissions per engine and version capabilities.
- Prepared/bound CQL statements for values; allowlisted identifiers.
- Appropriate client-to-node and node-to-node authentication/TLS.
- Network ACLs/firewalls and operator access gateways.
- Quotas and auditing for repair/compaction/backups.
- Protected snapshots and filesystem access.
- Partition-aware query limits and capacity monitoring.
- Separate permission models for application, repair agent, backup job, and DBA.

**Do not use "we already have Cassandra consistency level LOCAL_QUORUM" as an answer for authorization.** Consistency and security are orthogonal axes.

## 49. Redis: ACLs, Cache Data Scope, and Command Surface

Redis can act as a cache, session store, queue, or database depending on design. The threat model must **identify Redis's actual role**.

Risks:

- Redis listeners reachable from outside trusted networks.
- App credentials allowed to execute unnecessary commands.
- Keys containing PII/tokens enumerated via admin/debug tools.
- Key naming lacking tenant scope causing cross-tenant leakage.
- Excessive data evicting critical session/coordination keys.
- CPU-heavy commands or full keyspace scans causing DoS.
- Persistence/replication/backups retaining secrets beyond retention limits.
- Applications treating stale cache values as authoritative.
- Monitoring tools displaying sensitive keys/values.
- Operational credentials shared across all microservices.

Controls:

- ACLs restricting commands and key patterns to exact capabilities.
- TLS/auth/network restrictions matching the deployment mode.
- Never embed raw secrets in key names or logs.
- Separate namespaces/instances for data classes with different trust levels.
- Memory/eviction policies and request rate limits.
- Encrypted backups/persistence and access auditing.
- Do not rely on keyspace notifications as a durable audit/replay log.
- Define the correctness contract when the cache is down.

A multi-purpose Redis instance can overlap permissions: **a bug in a cache module must not grant the ability to delete durable coordination state**.

## 50. Search / OpenSearch / Elasticsearch: Support Queries and Index Security

Search engines are often **copies that can hold more PII than users see**. Threat paths:

- Public search endpoints omitting tenant filters.
- Client-controlled raw search DSL with expensive scripts/queries.
- Support tools allowing wildcard searches across all accounts.
- Index mappings containing private fields unnecessary for search.
- Search snapshots retained beyond retention policies.
- Reindexing from old source snapshots resurrecting soft-deleted/private records.
- Dashboard plugins with permission to read multiple indices.
- Bulk indexing logs/DLQs containing sensitive payloads.
- Query templates failing to recheck user permissions when indices are stale.

Controls:

- Index only fields required for the use case.
- Authorization at the search-serving API, with server-side tenant scoping.
- Dedicated read-only roles/query patterns for support.
- Bounds on depth, size, aggregations, sorts, and pagination.
- Secure query templates and per-user quotas.
- Read model freshness and delete/tombstone propagation.
- ACLs for dashboards, snapshots, and reindex jobs.
- Cross-tenant query tests after every schema/index migration.

Do not assume a search engine is "read-only" and needs no security: reading datasets at scale is a sensitive capability.

## 51. Threat Register: An Actionable Risk Table

A sample table:

| ID | Boundary | Threat | Impact | Priority Control | Evidence | Owner |
|---|---|---|---|---|---|---|
| TM-01 | Client → API | Reading another tenant's Order | High | Server-enforced tenant/object auth | Cross-tenant integration tests | API team |
| TM-02 | Input → query | NoSQL query injection | High | Typed allowlisted query builder | Negative query tests | API team |
| TM-03 | API → DB | Over-privileged credential | High | Split service roles | Role policy review | Platform |
| TM-04 | Admin → DB | Bulk delete with wrong scope | High | JIT + two-person approval + limits | Dry-run/audit test | DBA |
| TM-05 | DB → backup | Public backup/download | High | Restricted IAM/KMS/retention | Access analyzer + restore drill | Security |
| TM-06 | CDC → search | PII resurrected after delete | High | Tombstone/deletion propagation | Rebuild privacy test | Data team |
| TM-07 | Report export | Downloading another tenant's file | High | Job-scoped RBAC + signed URL expiry | Download authorization test | Admin team |
| TM-08 | Admin laptop | Stolen persistent DB key | High | Device policy + short-lived credential | Revocation drill | IT/Security |
| TM-09 | Query console → DB | Scan causing DoS | Medium/high | Query budgets + pool isolation | Load test OLTP p99 | SRE |
| TM-10 | Logs → observability | Secret/PII leakage | High | Redaction + RBAC | Log sampling/secret scan | Platform |

Each row needs **tracking status, due date, test reference, and residual risk**. This table is an example, not a conclusion that a learner's system actually has these flaws.

## 52. Attack Trees: From Attacker Goal to Paths

Take the abstract goal **"read Orders data outside permitted scope"**:

~~~mermaid
flowchart TD
    GOAL["Unauthorized Order Read"] --> A["API authorization flaw"]
    GOAL --> B["Compromised DB credential"]
    GOAL --> C["Exposure via backup/export"]
    GOAL --> D["Leak via search/cache"]
    A --> A1["Missing tenant filter"]
    A --> A2["Unchecked object ownership"]
    B --> B1["Over-privileged credential"]
    B --> B2["Exposed secret"]
    C --> C1["Misconfigured artifact ACL"]
    C --> C2["Unscoped admin export"]
    D --> D1["Wrong cache key scope"]
    D --> D2["Search query missing filter"]
~~~

The diagram highlights **multiple paths to the same impact**. Blocking path A is insufficient if B, C, or D remain open. Leaf nodes of the tree should become tests or control assessments.

Detailed exploit steps are not needed to build a strong threat model. What matters is **which trust boundary is violated and which outcome must be prevented**.

## 53. Mapping Threat → Control → Verification

A guiding flow:

~~~text
Threat statement
   -> prevention control
   -> detection control
   -> recovery control
   -> evidence/test
   -> owner and review cadence
~~~

Example TM-07: a user downloads another tenant's report file.

- **Prevention:** the export job stores the authorized tenant scope; every GET job/download revalidates principal and scope.
- **Detection:** audit cross-tenant denials and unusual downloads.
- **Recovery:** revoke signed URLs, disable compromised accounts, delete affected artifacts, notify per process.
- **Evidence:** integration test verifying user A cannot read B's job; expired/rotated URL fails; audit logs are complete.
- **Owner:** Admin API team + storage security owner.
- **Review:** when adding export endpoints, changing IAM, changing job stores, or modifying permissions.

A control written in documentation without evidence is hard to distinguish from an unimplemented assumption.

## 54. Test Design: Security Tests Must Cross the Right Boundaries

Valuable tests:

1. User A GETs/UPDATEs an Order belonging to user B in the same tenant without permission.
2. Tenant A cannot GET/SEARCH/EXPORT Tenant B's data.
3. API rejects raw query operators not in the allowlist.
4. Update DTO ignores/rejects server-owned fields.
5. Read-only DB credentials cannot execute write/admin commands.
6. Migration accounts only work within the granted scope and window.
7. Admin export job downloads must re-verify authorization.
8. Expired signed URLs cannot download artifacts.
9. Backup IAM roles cannot download/decrypt outside policy.
10. Search/rebuilds do not resurrect deleted records.
11. Log sanitizers do not emit raw secrets/tokens/PII to stdout/traces.
12. Heavy admin queries do not push OLTP p99 past its safety budget.
13. User permission revocation takes effect per contract across cache and search.
14. When a support operator switches tenants, all queries enforce the valid new scope.
15. Break-glass usage is audited, alerted, and auto-revoked.

Tests must include positive cases to verify legitimate access still works. **A single denied test does not prove policy completeness**; cover the matrix of roles × actions × resources × scopes.

## 55. Threat Modeling Workshop: A Session with Actionable Outputs

An effective session includes a backend engineer, DBA, SRE/platform engineer, security engineer, data engineer, and business process owner.

**Before the meeting:**

- Gather DFDs, data inventory, and current roles.
- List APIs, DBs, caches, event logs, admin tools, and backup paths.
- Confirm scope, assumptions, trust boundaries, and environments.
- Pick high-impact flows: checkout, admin export, account deletion.

**During the meeting:**

1. Trace a request from client to source and all copies.
2. Identify assets, actors, and boundaries for each process/store/flow.
3. Use STRIDE and misuse cases to write concrete threat statements.
4. Assess impact, likelihood, and deployed controls.
5. Add prevention/detection/recovery for each significant threat.
6. Assign owners, deadlines, and evidence/tests.
7. Record assumptions that still need proof.

**After the meeting:**

- Move threats into the backlog and track state.
- Add negative security tests, policy checks, alerts, and runbooks.
- Verify assumptions against real IAM, backups, and roles.
- Re-review when architecture or permissions change.

A good threat modeling session yields **executable actions or verified assumptions**, not just slides full of hacker icons.

## 56. Reusable Threat Model Document Template

~~~yaml
system: orders-nosql-platform
scope:
  environment: production
  included:
    - public-order-api
    - order-database
    - support-admin-portal
    - search-projection
    - backup-export
  excluded:
    - third-party-payment-provider-internals
assets:
  - order-customer-pii
  - reservation-integrity
  - db-admin-credentials
trustBoundaries:
  - id: public-to-api
  - id: api-to-database
  - id: admin-to-privileged-access
  - id: database-to-backup
threats:
  - id: TM-01
    boundary: public-to-api
    scenario: cross-tenant-order-read
    impact: high
    likelihood: medium
    control: server-enforced-tenant-and-object-auth
    verification: cross-tenant-integration-tests
    owner: order-api-team
    state: planned
reviewTriggers:
  - new-admin-export
  - new-data-store
  - permission-model-change
  - backup-region-change
~~~

This is a **decision-recording template**, not a direct configuration for MongoDB, Redis, or IAM. The document must link DFD versions, policy sources, test results, incident runbooks, and residual risks.

An unverified assumption should be recorded explicitly:

~~~text
Assumption:
  "Only backup service can download DB snapshots."

Evidence:
  inspect identity/resource/KMS policies;
  test denied access from non-backup role;
  verify audit events for download and decrypt.
~~~

Never write **"secured"** simply because that is what the diagram intends.

## 57. Tabletop Exercise: A Suspected Compromised Admin Credential

Scenario: security monitoring detects that a privileged credential may have been exposed from an admin workstation, with no confirmed proof of data exfiltration yet.

Questions:

1. Who owns the credential, and which DBs/regions/tenants can it access?
2. Can it be revoked/rotated without breaking other applications?
3. Are there active short-lived sessions/tokens that must be closed?
4. Are there audit logs of admin queries, exports, IAM changes, and schema changes?
5. What do snapshot download/decrypt logs show?
6. Which search/CDC/warehouse copies might have been accessed?
7. Is there evidence of data modification/deletion or read-only access?
8. How must logs, configurations, and evidence be preserved?
9. Can heavy exports be paused while keeping OLTP serving?
10. Who owns incident command, privacy/legal review, and communications?
11. How do we verify integrity after containment?
12. What long-term controls reduce blast radius (JIT, role split, device policy)?

Do not delete audit logs or arbitrarily reset infrastructure before agreeing on evidence preservation. Containment must balance continuity and forensic needs.

## 58. Runbook When Unauthorized Data Access Is Detected

System-level procedure:

1. **Triage:** verify the alert, principal, timestamp, source, and data type.
2. **Scope:** identify potentially affected credentials, permissions, tables, tenants, and copies.
3. **Contain:** revoke/rotate or restrict sessions/network routes per emergency procedure.
4. **Preserve evidence:** protect audit logs, traces, access events, and configuration snapshots.
5. **Assess impact:** determine what data was read/modified/deleted and whether backups/exports were involved.
6. **Protect integrity:** temporarily block risky operations and reconcile facts/versions if data was modified.
7. **Recover:** restore permissions and data per protocols/sources of truth.
8. **Validate:** run authorization tests, policy denies, audit coverage, and business invariants.
9. **Communicate:** follow security, privacy, and compliance notification processes.
10. **Improve:** fix root causes and update the threat model, alerts, and ownership.

A read-only breach can still be severe due to confidentiality. A write compromise can cause integrity loss without leaking PII; classify incidents accordingly.

## 59. When Must the Threat Model Be Updated?

Common triggers:

- Adding a public API, webhook, or partner integration.
- Adding a NoSQL engine, cache, search index, or region.
- Moving to shared multi-tenant collections.
- Opening an admin console, query editor, or report export.
- Changing IAM/SSO/service accounts/secrets rotation.
- Adding backups, warehouses, CDC replays, or data pipelines.
- Adopting a new vendor GUI/plugin/SaaS tool with access rights.
- Changing drivers, auth policies, query DSLs, or feature permissions.
- Adding batch jobs authorized to scan large amounts of data.
- Indexing additional sensitive fields or changing retention/deletion policies.
- Incidents, audits, pentests, or compliance reviews.
- Changes in team access or ownership.

Version the threat model alongside the architecture: DFD revision, owners, review date, open risks, and evidence links. **A model written once and forgotten creates a false sense of security after the system evolves.**

## 60. Common Misconceptions

| Misconception | Why It Is Wrong | Right Approach |
|---|---|---|
| "A DB password is enough" | API/backup/admin have separate paths | Inspect the full DFD |
| "TLS ensures authorization" | TLS does not check Order permissions | AuthZ per resource |
| "A valid JWT can read any record" | Authentication differs from authorization | Tenant/object checks |
| "A private network removes all risk" | Insiders and compromised workloads still connect | Network + identity |
| "NoSQL is immune to injection" | Dynamic operators/filters can be abused | Typed query builder |
| "A single GET cannot DoS a DB" | Full scans/aggregations can be very costly | Query cost budgets |
| "PATCH can accept any field" | Mass assignment | DTO allowlist |
| "Internal admins are always trusted" | Credential theft and human error happen | JIT/MFA/audit |
| "Hiding a UI button blocks access" | Endpoints can still be called directly | Server-side enforcement |
| "Read-only admin is harmless" | Can export PII or run scans causing DoS | Scoped reads/quotas |
| "Encrypted backups are completely safe" | KMS decrypt and IAM may be overly broad | Key/role policies |
| "Deleting source deletes all copies" | Search/logs/backups still retain data | Deletion propagation |
| "Search index is just a helper tool" | It may store out-of-scope PII | Field minimization |
| "More detailed query logs are always better" | May leak secrets/PII | Redaction/RBAC |
| "One superuser keeps things simple" | One compromise creates huge blast radius | Per-service identity |
| "Managed DB secures everything automatically" | App/IAM/data remain customer responsibility | Shared responsibility |
| "Admin export is just a GET" | Creates independent data copies | Artifact lifecycle |
| "Confirmation dialogs prevent bulk delete" | Do not bound scope or permissions | Scoped operations/approval |
| "Break-glass is fine for daily use" | Erodes emergency control and auditability | Separate JIT |
| "Threat models are written once" | Architecture and permissions evolve | Review by trigger |
| "No alerts means no breach" | Telemetry may be missing | Detection coverage |
| "Audit logs detect incidents by themselves" | Useless if nobody reviews them | Alerts and triage ownership |
| "Only external hackers are threats" | Human error can wipe data | Accidental misuse |
| "Vendors handle all security" | Third-party access is an attack surface | Vendor assessment |

## 61. Exercise A — Threat Model a Multi-Tenant Ordering System

Given the hypothetical system:

~~~text
Customer API -> Order service -> Document NoSQL
                           |-> Redis cache
                           |-> Search index

Support staff -> Admin portal -> Order service

DBA -> DB GUI -> NoSQL production

NoSQL -> Backup snapshots -> Object storage
NoSQL -> CDC -> Event log -> Analytics
~~~

Requirements:

1. Identify critical assets and data classifications.
2. Draw a DFD with at least five trust boundaries.
3. List six actors, including customer, support, DBA, and service identities.
4. Create two threat scenarios each for API, DB, and admin portal.
5. Use STRIDE to classify at least eight threats.
6. Write a cross-tenant read scenario including preconditions, impact, and assets.
7. Design tenant/object authorization from API down to cache/search.
8. Identify where PII may still exist outside the primary NoSQL store.
9. Propose three controls to reduce blast radius if a credential is compromised.
10. Document evidence/tests for each control.
11. Assign owners and review triggers.
12. List assumptions that must be verified before declaring backups safe.

### 61.1. Solution Approach

Do not start with "install a firewall." Start from **user journeys, identities, permission boundaries, and data copies**. A solid answer covers at least one confidentiality threat, one integrity threat, one availability threat, and one privileged operator action threat, each paired with an executable test.

## 62. Exercise B — Modeling Admin Exports

An admin portal allows support staff to export Orders over 90 days. A user is authorized for tenant T1, yet the request body sends:

~~~json
{
  "tenantId": "T2",
  "dateRangeDays": 365,
  "includeCustomerAddress": true,
  "format": "csv"
}
~~~

Requirements:

1. Place the trust boundary between client and admin API.
2. Which fields from the request must not be trusted?
3. Which role/action/scope actually authorizes the export?
4. What limits should apply to date range, rows, bytes, concurrency, and retries?
5. Once the job finishes, what must download authorization verify?
6. How should artifact URLs handle TTL, revocation, and auditing?
7. What formula injection and PII leakage risks exist in CSV exports?
8. Where can the file land in downloads, browser caches, or logs?
9. What actor, scope, ticket, result, and timestamp fields must auditing record?
10. If the operator's permissions are revoked while the job is RUNNING, what should policy dictate?
11. Design a test verifying user T1 cannot download T2's artifact.
12. If exports cause primary DB throttling, how should the architecture change?

An answer saying only "check JWT and store CSV on S3" misses **per-job/artifact authorization**, data minimization, retention, and quotas.

## 63. Exercise C — Permissions, Encryption Keys, and Backups

Suppose an organization shares one account across application, migration, and backup. Snapshots are encrypted, yet the `developer` role has download and decrypt permissions.

Tasks:

1. Trace the path from a compromised credential to plaintext snapshots.
2. Classify confidentiality, integrity, and availability consequences.
3. Separate identities for app, migration, backup, and DBA.
4. Design KMS/resource policies by function.
5. Explain why at-rest encryption does not stop a principal with a decrypt grant.
6. How should restore and download permissions be separated?
7. Design JIT and auditing for DBAs.
8. Control retention and permissions on snapshot copies.
9. Write a deny test for non-backup roles.
10. Propose a rotate/revoke workflow when a credential is exposed.
11. Design a restore drill that avoids bringing PII into under-secured test environments.
12. Document owners and evidence to check for every change.

## 64. Self-Check Questions

1. How do asset, threat, weakness, and risk differ?
2. What are the three objectives of the CIA triad?
3. Why must data copies outside the database be inventoried?
4. What threats can internal actors create?
5. What is a trust boundary?
6. Which access paths does a DFD help identify?
7. What are the six STRIDE categories?
8. How does authentication differ from authorization?
9. How do object-level authorization and tenant-level scope differ?
10. How does NoSQL query injection relate to query structure?
11. Why must filter/sort fields be allowlisted?
12. How can mass assignment corrupt an Order?
13. Can a valid GET request DoS a database?
14. What does a cache key missing tenant cause?
15. Does a search index need separate tenant filtering?
16. Why don't webhooks/queues automatically make payloads trustworthy?
17. Where do SSRF threats typically appear?
18. How do driver credentials relate to blast radius?
19. How is least privilege superior to a strong password?
20. Why can a read-only role still be dangerous?
21. Does network segmentation replace DB authentication?
22. How does encryption at rest differ from key management?
23. Why can backups holding PII be more sensitive than point-lookup APIs?
24. Can CDC/DLQs contain secrets or PII?
25. Why are metrics/logs also a data leakage path?
26. How do concurrent writes break integrity?
27. Which copies must still be handled after deleting a source record?
28. What does managed DB shared responsibility mean?
29. How does an admin console differ from a user API in trust assumptions?
30. How do JIT access and break-glass differ?
31. How does bulk export differ from GETting one document in blast radius?
32. Why do download URLs require TTLs and auditing?
33. How should CI/CD migration runners hold permissions?
34. How do vendor GUIs/plugins expand the attack surface?
35. How must audit logs be protected from tampering?
36. Which fields should a threat register contain?
37. What decisions does Threat → control → verification help a team make?
38. Why are negative authorization tests needed?
39. When does a threat model need updating?
40. What outputs and evidence should a tabletop exercise produce?

## 65. Summary: Protecting Both Data and Administrative Paths

A NoSQL system can have strong database authentication yet still leak data via APIs missing tenant checks, flawed cache keys, search indices, file exports, or backups. Conversely, an API may enforce accurate authorization while a long-lived DBA account with broad rights leaves the entire cluster exposed. **Threat modeling must cover data, permissions, transport paths, copies, and operational workflows.**

A repeatable practical workflow:

~~~text
1. Define scope, assets, and data classifications.
2. List user/service/admin actors and identities.
3. Draw the DFD across API, NoSQL, cache, CDC, backups, and admin tools.
4. Mark trust boundaries and high-privilege paths.
5. Use STRIDE and misuse cases to write threat scenarios.
6. Assess impact, likelihood, blast radius, and existing controls.
7. Define prevention, detection, and recovery for each threat.
8. Assign owners, tests/evidence, due dates, and residual risk.
9. Keep credentials least-privileged and short-lived; isolate admin workflows.
10. Verify tenant/object authorization on every read/write/export path.
11. Protect snapshots, KMS keys, event logs, search, and telemetry.
12. Re-review whenever new endpoints, pipelines, permissions, or environments appear.
~~~

**Key principle:** *A secure NoSQL system is not just a locked database. It is well-defined trust boundaries, proper access rights on every path, and evidence from tests, audits, and recovery plans proving that data stays confidential, intact, and available.*










