# Setting up PostgreSQL, MySQL, or a supported database

Database Monitoring (DBM) connects the question "where is the database busy?" with query metrics, session activity, and evidence provided by the engine. To get reliable data, you must select the right database instance, enable appropriate statistics sources, grant monitoring permissions, and configure the Agent. A successful TCP connection or an appearing CPU chart does not prove DBM is fully configured.

This lesson belongs to the **Databases** chapter, guiding Datadog setup for PostgreSQL, MySQL, and how to choose deployment paths for other supported engines. The hands-on section uses a test database, synthetic data, and an Agent with separate administrative control. The SQL commands and configurations below are examples to adapt to your environment; the lesson does not assume an existing connection to or modification of a real database.

## 1. Define the observability level to operationalize

Separate data layers from the start:

| Layer | Question addressed | Typical source |
| --- | --- | --- |
| Infrastructure | Are there CPU, memory, disk, or network issues? | Host Agent or cloud integration |
| Database integration | How are connections, cache, replication, and engine status? | Check logging into the database |
| DBM query metrics | Which query groups contribute load and time? | Engine query statistics |
| Activity/samples/plans | Which sessions are running or waiting, and which plans are sampled? | Activity sources, sampling, and extra permissions |
| Logs and APM | Which application calls SQL, and where are errors along the path? | Log collection and application instrumentation |

The layers complement one another. APM can see database call duration from the application, yet does not see workloads from every client. DBM can see query load at the engine, yet does not automatically know the entire user journey. Cloud integration can bring in RDS CPU, yet does not replace the Agent reading SQL statistics for DBM.

Set handoff criteria for each required layer. For example, stage one collects query metrics and activity for a test instance; explain plans, schema collection, and database logs are opened only after completing the corresponding permissions and data scope.

## 2. Choose the right engine, version, and hosting combination

A self-hosted PostgreSQL guide is not a universal script for Aurora, Cloud SQL, or every PostgreSQL-compatible engine. A system speaking the MySQL protocol is not guaranteed to support all the same DBM features as MySQL either.

Record a deployment profile before installing:

```text
Actual engine and version:
Provider / self-hosted:
Primary, replica, and per-instance endpoints:
Databases/schemas to observe:
Planned Agent and integration version:
Where the Agent runs, identity, and network path:
Features to enable immediately / defer to a later phase:
```

Check the current support matrix for the exact engine and provider. Do not assume the latest engine version is already supported by Datadog merely because a client library can log in. MariaDB has its own guide; SQL Server and Oracle also have separate configuration, permission, and topology branches. [Datadog: DBM Setup Architectures](https://docs.datadoghq.com/database_monitoring/architecture/), [MySQL](https://docs.datadoghq.com/database_monitoring/setup_mysql/), [SQL Server](https://docs.datadoghq.com/database_monitoring/setup_sql_server/), [Oracle](https://docs.datadoghq.com/database_monitoring/setup_oracle/).

Pick one branch to take all the way to acceptance, then scale out. You do not need to install both PostgreSQL and MySQL at once to learn the workflow.

## 3. Place the Agent where it can read the actual database

```mermaid
flowchart LR
    A[Agent and database check] -->|SQL connection with monitoring permissions| B[Database instance]
    A -->|Telemetry to the right Datadog site| C[Datadog DBM]
    D[Cloud integration if using managed DB] -->|Platform metrics and metadata| C
    E[Instrumented application] -->|APM and correlation if configured| C
```

With self-hosted setups, an Agent on the database host also observes the operating system. With managed databases, the Agent typically runs on a separate VM or container platform with network reachability to the instance. The Agent host's CPU is then the collector machine's CPU, not the managed database's CPU.

A check must target a stable instance. A pooler or load-balanced endpoint rotating across multiple backends can corrupt statistics delta calculations between collections. For Aurora and similar topologies, choose instance endpoints per the documentation instead of reusing a load-balancing application endpoint. [Datadog: Agent architectures for DBM](https://docs.datadoghq.com/database_monitoring/architecture/).

An authentication proxy or tunnel may be required by some providers. In those cases, follow the supported branch, ensure one check configuration maps to one instance, and verify the database identity Datadog receives. Changing a display name does not fix a connection route that actually hops across multiple backends.

## 4. Verify three independent access paths

Three paths must work:

1. The Agent resolves DNS and connects to the database SQL port.
2. The monitoring account logs in, reads the proper statistics views/tables, and calls permitted helpers.
3. The Agent sends telemetry to the right Datadog site via configured egress or proxy.

An admin laptop reaching the database does not prove an Agent container can reach it. Test from the same network namespace or runtime environment as the Agent. Inside a container, `localhost` usually means that container; only use it if the database truly shares that network scope.

Restrict ingress rules to the actual Agent source, using private connectivity where architecture allows. If connections traverse TLS, verify CA and hostname instead of disabling certificate verification to bypass errors. Check clock and DNS as well, since certificate or expiration errors can stem from them.

The Datadog API key is for sending telemetry. The database password is for the SQL path. The two credentials have different lifecycles and permissions; one being valid will not fix an error in the other.

## 5. Use a dedicated monitoring account and manage secrets

The account used to **set up** extensions, roles, or parameters may require DBA privileges. The account the **Agent runs with routinely** should be a dedicated monitoring account with the permissions needed for selected features. Do not leave the Agent using an admin account just because initial login testing was convenient.

Permission to read statistics does not imply no sensitive data exists. It can expose SQL, schema names, user activity, or other sessions. Document who may view DBM in Datadog and which data is allowed to be sent.

Use an Agent-supported secrets management mechanism. The `ENC[...]` notation is a reference to a secret whose backend is already configured; writing that syntax into YAML does not create the secret or automatically enable decryption. [Datadog: Secrets Management](https://docs.datadoghq.com/agent/configuration/secrets-management/).

When preparing secrets, verify the Agent's identity can read the needed entry, update credentials per process, and confirm the check reconnects after rotation. Do not put passwords in Git, CLI arguments that end up in shell history, or screenshots of diagnostic output. Diagnostic data should be reviewed and redacted before sharing.

## 6. Prepare the Agent and configure the integration

Install the Agent per the guide for your OS or container platform, selecting the right Datadog site and API key. Verify the Agent version and bundled integration meet the chosen DBM branch. If an Agent is already running, add the check to the managed configuration instead of spinning up an extra collector with unclear ownership.

On a typical Linux package installation, files may live at:

```text
/etc/datadog-agent/conf.d/postgres.d/conf.yaml
/etc/datadog-agent/conf.d/mysql.d/conf.yaml
```

These are deployment example paths, not files in the learning module. Windows, containers, Kubernetes, or Fleet Automation deliver configuration differently. Identify where effective configuration lives and how changes are applied in that environment.

An instance check starts with `dbm: true` to enable supported DBM features. This flag does not grant permissions, install extensions, or turn on Performance Schema. It instructs the Agent to use the sources the database and account have prepared.

Maintain a single primary configuration source. If two Agents read the same database instance outside a supported collection design, it can cause duplicate load or hard-to-explain data. Check both static configs and Autodiscovery before scaling out.

## 7. PostgreSQL branch: understand the two steps of pg_stat_statements

The following examples target self-hosted PostgreSQL 16 and a test database named `labdb`. Before applying to another version or managed service, choose the corresponding guide branch.

`pg_stat_statements` has a server-level loadable module and a database-level extension that creates SQL objects. Loading the module requires configuring `shared_preload_libraries` and restarting the server; running `CREATE EXTENSION` alone does not replace that step. [PostgreSQL: pg_stat_statements](https://www.postgresql.org/docs/16/pgstatstatements.html).

An illustrative configuration snippet for the lab:

```conf
# Example if no other libraries are currently in the list.
shared_preload_libraries = 'pg_stat_statements'
track_activity_query_size = 4096
```

If the server already loads other libraries, append to the existing list rather than overwriting and dropping them. Plan restarts for changes requiring a restart, record before/after values, and verify the configuration took effect after the server comes back up.

Check the query identifier mechanism of your version against the extension docs. Extra options such as I/O tracking or statements inside functions have their own purpose and overhead; do not turn everything on as a substitute for a clear measurement goal.

## 8. PostgreSQL: create baseline permissions for query metrics

In the lab, the DBA creates a dedicated account using the appropriate secret provisioning process. The SQL example uses a placeholder, not a working password:

```sql
CREATE ROLE dd_monitor LOGIN INHERIT
  PASSWORD '<LAB_PASSWORD_FROM_SECRET_PROCESS>';
GRANT CONNECT ON DATABASE labdb TO dd_monitor;
GRANT pg_monitor TO dd_monitor;
```

Connect to `labdb` as an appropriate admin account and prepare the extension objects:

```sql
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
GRANT USAGE ON SCHEMA public TO dd_monitor;
```

The example assumes the extension is installed in the `public` schema. If your environment places extensions in another schema, adjust permissions and name resolution per the supported branch; do not create a duplicate copy just to silence an error.

`pg_monitor` is a monitoring role with broad visibility into statistics, which should be evaluated alongside data policy. It is not permission to read all business tables. Do not add `SUPERUSER` or `SELECT` on all application data to fix an unanalyzed statistics error.

Full Datadog configuration also includes per-database objects for explain plans and additional features. The baseline here serves query metrics; it should not be treated as having all features enabled. When expanding, prepare each collected database according to the current PostgreSQL branch. [Datadog: Self-hosted PostgreSQL setup](https://docs.datadoghq.com/database_monitoring/setup_postgres/selfhosted/).

## 9. PostgreSQL: verify with the account the Agent will use

After changes, log in as `dd_monitor` from the Agent environment and run small read-only checks:

```sql
SELECT current_database(), current_user;
SHOW shared_preload_libraries;
SHOW track_activity_query_size;

SELECT extname, extversion
FROM pg_extension
WHERE extname = 'pg_stat_statements';

SELECT count(*) AS statement_groups
FROM pg_stat_statements;
```

Confirm you are on the right server/database and can read statistics. `count(*)` does not prove the Agent sees full query text for other workloads; test further with a synthetic application query run by another test user, then confirm query text and stats are not masked due to permissions.

If `pg_stat_statements` lacks expected rows, verify the workload actually ran, the module is loaded, the extension is in the right database, and the query identifier is active for your version. Do not call statistics reset functions to "clean up" production; resetting can disrupt other tools relying on counter deltas.

In PostgreSQL, installing an extension in one database does not make the extension's views automatically exist in every other database. When changing `dbname`, re-verify required objects in the new target. Distinguish server-wide query statistics from the connection scopes required for relation metrics or schema info.

## 10. PostgreSQL: initial-stage Agent configuration

Example for a lab database accessed via a hostname with a proper TLS certificate:

```yaml
init_config:

instances:
  - dbm: true
    host: pg-lab.internal.example
    port: 5432
    dbname: labdb
    username: dd_monitor
    password: 'ENC[dbm_lab_pg_password]'
    ssl: verify-full
    ssl_root_cert: /etc/datadog-agent/certs/lab-db-ca.pem
    service: orders-postgres
    tags:
      - env:staging
      - team:platform
    query_metrics:
      enabled: true
    query_activity:
      enabled: true
    query_samples:
      enabled: false
    collect_schemas:
      enabled: false
```

`query_samples` temporarily disables explain sample collection, and schema collection is separated into a later expansion step. With your installed integration version, check option names and support in the corresponding example file. `ssl: verify-full` requires a trusted CA and a hostname matching the certificate; the CA file must exist in the Agent's environment, not only on the administrator's machine. [Datadog: Postgres integration config example](https://github.com/DataDog/integrations-core/blob/master/postgres/datadog_checks/postgres/data/conf.yaml.example).

`service` here describes the database service, and does not automatically need to match every application calling the database. If multiple applications share an instance, keep database identity stable and perform application linking via appropriate correlation features.

Do not treat `dbname: labdb` as a guarantee that every telemetry type covers only `labdb`. Statistics and collection options have different scopes; use dedicated filtering configurations if you need to restrict data, then validate on actual data.

## 11. PostgreSQL: expanding to plans, relation metrics, and multiple databases

Once query metrics work, choose next features based on operational questions:

- **Explain plans:** prepare helper functions, schema, and permissions per your version's guide, then enable the corresponding samples options.
- **Relation metrics:** select tables/indexes to observe and database connection scope; avoid collecting every relation right from the start.
- **Multiple databases:** use supported database autodiscovery, include/exclude filters, and helper objects in each required database.
- **Schema/column statistics:** review permissions, metadata types sent, and catalog-reading cost before enabling.

Helpers with `SECURITY DEFINER` execute with the owner's privileges, so inspect the owner, `EXECUTE` grants, object resolution, and input scope. Do not replace the helper with an arbitrary SQL execution function. Use the vendor-supported definition for your exact version and manage changes to it as an operational artifact.

Do not swap `EXPLAIN` for `EXPLAIN ANALYZE` to get "richer data": ANALYZE executes the statement. Plan collection has its own mechanisms and limits, and not every query type gets a sample plan. [PostgreSQL: EXPLAIN](https://www.postgresql.org/docs/16/sql-explain.html).

Enable one feature group at a time, checking data and overhead after each step. If plans are missing while query metrics already work, record acceptance status per feature; do not wipe working configuration to start over from scratch.

## 12. MySQL branch: prepare Performance Schema

The MySQL example uses self-hosted version 8.0. MariaDB requires a separate guide branch. Performance Schema is the engine's activity-observability source; statement summary digests and statement history are not the same table with the same retention.

An illustrative lab configuration:

```ini
[mysqld]
performance_schema=ON
max_digest_length=4096
performance_schema_max_digest_length=4096
performance_schema_max_sql_text_length=4096
performance-schema-consumer-events-statements-current=ON
performance-schema-consumer-events-waits-current=ON
performance-schema-consumer-events-statements-history-long=ON
```

Verify option names, availability, and restart requirements for your deployed version. Length limits govern how much SQL/digest is observable; raising them also calls for resource consideration. Do not assume editing a config file without restarting changes the running values.

Performance Schema has instruments and consumers. Even when enabled at the server level, if a required consumer is off, the corresponding feature will lack data. [MySQL: Performance Schema Quick Start](https://dev.mysql.com/doc/refman/8.0/en/performance-schema-quick-start.html).

With managed MySQL, these values may be managed via parameter groups/flags, and some consumers are configured at runtime. Do not edit files on a host you do not manage; use the appropriate provider branch.

## 13. MySQL: monitoring account and host scope

MySQL distinguishes accounts by user and host. In a local lab example, you can use an account matching connections from `127.0.0.1`; for a remote Agent, substitute the properly restricted source and verify which account actually matches upon login.

```sql
CREATE USER 'dd_monitor'@'127.0.0.1'
  IDENTIFIED BY '<LAB_PASSWORD_FROM_SECRET_PROCESS>';
ALTER USER 'dd_monitor'@'127.0.0.1'
  WITH MAX_USER_CONNECTIONS 5;
GRANT PROCESS, REPLICATION CLIENT ON *.*
  TO 'dd_monitor'@'127.0.0.1';
GRANT SELECT ON performance_schema.*
  TO 'dd_monitor'@'127.0.0.1';
```

These are baseline permissions to read statistics, not full permissions for every feature. Suitable connection limits also depend on additional collection jobs enabled; monitor the limit instead of raising it indefinitely on connection errors.

`PROCESS` can expose session/query details of other users. Do not claim this account "cannot see any sensitive data." Also do not grant `SELECT ON *.*` or admin privileges as a substitute for analyzing a missing feature.

For schema metadata, index metrics, explain procedures, and runtime consumer setup, different additional privileges apply. Follow the exact version branch and feature purpose; for example, seeing metadata does not necessarily require permission to read table rows. [Datadog: Self-hosted MySQL setup](https://docs.datadoghq.com/database_monitoring/setup_mysql/selfhosted/).

## 14. MySQL: verify statistics sources with read-only SQL

Log in with the Agent account and check identity alongside runtime configuration:

```sql
SELECT VERSION(), CURRENT_USER(), USER();
SHOW VARIABLES LIKE 'performance_schema';
SHOW VARIABLES LIKE '%digest_length';

SELECT NAME, ENABLED
FROM performance_schema.setup_consumers
WHERE NAME IN (
  'statements_digest',
  'events_statements_current',
  'events_statements_history_long',
  'events_waits_current'
);

SELECT COUNT(*) AS digest_groups
FROM performance_schema.events_statements_summary_by_digest
WHERE DIGEST IS NOT NULL;
```

`CURRENT_USER()` confirms the active privilege account; differences from the connecting user/host give clues when account rules do not match as expected. If login fails, check connection source, auth plugin, and TLS before creating additional wildcard accounts.

If digests have rows yet your test workload is absent, check statement instrumentation, executing user, schema, and retention time. History tables have finite size; short or infrequent queries may lack samples even when summary statistics exist.

Enabling/disabling consumers modifies observability configuration and is no longer a read-only query. Have a DBA perform this within agreed scope or via supported bounded procedures. Do not grant broad UPDATE privileges on Performance Schema to the Agent just to avoid creating a procedure.

## 15. MySQL: initial-stage Agent configuration

Example for an Agent connecting directly to a lab database over TLS. Hostname, secret, and CA must be replaced with real values from your test environment:

```yaml
init_config:

instances:
  - dbm: true
    host: mysql-lab.internal.example
    port: 3306
    username: dd_monitor
    password: 'ENC[dbm_lab_mysql_password]'
    ssl:
      ca: /etc/datadog-agent/certs/lab-db-ca.pem
      check_hostname: true
    service: orders-mysql
    tags:
      - env:staging
      - team:platform
    query_metrics:
      enabled: true
    query_activity:
      enabled: true
    query_samples:
      enabled: false
    index_metrics:
      enabled: false
    collect_schemas:
      enabled: false
```

This configuration intentionally validates metrics/activity first without requiring explain procedures or index/schema permissions yet. Compare options against the installed integration, as defaults and capabilities can vary. [Datadog: MySQL integration config example](https://github.com/DataDog/integrations-core/blob/master/mysql/datadog_checks/mysql/data/conf.yaml.example).

If the Agent is co-located and uses TCP loopback, use an account host matching that connection. If using a Unix socket, configure `sock` per integration docs and check socket file permissions; do not assume `localhost` always means socket. For remote connections, validate certificates against the real hostname and keep hostname verification enabled.

A TCP connect timeout differs from an access denied error. An unreadable CA differs from a wrong password. Record the specific error and isolate one layer at a time, avoiding simultaneous parameter changes that obscure what fixed the issue.

## 16. MySQL: expanding samples, plans, and metadata

When you want query samples/plans, create the procedures and grant `EXECUTE` per Datadog's guide for the schemas to collect. Inspect procedure ownership, definer privileges, and target schemas. An account with only the baseline privileges from earlier sections cannot automatically fetch all plans.

If you want schema metadata, confirm visibility of tables in `INFORMATION_SCHEMA`. In MySQL, metadata visibility is a separate issue; you can have query metrics while table lists are incomplete because the account cannot see the tables. Check options such as `REFERENCES` in the current guide and grant only at the required scope instead of opening read access to all data.

If you want index metrics, grant the exact supporting privileges required by your integration version. Keep limits on index/schema counts and measurable collection rates. Do not turn on broad schema collection on an instance with very many tables before timing catalog queries.

Using a procedure to enable consumers at runtime also requires checking state after restarts or failovers. Startup config, runtime state, and what the Agent observes must remain consistent. [Datadog: MySQL DBM troubleshooting](https://docs.datadoghq.com/database_monitoring/setup_mysql/troubleshooting/).

## 17. Managed databases: follow the provider deployment path

With RDS, Aurora, Cloud SQL, or Azure, place the Agent where it can reach each instance. Database user, network identity, cloud API identity, and secret-reading identity can be four distinct principals.

Engine changes typically go through parameter groups, flags, or provider-supported configuration tools. Distinguish stored values from runtime values and pending-reboot status. Read replicas may disallow DDL to install objects; perform setup on the writer according to engine/provider replication, then verify results on replicas.

For RDS, read the dedicated branch combining cloud integration, database parameters, and Agent setup. Do not grant full admin privileges simply because a managed service lacks a self-hosted-style superuser. [Datadog: RDS PostgreSQL](https://docs.datadoghq.com/database_monitoring/setup_postgres/rds/), [RDS MySQL](https://docs.datadoghq.com/database_monitoring/setup_mysql/rds/).

Telemetry identity must match the real resource: instance endpoint, account, region, and required provider metadata. If the Agent runs on an EC2 instance next to RDS, the EC2 host tag does not substitute for the RDS identifier.

During failover, watch which instance changes role and whether the check route switches backends unexpectedly. Only conclude monitoring survives failover after verifying data, identity, and check status in an authorized test.

## 18. Apply and check the Agent layer by layer

After preparing the database, secrets, certificates, and config, apply changes via your environment's Agent management mechanism. Reference commands on Linux:

```bash
sudo datadog-agent configcheck
sudo datadog-agent status
sudo datadog-agent check postgres
# Or when validating MySQL:
sudo datadog-agent check mysql
```

The `check` command actually connects to and reads the database; run it only on authorized targets and a reasonable number of times. Restart/reload per platform guidelines if needed to load new configuration. Do not repeatedly run manual checks alongside the service and create extra collection load.

Read results in order:

1. Was the check loaded properly and only for the intended instance?
2. Were secrets resolved, and did DNS/TLS/auth succeed?
3. Do enabled metrics, activity, and samples jobs report individual errors?
4. Is the Agent sending payloads to the right site?
5. Does the UI show fresh data for the right database instance and time range?

Do not rely solely on a green service check. A successful connection can still accompany permission errors in a secondary job. Diagnostic output can also contain endpoints, SQL, or sensitive config; review privately and redact before sharing with others.

## 19. Verify in Datadog with a small workload

Select the staging environment, instance, and an absolute time range. Check displayed identity, engine/version, and tags. Do not glance at a similarly named database and conclude the new config reached the right place.

Run a small read workload against a prepared synthetic table, such as fetching an order by primary key. Repeat a bounded number of times, recording start/end timestamps and executing user. Do not run large table scans or intentionally exhaust the connection pool just to make a chart line easy to spot.

Validate by feature:

| Selected feature | Required evidence | Limits to record |
| --- | --- | --- |
| Query metrics | Test query group and changing statistics | Grouped by normalized query |
| Activity | Observable session/workload if long enough | Short queries may not be caught in samples |
| Explain plan | Plan/sample for supported queries | Do not expect every invocation to have a plan |
| Schema/relation | Right objects within permitted scope | Include/exclude rules and collection caps |
| Host/cloud metrics | Resources for the right instance | Cloud sources have their own latency |

Aggregate statistics and query samples do not have the same coverage. Lacking a sample for a specific query does not prove that query never ran. Conversely, seeing one sample does not tell you total execution counts. Wait an appropriate collection interval and compare from the same source and time window.

## 20. Control collected data and costs

DBM normalizes queries to group statements with the same structure. However, table names, column names, database names, SQL comments, and database logs can carry sensitive information; do not treat query parameter obfuscation as protection for every data channel. [Datadog: Database Monitoring Data Collected](https://docs.datadoghq.com/database_monitoring/data_collected/).

Test with synthetic data and inspect the displayed payload: object names, comments, query text, samples, and plans. If your organization prohibits a type of metadata, identify which feature sends it and configure/restrict it before scaling out. Do not put user IDs, emails, or tokens into SQL comments or schema names to assist tracing.

Monitor connection counts of the monitoring account, duration of collector queries, and CPU/memory on both the Agent and the database. There is no guaranteed fixed overhead ratio across all workloads. Sampling, relation metrics, catalog collection, and custom queries can all shift the amount of work performed.

Costs also relate to DBM instance counts, log volume, and extra metrics generated. Keep instance identifiers stable, avoiding multiple identities for the same resource due to collector renaming or proxy configuration. Check your account's usage model when scaling out rather than assuming a `dbm: true` flag incurs no cost.

## 21. Troubleshoot by symptom

| Symptom | Check first | Properly scoped action |
| --- | --- | --- |
| Cannot connect | DNS, route, port, Agent namespace | Fix connectivity path and ingress source |
| Access denied / auth failed | Account host, secret, plugin/TLS, role | Fix credentials/permissions for the right user |
| Base metrics present, query metrics missing | `dbm`, stats source, read permissions | Check pg_stat_statements or digests |
| PostgreSQL reports missing relation/view | Extension database/schema, preload | Check exact target and runtime config |
| Metrics present, plans missing | Samples, helper/procedure, supported query | Complete proper plan permissions/features |
| Missing tables/schemas | Connection scope and metadata visibility | Grant/filter what is needed, not everything |
| Data jumps between hosts | Load-balanced endpoint or wrong identity | Split checks per actual instance |
| Healthy connection but UI lacks data | Site, egress, time range, and filters | Verify intake path and actual tags |

When one branch fails, preserve evidence of the layers that already work. Do not keep escalating permissions or toggling every option at random. One change with a clear hypothesis, followed by retesting, isolates root cause much faster.

If debugging is needed, enable it for a bounded time and narrow scope, noting when to turn it off. Before sharing logs, strip secrets and sensitive query content. Do not leave debug logging running indefinitely waiting for an issue with no reproduction plan.

## 22. Scale out, hand off, and ensure reversibility

Once an instance meets acceptance criteria, move the configuration into your agreed management mechanism. Parameterize endpoint, environment, secret reference, and feature scope. Do not copy the same `reported_hostname` or database identifier across every instance.

Break rollout into verifiable changes: engine config, SQL objects/permissions, secret/network, Agent config, and UI acceptance. Parts may require coordination across DBA, platform, and application teams, yet someone must own the end-to-end outcome.

A rollback/offboarding plan must distinguish stopping collection from deleting shared objects. You can disable the check or new feature first, confirm the Agent is no longer using the credential, and then revoke the dedicated role/account per procedure. Do not unilaterally drop `pg_stat_statements`, disable Performance Schema, or remove preload libraries if other tools depend on them.

Secret rotation, engine/Agent upgrades, topology changes, and failovers are all moments requiring re-verification. For new replicas, new databases, or new schemas, verify permissions and filters extend as expected; do not assume Autodiscovery automatically provisions missing objects or permissions.

## 23. Acceptance template and lab exercise

```text
Target:
  Engine/version, self-hosted or provider:
  Instance endpoint, primary/replica, database/schema:

Collector:
  Agent/integration version, run location, site:
  Owner of the single check configuration:

Access:
  Monitoring account, host rule/role, secret reference:
  TLS/CA/hostname verification:
  Effective statistics source configuration:

Features:
  Query metrics / activity / samples / plans:
  Relation/index/schema collection:
  Logs and APM correlation if applicable:

Evidence:
  Check loaded cleanly, login as monitoring user:
  Synthetic workload, timestamp, and data in Datadog:
  Items absent or out of scope:

Operations:
  Overhead/connection baseline, rotation, and owner:
  How to stop collection, revoke permissions, and re-verify after changes:
```

The minimum lab is to pick a test PostgreSQL or MySQL instance, complete the metrics/activity path, and fill out the acceptance sheet. Then choose exactly one additional feature such as explain plans or schema collection, add the necessary permissions/config, and record the difference in data and overhead.

The desired outcome is a properly identified database instance, an Agent reading with verified monitoring permissions, telemetry appearing within the intended scope, and unenabled parts clearly documented. Once those are evidenced, DBM data has the foundation needed for query, latency, and operational investigations.
