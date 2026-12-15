# Choosing a Database Based on Supported Configurations

## Objectives and Scope

The database is a foundational dependency of Keycloak. It stores critical identity and configuration data such as users, clients, roles, realms, and sensitive material depending on the deployment configuration. Choosing a database management system solely because a test connection succeeds is not enough to guarantee upgradeability, recoverability, and production operation.

This opening lesson of the **Data and Configuration** chapter helps you:

- Read the support matrix according to the exact Keycloak version in use.
- Distinguish between supported database management systems, tested versions, and products that merely claim compatibility.
- Choose appropriate connection configurations, TLS, permissions, schemas, and connection pool budgets.
- Evaluate HA, backup, recovery, and migration before putting a database into production.
- Document the selection decision so security, operations, and development teams can audit it.

The examples use Keycloak as a centralized identity management system for a learning platform. The content focuses on general security and operations, independent of the language or framework of the applications using Keycloak. Configuration numbers in this lesson are illustrative and must be measured and cross-checked before deployment.

## 1. Start with a Configuration Set, Not Just a Database Name

### 1.1. The Unit Requiring Support Is the Entire Combination

A complete decision takes the form:

```text
Keycloak distribution and version
+ database type
+ database version/edition
+ accompanying connection components per documentation
+ topology and endpoints
+ TLS, schema, charset/collation
+ upgrade and recovery strategy
```

For example, "use PostgreSQL" omits the version, whether it is managed or self-operated, the writer endpoint, the server verification method, and the upgrade plan. "Use a PostgreSQL-compatible database" additionally requires confirming whether the specific product falls within the support scope of the Keycloak version.

The [Supported Configurations](https://www.keycloak.org/server/supported-configurations) and [Configuring the database](https://www.keycloak.org/server/db) documentation are the official starting points. When finalizing a deployment, use documentation tied to the chosen release or distribution; the `latest` page may change over time.

### 1.2. Three Concepts to Distinguish

| Concept | Practical Meaning | What Must Not Be Inferred |
|---|---|---|
| Supported | The combination falls within the scope declared as supported by the project/distribution | That every feature or topology of the vendor is supported |
| Tested | The version is stated to have been used in corresponding testing | That other versions will definitely fail or are definitely supported |
| Compatible | Has protocol/SQL compatibility as described by the vendor | That Keycloak has validated all transactions, schema migrations, and failover |

A database may use a familiar protocol yet differ in locking behavior, transactions, collation, or DDL. Those differences might only appear during upgrades or when multiple nodes operate concurrently, rather than during the initial realm creation.

### 1.3. Community vs. Commercially Supported Distributions

If the organization uses a commercial distribution, review both the matrix and policies of that distribution. Do not mechanically apply a list from a newer community release to a product version supported under its own lifecycle.

Also distinguish between "the database vendor supports this service" and "the Keycloak support provider accepts this combination." The two scopes are not necessarily identical.

## 2. Option Categories and Evaluation Questions

Keycloak's database guide lists systems such as PostgreSQL, MySQL, MariaDB, Microsoft SQL Server, and Oracle, along with certain specifically named products/services. Exact versions and scope must be read from the current table for the selected release rather than fixed to the list below.

| Option Category | Suitable to Consider When | What to Verify |
|---|---|---|
| PostgreSQL | The team has matching operational capability and ecosystem | Supported version, HA, backup, pooling, and resources |
| MySQL/MariaDB | The organization already has the corresponding platform and processes | The two products must not be treated as one; verify version, charset/collation, and specific requirements |
| Microsoft SQL Server / corresponding service | Suitable administration, monitoring, and support systems are in place | Specific edition/service, collation, TLS, and published configuration |
| Oracle | The organization has Oracle standards and an Oracle operations team | Version, licensing terms, and connection component packaging requirements per documentation |
| Explicitly listed managed service | Wanting to offload part of the operational work to the provider | Actual engine/version, endpoints, service limits, failover, and recovery responsibilities |
| Product only claiming "compatible" | Special requirements need separate evaluation | Not assumed to be a supported option by default; requires accepted evidence/scope |

This table does not rank speed or cost. The quality of a choice depends on the operations team, workload data, recovery deadlines, and the organization's product lifecycle.

### Do Not Use a Development Database for Production

`dev-file` is for development and is unsuitable for production. The fact that a sample installation runs with it does not prove it has the necessary HA, backup, or upgrade capabilities. The Keycloak guide requires replacing it with an appropriate production database; see [Configuring the database](https://www.keycloak.org/server/db).

Do not use a local demo as a performance or data durability baseline for a real cluster. Test using a representative database and topology.

## 3. Define Requirements Before Choosing a Vendor

### 3.1. Data Types and Impact Levels

Keycloak manages accounts, credentials, clients, roles, groups, and protocol configurations. Depending on the version/features, session data and other state may also be persisted. Do not assume all state resides only in cache or that all state is covered identically by database backups.

Losing or improperly restoring data can cause:

- Users being unable to log in.
- Clients no longer being able to authenticate or using the wrong credentials.
- Signing keys/trust relationships becoming mismatched with surrounding systems.
- Granted or revoked permissions reverting to an old state.
- Sessions and tokens behaving unexpectedly after recovery.

Therefore, the identity system's database must be treated as a security asset, not merely a storage location for application tables.

### 3.2. Objectives to Quantify

| Criterion | Questions Requiring Answers |
|---|---|
| RPO | What is the maximum acceptable data loss and what types of changes? |
| RTO | How quickly must login functionality be restored? |
| Latency | What database latency is acceptable on the login/refresh path? |
| Load | What are the peak rates for logins, refreshes, profile updates, syncs, and administration? |
| Growth | How do users, clients, groups, events, and session data grow? |
| Security | Who can connect, read backups, administer schemas, and provision credentials? |
| Lifecycle | When Keycloak or the DB reaches end of support, what is the upgrade plan? |
| Operational capability | Who is on call for incidents, tests restores, and handles failover? |

Account count is not the only load metric. A system with few accounts but continuous refreshes or large syncs can create different pressure than one with many mostly inactive accounts.

## 4. An Auditable Selection Process

### Step 1: Pin the Target Keycloak Version

Record the specific version, distribution, and approved image/artifact. Do not rely on the `latest` tag in the decision record. If using custom extensions or custom images, record the relevant components.

### Step 2: Read the Exact Matrix

List the supported engines/versions for that release. Note the tested versions and specific remarks. Also check the database lifecycle on the vendor side: a combination may still run today yet be near the end of the timeframe acceptable to the organization.

### Step 3: Filter by Operational Capability

Keep only options the team can secure, back up, restore, and upgrade. A database with strong features but no staff able to handle incidents may fail to meet the organization's RTO.

### Step 4: Evaluate the Specific Topology

Identify the primary/writer, replicas, failover endpoint, network zones, and TLS path. If using a managed service, investigate how endpoint names or IPs change during failover and how existing connections are handled.

### Step 5: Prove Through Representative Testing

Test schema creation, realm/client/user creation, login, refresh, administration, load, failover, backup/restore, and upgrades on the intended combination. A `SELECT 1` test proves only a very small part.

### Step 6: Record the Decision and Re-evaluation Conditions

Document the rationale, constraints, evidence, and owner. Review the decision when upgrading Keycloak, changing DB versions, changing topology, switching managed services, or modifying connection security mechanisms.

## 5. Separate Build and Runtime Configuration

### 5.1. Engine Selection Must Match the Artifact

Keycloak has options applied at build time and options supplied at runtime. With optimized images, the database choice must match how the image was prepared. Do not change a runtime variable and assume the old artifact can arbitrarily switch to another engine.

Configuration methods and precedence across CLI, environment variables, and files are described in [Configuring Keycloak](https://www.keycloak.org/server/configuration). Use the product's official options rather than arbitrarily overriding underlying configurations.

Database passwords must be supplied at deployment/runtime via an appropriate secrets mechanism. Do not bake production values into the image during the build step just because the image is optimized.

### 5.2. Example PostgreSQL Configuration Snippet

```ini
# Illustrative environment variables for a verified supported combination.
KC_DB=postgres
KC_DB_URL_HOST=postgres.internal.example.org
KC_DB_URL_PORT=5432
KC_DB_URL_DATABASE=keycloak
KC_DB_USERNAME=keycloak_app
KC_DB_SCHEMA=keycloak

KC_DB_POOL_INITIAL_SIZE=5
KC_DB_POOL_MIN_SIZE=5
KC_DB_POOL_MAX_SIZE=25
```

This is not yet a complete production configuration. It omits the password, TLS, public hostname, management settings, and other components. The database/schema/user names are examples; the database and permissions must be prepared properly according to procedure.

The password is supplied separately through a supported secret source. Do not place illustrative strings such as `<SECRET>` into real environments, do not print values in logs, and do not assume Vault expressions used for a realm field are also processed in this server configuration field.

If a full connection URL is present, it may override or prevent individual component options from determining the actual destination. Avoid having an old `KC_DB_URL` while modifying host/port separately and assuming the database has been switched. Verify the effective configuration without exposing credentials.

### 5.3. Do Not Use Arbitrary Connection Components to Bypass the Matrix

Some options have specific packaging requirements explicitly stated in the documentation. Follow those supported exceptions accurately. Do not manually replace bundled connection components with the latest version to turn an out-of-matrix engine/version into a "supported" option.

Upgrades must also be tested for custom images. The fact that an extension or added component runs does not mean it is tested with every future Keycloak patch.

## 6. Connection Security and Database Permissions

### 6.1. Network, TLS, and Server Verification

The database should not become a public endpoint for every client on the platform. Only allow connection paths from Keycloak workloads and authorized administrative tools.

TLS must protect both the payload and server identity. Enabling encryption while skipping certificate/hostname verification still allows connections to an unverified destination if network traffic is redirected.

With Keycloak versions supporting unified TLS options, the PostgreSQL configuration snippet may include:

```ini
KC_DB_TLS_MODE=verify-server
KC_DB_TLS_TRUST_STORE_FILE=/run/keycloak-trust/database-ca.pem
```

Trust material formats and option availability depend on the database and version. Cross-check the TLS section in the [Keycloak database guide](https://www.keycloak.org/server/db). For other versions, use the corresponding mechanism specified in the documentation for that combination.

Test wrong CA, wrong hostname, and expired certificates in a controlled environment. Do not resolve errors by accepting all certificates. If the database uses mTLS, also manage the client certificate/key and the permissions of that identity; mTLS does not automatically grant permissions across all schemas.

### 6.2. Dedicated Accounts, Clear Scope

Use accounts dedicated to Keycloak and the environment. Do not use a server-wide administrative account as a default solution.

The account must have permissions appropriate for the schema/data operations required by the chosen operational model. Initial schema creation and migrations may require different permissions than runtime operations. If the organization separates migration and runtime accounts, confirm that the workflow is supported by the combination and test it thoroughly; do not strip permissions and hope startup never requires schema changes.

| Identity | Responsibility | What to Avoid |
|---|---|---|
| Keycloak workload | Read/write data and operations permitted by procedure | Server-wide database administration privileges |
| Migration task | Execute controlled schema changes | Credentials used daily by every job |
| Backup/restore | Back up and restore within scope | Application users being able to download backups |
| Diagnostic operator | View necessary state | Arbitrarily editing rows to change users/roles |

Do not edit internal tables directly to grant permissions, fix credentials, or resolve routine application states. Those actions can bypass validation, caching, auditing, and model constraints. Use the Admin API/Console or supported repair procedures.

### 6.3. Protecting Data at Rest

Encrypt disks/databases and protect backups according to organizational requirements. TLS does not protect a backup file copied elsewhere. Storage containing backups with identity data, client credentials, or keys also falls within Keycloak's security boundary.

Separate production and non-production in data, credentials, and permissions. Do not use a production snapshot as routine test data and simply change the SMTP endpoint after starting the copy.

## 7. Schema, Encoding, and Specific Configurations

### 7.1. Prepare Before the First Run

Finalize the database, schema, and required defaults before Keycloak creates its structure. Charset/collation is not a cosmetic detail; it affects storage, comparisons, and potentially migrations.

A Vietnamese-language platform must test representative Unicode names, attributes, and data. Do not test only ASCII strings. At the same time, respect field and DBMS limits; being able to store one Vietnamese name does not prove every field shares the same character limit.

### 7.2. Do Not Arbitrarily Change Transaction Defaults

Each engine has its own requirements and optimizations. Do not change isolation levels, commit modes, collation, indexes, or key generation features just because of a generic performance blog post.

A change may make a benchmark faster yet break consistency assumptions or cause schema migrations to fail. Only apply configurations that are documented or have undergone corresponding technical evaluation and verification within the support scope.

### 7.3. A Dedicated Database Is Not Per-Realm Databases by Default

A Keycloak deployment can manage multiple realms on its datastore. There is not by default a simple option for each realm to use an arbitrary database and thereby create physical isolation.

If strong isolation between environments or tenant groups is required, evaluate deployment, credential, data, and administrative privilege boundaries accordingly. A realm is a logical separation layer and does not replace all infrastructure isolation layers.

## 8. Connection Pools Must Be Calculated Cluster-Wide

### 8.1. Why a Larger Pool Is Not Always Faster

A connection pool limits and reuses connections. When all connections are busy, requests may have to wait. Increasing the pool may help under certain loads, but it also increases database sessions, contention, memory, and I/O.

If the database is already saturated on CPU or locks, adding connections can worsen latency. Measure pool utilization, connection acquisition wait time, transaction duration, and DB resources.

### 8.2. Account for Scale-Out and Rolling Updates

A simple budget formula:

```text
Expected maximum connections
= sum(max pool of each Keycloak node)
+ related tools/tasks
+ administrative and recovery reserve
```

Example:

- 4 normally active nodes, each with pool max 25: up to 100.
- Rolling updates may temporarily add 1 extra node: up to 25 more.
- Tools, tasks, and administrative connections need a reserve of 20.

The planned total is 145 before other buffers. If the usable limit is only 120, a configuration that looks reasonable during normal operation can fail right during an update or failover.

This is a planning bound, not an assertion that every pool stays open at max. Also account for autoscaling, simultaneous node reconnects, and pool minimum/initial policies.

### 8.3. Database Poolers or Proxies

A proxy can help manage connections or failover, but it also adds a layer of behavior. Verify that the pooling mode is compatible with transactions, session state, and the operations Keycloak needs.

Do not assume that a pooler working well for another application will support every migration or connection pattern of Keycloak. Test schema initialization, upgrades, real load, and failover, and cross-check the support scope.

## 9. Keycloak HA Requires Matching Database HA

```mermaid
flowchart LR
    L[Load balancer] --> K1[Keycloak node 1]
    L --> K2[Keycloak node 2]
    K1 --> W[Designated write endpoint]
    K2 --> W
    W --> P[Database primary / writer]
    P --> R[Replica / standby]
    P --> B[Backup and point-in-time recovery]
```

The diagram is a conceptual model. Synchronization type, failover, and topology requirements must follow the chosen combination.

### 9.1. Multiple Keycloak Nodes Do Not Eliminate the Database Single Point of Failure

If all nodes depend on a single database without a recovery plan, adding Keycloak nodes does not solve data loss or database outages. Cache is also not a complete replacement copy for continuing all identity operations when the datastore is lost.

Agree on:

- Which endpoint always points to the authorized writer.
- When the writer changes, how DNS/proxies/existing connections behave.
- How in-flight transactions might fail.
- Whether failover RTO/RPO meets product requirements.
- Whether mechanisms exist to prevent unintended dual writers and split brain.

### 9.2. Do Not Arbitrarily Redirect Writes to Read Replicas

Read replicas may serve specific purposes of the database service, but must not be assumed as replacement endpoints for Keycloak workloads that need to write and alter schemas.

Similarly, manually splitting reads/writes or using a multi-writer topology solely because a vendor advertises that capability does not prove suitability for Keycloak. Use corresponding HA blueprints and configurations, and test for consistent and supported behavior.

### 9.3. Cross-Region Latency and Failover

Distant connections increase transaction duration and DB-dependent processing paths. A database placed far from all nodes can introduce significant latency even when CPU remains idle.

If multi-region/multi-site is required, evaluate according to the version's HA guide. Test partitions, failover, replication lag, and post-switchover data. Do not just measure ping or test login when all components are healthy.

## 10. Migration and Upgrades Are Part of the Initial Choice

### 10.1. Plan Before Schema Changes

Before upgrading:

1. Read the [Keycloak Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/) for the specific version path.
2. Verify the current DB is still supported by the target Keycloak release.
3. Test the upgrade on a representative dataset in a protected environment.
4. Measure schema change duration, locks, disk space, and planned accessibility.
5. Take a restorable backup, pin artifacts/configurations, and define abort points.
6. Only run concurrent versions when that rolling upgrade path is explicitly supported.

Do not allow arbitrary versions to write concurrently to the same schema just because they both start up. Also do not use repeated restarts to try to force past a migration failure.

### 10.2. Rolling Back an Image Does Not Mean Rolling Back Data

After a schema has been upgraded, the old image may be incompatible. A rollback plan must consider data and versions together, not just switching container tags.

If restoring a pre-upgrade backup, changes occurring after the backup point may be lost. For an identity system, those changes could be recently changed passwords, revoked permissions, or rotated client secrets. Analyze security and business impacts before proceeding.

### 10.3. Changing Engines Is a Separate Migration Project

Changing `KC_DB` from one engine to another does not automatically migrate data. A supported method, mapping, data validation, cutover window, and rollback plan are required.

Realm export/import has its own purpose and limitations. It is not equivalent to a full database backup or copying all running state. Official documentation describes uncovered data and consistency requirements during export/import; see [Importing and exporting realms](https://www.keycloak.org/server/importExport).

Do not use a partial export from the Admin Console as proof that the entire system, credentials, and sessions can be restored to their pre-incident state.

## 11. Backups and Recovery Drills

### 11.1. A Successful Backup Does Not Prove a Successful Restore

Test restoring into a suitably isolated environment and confirm:

- The database opens with the expected version.
- Keycloak starts with compatible artifacts/configurations.
- Realms, clients, roles, groups, and required user data are accurate.
- External keys and secrets are provisioned from the proper sources.
- Login, tokens, refresh, and external integrations operate according to policy.
- No real emails are sent or unintended writes are made to real LDAP during the drill.

The total time to complete all these steps is the useful data for evaluating RTO.

### 11.2. Dependencies Outside the Database

A backup containing `${vault...}` references still needs the secret store and appropriate read permissions. Themes, extensions, certificates, proxy configurations, and external services may also be required for proper operation.

If a client secret was revoked by an external provider, restoring a backup containing the old value does not make it valid again. Conversely, restoring an old permission state can reinstate previously revoked permissions; a post-restore reconciliation plan is required.

### 11.3. Do Not Use Replicas as a Substitute for Backups

Replicas help certain availability goals, but an accidental deletion or erroneous update can replicate to the replica. Backups and point-in-time recovery solve a different problem.

Retention policies must cover delayed incident detection, data requirements, and processing time. Protect backup credentials, encryption keys, and backup deletion permissions with the same rigor as production credentials.

## 12. Database Combination Acceptance Matrix

| Check Category | Required Evidence |
|---|---|
| Support scope | Specific Keycloak/DB/service versions and reference documentation |
| Fresh install | Schema created properly, sufficient permissions, no unintended full-privilege accounts |
| Basic identity | Realm/client/user creation, login, and token issuance succeed |
| Vietnamese data | Representative Unicode data stored/read and valid limits respected |
| TLS | Valid CA/hostname succeeds; wrong CA/name/expired cert is rejected |
| Credentials | No secrets in images/logs; rotation works and new nodes can still connect |
| Load | Representative mix of login/refresh/admin/sync traffic |
| Pool | Cluster-wide budget, autoscaling, and rolling updates |
| Failover | Writer endpoint, new connections, failed transactions, and recovery time |
| Migration | Specific upgrade path, duration, and rollback point |
| Backup/restore | Actual restore and business flow verification |
| Observability | Connections, latency, locks, storage, errors, backup age, and appropriate alerts |

Do not expand testing into random configuration changes. Each test must answer a question about the chosen combination and have clear pass criteria.

## 13. Decision Exercise

A team is preparing production Keycloak with the following options:

- A: PostgreSQL in the target release's matrix; the team already has backup/restore runbooks.
- B: A service advertised as PostgreSQL-compatible, though the specific product does not appear in the matrix.
- C: The development database currently used in demos, with no HA yet.

The team wants 4 Keycloak nodes, scaling up to 6 nodes at peak; the database only permits a budget of 180 connections. Each node is planned with a max pool of 40, and rolling updates may spin up 1 extra node.

**Task:** Select an initial evaluation direction, calculate the pool risk, and state the evidence required before production.

**Analysis approach:**

1. A is the suitable candidate to proceed because it has support evidence and operational capability, though specific versions, topology, TLS, load, and migration still need verification.
2. B cannot be concluded as definitely unable to run, but lacks sufficient basis to be considered a supported configuration. Clarify scope before committing to production.
3. C does not meet the requirements for a production database based solely on demo results.
4. At 6 nodes plus 1 rolling-update node, max pools alone reach `7 × 40 = 280`, exceeding 180 even before tools and reserves. Adjust pool/scale/budget based on measured load rather than looking only at the initial 4 nodes.
5. Restore, failover, and upgrade tests must be run on the finalized combination; logs of successful backups do not substitute for restore testing.

An architecture decision template to record:

```text
Keycloak distribution/version and artifact:
Database engine/edition/version/service:
Support matrix evidence:
Writer/replica/failover topology:
Encoding, collation, and schema:
TLS and trust source:
Runtime/migration/backup identities:
Pool budget with max nodes and surge:
RPO/RTO and restore/failover results:
Upgrade path and rolling update limits:
Exceptions or custom components:
Owner, review date, and re-evaluation conditions:
```

A good choice is not merely a familiar DBMS name. It is a supported, secured combination with a clear resource budget and verified upgrade and recovery evidence suitable for the identity system the organization operates.