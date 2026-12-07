# Least-privilege database permissions and connection source selection

A good Database Monitoring configuration must answer two questions: what is the Agent allowed to read, and which database instance are the numbers coming from? If permissions are too broad, the monitoring account can exceed its operational purpose. If the wrong endpoint is chosen, the dashboard still shows numbers, yet you might be analyzing a replica while the application is failing elsewhere.

In Datadog, design permissions and connection paths together. This lesson uses PostgreSQL as the hands-on example, then compares it with MySQL, SQL Server, and cloud-managed databases. The goal is a verifiable collection contract: the right principal, the right source, sufficient data for selected features, and evidence of access boundaries.

## 1. "Least privilege" must be tied to specific features

There is no single `GRANT` statement that fits every engine and every need. Before requesting permissions, list the data to collect and why it is needed.

| Operational need | Desired data | Permission scope to review |
|---|---|---|
| Know whether the instance is up | Connections, status, and counters | Login and reading appropriate system info |
| Find SQL groups generating load | Query execution statistics | Statistics views or Performance Schema |
| Analyze waiting sessions | Sessions, activity, and waits | Ability to see other sessions' details |
| View explain plans | Query plans | Explain mechanism supported by engine/integration |
| Custom business metric | Results of team-written SQL | Permissions on the exact view or table queried |
| Collect database logs | Log files or log service | Log read permissions at source, separate from SQL privileges |

A metric counting orders from an application table is a different requirement from reading database statistics. Enabling extra features can change the access contract; do not assume an account sufficient for one feature is automatically sufficient or appropriate for all.

State the request concretely, for example: "Collect query metrics and session states on instance orders-primary; do not collect custom queries reading the orders table." This lets the DBA evaluate permissions and helps operators understand which data is intentionally absent.

## 2. Distinguish three database observation sources

Databases often have multiple paths sending signals to Datadog:

```mermaid
flowchart LR
    APP[Application and tracer] -->|Business SQL| DB[(Database instance)]
    APP -->|APM spans| DD[Datadog]
    AG[Datadog Agent] -->|Monitoring SQL connection| DB
    AG -->|DBM telemetry| DD
    CLOUD[Cloud APIs and log services] -->|Metrics or logs| DD
```

The DBM Agent uses a SQL user to query performance data. For self-hosted databases, the Agent can run on the database machine; for managed services, the Agent connects from an external machine or workload. [DBM Setup Architectures](https://docs.datadoghq.com/database_monitoring/architecture/).

These paths answer different questions:

- APM shows which database operation the application ran within a traced request.
- DBM shows state and workload seen from the monitored database instance.
- Cloud metrics show signals provided by the cloud service.
- Database logs can record errors, events, or SQL depending on logging configuration.

Therefore, seeing RDS CPU in Datadog does not prove the Agent has logged in via SQL successfully. Having a database client span in APM does not prove DBM sees all workloads on the server either. When investigating missing data, identify the collection path first and only then fix permissions on that path.

## 3. Choose where the Agent runs and the target address

Examine both the connection origin and the destination it actually reaches:

| Model | Connection origin to check | Target to identify |
|---|---|---|
| Agent on same machine as PostgreSQL | Agent service account, loopback, or socket | PostgreSQL process on that machine |
| Agent on separate VM | Network address seen by the database | Endpoint of the specific instance |
| Agent in container | Network namespace, routes, and mounts | Database outside container or mounted socket |
| Agent monitoring managed DB | Agent workload and private network | Provider-supported endpoint for the instance |
| Multiple Agents watching one target | Check ownership and schedule | Whether the same instance is collected twice |

`localhost` inside a container points to the container itself according to the network mode, not automatically the database machine. Likewise, testing connectivity from an admin laptop does not prove an Agent in another subnet has the same path.

For self-hosted PostgreSQL DBM, Datadog requires connecting directly to the monitored host, preferring loopback or socket when the Agent is on the same machine. Poolers, load balancers, or failover endpoints that switch backends can corrupt statistics deltas across collections. [Self-hosted Postgres DBM](https://docs.datadoghq.com/database_monitoring/setup_postgres/selfhosted/).

An example of why per-instance endpoints matter:

```text
Collection 1: endpoint shared-db -> instance A, counter = 1,000
Collection 2: endpoint shared-db -> instance B, counter = 8,000
```

The delta of 7,000 in this example is not evidence that instance A just ran 7,000 operations. The two values belong to two different sources. Renaming a tag to a shared name does not fix the measurement source problem.

When both writer and replicas need monitoring, configure an entry per instance, confirm actual roles, and verify data on each entry. A replica lets you observe its workload and status; do not use replica numbers to infer total writer activity.

For a provider-mandated authentication proxy, check its dedicated guide: that path must bind stably to the intended instance and report the right identity. `reported_hostname` helps name the source in some proxy architectures; it does not turn a load-balanced path across multiple backends into a single statistics source. [RDS Postgres: working with hosts through a proxy](https://docs.datadoghq.com/database_monitoring/setup_postgres/rds/#working-with-hosts-through-a-proxy).

## 4. Separate setup privileges from the long-lived Agent account

An administrator or admin pipeline may need to create users, install extensions, create helper functions, and change server parameters. The Agent's day-to-day account does not need to inherit all the privileges of whoever performed those tasks.

| Principal | Work | Evidence to retain |
|---|---|---|
| DBA or setup pipeline | Create principal and helper objects | SQL migrations, owner, and scope |
| Agent database user | Run selected collection queries | Effective privileges and verification output |
| Agent OS/workload identity | Read config, secrets, CA, and send telemetry | Permissions in the Agent runtime environment |
| Datadog viewer | View collected observability data | Datadog permissions aligned with responsibility |

Avoid reusing a database owner or application account as the monitoring user. Separate accounts make it easier to distinguish activity, rotate secrets, and revoke access without changing application logins.

Read-only permission on application tables is also no guarantee of zero resource impact. A read query still uses CPU, I/O, and a connection. When evaluating additional features, weigh data scope alongside query frequency and cost.

## 5. PostgreSQL example: principal for monitoring

The example below targets PostgreSQL 15–18 in a self-hosted lab and illustrates the baseline principal/permissions. Follow documentation for your exact engine, Agent, and hosting when deploying. This is not yet the full DBM setup for every feature.

The DBA creates a dedicated login role without these administrative attributes:

```sql
CREATE ROLE datadog
    LOGIN INHERIT
    NOSUPERUSER NOCREATEDB NOCREATEROLE
    NOREPLICATION NOBYPASSRLS;
```

In `psql`, the DBA sets the password via the environment's secret management process; you can use the following interactive command rather than putting real passwords into sample SQL or shell history:

```text
\password datadog
```

Role attributes and ownership in PostgreSQL have scopes that must be understood separately; roles are defined at the cluster level. Setting `NOSUPERUSER` does not strip all privileges inherited through role memberships or other object grants. [PostgreSQL CREATE ROLE](https://www.postgresql.org/docs/18/sql-createrole.html).

Grant the principal connect rights to the expected bootstrap database and the monitoring role:

```sql
GRANT CONNECT ON DATABASE postgres TO datadog;
GRANT pg_monitor TO datadog;
```

`pg_monitor` allows reading monitoring information, settings, and statistics that are otherwise restricted; it includes related monitoring roles. It differs from `pg_read_all_data`, which is meant for reading object data. [PostgreSQL predefined roles](https://www.postgresql.org/docs/18/predefined-roles.html).

Do not add `pg_read_all_data`, write permissions, or membership in application roles just to make an unclassified error disappear. First identify which collector failed, which SQL it needs to run, and whether that feature is within the chosen scope.

`GRANT CONNECT` on one database does not automatically forbid connecting to remaining databases. Privileges via `PUBLIC`, role membership, and authentication configuration still count toward effective access. Similarly, `USAGE` on a schema and `SELECT` on a table are distinct privileges. [PostgreSQL GRANT](https://www.postgresql.org/docs/18/sql-grant.html).

## 6. Proper permissions still require properly prepared statistics

`pg_stat_statements` must be preloaded on the server; adding or removing a module in `shared_preload_libraries` requires a restart. The extension's views and functions are created in each database with `CREATE EXTENSION`. Module statistics are server-wide, whereas the objects used to access them reside in the database where the extension is installed. [PostgreSQL pg_stat_statements](https://www.postgresql.org/docs/18/pgstatstatements.html).

This explains a common situation: the user can log in and has `pg_monitor`, yet the Agent reports the view cannot be found. The cause may be that the extension is not installed in the connected database, not a lack of permission to read all application tables.

The DBA must prepare extensions and helpers per selected features. For PostgreSQL DBM, the Datadog guide includes a supporting schema, explain functions, and additional steps. Perform those steps in the right database under an appropriate owner; do not grant extension-creation privileges or long-lived superuser to the Agent just so it can self-install. [Postgres DBM setup](https://docs.datadoghq.com/database_monitoring/setup_postgres/selfhosted/#grant-the-agent-access).

In a replicated cluster, setup changes must be performed on the writer per the replication model and hosting guide. Logging into a read replica to try creating objects can fail due to server role; escalating login privileges will not fix being in the wrong place to make the change.

Place two checks side by side:

| Check | Question |
|---|---|
| Prerequisite | Does the module/view/helper exist in the right place? |
| Authorization | Is the Agent principal allowed to use that object? |

If a prerequisite is missing, record the exact gap. Avoid widening permissions and losing track of the root cause.

## 7. Authentication, network, and TLS are separate layers

For self-hosted PostgreSQL, a lab HBA rule can restrict database, user, source address, and authentication method:

```text
# Example: replace address with the actual source seen by the server.
hostssl  postgres  datadog  10.20.1.15/32  scram-sha-256
```

This is just one example record, not an entire HBA policy. PostgreSQL selects the first matching record; if authentication for that record fails, it does not fall through to subsequent records. Check rule ordering and the OS-appropriate reload mechanism. [PostgreSQL pg_hba.conf](https://www.postgresql.org/docs/18/auth-pg-hba-conf.html).

Firewalls/security groups and routes must also permit the right source to reach the right port. The source address after NAT or a proxy can differ from the address seen inside a container. Use infrastructure and database-side evidence to confirm; do not open the whole Internet simply because the source IP is unknown.

For TCP connections with TLS, `verify-full` both validates the CA chain and checks the hostname in the certificate. `require` and `verify-full` do not share the same identity verification guarantees. Choose hostname, CA, and TLS mode consistently with the database service. [PostgreSQL SSL support](https://www.postgresql.org/docs/18/libpq-ssl.html).

If certificate errors appear when switching from hostname to IP, check the names in the certificate before disabling verification. If the CA is mounted in a container yet the service account cannot read it, that is a file-access error on the Agent side, not a SQL privilege issue on the database user.

With a Unix socket, there is no TLS hostname verification as with TCP. Evaluate socket file permissions and local authentication rules instead of copying network-connection assumptions verbatim.

## 8. Verify from the exact place the Agent runs

Run probes in the Agent runtime environment or a test environment sharing the same network path, CA, and credential mechanism. A root shell succeeding does not prove the Agent service account can read the same secret and CA.

Example using `psql` prompting interactively for a password; replace placeholders before running in the lab:

```sh
psql "host=<INSTANCE_HOSTNAME> port=5432 dbname=postgres user=datadog sslmode=verify-full sslrootcert=<CA_FILE> connect_timeout=5" -W
```

Do not paste passwords into commands, screenshots, or captured outputs. Once in the session, verify identity and connection target:

```sql
SELECT current_user,
       session_user,
       current_database(),
       inet_server_addr(),
       inet_server_port(),
       pg_is_in_recovery();
```

Record the output together with endpoint and timestamp; cross-check against infrastructure inventory. IP or recovery status alone is not an immutable global identifier. With sockets, network addresses may not appear as in TCP connections. These session-info functions help verify execution location and principal. [PostgreSQL system information functions](https://www.postgresql.org/docs/18/functions-info.html).

Next, check baseline statistics with bounded queries:

```sql
SELECT datname, numbackends
FROM pg_stat_database
WHERE datname = current_database();

SELECT extname
FROM pg_extension
WHERE extname = 'pg_stat_statements';

SELECT count(*) AS statement_groups
FROM pg_stat_statements;
```

If the extension is in another schema, adjust schema qualification or `search_path` per design. Zero groups does not mean the same thing as "relation does not exist" or "permission denied." Those outcomes lead to different troubleshooting steps. [Troubleshooting Postgres DBM setup](https://docs.datadoghq.com/database_monitoring/setup_postgres/troubleshooting/).

### Prove visibility of other sessions

Reading only your own row does not prove monitoring permissions are sufficient. In the lab, use a separate workload user to open a session with `application_name=orders-lab-workload` and run a harmless operation long enough to observe:

```sql
SELECT pg_sleep(12);
```

During that time, the `datadog` session checks:

```sql
SELECT usename, datname, application_name, state, query
FROM pg_stat_activity
WHERE application_name = 'orders-lab-workload';
```

Expect to see the lab session and known synthetic query rather than masked values. If no row appears, first check whether both sessions are on the same instance and running concurrently. Do not conclude missing permissions from a single check that missed the timing window.

`pg_stat_activity` describes current activity, whereas cumulative statistics follow their own update and snapshot rules. Reads inside a long-running transaction may not change as expected. Use short check sessions and understand the type of view you are reading. [PostgreSQL monitoring statistics](https://www.postgresql.org/docs/18/monitoring-stats.html).

Do not copy raw queries from real workloads into permission reports. Synthetic workloads test SQL visibility without using customer data.

## 9. Also verify permission boundaries

A privilege contract must prove both allowed operations and intended boundaries. Do not run test write commands on production tables to check limits.

In the lab database, the DBA can create a synthetic object under an admin owner, not owned by `datadog`:

```sql
CREATE SCHEMA permission_lab;
CREATE TABLE permission_lab.private_marker (id integer PRIMARY KEY);
INSERT INTO permission_lab.private_marker VALUES (1);
REVOKE ALL ON SCHEMA permission_lab FROM PUBLIC;
REVOKE ALL ON TABLE permission_lab.private_marker FROM PUBLIC;
GRANT USAGE ON SCHEMA permission_lab TO datadog;
```

This example intentionally allows resolving the schema without granting table read access. As `datadog`, test each statement separately:

```sql
SELECT * FROM permission_lab.private_marker;
```

```sql
UPDATE permission_lab.private_marker SET id = id;
```

Expect both to be denied if no additional effective grants exist. Denial here is the passing result of the lab. If either succeeds, investigate role memberships, grants, ownership, and inherited permissions before calling the account least-privilege.

The DBA can inspect effective privileges without issuing writes:

```sql
SELECT has_table_privilege(
    'datadog', 'permission_lab.private_marker', 'SELECT'
) AS can_read_marker;

SELECT has_table_privilege(
    'datadog', 'permission_lab.private_marker', 'UPDATE'
) AS can_update_marker;
```

Privilege inquiry functions help determine permissions on a specific object; they do not replace auditing all role memberships, helpers, and other access paths. [Access privilege inquiry functions](https://www.postgresql.org/docs/18/functions-info.html#FUNCTIONS-INFO-ACCESS-TABLE).

A lab result showing "cannot read/write private_marker" only proves the boundary for that object. It does not prove the principal cannot see any sensitive data: statistics, SQL text, or other objects still must be evaluated under the collection contract.

## 10. Agent configuration must express the right scope

After preparing permissions and prerequisites, configure the Postgres check on the Agent. The following example is for a dedicated TCP source in the lab, with query metrics enabled and explain plans deliberately disabled:

```yaml
init_config:
instances:
  - host: "<INSTANCE_HOSTNAME>"
    port: 5432
    dbname: postgres
    username: datadog
    password: "ENC[orders_lab_dbm_password]"
    ssl: verify-full
    ssl_root_cert: "<CA_FILE_VISIBLE_TO_AGENT>"
    dbm: true
    query_samples:
      enabled: false
    tags:
      - env:lab
      - service:orders-db
      - team:platform
```

Keys such as `dbname`, `ssl`, `ssl_root_cert`, `dbm`, and `query_samples` must be verified against the installed check version. `query_samples.enabled: false` here disables explain-plan samples; it should not be interpreted as turning off all forms of SQL data. [Postgres check configuration reference](https://github.com/DataDog/integrations-core/blob/master/postgres/datadog_checks/postgres/data/conf.yaml.example).

`ENC[...]` is a secret reference. It works only when the corresponding secret backend is configured and the Agent's runtime identity is authorized to fetch that secret. This syntax does not generate or encrypt a password just pasted into YAML. [Agent Secrets Management](https://docs.datadoghq.com/agent/configuration/secrets-management/).

Choose stable secret names per environment and account, storing values in your secret management backend. The Agent workload identity needs read access to only the secrets it uses; avoid pulling all application secrets into the same scope merely for convenience.

After applying changes according to your Agent deployment method, inspect `status`, check output, and related logs. Use the command matching your OS or container; with the Agent CLI on Linux, common diagnostic commands are:

```sh
sudo datadog-agent status
sudo datadog-agent check postgres
```

The `check` command triggers a diagnostic collection run, so run it in a lab or per your environment's operational procedure. Keep useful errors, and strip credentials and sensitive SQL before sharing output. [Agent commands](https://docs.datadoghq.com/agent/configuration/agent-commands/).

In Datadog, verify the instance, freshest data timestamp, and a known lab workload. A green Agent check is local evidence; you still need evidence of data arriving at the right instance on the backend to complete end-to-end verification.

## 11. Expanded permissions require their own justification

### Explain plans and helper functions

When explain plans are needed, prepare helpers per the engine and hosting guide, enable the feature, and retest with a lab query. Do not use missing plans as a reason to grant broad superuser to the Agent.

With `SECURITY DEFINER` helpers, SQL runs with the privileges of the function owner. The DBA must inspect the owner, `search_path`, and `EXECUTE` privileges; by default, execute access on new functions may be granted to `PUBLIC`. PostgreSQL documentation explains how to restrict privileges and avoid untrusted schemas in `search_path`. [PostgreSQL CREATE FUNCTION](https://www.postgresql.org/docs/18/sql-createfunction.html#SQL-CREATEFUNCTION-SECURITY).

A privileged helper is part of the access surface, even if the caller lacks direct table write access. Keep helper definitions in managed migrations with clear ownership and re-verify on upgrades. Do not modify a collection helper into an arbitrary SQL execution function.

### Custom metrics reading application data

Suppose a team wants a metric for "number of pending jobs." Before granting permissions, decide whether a fixed aggregate view suffices to answer the question. The application table may hold payloads that do not belong in the observability system.

Datadog supports `custom_queries`; extra queries reading tables may need corresponding `SELECT` permissions. [Postgres custom metric collection](https://docs.datadoghq.com/integrations/faq/postgres-custom-metric-collection-explained/).

A proposed contract could be:

```text
Input: view reporting.pending_job_count
Output: one numeric value, no customer_id or payload
Collection schedule: defined and impact-tested by ops team
Permissions: USAGE on schema reporting, SELECT on the exact view
Owner: DBA-managed; Agent does not alter view definition
```

This is an illustrative design to evaluate in a real environment. Returning a single number does not automatically make a view cheap; inspect the plan, calculation, and impact as the table grows.

Do not grant `SELECT ON ALL TABLES` or broad default privileges just for one custom metric. If scope genuinely needs to widen, document it as an intentional change and re-verify prior access boundaries.

### Multiple logical databases

The `postgres` bootstrap database does not mean every feature in every database is prepared. Relation metrics, schema metadata, helpers, and custom queries each have their own scope. Datadog provides per-database connection configs or autodiscovery for those needs. [Monitoring multiple databases](https://docs.datadoghq.com/database_monitoring/setup_postgres/rds/#monitoring-multiple-databases-on-a-database-host).

If enabling autodiscovery, verify the actual target list and permissions on every database. Filters in collection configuration control what the Agent chooses to read; they do not replace SQL permissions barring a principal from out-of-scope data.

## 12. Do not copy PostgreSQL permissions directly to other engines

Each engine has a different account, metadata, and monitoring model.

| Engine | What to verify | Mistake to avoid |
|---|---|---|
| PostgreSQL | Monitoring roles, extensions, databases/schemas, and helpers | Equating `pg_monitor` with read access to all tables |
| MySQL | User/host accounts, Performance Schema, and helper procedures | Using app accounts or wildcard hosts unnecessarily |
| SQL Server | Logins, database users, server/database permissions, and features | Granting `sysadmin` to bypass unclassified permission errors |
| Managed services | Engine version, provider limits, and auth mechanisms | Assuming managed admin equals self-hosted superuser |

For MySQL DBM, Datadog's guide distinguishes permissions such as `REPLICATION CLIENT`, `PROCESS`, `SELECT` on `performance_schema`, and permissions/procedures for additional features. The account `datadog@'localhost'` has a different login scope from `datadog@'%'`; choose a host matching the actual connection path. [Self-hosted MySQL DBM](https://docs.datadoghq.com/database_monitoring/setup_mysql/selfhosted/).

For SQL Server, follow the exact version and feature guide; for instance, permissions for server state, object definitions, and extra requirements in `msdb` should not be collapsed into one broad administrative role. [Self-hosted SQL Server DBM](https://docs.datadoghq.com/database_monitoring/setup_sql_server/selfhosted/).

This lesson uses PostgreSQL to illustrate reasoning and verification. Do not run PostgreSQL SQL statements on MySQL or SQL Server, and do not translate privilege names by English meaning and assume equivalence.

## 13. Cloud identity and database identity must be checked separately

In managed environments, at least three things must be distinguished:

1. Which resources/metrics the cloud integration may read via cloud APIs.
2. Which secrets or authentication mechanisms the Agent workload may use.
3. Which SQL objects the database principal may read after authenticating.

Having permission to read a secret does not prove the password inside is still valid. Having IAM permission for authentication does not automatically prove the database user has statistics permissions. Conversely, proper database GRANTs do not open routes or security groups from the Agent to the server.

For RDS PostgreSQL, Datadog provides distinct setup and auth paths, including self-managed configuration or supported automated workflows. Pick one fitting path and verify the principal used during both setup and ongoing collection. [RDS Postgres DBM setup](https://docs.datadoghq.com/database_monitoring/setup_postgres/rds/).

In multi-account/project/subscription setups, record cloud scope alongside database identity. Two instances with the same database name `orders` are not the same source. Link them via inventory, endpoint, Region, and appropriate resource attributes.

## 14. Diagnose by layer, do not escalate permissions by guesswork

| Symptom | First layer to check | Verification action |
|---|---|---|
| Connection open timeout | DNS, route, firewall, and port | Probe from Agent location to exact endpoint |
| Invalid certificate | CA, hostname, expiry, and file access | Match certificate with target and TLS config |
| Authentication failed | User, secret, auth method | Verify principal and active secret version |
| No HBA entry | PostgreSQL auth policy | Check database/user/source/TLS and rule order |
| Permission denied on query | SQL authorization | Identify exact object and collector |
| Extension view missing | Prerequisites or target DB/schema | Check extension and where Agent connects |
| Only sees own session | Monitoring privileges or wrong test sample | Use another user's lab workload on same instance |
| Healthy check, no DBM data | Config and telemetry intake path | Check DBM flag, intake, API key/site, and time |
| Metadata switches source unexpectedly | Endpoint/instance identity | Check failover, pooler, and routing |
| Unintended extra data collected | Collection scope | Check autodiscovery and newly enabled features |

Datadog has a dedicated guide for DBM failing to send data to intake. Hence, a successful SQL login does not prove the Agent-to-Datadog path is clear. [Troubleshooting Database Monitoring](https://docs.datadoghq.com/database_monitoring/troubleshooting/).

When logging an error, retain the collector name, denied object, SQLSTATE if available, instance, timestamp, and latest change. These facts support proposing the exact needed change rather than trying broad privileges blindly and losing sight of what fixed it.

## 15. Manage the lifecycle of credentials and connection sources

Least privilege must be maintained across changes, not only at initial setup. When rotating passwords, updating CAs, moving the Agent, or failing over a database, re-run the probes used during setup.

A rotation workflow can be organized around these milestones:

1. Identify every check using the principal/secret, including writers and replicas.
2. Prepare the new credential using a rotation mechanism supported by engine and secret backend.
3. Update where the Agent retrieves the credential and apply the version-appropriate refresh/reload mechanism.
4. Verify the new connection, check, and fresh data in Datadog.
5. Revoke the old credential once all sources have switched over; watch for reconnection errors.

Exact sequencing depends on whether two credentials can be valid simultaneously or whether user rotation is used. Do not assume updating a secret backend value immediately re-authenticates every already-open connection. In the lab, verify a fresh connection instead of looking only at a pre-rotation session.

When stopping monitoring, remove checks within your ownership scope and revoke unused principals, secret access, and network rules. For shared helpers, schemas, or extensions, check dependencies before dropping them. Stopping one Agent does not mean it is safe to delete cluster-wide supporting objects.

Instance name or tag changes must be managed alongside inventory. Clean, stable names help investigations, yet must continue mapping accurately to the physical or managed instance.

## 16. Observability data also needs boundaries

A user without `SELECT` on business tables can still see information exposed for monitoring. SQL text, table names, database names, or session metadata can carry sensitive context.

DBM normalizes and obfuscates query parameters; object/schema names are not masked the same way. Database logs are a separate collection path and may contain full SQL depending on configuration. [Database Monitoring data collected](https://docs.datadoghq.com/database_monitoring/data_collected/#sensitive-information).

Therefore, test with synthetic data before enabling more collectors. When correlating DBM with logs and APM, document which signals are needed for diagnosis, who can view them, and whether full content is actually needed. Avoid putting secrets, customer names, or personal data into tag values, lab table names, and test SQL comments.

Scoping observability also controls resources and costs. With many logical databases or relations, expand scope incrementally while measuring connection counts, collection query durations, and actual metric volume. A configuration working on a small database does not prove suitability for thousands of tables.

## 17. Lab: hand off an evidenced connection contract

Pick a lab PostgreSQL instance, an Agent, and a synthetic workload. You do not need to enable every DBM feature to meet the permissions and connection-source goals.

Proceed step by step:

1. Record engine/version, hosting, target instance, Agent location, and planned features.
2. Select a per-instance endpoint; identify TCP/TLS or socket path and actual source address.
3. Have the DBA prepare the principal, monitoring role, and prerequisites. Keep setup privileges out of the long-lived Agent account.
4. From the Agent environment, connect as the collection user and confirm user, database, server, and recovery role.
5. Check statistics and observe a lab workload from another user.
6. Run boundary checks against `permission_lab.private_marker`; save both allowed and expected denied results.
7. Configure the check with a secret reference, run diagnostics, and verify data reaches the right instance in Datadog.
8. Test one lab fault such as a wrong secret or wrong TLS hostname, classify the error, and restore the valid config. Do not widen SQL permissions to fix network or certificate errors.

Use this short handoff template:

```text
Collection purpose:
Engine / version / hosting:
Instance or cloud resource:
Endpoint and bootstrap database:
Agent location / observed network source:
Database principal / role membership:
Who holds setup privileges:
Extension / helper / owner:
Enabled features and intentionally disabled features:
TLS or socket authentication:
Secret reference and rotation method:
Passed positive probes:
Passed boundary probes:
Instance identity appearing in Datadog:
Missing data gaps and reasons:
Check owner / revocation procedure:
```

A good handoff clearly states "collects query metrics from instance A, explain plans disabled, no read privileges on business tables." It also specifies what changes are required if a custom metric is added later, instead of leaving the recipient guessing from a YAML file.

You meet the objective when you can explain which collector each permission serves, prove the Agent connects to the right source, and classify errors before changing privileges. Whenever feature scope or topology changes, reuse the contract and probes to keep observability data trustworthy.
