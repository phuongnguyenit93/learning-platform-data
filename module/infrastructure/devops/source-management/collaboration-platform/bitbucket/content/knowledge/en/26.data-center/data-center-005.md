# Installing and Configuring the Database and Data Directories for Bitbucket Data Center

> **Chapter:** Data Center  
> **Module:** `COLLABORATION_BITBUCKET` — learn to organize collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, and code reviews; apply merge checks, Bitbucket Pipelines, webhooks, runners, and security to manage code changes and team releases.  
> **Scope:** Installing Bitbucket Data Center on Linux, configuring an external database (illustrated with PostgreSQL), distinguishing the installation directory, local home, and shared home, preparing the file system for standalone/cluster, configuring `bitbucket.properties`, verifying connectivity, and taking consistent backups. Content references **Bitbucket Data Center 11.0** documentation as of **December 15, 2026**. Sample hostnames, accounts, passwords, paths, and commands are hypothetical; substitute organization-approved values. Never run commands that create/drop databases or modify storage in production without a change plan, backups, and a maintenance window.

An enterprise deploys Bitbucket Data Center to host source code and manage pull requests for development teams. Initially, the system runs on a test host with an embedded database and data directory on local disk. As repository count, users, and Git operations grow, the team wants to migrate to a dedicated PostgreSQL server and scale out to multiple application nodes.

If you simply install additional nodes without understanding **what the database stores**, **which folder holds Git repositories**, **which directory is shared**, and **which components backups must capture together**, the system may start unstably or restore incompletely.

Bitbucket Data Center has three critical data components:

1. **Database:** stores governance and collaboration data such as users, groups, permissions, pull requests, comments, and related metadata.
2. **Bitbucket home directory:** stores repository data, configuration, plugins, logs, caches, and other required files.
3. **Search service:** stores search indexes that can be rebuilt from source data in home and the database.

In a cluster, the database is shared across application nodes; shared home is also mounted to every node at the identical path. Each node still maintains its own **local home**. These three concepts must be designed and backed up consistently.

**Rule:** Use a supported external database for production, keep `BITBUCKET_HOME` separate from the installation directory, and in a cluster share only the `shared` folder. Never use the embedded database or a single local folder to simulate an HA architecture.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish Bitbucket Data Center from Bitbucket Cloud and explain when self-managed installation is needed.
2. Distinguish the **installation directory**, **local home directory**, and **shared home directory**.
3. Describe which groups of data reside in the database versus the filesystem.
4. Identify platforms supported by Bitbucket Data Center 11.0 and verify compatibility before installation.
5. Install Bitbucket on Linux via the installer, creating a service account and specifying installation/home paths.
6. Explain why bundled H2 suits evaluation only and production requires a supported external database.
7. Prepare a dedicated PostgreSQL role/database, UTF-8, network access, `pg_hba.conf`, and idle connection lifetime.
8. Connect Bitbucket to PostgreSQL via the Setup Wizard or `bitbucket.properties`.
9. Configure `jdbc.driver`, `jdbc.url`, `jdbc.user`, and `jdbc.password` in the proper location and protect credentials.
10. Estimate connection capacity from application node count and pool size.
11. Distinguish data stored in a cluster's local home versus shared home.
12. Prepare a shared file system with NFS and consistent permissions across nodes.
13. Explain conditions for NFSv3/NFSv4 and file system choices once all repositories migrate to Bitbucket Mesh.
14. Configure database/file storage for standalone and clustered setups in the proper order.
15. Verify startup, database connectivity, repository storage, node membership, and logs.
16. Migrate from the embedded database to an external DB using the Database Migration Wizard with appropriate backups and downtime.
17. Understand why the Database Migration Wizard must run before starting multiple cluster nodes.
18. Synchronously back up the database, home/shared data, Mesh node homes, and encryption keys.
19. Diagnose JDBC errors, connection pool issues, permissions, NFS mounts, shared home problems, and disk exhaustion.
20. Complete a sandbox lab verifying a Bitbucket installation connected to its database and using the proper home directory.

**Prerequisites:** Basic Linux, TCP/IP, SQL, and service management knowledge. OS, database, and Bitbucket admin privileges are required. Labs use a test environment; never use example passwords or alter production configuration directly.

## 2. Data Architecture Overview

```text
Developer / Browser / Git clients
               │
               ▼
       Load balancer / proxy
               │
       ┌───────┴────────┐
       ▼                ▼
  Bitbucket node 1  Bitbucket node 2
  local home        local home
       │                │
       └───────┬────────┘
               │
      ┌────────┴─────────────┐
      ▼                      ▼
 Shared home             External database
 Git/config/shared       PRs, users, groups,
 plugins and data        permissions, metadata
      │
      └──────────────────────────┐
                                 ▼
                           Remote OpenSearch
                           Search indexes
```

### 2.1. Three Main Data Categories

| Component | What does it hold? | Shared across cluster? |
| --- | --- | --- |
| **External database** | Users, groups, permissions, PRs, comments, metadata | All nodes share the database service |
| **Shared home** | Git repositories (depending on storage mode), shared configuration, shared plugins, and common data | Yes, identical mount path on all nodes |
| **Local home** | Caches, logs, temporary files, and node-specific data | No, each node has its own home |
| **OpenSearch** | Search indexes | Remote search service; indexes can be rebuilt |

The database and home directory **do not replace each other**. A database-only backup lacks Git repositories; a copy of the Git directory lacks users, groups, permissions, and pull requests.

### 2.2. Standalone vs. Cluster Deployment Structure

<text/>

**Standalone (single application node):**

```text
Node A
├── Bitbucket installation
├── BITBUCKET_HOME
│   ├── local files
│   └── shared/
│       ├── repositories and data
│       ├── config/
│       └── bitbucket.properties
├── External database
└── Search service (per installation type)
```

**Cluster (multiple application nodes):**

```text
Load balancer
    │
    ├── Node A
    │    ├── installation
    │    └── local BITBUCKET_HOME
    │         └── shared/ ─────────────┐
    │                                  │
    └── Node B                         │
         ├── installation              │
         └── local BITBUCKET_HOME      │
              └── shared/ ────────────┤
                                      ▼
                              Shared file system
                              (same mount path)
                                      │
                 ┌────────────────────┴─────────────────┐
                 ▼                                      ▼
          External database                         OpenSearch
          (shared service)                          (remote service)
```

In a cluster, **only `${BITBUCKET_HOME}/shared` is shared**. Remaining folders of `BITBUCKET_HOME` must remain node-local. Never mount Node A's entire home onto Node B.

## 3. Pre-Installation Version and Platform Checks

The referenced documentation is **Bitbucket Data Center 11.0**, released **December 8, 2026**. This is a platform release with notable compatibility changes.

### 3.1. Key Requirements for Bitbucket Data Center 11.0

| Component | Support per 11.0 documentation | Notes |
| --- | --- | --- |
| CPU | x86-64, minimum 2 cores | Production sizing depends on load |
| Memory | Minimum 3 GB available | Docs suggest 1 GB for Bitbucket and 2 GB for Git operations |
| OS | Linux for production | macOS is evaluation-only, not for production |
| Java | Java 25 | Java 21 is dropped in 11.0 |
| PostgreSQL | 16–18 | Verify exact patch/version |
| SQL Server | 2019, 2022; 11.0 release notes add 2025 | Check both supported-platform matrix and release notes |
| Oracle | 19c, 23ai | Verify supported configuration |
| Azure PostgreSQL Flexible Server | Single primary node | Do not assume all topologies are supported |
| Amazon Aurora PostgreSQL | 16–17 | Documented topology is one writer, optional readers |
| H2 bundled | Evaluation for Data Center | Do not use as a production database |
| MySQL | Unsupported | Migrate to a supported DBMS prior to upgrading |

**Note:** Platform lists change across releases. Release notes for 11.0 mention SQL Server 2025 support was added; if the supported-platform matrix has not reflected it simultaneously, verify the updated page and compatibility matrix before deploying.

### 3.2. Do Not Overlook the Java Runtime

Bitbucket 11.0 requires Java 25. If managing Java independently instead of using the installer-bundled JRE:

1. Install exact Java 25 on every node.
2. Configure Bitbucket to use that runtime.
3. Verify the service's `JAVA_HOME`/JVM path.
4. Do not use Java 21 for Bitbucket 11.0.
5. Check app/plugin compatibility with Platform 9 before upgrading.

### 3.3. Choose the Topology Up Front

| Need | Suitable architecture |
| --- | --- |
| Lab or small team, HA not yet required | Single Data Center node |
| HA and scaling web/Git load needed | Multiple application nodes, shared DB, shared home, remote search |
| Accelerate clones/pulls across regions | Evaluate Bitbucket Mesh/Smart Mirroring per architecture |
| DR needed | Consistent database and filesystem backups with dedicated restore plan |

A Data Center license can run on a single node; using a Data Center license does not automatically turn a single machine into an HA cluster.

## 4. Distinguishing Installation Directory and `BITBUCKET_HOME`

### 4.1. Installation Directory

This is where the Bitbucket application software is installed, for example:

```text
/opt/atlassian/bitbucket
```

It contains binaries, scripts, bundled libraries, and application components. During upgrades, the installer can replace or update contents here.

### 4.2. Bitbucket Home Directory

This is where runtime data and configuration live, for example:

```text
/var/atlassian/application-data/bitbucket
```

The path is created by the installer. If installing manually from an archive, specify `BITBUCKET_HOME` via environment variable or the `set-bitbucket-home.sh` script on Linux.

**Critical rule:** `BITBUCKET_HOME` must be separate from the installation directory; do not place home inside the installation directory or make the two directories identical. Misplacing it risks losing data during upgrades and may prevent Bitbucket from starting.

### 4.3. Configuring Home When Installing from Archive

Illustrative example:

```bash
# Applies only to manual archive installations on Linux.
# Choose an absolute path outside the installation directory.
export BITBUCKET_HOME=/var/atlassian/application-data/bitbucket
```

Or configure the `BITBUCKET_HOME` line in:

```text
<BITBUCKET_INSTALL>/bin/set-bitbucket-home.sh
```

With the official installer, the home path is prompted during installation. No separate configuration is needed if the installer sets it properly.

### 4.4. Do Not Share One Home Across Independent Instances

Each independent Bitbucket instance requires its own home. Only nodes belonging to **the same cluster** share the `shared` folder by design. Two different instances must never write to the same shared home.

## 5. What Data Resides in Bitbucket Home?

The exact layout varies by version, topology, and enabled features. Key items may include:

| Relative path | Role | Shared in cluster? |
| --- | --- | --- |
| `shared/` | Common data and configuration | Yes |
| `shared/bitbucket.properties` | Bitbucket system properties | Yes |
| `shared/config/` | Application configuration | Yes |
| `shared/data/` | Repository data and related shared data depending on storage mode | Yes |
| `shared/plugins/` | Shared plugin data | Yes |
| `shared/keys/` | Encryption keys | Yes; must back up |
| `shared/secured/` | Secured configuration data | Yes; must back up |
| `shared/secrets-config.yaml` | Secret storage configuration | Yes; must back up |
| `caches/` | Local caches and indexes | No |
| `log/` | Node logs | No |
| `tmp/` | Temporary files | No |
| `export/` | Export/migration files | Node- and workflow-dependent |
| `plugins/`, `lib/`, `bin/` | Local components depending on install | No |

Never manually edit or delete repository directories or data files while Bitbucket is running. Never assume every file under home is temporary; accidentally deleting `shared/data`, `shared/keys`, or `shared/secured` can cause data loss or prevent the application from decrypting secrets.

### 5.1. Capacity to Monitor

Track storage separately by category:

- Git repositories: objects, packfiles, and history growth.
- Git LFS or external storage: configuration-dependent.
- Shared configuration and plugins.
- Local caches/indexes.
- Logs and temporary files.
- Database data, transaction logs/WAL, and backup snapshots.
- Mesh node storage if Mesh is used.

Keep headroom for Git repacks, migrations, indexing, backups, and maintenance tasks. Never size strictly for current working repository size.

## 6. Installing Bitbucket Data Center on Linux

Production installations should run under a dedicated service account, never a personal user account.

### 6.1. Pre-Installer Preparation

- Verify Linux distribution/version against supported platforms.
- Verify CPU, RAM, disk, and filesystems.
- Prepare hostname/FQDN and DNS.
- Choose the installation directory.
- Place `BITBUCKET_HOME` on a dedicated data volume.
- Provision the database and allow connectivity from the node.
- Prepare the license and initial admin account.
- Check firewalls, reverse proxy/load balancer, and TLS.
- For clusters, prepare the shared file system and remote OpenSearch per architecture.

### 6.2. Installing via Installer

Example:

```bash
# Run in the directory where the installer was downloaded.
chmod +x atlassian-bitbucket-x.x.x-x64.bin

# Launch installer to create dedicated service account and service.
sudo ./atlassian-bitbucket-x.x.x-x64.bin
```

`x.x.x` must be replaced with the exact version downloaded from Atlassian. The installer prompts for details such as:

1. Instance/topology type.
2. Installation directory.
3. Home directory.
4. HTTP connector port and control port.

Choose the proper deployment type per 11.0 instructions for single-node or cluster. Do not copy an installer option from an older release without checking current documentation.

### 6.3. Launching the Setup Wizard

Once the installer finishes and Bitbucket starts, navigate to:

```text
http://localhost:7990
```

In production, complete DNS, HTTPS, and reverse proxy setup per design before opening user access. Port `7990` is the common default HTTP port on the node; the load balancer can serve HTTPS externally.

### 6.4. Initial Configuration

The Setup Wizard requests the license, base URL, and database connection. If database properties are already fully configured in `bitbucket.properties` before first startup, the wizard may skip the database input step. Verify the actual configuration after completing the wizard.

## 7. Why Does Production Need an External Database?

Bitbucket includes an embedded database so it can start immediately for evaluation. This is not suitable for production Data Center.

### 7.1. Embedded Database

- H2 is bundled in Bitbucket Data Center 11.0.
- H2 suits evaluation/sandbox use.
- Never use H2 as the production database of a Data Center instance.
- HSQLDB is unsupported in Bitbucket Data Center.
- H2 has a specific case for Bitbucket Mirror in the supported-platform matrix; do not confuse that with the Data Center primary instance database.

### 7.2. External Database

Production should use a DBMS from the supported-platform matrix, such as supported versions of PostgreSQL, SQL Server, or Oracle.

Benefits:

- Isolates database workload from the application node.
- Uses standard DBMS backup/monitoring tools.
- Manages HA and capacity under a supported topology.
- Improves control over transaction logs, storage, recovery, and maintenance.
- Supports multi-node application cluster architectures.

### 7.3. Do Not Pick a DBMS Just Because the App Connects

A JDBC driver may connect to a DBMS absent from supported platforms, yet that **does not make that DBMS supported by Atlassian**. Verify version, topology, and known issues before designing.

## 8. Choosing a Supported Database

### 8.1. Example List for Bitbucket 11.0

| DBMS | Documented versions | Notes |
| --- | --- | --- |
| PostgreSQL | 16–18 | Common choice for new installations |
| Microsoft SQL Server | 2019, 2022; 2025 noted in 11.0 release notes | Verify exact matrix/patch |
| Oracle | 19c, 23ai | Verify configuration and driver |
| Azure PostgreSQL Flexible Server | Single primary node | Do not assume multi-primary |
| Amazon Aurora PostgreSQL | 16–17 | Documented as one writer with reader replicas |
| H2 bundled | Evaluation-only for Data Center | Do not use in production |
| MySQL | Unsupported | Migrate to a supported DBMS |

### 8.2. Designing Database Topology

- All application nodes connect to **the same database service**.
- Use a topology listed in supported platforms.
- For managed/clustered services, verify Bitbucket's requirement for a writable primary and failover behavior.
- Never deploy multi-writer/active-active without an Atlassian-supported configuration.
- Keep the database close to application nodes in network latency.
- Configure firewalls to permit only Bitbucket nodes and authorized DB administrators.

## 9. Preparing PostgreSQL for Bitbucket

The example below uses:

```text
PostgreSQL host: db01.example.internal
Database port: 5432
Database name: bitbucket
Database role: bitbucket_app
Bitbucket node: bb-node-01
```

These values are hypothetical. Replace them with organization-approved hostnames, roles, and policies.

### 9.1. Installing a Supported PostgreSQL Version

1. Pick a PostgreSQL version listed in the Bitbucket 11.0 matrix.
2. Install on an approved host/managed service.
3. Enable the service and verify healthy state.
4. Provision database volumes/storage with adequate IOPS and space.
5. Configure backups and point-in-time recovery per policy.
6. Configure TLS/network access from Bitbucket nodes.

Do not install a brand-new major version just because PostgreSQL released it if Bitbucket does not yet support that version.

### 9.2. Creating a Dedicated Role and Database

Using `psql` or an approved PostgreSQL admin tool with a DBA account:

```sql
CREATE ROLE bitbucket_app
  WITH LOGIN PASSWORD '<REPLACE_WITH_MANAGED_SECRET>';

CREATE DATABASE bitbucket
  WITH ENCODING = 'UTF8'
  OWNER = bitbucket_app;
```

**Never use example password strings or store real passwords in Git/tickets.** Store secrets in an organization-approved secret manager and inject them securely.

### 9.3. Why Is a Dedicated Role Necessary?

- Avoids sharing DB roles with other applications.
- Simplifies auditing Bitbucket activity.
- Enables independent credential rotation schedules.
- Limits blast radius if a credential leaks.
- Simplifies permissions and connection management.

Bitbucket needs database privileges sufficient to create and alter schema objects for installation/upgrades. Do not assign a read-only role to the application; likewise, never run Bitbucket under a PostgreSQL superuser account.

### 9.4. UTF-8 and Schema

The database must use UTF-8. PostgreSQL defaults to the `public` schema; if creating a custom schema, set it as the default for the Bitbucket database role. Bitbucket uses the role's default schema and provides no separate field in the Setup Wizard to specify a schema.

Do not create a separate schema while omitting `search_path`, or Bitbucket may fail to locate required tables.

## 10. Opening Connectivity from Bitbucket to PostgreSQL

If the database runs on a separate host:

1. PostgreSQL must listen on the appropriate network address.
2. `pg_hba.conf` must allow the IPs/subnets of Bitbucket nodes.
3. Firewalls/security groups must allow TCP to the PostgreSQL port.
4. DNS must resolve accurately from every node.
5. TLS/certificates are configured per policy.
6. Test connectivity from every node before running the Setup Wizard.

Illustrative `pg_hba.conf` example:

```text
# Placeholder: replace subnet with Bitbucket node addresses.
hostssl  bitbucket  bitbucket_app  10.20.30.0/24  scram-sha-256
```

This line is a policy example; authentication method and subnet must align with PostgreSQL version, TLS, and organizational standards. Never open `0.0.0.0/0` or the entire Internet to troubleshoot connection errors.

### 10.1. Testing with psql from a Bitbucket Node

```bash
psql "host=db01.example.internal port=5432 dbname=bitbucket user=bitbucket_app sslmode=require"
```

The tool prompts for the password securely. If CA/hostname verification is required, use the appropriate TLS mode and approved CA certificate.

Verify:

```sql
SELECT current_database();
SELECT current_user;
SHOW server_encoding;
SHOW search_path;
```

Confirm the correct database, correct role, UTF8 encoding, and valid schema search path.

### 10.2. Checking Idle Connection Timeout

Atlassian requires PostgreSQL to retain idle connections for at least **10 minutes**. If the database or a proxy closes connections sooner, Bitbucket may encounter intermittent errors when reusing pooled connections.

Check all of:
- PostgreSQL server settings.
- Managed DB idle timeout.
- Connection proxy/pooler if present.
- Firewalls/NAT timeouts along the network path.

## 11. Connecting PostgreSQL in the Setup Wizard

On initial startup:

1. Open the Bitbucket Setup Wizard.
2. Under **Database**, choose **External**.
3. Choose **PostgreSQL**.
4. Enter the hostname or IP.
5. Enter the TCP port (PostgreSQL defaults to `5432`).
6. Enter the database name.
7. Enter the database username.
8. Enter the database password via the secure form.
9. Test the connection.
10. Continue and finish the wizard.

| Field | Example | Meaning |
| --- | --- | --- |
| Hostname | `db01.example.internal` | Database server |
| Port | `5432` | TCP port |
| Database | `bitbucket` | DB holding Bitbucket data |
| Username | `bitbucket_app` | Dedicated Bitbucket role |
| Password | Secret manager value | Never store in source control |

After finishing the wizard, open the Database administration section to verify Bitbucket is using the intended DB. Do not rely solely on the login page loading.

## 12. Configuring the Database via `bitbucket.properties`

Bitbucket 11.0 uses the file:

```text
${BITBUCKET_HOME}/shared/bitbucket.properties
```

The file is created automatically in certain workflows, such as database migration; it may need manual creation for automated setups. It uses Java properties format. Configuration changes require restarting Bitbucket.

### 12.1. PostgreSQL Configuration Example

```properties
jdbc.driver=org.postgresql.Driver
jdbc.url=jdbc:postgresql://db01.example.internal:5432/bitbucket
jdbc.user=bitbucket_app
jdbc.password=<STORE_AS_A_SECRET>
```

Values must match the created database and role. `jdbc.url` must be a valid JDBC URL for the driver and topology.

**Never embed username/password inside the JDBC URL.** Atlassian warns that `jdbc.url` can be read by plugins via `ApplicationPropertiesService` and may appear in support requests. Keep username/password in their separate properties.

### 12.2. When Does the Wizard Skip the Database Screen?

If `jdbc.driver`, `jdbc.url`, `jdbc.user`, and `jdbc.password` are already defined in `bitbucket.properties` before the Setup Wizard runs, Bitbucket uses those values and skips the standard database entry step.

This helps automated provisioning, but verify the file and secret injection prior to starting.

### 12.3. Protecting the Properties File

- Grant read access only to the Bitbucket service account and authorized admins.
- Never commit the file to Git.
- Never attach files containing secrets to support tickets.
- Never paste file contents into chat.
- Protect backups containing this file.
- Use secure properties/secret storage supported in Bitbucket 11.0.
- Rotate DB credentials on schedule and update secret storage safely.

## 13. Protecting Database Passwords with Secret Storage

Bitbucket 11.0 supports secured properties. Under current configuration behavior, `jdbc.password` belongs to properties protected by secure storage.

Once security is configured, Bitbucket can replace the plaintext value in `bitbucket.properties` with a marker such as:

```properties
jdbc.password={ATL_SECURED}
```

The actual secret is moved into the backend secret store defined in `secrets-config.yaml`.

### 13.1. Files That Must Be Protected

In shared home are critical assets:

```text
${BITBUCKET_HOME}/shared/keys/
${BITBUCKET_HOME}/shared/secured/
${BITBUCKET_HOME}/shared/secrets-config.yaml
```

- `keys/`: encryption keys.
- `secured/`: secured configuration data.
- `secrets-config.yaml`: secret storage configuration.

**Never back up only `bitbucket.properties` while omitting encryption keys.** Upon restore, Bitbucket may fail to decrypt secured secrets if corresponding keys or secured data are missing.

### 13.2. Database Password Rotation Procedure

1. Identify the database role and current secret storage location.
2. Schedule a change window and confirm Bitbucket can stop/restart.
3. Update the password in PostgreSQL via DBA.
4. Update the secure secret backend/secured property per Bitbucket instructions.
5. Restart Bitbucket as required.
6. Verify connection pool and startup logs.
7. Confirm no node is still using the old credential.
8. Record rotation timestamp and operator.

Never change the password in PostgreSQL while leaving Bitbucket on the old credential, and never arbitrarily replace `{ATL_SECURED}` markers with plaintext.

## 14. Database Connection Pool and Capacity

Bitbucket uses the HikariCP connection pool. The database must provide enough connections for all application nodes and other applications/clients.

### 14.1. Numbers to Understand

Per PostgreSQL integration documentation:

- Bitbucket typically uses around **25–30 connections** in normal operation.
- Maximum pool size is a configurable property.
- `db.pool.size.max` defaults to **80 connections per node**.

80 is the configured pool ceiling, not the number of connections always held open.

### 14.2. Cluster Estimation

Example 4-node cluster:

```text
Maximum pool capacity per node = 80
Application nodes              = 4
Potential aggregate capacity   = 4 × 80 = 320
```

The database also needs connections for DBAs, backup/monitoring, migrations, and related components. Therefore, never set PostgreSQL `max_connections` to exactly 320 ignoring overhead.

### 14.3. Common Properties

| Property | Default per config docs | Meaning |
| --- | ---: | --- |
| `db.pool.size.max` | 80 | Maximum connections in pool |
| `db.pool.size.idle` | 5 | Idle connections the pool attempts to retain |
| `db.pool.timeout.connect` | 15 seconds | Timeout when opening a connection |
| `db.pool.timeout.idle` | 1750 seconds | Maximum idle time before closing |
| `db.pool.timeout.lifetime` | 30 minutes | Maximum connection lifetime |
| `db.pool.timeout.leak` | 0 | Leak detection disabled by default |

Do not increase `db.pool.size.max` blindly when seeing pool exhaustion. Check query latency, DB CPU/IOPS, connection waits, node count, transaction duration, and DB capacity first.

### 14.4. When Should You Tune It?

- Connection pool exhausts repeatedly during peak hours.
- Database retains spare capacity.
- Queries/transactions are not stalled by DB CPU or disk bottlenecks.
- Connection limits account for all nodes.
- Leaks/long-running transactions have been ruled out.

If the database is already overloaded, enlarging the pool can worsen contention.

## 15. Configuring the Database in a Cluster

In a Bitbucket Data Center cluster:

- All application nodes share one external database service.
- The database must run on a supported platform/topology.
- Each node maintains its own connection pool.
- Nodes need stable network connectivity to the database.
- Database failover must align with the driver and connection URL setup.

### 15.1. Do Not Migrate the DB While Multiple Nodes Are Running

The Database Migration Wizard is **not supported when more than one cluster node is running**. If migrating from the embedded database or between DBMS engines:

1. Prepare the target DBMS and take backups.
2. Execute the migration with only a single node running per supported procedure.
3. Verify migration success and data integrity.
4. Only then configure/start the remaining nodes.

Never run the wizard concurrently on an active multi-node cluster.

### 15.2. Avoid Unsupported Active-Active Databases

Bitbucket requires a database topology compatible with supported platforms. Do not configure multiple writable primaries for one Bitbucket instance. For managed services like Aurora PostgreSQL, verify Atlassian-listed topologies, such as one writer with read replicas.

## 16. Database Migration Wizard

If Bitbucket was installed with the embedded database or needs to move to an external DB, use the **Database Migration Wizard** per version documentation.

### 16.1. Sequence

1. Create the new external database and dedicated role.
2. Verify version/encoding/permissions/networking.
3. Back up the current database.
4. Back up the entire Bitbucket home directory.
5. Schedule a maintenance window.
6. Ensure only one cluster node is running when migrating Data Center.
7. Log in to Bitbucket Administration.
8. Open **Settings → Database**.
9. Select **Migrate database**.
10. Select the database type and enter target DB details.
11. Run the migration and monitor logs.
12. Post-migration, verify repositories, PRs, users, permissions, and Pipelines integrations.
13. Confirm `bitbucket.properties` updated accurately.
14. Retain backups and migration evidence per retention policy.
15. Reopen user traffic only after thorough verification.

### 16.2. Important Caveats

- Bitbucket is unavailable during migration.
- Run outside peak hours.
- Use a fresh, clean, dedicated target database for Bitbucket.
- If migration fails partway, the target DB may be partially populated; be ready to recreate a clean DB to retry.
- Database migration can take significantly longer on large datasets.
- Back up both the home directory and database, never just one.
- In a cluster, migration must finish before starting multiple nodes.

### 16.3. Post-Migration

Verify:

```text
Administration → Database
```

Confirm the expected DBMS/connection. Continue verifying:

- Bitbucket startup logs.
- Database connectivity from every node.
- Sandbox repository browse/clone/push.
- PR metadata, comments, and permissions.
- Webhooks, integrations, and background jobs.
- Search indexing.
- Post-migration backup job.

Do not immediately delete dumps in `export/` or migration evidence right after the wizard finishes if the organization retains them for troubleshooting.

## 17. Local Home and Shared Home in a Cluster

### 17.1. Local Home

Each application node has its own home:

```text
Node A: /var/atlassian/application-data/bitbucket
Node B: /var/atlassian/application-data/bitbucket
```

The path can match across nodes, yet the underlying filesystem is each host's local disk. This holds caches, logs, temporary files, and node-specific data.

### 17.2. Shared Home

The `shared` directory inside each local home is mounted from the same shared file system:

```text
Node A:
  /var/atlassian/application-data/bitbucket/shared
           │
           └──────────────┐
                          ▼
                   NFS shared export
                          ▲
           ┌──────────────┘
Node B:
  /var/atlassian/application-data/bitbucket/shared
```

All nodes view identical contents via **the same mount path**.

### 17.3. Share Only `shared`

Atlassian requires:

- `${BITBUCKET_HOME}/shared` is shared.
- Remaining folders of `${BITBUCKET_HOME}` are node-local.
- Never mount all of `BITBUCKET_HOME` on NFS.
- Never let two nodes write into each other's local home.

Violating this model can prevent cluster formation or corrupt data/caches.

## 18. Preparing NFS Shared Home

Unless all Git repositories have migrated to Bitbucket Mesh, the shared home file system must meet performance and consistency requirements.

### 18.1. File Server Conditions

- Dedicated file server; avoid running unrelated services on it.
- Same physical data center as cluster nodes.
- High-speed LAN connectivity.
- NFS mounted as a single unified mount point.
- NFS lock service enabled.
- Sufficient throughput, IOPS, and capacity.
- Monitoring for latency, queues, and filesystem health.

### 18.2. NFS Version

- **NFSv3** is the option guided by 11.0 installation documentation.
- If **all repositories** have migrated to Bitbucket Mesh, NFSv4 and listed file-system options such as EFS or FSx may be used.
- While repositories remain in shared home, do not switch to NFSv4 or other storage backends merely because Mesh is partially enabled.

### 18.3. File Server Account

Atlassian requires the `bitbucket` user on the file server to have read/write permissions on the shared subdirectory.

To guarantee consistent permissions:

- User `bitbucket` owns files/folders in the shared subdirectory.
- Umask is set to `0027` per documentation.
- The UID of `bitbucket` must match across the NFS server and all Bitbucket cluster nodes.

If UIDs differ, access can fail with permission errors despite identical usernames.

### 18.4. NFSv3 Mount Example

Assumptions:

```text
NFS export: nfs01.example.internal:/exports/bitbucket-shared
Local home: /var/atlassian/application-data/bitbucket
Shared mount: /var/atlassian/application-data/bitbucket/shared
```

Example `/etc/fstab`:

```text
nfs01.example.internal:/exports/bitbucket-shared \
/var/atlassian/application-data/bitbucket/shared \
nfs rw,nfsvers=3,lookupcache=pos,noatime,_netdev 0 0
```

Then on each node:

```bash
sudo mkdir -p /var/atlassian/application-data/bitbucket/shared
sudo mount -a
mount | grep bitbucket
df -h /var/atlassian/application-data/bitbucket/shared
```

Mount commands must be adapted to your Linux distribution, NFS server, storage provider, and validated mount options. Never copy examples into production without verifying export and ownership.

## 19. Configuring Shared Home Across Nodes

Once the shared file system is ready:

1. Create a dedicated local home on each node.
2. Create the `shared` directory inside each local home.
3. Mount the same NFS export onto `${BITBUCKET_HOME}/shared`.
4. Verify every node sees the same test file.
5. Verify UID/GID and permissions.
6. Verify directories outside `shared` were not accidentally mounted.
7. Verify NFS locking and filesystem health.
8. Place `bitbucket.properties` inside shared home.
9. Configure cluster discovery and credentials per documentation.
10. Start the first node, then join remaining nodes sequentially.

### 19.1. Clock Synchronization

All nodes require:

- Synchronized clocks via NTP or equivalent.
- Identical configured timezone.
- No significant clock drift.

Clock skew complicates session handling, logs, cluster events, and incident investigation.

### 19.2. Cluster Communication

In a cluster, verify:

- Nodes run identical Bitbucket versions.
- Network allows Hazelcast cluster communication (typically port `5701` by default).
- Load balancer supports HTTP for web traffic and TCP for SSH.
- Session affinity/sticky sessions match supported configuration.
- Remote OpenSearch service is connected.
- External DB and shared file system are both ready.

Never open cluster ports wider than the required subnet/nodes.

## 20. Configuring `bitbucket.properties` in a Cluster

Shared configuration file:

```text
${BITBUCKET_HOME}/shared/bitbucket.properties
```

Illustrative cluster discovery example:

```properties
# Multicast discovery if network supports it.
hazelcast.network.multicast=true

# Set a unique cluster name on the LAN.
hazelcast.group.name=commerce-bitbucket-cluster

# Replace with a dedicated securely stored secret.
hazelcast.group.password=<CLUSTER_SECRET>
```

If the network does not support multicast, use TCP/IP discovery per current version instructions and list cluster node addresses.

**Never reuse the same cluster group name/password for independent clusters on the same LAN.** Identical settings can cause nodes to join the wrong cluster.

### 20.1. Reverse Proxy/Load Balancer Configuration

Example properties when TLS terminates at HAProxy/load balancer:

```properties
server.proxy-name=bitbucket.example.com
server.proxy-port=443
server.secure=true
server.require-ssl=true
```

Verify `base URL`, scheme, context path, and HTTPS headers. Never allow direct HTTP user access when policy mandates HTTPS.

## 21. Repository Storage and Bitbucket Mesh

Bitbucket Mesh can change where Git repositories live in a Data Center architecture. When Mesh is used:

- Git repositories can reside on Mesh nodes.
- Each Mesh node has its own home/storage.
- Application nodes communicate with Mesh per product architecture.
- Shared home still retains configuration and common components.
- Backups must include Mesh node homes whenever Mesh manages repositories.

Do not assume enabling Mesh means all data has left shared home. Track which repositories have migrated and each group's storage backend.

### 21.1. Shared Filesystem with Mesh

Once **all Git repositories** have moved to Mesh, Bitbucket 11.0 permits additional shared home file system options, including:

- NFSv4.
- Amazon EFS.
- Amazon FSx for NetApp ONTAP NFS.
- Amazon FSx for OpenZFS.
- Amazon FSx for Lustre.

Select only after checking supported platforms, topology, and storage provider performance.

### 21.2. SCM Cache

The bundled SCM Cache plugin in Bitbucket Data Center reduces load on the shared file server. This cache resides on each cluster node's **local disk/SSD**, not on the NFS shared mount.

Allocate adequate disk/SSD for effective caching, monitor space, and never manually delete caches while Bitbucket is running.

## 22. Verifying Database Connectivity and Application Startup

After configuring the database:

1. Start Bitbucket under its service account.
2. Monitor startup logs.
3. Confirm no JDBC/authentication/schema errors.
4. Open the Bitbucket web UI.
5. Open Administration → Database to verify the database.
6. Verify user/group setup.
7. Create a sandbox repository.
8. Push/clone a test commit.
9. Create a PR and verify metadata.
10. Inspect database connections and query latency.
11. For clusters, verify each node joins the right cluster.
12. Verify load balancer and remote search.

### 22.1. Logs to Inspect

Exact paths depend on installation/home paths. Common logs include:

- `atlassian-bitbucket.log`.
- Service manager logs.
- PostgreSQL server logs.
- NFS/file server logs.
- OpenSearch logs.
- Load balancer/reverse proxy logs.

Never post logs containing JDBC URLs, credentials, tokens, or sensitive data into public tickets.

### 22.2. Verifying Database via SQL

Examples:

```sql
SELECT current_database();
SELECT current_user;
SELECT version();
SHOW server_encoding;
```

To inspect connections:

```sql
SELECT state, count(*)
FROM pg_stat_activity
WHERE datname = 'bitbucket'
GROUP BY state;
```

Never directly edit or delete Bitbucket tables via SQL for a "quick fix." Tables are internal application structures; unsupported modifications can corrupt data.

## 23. Backups Must Include Consistent Database and Home Directory

Bitbucket Data Center stores state across multiple places:

1. Home directory (shared/local data as appropriate).
2. External database.
3. If using Mesh, each Mesh node's home.
4. Encryption keys and secured configuration.
5. Configuration files needed to start and decrypt secrets.

### 23.1. Why Must Snapshots Be Consistent?

The database holds PRs, comments, users, groups, and permissions. Home holds Git repositories, plugins, configuration, and other data. Capturing the two sources at different timestamps can cause restores with mismatched repository state and metadata.

### 23.2. Critical Files

Back up components explicitly called out by Atlassian:

```text
${BITBUCKET_HOME}/shared/keys/
${BITBUCKET_HOME}/shared/secured/
${BITBUCKET_HOME}/shared/secrets-config.yaml
${BITBUCKET_HOME}/shared/bitbucket.properties
```

Never lose encryption keys during backup/restore. Without keys, Bitbucket may fail to decrypt secured secrets.

### 23.3. Search Indexes

When using remote OpenSearch, search indexes can be rebuilt from home and database data. Still, prepare a reindex plan and estimate rebuild duration; do not confuse "reconstructible" with "zero service impact."

### 23.4. Backup Options

Atlassian documents:

- **Zero Downtime Backup:** uses consistent database snapshots and block-level filesystem snapshots.
- **DIY Backup:** coordinates database dumps/snapshots and filesystem snapshots, potentially requiring a brief Bitbucket lock.
- Snapshotting home and database while all nodes are stopped, per appropriate procedure.

Choose based on RPO/RTO, filesystem/database capabilities, and acceptable downtime.

## 24. Common Database Configuration Errors

| Symptom | Possible cause | Check | Resolution |
| --- | --- | --- | --- |
| Setup Wizard cannot connect to DB | Wrong host/port or firewall | DNS, TCP port, network path | Fix DB endpoint/firewall |
| PostgreSQL reports password authentication failed | Mismatched role/password | `pg_hba.conf`, role, secret store | Verify and rotate proper credential |
| `no pg_hba.conf entry` | DB blocks Bitbucket IP | Client IP and HBA rules | Add rule scoped to proper subnet |
| `database does not exist` | Wrong DB name or not created | `\l`, database name | Create/enter exact DB |
| Permission denied creating tables | Role lacks DDL rights | Owner/schema privileges | Grant necessary schema rights |
| Encoding error | Database not UTF-8 | `server_encoding` | Recreate UTF-8 database properly |
| Intermittent errors when idle | DB/proxy closes idle connections too early | Idle timeout | Retain idle connections at least 10 minutes |
| Connection pool exhausted | Slow DB or small pool/long queries | Pool metrics, DB CPU/IO | Diagnose before enlarging pool |
| Too many connections | Combined node pools exceed DB limit | Node count × max pool + overhead | Capacity planning |
| JDBC driver class not found | Incompatible driver/version | `jdbc.driver`, bundled drivers | Select supported driver |
| Bitbucket uses H2 in production | Setup Wizard mistakenly chose embedded DB | Administration → Database | Migrate to external DB per plan |
| MySQL connection works yet unsupported | DBMS absent from supported matrix | Platform compatibility | Migrate to supported DBMS |
| DB failover breaks Bitbucket connectivity | Incompatible JDBC URL/topology | DB provider, logs | Use supported topology/driver |
| `jdbc.password` fails to decrypt | Missing keys/secured data | `shared/keys`, `shared/secured` | Restore consistent backup/config |
| DB migration timeout | Large data or active traffic | Migration logs, active users | Use maintenance window, back up, retry |
| Migration target already partially populated | Prior failed migration | Target DB state | Use clean DB per procedure |
| Database Wizard run with multiple active nodes | Wrong migration sequence | Cluster node count | Reduce cluster to supported topology before migrating |

## 25. Common Data Directory and Shared Home Errors

| Symptom | Possible cause | Check | Resolution |
| --- | --- | --- | --- |
| Bitbucket fails to start due to home path | Home inside installation directory | `BITBUCKET_HOME` and install path | Move home to separate location |
| Installer put home on wrong volume | Wrong path chosen | Disk mounts/installer settings | Fix per supported procedure |
| Node fails to join cluster | Incorrect shared mount | `mount`, path, and permissions | Mount proper shared export |
| Two nodes see different data | Mismatched NFS exports/paths | `df`, mount source | Align mount paths |
| Permission denied on shared | Different UIDs/GIDs | `id bitbucket`, `ls -ln` | Align UID/GID and ownership |
| Shared home full | Insufficient capacity/headroom | `df -h`, inodes, IOPS | Expand storage and clean safely |
| Node B overwrites Node A's local cache | Mounted entire home by mistake | Mount table | Share only `shared` |
| High NFS latency | Overloaded storage/server/network | NFS metrics, latency | Tune storage/network |
| NFS lock error | Lock service/mount config | NFS logs | Fix NFS locking |
| `bitbucket.properties` not applied | Wrong path or missing restart | File path, permissions | Place in `shared` and restart |
| Secrets fail to decrypt | Missing keys/secured config | `shared/keys`, `shared/secured` | Restore from same snapshot |
| Search returns no results | OpenSearch unreachable or corrupt index | Search logs/health | Restore search, reindex |
| Mesh repo unreachable | Mesh node home/network/storage error | Mesh logs and node health | Investigate Mesh storage |
| Home backup exists but DB missing | Inconsistent backup | Snapshot timestamps | Restore both sources synchronously |
| DB backup exists but repos missing | Shared home/Mesh not backed up | Home/mesh inventory | Add filesystem snapshots |

## 26. Post-Installation Verification Procedure

### 26.1. Standalone

- [ ] Bitbucket service runs under dedicated account.
- [ ] Installation directory and `BITBUCKET_HOME` are separate.
- [ ] Home resides on a volume with sufficient space and proper permissions.
- [ ] Database is a supported external DB.
- [ ] Dedicated database role exists for Bitbucket.
- [ ] UTF-8, schema, and connection settings are accurate.
- [ ] `bitbucket.properties` is in the proper location.
- [ ] Credentials are protected.
- [ ] Sandbox repository create/clone/push succeeds.
- [ ] Logs show zero JDBC/authentication errors.
- [ ] Database and home backups are configured.

### 26.2. Cluster

- [ ] All nodes run identical Bitbucket versions.
- [ ] Java runtime matches required version.
- [ ] Each node has its own local home.
- [ ] Only `shared` is mounted centrally.
- [ ] Shared path matches across all nodes.
- [ ] NFS version/storage is supported for current Mesh status.
- [ ] Service account UID/GID matches across nodes.
- [ ] NFS locking and consistency are verified.
- [ ] External DB has enough connections for all nodes.
- [ ] Remote OpenSearch service is healthy.
- [ ] Clocks/timezones are synchronized.
- [ ] Hazelcast cluster communication is permitted.
- [ ] Load balancer sticky sessions and HTTP/TCP routing are correct.
- [ ] Restore/backup plan has been rehearsed.

## 27. Hands-On Labs

### Lab A — Distinguishing Directories

Given paths:

```text
/opt/atlassian/bitbucket
/var/atlassian/application-data/bitbucket
/var/atlassian/application-data/bitbucket/shared
```

Identify:

1. Which is the installation directory?
2. Which is `BITBUCKET_HOME`?
3. Which is shared home in a cluster?
4. Why not place home inside the installation directory?
5. If two independent instances exist, may they share a home?

### Lab B — Preparing Sandbox PostgreSQL

1. Choose a PostgreSQL version supported by Bitbucket 11.0.
2. Create role `bitbucket_app`.
3. Create UTF-8 database `bitbucket`.
4. Configure default schema.
5. Permit Bitbucket node networking via `pg_hba.conf`.
6. Verify connection using `psql`.
7. Verify idle timeout is at least 10 minutes.
8. Never use example passwords; retrieve secrets from an approved vault.

### Lab C — Connecting via Setup Wizard

1. Install Bitbucket on Linux sandbox.
2. Select external database.
3. Select PostgreSQL.
4. Enter host/port/database/user/password.
5. Finish the wizard.
6. Open Administration → Database.
7. Confirm DBMS and connection.
8. Create a test repository and push a commit.
9. Review logs and database connections.

### Lab D — Configuring via `bitbucket.properties`

1. Locate shared home.
2. Create `shared/bitbucket.properties`.
3. Define JDBC driver/URL/user.
4. Protect the password with secure properties/secret storage.
5. Restart Bitbucket per change plan.
6. Check Setup Wizard and database connectivity.
7. Confirm the file is not committed or leaked in logs.

### Lab E — Designing Cluster Home

With two nodes:

```text
bb-node-01: /var/atlassian/application-data/bitbucket
bb-node-02: /var/atlassian/application-data/bitbucket
nfs01:      /exports/bitbucket-shared
```

Perform:

- Mount the same NFS export onto `.../bitbucket/shared` on both nodes.
- Confirm local directories remain local.
- Verify UID/GID of `bitbucket`.
- Check permissions and NFS locks.
- Confirm a test file in `shared` appears on both nodes.
- Never run a production cluster solely to complete a lab.

### Lab F — Calculating Connection Capacity

A 3-node cluster has default max pool 80 per node. Calculate:

```text
3 × 80 = 240 possible pooled connections
```

Then add connection budget for DBAs, backup/monitoring, and other clients. Propose a suitable database max connection setting with headroom rather than relying on an unverified fixed number.

### Lab G — Migrating the Database

An instance running evaluation H2 needs migration to PostgreSQL:

1. Back up home directory.
2. Create PostgreSQL database/role.
3. Pick a maintenance window.
4. Run Database Migration Wizard.
5. Verify `bitbucket.properties`.
6. Verify repositories/PRs/permissions.
7. For a Data Center cluster, finish migration before starting multiple nodes.
8. Record results and keep backups per retention policy.

### Lab H — Restore Drill

Use sandbox snapshots to restore database and home synchronously. Verify:

- Git repository data.
- Users/groups/permissions.
- Pull requests/comments.
- Shared encryption keys.
- Secured configuration.
- Mesh node data if present.
- Rebuildability of search indexes.
- Recovery time and consistency.

## 28. Self-Assessment Questions

1. How does Bitbucket Data Center differ from Bitbucket Cloud in infrastructure responsibility?
2. How do the installation directory and `BITBUCKET_HOME` differ?
3. Why must home reside outside the installation directory?
4. When installing from an archive, where is `BITBUCKET_HOME` set?
5. Which data groups reside in the database?
6. Does Git repository data live in the database or home/storage?
7. What purpose does H2 serve?
8. Why does production need an external database?
9. Is MySQL supported for Bitbucket Data Center?
10. Which Java version does Bitbucket 11.0 require?
11. Which PostgreSQL versions are listed for 11.0?
12. Which release document mentions SQL Server 2025?
13. Why should the database role be dedicated to Bitbucket?
14. Which character set does the database require?
15. Why must `pg_hba.conf` allow the exact Bitbucket nodes?
16. What is the minimum idle connection timeout cited in documentation?
17. Roughly how many DB connections does Bitbucket normally use?
18. What is the default `db.pool.size.max`?
19. Why calculate aggregate connections across cluster nodes?
20. Where is `bitbucket.properties` located?
21. Which JDBC properties configure PostgreSQL?
22. Why avoid embedding the password in the JDBC URL?
23. What does `jdbc.password={ATL_SECURED}` mean?
24. Why must `shared/keys` and `shared/secured` be backed up?
25. How does shared home differ from local home?
26. In a cluster, which directory is share-mounted?
27. Why avoid mounting all of `BITBUCKET_HOME`?
28. Under what conditions are NFSv3 and NFSv4 used?
29. Why must the service account UID match across nodes?
30. What role does the NFS lock service play?
31. How does Bitbucket Mesh change repository storage?
32. Does OpenSearch need backing up alongside the database/home?
33. Why must database migration not run while multiple nodes are active?
34. Which data sources must be backed up consistently?
35. Why is backing up only the database insufficient?
36. During restore, why can missing encryption keys break access to secrets?
37. Why test repository clone/push after installation?
38. Is a pool exhausted error always fixed by increasing pool size?
39. What symptoms indicate shared home is mounted incorrectly?
40. Besides application nodes, what infrastructure components does a complete cluster require?

**Completion criteria:** Learners can explain database/home/shared-home, create a UTF-8 PostgreSQL database and connect a Bitbucket sandbox, configure `bitbucket.properties` properly, distinguish local/shared directories in a cluster, and design a consistent backup plan covering database, home, and encryption keys.

## 29. Production Deployment Checklist

### Platform and Installation

- [ ] Bitbucket version remains under support.
- [ ] Java/OS/DBMS are listed in supported platforms.
- [ ] Dedicated service account with least privilege.
- [ ] Installation directory and home directory are separate.
- [ ] DNS/FQDN, HTTPS, and reverse proxy are accurate.
- [ ] License and admin accounts are securely managed.
- [ ] Firewall opens only required ports.

### Database

- [ ] Supported external DBMS.
- [ ] Dedicated database and dedicated role.
- [ ] UTF-8 and default schema configured properly.
- [ ] `pg_hba.conf`/firewall permits only appropriate nodes.
- [ ] TLS and credential storage comply with policy.
- [ ] Idle connections kept alive for at least 10 minutes.
- [ ] Connection pool sized for node count.
- [ ] DB monitoring, backups, and failover tested.
- [ ] No unsupported active-active topology used.

### Home and Storage

- [ ] `BITBUCKET_HOME` resides outside installation directory.
- [ ] Each node has its own local home.
- [ ] Only `${BITBUCKET_HOME}/shared` is mounted centrally.
- [ ] Shared file system meets consistency/locking/performance requirements.
- [ ] Consistent UID/GID and umask.
- [ ] NFS version matches Mesh migration state.
- [ ] Capacity and inode headroom available.
- [ ] Mesh node homes backed up if Mesh is used.

### Security and Backups

- [ ] `bitbucket.properties` is protected from exposure.
- [ ] DB password is protected via secret storage.
- [ ] `shared/keys`, `shared/secured`, and `secrets-config.yaml` are backed up.
- [ ] Database and home snapshots are consistent.
- [ ] Offsite backups and retention exist.
- [ ] Periodic restore drills run.
- [ ] Search index rebuild plan exists.
- [ ] Logs/metrics cover database, NFS, nodes, and OpenSearch.

## 30. Official References

The sources below were reviewed against Bitbucket Data Center 11.0 and related Atlassian documentation. Always re-verify supported platforms and patch releases prior to production deployment.

- [Install Bitbucket Data Center — Atlassian Documentation](https://confluence.atlassian.com/bitbucketserver/install-bitbucket-data-center-872139817.html)
- [Supported platforms — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html)
- [Bitbucket Data Center 11.0 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-11-0-release-notes-1904149891.html)
- [Connect Bitbucket to PostgreSQL — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/connect-bitbucket-to-postgresql-776640389.html)
- [Connect Bitbucket to an external database](https://confluence.atlassian.com/bitbucketserver/connect-bitbucket-to-an-external-database-776640378.html)
- [Configuration properties — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-config-properties-776640155.html)
- [Set the home directory — Atlassian Documentation](https://confluence.atlassian.com/bitbucketserver/set-the-home-directory-1188783738.html)
- [Set up a Bitbucket Data Center cluster](https://confluence.atlassian.com/bitbucketserver/set-up-a-bitbucket-data-center-cluster-776640052.html)
- [Adding and removing Data Center nodes](https://confluence.atlassian.com/bitbucketserver/adding-and-removing-data-center-nodes-776640065.html)
- [Bitbucket Data Center requirements](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-requirements-776640081.html)
- [Data recovery and backups — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/data-recovery-and-backups-776640050.html)
- [Bitbucket DIY Backup](https://confluence.atlassian.com/bitbucketserver/bitbucket-diy-backup-776640059.html)
- [Bitbucket Zero Downtime Backup](https://confluence.atlassian.com/bitbucketserver/bitbucket-zero-downtime-backup-776640061.html)
- [Install and configure a remote OpenSearch server](https://confluence.atlassian.com/bitbucketserver/install-and-configure-a-remote-opensearch-server-776640090.html)
- [Bitbucket Mesh](https://confluence.atlassian.com/bitbucketserver/bitbucket-mesh-776640103.html)

**Remember:** Bitbucket Data Center requires the database and home directory to be configured properly together. The database stores collaboration metadata and permissions; home/shared storage holds Git repositories, configuration, and application data. In a cluster, all nodes share the external database and **only** `${BITBUCKET_HOME}/shared`; the rest of home remains local. Production requires a supported DBMS, UTF-8, a dedicated role, adequate connection capacity, a file system with proper consistency/locking, and consistent backups of the database, home, Mesh data, and encryption keys. An installation is considered complete only after verifying startup, clone/push, PR metadata, cluster membership, and a restore plan.